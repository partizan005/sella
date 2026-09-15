"""FastAPI read adapters for buyer and seller return requests."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_account_read_service import bounded_int
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import (
    normalize_optional_seller_id_hint,
    resolve_seller_for_user_sync,
    run_with_client_sync,
)
from bot.fastapi_return_read_service import (
    buyer_returns_list_sync,
    seller_returns_list_sync,
)
from bot.fastapi_return_service import seller_has_normal_return_authority
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _invalid_seller_id_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


def register_fastapi_return_reads(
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

    @app.post("/returns/list", include_in_schema=False)
    async def returns_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        buyer_id = str(telegram_id)
        limited = await _limited(
            limiter,
            f"returns-list:{buyer_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited
        limit = bounded_int(data.get("limit"), default=50, minimum=1, maximum=100)
        offset = bounded_int(data.get("offset"), default=0, minimum=0, maximum=10_000)
        try:
            rows = await run_sync(
                buyer_returns_list_sync,
                buyer_id,
                limit,
                offset,
            )
            return _response({"ok": True, "requests": rows, "api_version": API_VERSION})
        except Exception as error:
            print(f"[fastapi_returns_list] error={type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/seller-returns/list", include_in_schema=False)
    async def seller_returns_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        requested_seller_id, seller_id_error = normalize_optional_seller_id_hint(
            data.get("seller_id")
        )
        if seller_id_error:
            return _invalid_seller_id_response()
        try:
            seller, _ = await run_sync(
                resolve_seller_for_user_sync,
                str(telegram_id),
                requested_seller_id,
            )
            if not seller:
                return _response({"ok": False, "error": "Seller not found"}, status=404)
            if not seller_has_normal_return_authority(seller):
                return _response(
                    {
                        "ok": False,
                        "error": "Seller return access denied",
                        "code": "SELLER_RETURN_ACCESS_DENIED",
                    },
                    status=403,
                )
            seller_id = str(seller["id"])
            limited = await _limited(
                limiter,
                f"seller-returns-list:{seller_id}",
                max_calls=30,
                window=60,
            )
            if limited:
                return limited
            limit = bounded_int(data.get("limit"), default=50, minimum=1, maximum=100)
            offset = bounded_int(data.get("offset"), default=0, minimum=0, maximum=10_000)
            rows = await run_sync(
                seller_returns_list_sync,
                seller_id,
                limit,
                offset,
            )
            return _response({"ok": True, "requests": rows, "api_version": API_VERSION})
        except Exception as error:
            print(f"[fastapi_seller_returns_list] error={type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
