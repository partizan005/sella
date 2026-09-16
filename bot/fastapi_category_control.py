"""FastAPI adapters for DZ marketplace category taxonomy authority."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.category_control_service import (
    CategoryControlError,
    list_control_categories_sync,
    list_public_categories_sync,
    save_category_sync,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import ADMIN_CHAT_ID, CONTROL_PLANE_VERSION, run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import _invalid_json_response, _limited, _read_json_object, _response
from bot.fastapi_security import parse_and_verify_init_data


def _category_error(error: CategoryControlError):
    payload: dict[str, Any] = {
        "ok": False,
        "error": error.message,
        "api_version": API_VERSION,
        "control_plane_version": CONTROL_PLANE_VERSION,
    }
    if error.code:
        payload["code"] = error.code
    return _response(payload, status=error.status)


def register_fastapi_category_control(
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

    async def authorize(init_data: str, *, scope: str):
        telegram_id, error = parse_and_verify_init_data(init_data)
        if error or str(telegram_id) != str(ADMIN_CHAT_ID):
            return None, _response(
                {
                    "ok": False,
                    "error": "Forbidden",
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=403,
            )
        telegram_id = str(telegram_id)
        limited = await _limited(
            limiter,
            f"{scope}:{telegram_id}",
            max_calls=30,
            window=60,
        )
        return (None, limited) if limited else (telegram_id, None)

    @app.get("/public/categories", include_in_schema=False)
    async def public_categories(request: Request):
        limited = await _limited(
            limiter,
            f"public-categories:{client_ip(request)}",
            max_calls=180,
            window=60,
        )
        if limited:
            return limited
        try:
            categories, fallback = await run_sync(list_public_categories_sync)
            return _response(
                {
                    "ok": True,
                    "categories": categories,
                    "fallback": fallback,
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                }
            )
        except Exception as error:
            print(
                f"[fastapi_public_categories] error: {type(error).__name__}",
                flush=True,
            )
            return _response(
                {
                    "ok": False,
                    "error": "Category configuration temporarily unavailable",
                    "fallback_required": True,
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=503,
            )

    @app.post("/control/categories/list", include_in_schema=False)
    async def control_categories_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize(
            data.get("init_data", ""),
            scope="control-categories-read",
        )
        if denied:
            return denied
        try:
            categories = await run_sync(list_control_categories_sync)
            return _response(
                {
                    "ok": True,
                    "categories": categories,
                    "telegram_id": telegram_id,
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                }
            )
        except Exception as error:
            print(
                f"[fastapi_control_categories_list] error: {type(error).__name__}",
                flush=True,
            )
            return _response(
                {
                    "ok": False,
                    "error": "Category control data unavailable",
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=500,
            )

    @app.post("/control/categories/save", include_in_schema=False)
    async def control_categories_save(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize(
            data.get("init_data", ""),
            scope="control-categories-write",
        )
        if denied:
            return denied
        try:
            payload = await run_sync(
                save_category_sync,
                telegram_id,
                data,
                client_ip(request),
            )
            return _response(
                {
                    "ok": True,
                    **payload,
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                }
            )
        except CategoryControlError as error:
            return _category_error(error)
        except Exception as error:
            print(
                f"[fastapi_control_categories_save] error: {type(error).__name__}",
                flush=True,
            )
            return _response(
                {
                    "ok": False,
                    "error": "Category was not saved",
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=500,
            )
