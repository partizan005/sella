"""FastAPI HTTP adapter for authoritative DZ superadmin seller mutations."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_admin_mutation_service import (
    AdminMutationError,
    SELLER_ACTIONS,
    seller_action_sync,
    set_seller_free_mode_sync,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import ADMIN_CHAT_ID, run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import _invalid_json_response, _limited, _read_json_object, _response
from bot.fastapi_security import parse_and_verify_init_data


def _admin_error(error: AdminMutationError):
    payload: dict[str, Any] = {"ok": False, "error": error.message, "api_version": API_VERSION}
    if error.code:
        payload["code"] = error.code
    return _response(payload, status=error.status)


def register_fastapi_admin_mutations(
    app: FastAPI,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    rate_limiter: FastAPIRateLimiter | None = None,
    verify_init_data: Callable[..., tuple[Any, Any]] = parse_and_verify_init_data,
    service_operation: Callable[..., Any] = seller_action_sync,
    free_mode_operation: Callable[..., Any] = set_seller_free_mode_sync,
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

    @app.post("/seller-action", include_in_schema=False)
    async def seller_action(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required", "api_version": API_VERSION}, status=403)
        telegram_id = str(telegram_id)
        if telegram_id != str(ADMIN_CHAT_ID):
            return _response({"ok": False, "error": "Forbidden", "api_version": API_VERSION}, status=403)

        limited = await _limited(
            limiter,
            f"seller-action:{telegram_id}",
            max_calls=20,
            window=60,
        )
        if limited:
            return limited

        action = str(data.get("action") or "").strip().lower()
        if action not in SELLER_ACTIONS:
            return _response({"ok": False, "error": "Unknown action", "api_version": API_VERSION}, status=400)
        target_telegram_id = str(data.get("telegram_id") or "").strip()
        if not target_telegram_id:
            return _response({"ok": False, "error": "Missing telegram_id", "api_version": API_VERSION}, status=400)

        try:
            result = await run_sync(
                service_operation,
                telegram_id,
                action,
                target_telegram_id,
                data.get("plan"),
                client_ip(request),
                data.get("access_days"),
                data.get("grant_reason"),
            )
            return _response({
                "ok": True,
                "api_version": API_VERSION,
            })
        except AdminMutationError as error:
            return _admin_error(error)
        except Exception as error:
            print(f"[fastapi_seller_action] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error", "api_version": API_VERSION}, status=500)

    @app.post("/seller-free-mode", include_in_schema=False)
    async def seller_free_mode(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required", "api_version": API_VERSION}, status=403)
        telegram_id = str(telegram_id)
        if telegram_id != str(ADMIN_CHAT_ID):
            return _response({"ok": False, "error": "Forbidden", "api_version": API_VERSION}, status=403)

        limited = await _limited(
            limiter,
            f"seller-free-mode:{telegram_id}",
            max_calls=10,
            window=60,
        )
        if limited:
            return limited

        enabled = data.get("enabled")
        if not isinstance(enabled, bool):
            return _response({"ok": False, "error": "enabled must be boolean", "api_version": API_VERSION}, status=400)
        try:
            result = await run_sync(
                free_mode_operation,
                telegram_id,
                enabled,
                data.get("reason"),
                data.get("ai_daily_limit"),
                data.get("ai_daily_global_limit"),
            )
            return _response({
                "ok": True,
                "api_version": API_VERSION,
                "result": result,
            })
        except AdminMutationError as error:
            return _admin_error(error)
        except Exception as error:
            print(f"[fastapi_seller_free_mode] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error", "api_version": API_VERSION}, status=500)
