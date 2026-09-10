"""FastAPI adapters for DZ Control Plane and superadmin read surfaces."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_admin_read_service import control_home_list_sync, superadmin_data_sync
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import ADMIN_CHAT_ID, CONTROL_PLANE_VERSION, run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data
from bot.store_merchandising_service import list_store_controls_sync


SUPERADMIN_SECTIONS = frozenset({
    "access", "overview", "sellers", "pending", "orders", "online", "audit"
})


def register_fastapi_admin_reads(
    app: FastAPI,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    rate_limiter: FastAPIRateLimiter | None = None,
) -> None:
    limiter = rate_limiter or FastAPIRateLimiter(
        supabase_client=supabase_client,
        client_factory=client_factory,
    )

    async def run_sync(operation, *args):
        return await asyncio.to_thread(
            run_with_client_sync,
            operation,
            supabase_client,
            client_factory,
            *args,
        )

    @app.post("/control/home/banners/list", include_in_schema=False)
    async def control_home_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error or str(telegram_id) != str(ADMIN_CHAT_ID):
            return _response(
                {
                    "ok": False,
                    "error": "Forbidden",
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=403,
            )
        limited = await _limited(
            limiter,
            f"control-home-read:{telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited
        try:
            payload = await run_sync(control_home_list_sync)
            return _response({
                "ok": True,
                **payload,
                "telegram_id": str(telegram_id),
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_control_home_list] error: {type(error).__name__}", flush=True)
            return _response({
                "ok": False,
                "error": "Control data unavailable",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=500)

    @app.post("/control/stores/list", include_in_schema=False)
    async def control_stores_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error or str(telegram_id) != str(ADMIN_CHAT_ID):
            return _response(
                {
                    "ok": False,
                    "error": "Forbidden",
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=403,
            )
        limited = await _limited(
            limiter,
            f"control-stores-read:{telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited
        try:
            payload = await run_sync(list_store_controls_sync)
            return _response({
                "ok": True,
                **payload,
                "telegram_id": str(telegram_id),
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_control_stores_list] error: {type(error).__name__}", flush=True)
            return _response({
                "ok": False,
                "error": "Store control data unavailable",
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            }, status=500)

    @app.post("/superadmin-data", include_in_schema=False)
    async def superadmin_data(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        limited = await _limited(
            limiter,
            f"auth-ip:{client_ip(request)}",
            max_calls=120,
            window=60,
        )
        if limited:
            return limited
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error or str(telegram_id) != str(ADMIN_CHAT_ID):
            return _response({"ok": False, "error": "Forbidden"}, status=403)
        limited = await _limited(
            limiter,
            f"superadmin:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited

        section = str(data.get("section") or "access").strip().lower()
        if section not in SUPERADMIN_SECTIONS:
            return _response({"ok": False, "error": "Invalid section"}, status=400)
        if section == "access":
            return _response({
                "ok": True,
                "telegram_id": str(telegram_id),
                "api_version": API_VERSION,
            })
        try:
            payload = await run_sync(superadmin_data_sync, section)
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except Exception as error:
            print(f"[fastapi_superadmin_data] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
