"""Framework-neutral background housekeeping for the FastAPI runtime.

The legacy aiohttp app currently runs the same three database housekeeping jobs.
This module preserves their RPC authority and timing while moving lifecycle
ownership to FastAPI. Blocking Supabase SDK calls always run in worker threads.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.fastapi_admin_mutation_service import (
    FREE_PRODUCT_LIMIT,
    hide_products_over_limit_sync,
)
from bot.dz_db_contract import (
    CLEANUP_ONLINE_USERS_RPC,
    CLEANUP_RATE_LIMITS_RPC,
    RELEASE_EXPIRED_RESERVATIONS_RPC,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_runtime_config import background_worker_config
from bot.observability import log_event


ClientFactory = Callable[[], Any]


def _rpc_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data if isinstance(data, dict) else {}


def _scalar_int(response: Any) -> int:
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    try:
        return max(0, int(data or 0))
    except (TypeError, ValueError):
        return 0


class FastAPIBackgroundWorkers:
    """Own the three proven housekeeping loops and stop them deterministically."""

    def __init__(
        self,
        *,
        client_factory: ClientFactory = create_server_supabase_client,
        config: dict[str, int] | None = None,
    ) -> None:
        self.client_factory = client_factory
        self.config = dict(config or background_worker_config())
        self._tasks: dict[str, asyncio.Task[None]] = {}

    @property
    def running(self) -> bool:
        return bool(self._tasks) and all(
            not task.done() for task in self._tasks.values()
        )

    @property
    def task_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._tasks))

    def _release_expired_reservations_sync(self) -> int:
        client = self.client_factory()
        response = client.rpc(
            RELEASE_EXPIRED_RESERVATIONS_RPC,
            {"p_limit": 100},
        ).execute()
        payload = _rpc_payload(response)
        try:
            return max(0, int(payload.get("released_count") or 0))
        except (TypeError, ValueError):
            return 0

    def _cleanup_rate_limits_sync(self) -> int:
        client = self.client_factory()
        response = client.rpc(
            CLEANUP_RATE_LIMITS_RPC,
            {
                "p_max_age_hours": int(
                    self.config["rate_limit_retention_hours"]
                )
            },
        ).execute()
        return _scalar_int(response)

    def _cleanup_online_users_sync(self) -> int:
        client = self.client_factory()
        response = client.rpc(
            CLEANUP_ONLINE_USERS_RPC,
            {
                "p_retention_seconds": int(
                    self.config["online_retention_seconds"]
                )
            },
        ).execute()
        return _scalar_int(response)


    def _reconcile_expired_seller_entitlements_sync(self) -> tuple[int, int]:
        client = self.client_factory()
        now = datetime.now(timezone.utc)
        response = (
            client.table("sellers")
            .select("id,plan,plan_expires_at")
            .in_("plan", ["basic", "pro", "vip"])
            .lte("plan_expires_at", now.isoformat())
            .order("plan_expires_at")
            .limit(100)
            .execute()
        )

        reconciled = 0
        hidden_total = 0
        for seller in response.data or []:
            seller_id = str(seller.get("id") or "").strip()
            previous_plan = str(seller.get("plan") or "").strip().lower()
            if not seller_id or previous_plan not in {"basic", "pro", "vip"}:
                continue

            request_id = append_audit_event_sync(
                client,
                actor_telegram_id="system",
                actor_role="system",
                seller_id=seller_id,
                action="seller.plan_expired",
                entity_type="seller",
                entity_id=seller_id,
                outcome="requested",
                metadata={"previous_plan": previous_plan, "target_plan": "free"},
                required=True,
            )
            if not request_id:
                continue

            try:
                hidden = hide_products_over_limit_sync(
                    client,
                    seller_id,
                    FREE_PRODUCT_LIMIT,
                    raise_on_error=True,
                )
                (
                    client.table("sellers")
                    .update({"plan": "free", "plan_expires_at": None})
                    .eq("id", seller_id)
                    .execute()
                )
            except Exception as error:
                append_audit_event_sync(
                    client,
                    actor_telegram_id="system",
                    actor_role="system",
                    seller_id=seller_id,
                    action="seller.plan_expired",
                    entity_type="seller",
                    entity_id=seller_id,
                    outcome="failure",
                    request_id=request_id,
                    metadata={
                        "previous_plan": previous_plan,
                        "target_plan": "free",
                        "error_code": type(error).__name__,
                    },
                    required=False,
                )
                continue

            append_audit_event_sync(
                client,
                actor_telegram_id="system",
                actor_role="system",
                seller_id=seller_id,
                action="seller.plan_expired",
                entity_type="seller",
                entity_id=seller_id,
                outcome="success",
                request_id=request_id,
                metadata={
                    "previous_plan": previous_plan,
                    "target_plan": "free",
                    "hidden_products": hidden,
                },
                required=False,
            )
            reconciled += 1
            hidden_total += hidden

        return reconciled, hidden_total

    async def _reservation_loop(self) -> None:
        while True:
            try:
                released = await asyncio.to_thread(
                    self._release_expired_reservations_sync
                )
                if released:
                    log_event(
                        "reservation_worker.released",
                        component="reservations",
                        state="released",
                    )
                reconciled, hidden = await asyncio.to_thread(
                    self._reconcile_expired_seller_entitlements_sync
                )
                if reconciled:
                    log_event(
                        "seller_entitlement_worker.reconciled",
                        component="seller_entitlements",
                        state="reconciled",
                        reconciled_count=reconciled,
                        hidden_products=hidden,
                    )
            except asyncio.CancelledError:
                raise
            except Exception as error:
                log_event(
                    "reservation_worker.failed",
                    level="error",
                    component="reservations",
                    error_type=type(error).__name__,
                    reason_code="retry_next_sweep",
                )
            await asyncio.sleep(self.config["reservation_sweep_seconds"])

    async def _rate_limit_loop(self) -> None:
        while True:
            try:
                deleted = await asyncio.to_thread(
                    self._cleanup_rate_limits_sync
                )
                if deleted:
                    log_event(
                        "rate_limit_worker.cleaned",
                        component="rate_limit",
                        state="cleaned",
                    )
            except asyncio.CancelledError:
                raise
            except Exception as error:
                log_event(
                    "rate_limit_worker.failed",
                    level="error",
                    component="rate_limit",
                    error_type=type(error).__name__,
                    reason_code="retry_next_sweep",
                )
            await asyncio.sleep(self.config["rate_limit_cleanup_seconds"])

    async def _online_presence_loop(self) -> None:
        while True:
            try:
                deleted = await asyncio.to_thread(
                    self._cleanup_online_users_sync
                )
                if deleted:
                    log_event(
                        "online_presence_worker.cleaned",
                        component="online_presence",
                        state="cleaned",
                    )
            except asyncio.CancelledError:
                raise
            except Exception as error:
                log_event(
                    "online_presence_worker.failed",
                    level="error",
                    component="online_presence",
                    error_type=type(error).__name__,
                    reason_code="retry_next_sweep",
                )
            await asyncio.sleep(self.config["online_cleanup_seconds"])

    async def start(self) -> None:
        if self._tasks:
            return
        self._tasks = {
            "reservation_expiry": asyncio.create_task(
                self._reservation_loop(),
                name="dz-fastapi-reservation-expiry",
            ),
            "rate_limit_cleanup": asyncio.create_task(
                self._rate_limit_loop(),
                name="dz-fastapi-rate-limit-cleanup",
            ),
            "online_presence_cleanup": asyncio.create_task(
                self._online_presence_loop(),
                name="dz-fastapi-online-presence-cleanup",
            ),
        }
        log_event(
            "api.background_workers.started",
            component="housekeeping",
            state="running",
        )

    async def stop(self) -> None:
        if not self._tasks:
            return
        tasks = list(self._tasks.values())
        self._tasks = {}
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        log_event(
            "api.background_workers.stopped",
            component="housekeeping",
            state="stopped",
        )
