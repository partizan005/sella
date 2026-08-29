"""Framework-neutral background housekeeping for the FastAPI runtime.

The legacy aiohttp app currently runs the same three database housekeeping jobs.
This module preserves their RPC authority and timing while moving lifecycle
ownership to FastAPI. Blocking Supabase SDK calls always run in worker threads.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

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
