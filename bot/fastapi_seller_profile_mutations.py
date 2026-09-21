"""FastAPI adapters for seller shop-profile mutations."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import resolve_seller_for_user_sync, run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data
from bot.fastapi_seller_profile_mutation_service import (
    SellerProfileMutationError,
    update_logo_sync,
    update_shop_sync,
)


_SHOP_FIELDS = (
    "shop_name",
    "description",
    "instagram",
    "phone",
    "delivery_info",
    "return_policy",
    "pickup_city",
    "pickup_address",
)


def _service_error_response(error: SellerProfileMutationError):
    payload = {"ok": False, "error": error.message}
    if error.code:
        payload["code"] = error.code
        payload["api_version"] = API_VERSION
    return _response(payload, status=error.status)


def register_fastapi_seller_profile_mutations(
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

    async def resolve_for_rate_limit(telegram_id: str, requested_seller_id: str | None):
        seller, _ = await run_sync(
            resolve_seller_for_user_sync,
            str(telegram_id),
            requested_seller_id,
        )
        if not seller:
            return None, _response(
                {"ok": False, "error": "Seller not found"},
                status=404,
            )
        limited = await _limited(
            limiter,
            f"seller-profile-write:{seller['id']}",
            max_calls=20,
            window=60,
        )
        if limited:
            return None, limited
        return seller, None

    @app.post("/update-shop", include_in_schema=False)
    async def update_shop(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()

        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error:
            return _response({"ok": False, "error": auth_error}, status=403)

        requested_seller_id = str(data.get("seller_id") or "").strip() or None
        _, early_response = await resolve_for_rate_limit(
            str(telegram_id),
            requested_seller_id,
        )
        if early_response:
            return early_response

        fields = {field: data.get(field) for field in _SHOP_FIELDS}
        try:
            saved_slug, saved_seller = await run_sync(
                update_shop_sync,
                str(telegram_id),
                requested_seller_id,
                fields,
                client_ip(request),
            )
            return _response({
                "ok": True,
                "slug": saved_slug,
                "seller": saved_seller,
                "api_version": API_VERSION,
            })
        except SellerProfileMutationError as error:
            return _service_error_response(error)
        except Exception as error:
            print(f"[fastapi_update_shop] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/update-logo", include_in_schema=False)
    async def update_logo(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()

        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error:
            return _response({"ok": False, "error": "Auth required"}, status=403)

        requested_seller_id = str(data.get("seller_id") or "").strip() or None
        _, early_response = await resolve_for_rate_limit(
            str(telegram_id),
            requested_seller_id,
        )
        if early_response:
            return early_response

        try:
            saved_seller = await run_sync(
                update_logo_sync,
                str(telegram_id),
                requested_seller_id,
                data.get("logo") or "",
                client_ip(request),
            )
            return _response({
                "ok": True,
                "seller": saved_seller,
                "api_version": API_VERSION,
            })
        except SellerProfileMutationError as error:
            return _service_error_response(error)
        except Exception as error:
            print(f"[fastapi_update_logo] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
