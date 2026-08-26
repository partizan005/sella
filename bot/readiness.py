"""Cached, dependency-aware readiness for the DZ API process."""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any

from observability import (
    capture_exception,
    log_event,
    observability_status,
)


DATABASE_CHECK_TABLE = "nevo_runtime_leases"
DEFAULT_CACHE_TTL_SECONDS = 15.0
DEFAULT_FAILURE_CACHE_TTL_SECONDS = 5.0
DEFAULT_DATABASE_TIMEOUT_SECONDS = 3.0


def _bounded_float(
    env_name: str,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    try:
        value = float(os.getenv(env_name, str(default)).strip())
    except (TypeError, ValueError):
        return default
    return min(maximum, max(minimum, value))


class ApiReadinessProbe:
    """Keep health probes cheap while still proving database connectivity."""

    def __init__(self, *, app: Any, supabase: Any, api_version: str):
        self.app = app
        self.supabase = supabase
        self.api_version = api_version
        self.cache_ttl = _bounded_float(
            "READINESS_CACHE_TTL_SECONDS",
            DEFAULT_CACHE_TTL_SECONDS,
            2.0,
            60.0,
        )
        self.failure_cache_ttl = _bounded_float(
            "READINESS_FAILURE_CACHE_TTL_SECONDS",
            DEFAULT_FAILURE_CACHE_TTL_SECONDS,
            1.0,
            30.0,
        )
        self.database_timeout = _bounded_float(
            "READINESS_DATABASE_TIMEOUT_SECONDS",
            DEFAULT_DATABASE_TIMEOUT_SECONDS,
            0.5,
            10.0,
        )
        self._lock = asyncio.Lock()
        self._cached_at = 0.0
        self._cached_database: dict[str, Any] | None = None
        self._last_signature: tuple[Any, ...] | None = None

    def _database_query(self) -> None:
        response = (
            self.supabase.table(DATABASE_CHECK_TABLE)
            .select("lease_name")
            .limit(1)
            .execute()
        )
        if not hasattr(response, "data"):
            raise RuntimeError("Supabase readiness response has no data field")

    async def _refresh_database(self) -> dict[str, Any]:
        started_at = time.monotonic()
        failure: BaseException | None = None
        try:
            await asyncio.wait_for(
                asyncio.to_thread(self._database_query),
                timeout=self.database_timeout,
            )
            result = {
                "ok": True,
                "status": "ready",
                "latency_ms": round((time.monotonic() - started_at) * 1000, 1),
            }
        except asyncio.TimeoutError as error:
            failure = error
            result = {
                "ok": False,
                "status": "timeout",
                "latency_ms": round((time.monotonic() - started_at) * 1000, 1),
            }
        except Exception as error:
            failure = error
            result = {
                "ok": False,
                "status": "unavailable",
                "latency_ms": round((time.monotonic() - started_at) * 1000, 1),
            }

        previous_status = (
            str(self._cached_database.get("status"))
            if self._cached_database
            else "unknown"
        )
        if failure is not None and previous_status not in {"timeout", "unavailable"}:
            capture_exception(
                failure,
                event="readiness.database_failed",
                component="database",
                status=result["status"],
            )
        return result

    async def database(self) -> tuple[dict[str, Any], bool]:
        now = time.monotonic()
        if self._cached_database is not None:
            ttl = (
                self.cache_ttl
                if self._cached_database["ok"]
                else self.failure_cache_ttl
            )
            if now - self._cached_at < ttl:
                return dict(self._cached_database), True

        async with self._lock:
            now = time.monotonic()
            if self._cached_database is not None:
                ttl = (
                    self.cache_ttl
                    if self._cached_database["ok"]
                    else self.failure_cache_ttl
                )
                if now - self._cached_at < ttl:
                    return dict(self._cached_database), True

            refreshed = await self._refresh_database()
            self._cached_database = dict(refreshed)
            self._cached_at = time.monotonic()
            return refreshed, False

    def seller_webhook(self) -> dict[str, Any]:
        enabled = bool(self.app.get("dz_seller_webhook_enabled", False))
        configured = bool(self.app.get("dz_seller_webhook_configured", False))
        ready = bool(self.app.get("dz_seller_webhook_ready", False))
        runtime_status = str(
            self.app.get("dz_seller_webhook_status", "disabled")
        )

        if not enabled:
            return {
                "ok": True,
                "status": "disabled",
                "required": False,
            }
        if not configured:
            return {
                "ok": False,
                "status": "config_invalid",
                "required": True,
            }
        return {
            "ok": ready,
            "status": "ready" if ready else runtime_status or "registering",
            "required": True,
        }

    def seller_payments(self) -> dict[str, Any]:
        """Expose Stars as required and Platega as an optional external rail."""
        if not bool(self.app.get("dz_seller_webhook_enabled", False)):
            disabled = {
                "ok": True,
                "status": "disabled",
                "required": False,
            }
            return {
                "ok": True,
                "status": "disabled",
                "required": False,
                "provider": "telegram_stars",
                "providers": {
                    "telegram_stars": dict(disabled),
                    "platega": dict(disabled),
                },
            }

        stars_enabled = bool(
            self.app.get("dz_seller_payment_checkout_enabled", False)
        )
        stars_status = str(
            self.app.get(
                "dz_seller_payment_checkout_status",
                "config_invalid",
            )
        )
        platega_enabled = bool(
            self.app.get("dz_seller_platega_checkout_enabled", False)
        )
        platega_status = str(
            self.app.get(
                "dz_seller_platega_checkout_status",
                "disabled",
            )
        )

        stars = {
            "ok": stars_enabled,
            "status": "ready" if stars_enabled else stars_status,
            "required": True,
        }
        platega = {
            "ok": platega_enabled,
            "status": "ready" if platega_enabled else platega_status,
            "required": False,
        }
        return {
            # Core API readiness intentionally follows the required Stars rail.
            # An optional Platega configuration/provider issue stays visible but
            # cannot take the whole seller/API runtime down.
            "ok": stars["ok"],
            "status": stars["status"],
            "required": True,
            "provider": "telegram_stars",
            "providers": {
                "telegram_stars": stars,
                "platega": platega,
            },
        }

    async def snapshot(self) -> dict[str, Any]:
        database, cached = await self.database()
        seller_webhook = self.seller_webhook()
        seller_payments = self.seller_payments()
        ready = bool(
            database["ok"]
            and seller_webhook["ok"]
            and seller_payments["ok"]
        )
        platega_status = str(
            seller_payments.get("providers", {})
            .get("platega", {})
            .get("status", "disabled")
        )
        signature = (
            ready,
            database["status"],
            seller_webhook["status"],
            seller_payments["status"],
            platega_status,
        )
        if signature != self._last_signature:
            log_event(
                "readiness.state_changed",
                level="info" if ready else "error",
                ready=ready,
                database_status=database["status"],
                seller_webhook_status=seller_webhook["status"],
                seller_payment_status=seller_payments["status"],
                seller_platega_status=platega_status,
            )
            self._last_signature = signature

        database["cached"] = cached
        return {
            "ok": ready,
            "ready": ready,
            "service": "nevo-api",
            "api_version": self.api_version,
            "checks": {
                "database": database,
                "seller_webhook": seller_webhook,
                "seller_payments": seller_payments,
            },
            "observability": observability_status(),
        }


def register_api_readiness(app: Any, *, supabase: Any, api_version: str) -> None:
    """Register /health/ready before aiohttp freezes the application router."""

    from aiohttp import web

    probe = ApiReadinessProbe(
        app=app,
        supabase=supabase,
        api_version=api_version,
    )
    app["api_readiness_probe"] = probe

    async def health_ready(request: Any) -> Any:
        payload = await probe.snapshot()
        payload["request_id"] = request.get("request_id", "")
        return web.json_response(
            payload,
            status=200 if payload["ready"] else 503,
        )

    app.router.add_get("/health/ready", health_ready)
