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
PLATEGA_PAYMENTS_ENABLED_ENV = "DZ_PLATEGA_PAYMENTS_ENABLED"
PLATEGA_MERCHANT_ENV = "PLATEGA_MERCHANT_ID"
PLATEGA_SECRET_ENV = "PLATEGA_SECRET"
_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})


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


def _env_enabled(env_name: str) -> bool:
    return os.getenv(env_name, "").strip().lower() in _TRUE_VALUES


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
        if not _env_enabled(PLATEGA_PAYMENTS_ENABLED_ENV):
            return {
                "ok": True,
                "status": "disabled",
                "required": False,
            }

        merchant_present = bool(os.getenv(PLATEGA_MERCHANT_ENV, "").strip())
        secret_present = bool(os.getenv(PLATEGA_SECRET_ENV, "").strip())
        if not merchant_present or not secret_present:
            return {
                "ok": False,
                "status": "config_invalid",
                "required": True,
            }

        enabled = bool(
            self.app.get("dz_seller_payment_checkout_enabled", False)
        )
        runtime_status = str(
            self.app.get(
                "dz_seller_payment_checkout_status",
                "config_invalid",
            )
        )
        return {
            "ok": enabled,
            "status": "ready" if enabled else runtime_status,
            "required": True,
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
        signature = (
            ready,
            database["status"],
            seller_webhook["status"],
            seller_payments["status"],
        )
        if signature != self._last_signature:
            log_event(
                "readiness.state_changed",
                level="info" if ready else "error",
                ready=ready,
                database_status=database["status"],
                seller_webhook_status=seller_webhook["status"],
                seller_payment_status=seller_payments["status"],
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
