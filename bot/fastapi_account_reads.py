"""FastAPI adapters for authenticated buyer/seller account reads.

Transport/auth/rate-limit concerns stay here. Synchronous Supabase SDK work is
executed only through ``asyncio.to_thread`` using framework-neutral services.
"""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_account_read_service import (
    bounded_int,
    favorites_list_sync,
    my_orders_sync,
    normalize_relation_id,
    seller_orders_sync,
    seller_product_variants_sync,
    seller_profile_sync,
    shop_subscription_status_sync,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import (
    normalize_optional_seller_id_hint,
    run_with_client_sync,
)
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _invalid_seller_id_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


def register_fastapi_account_reads(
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

    @app.post("/favorites/list", include_in_schema=False)
    async def favorites_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter,
            f"favorites-list:{telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited

        limit = bounded_int(data.get("limit"), default=200, minimum=1, maximum=500)
        offset = bounded_int(data.get("offset"), default=0, minimum=0, maximum=10_000)
        try:
            product_ids = await run_sync(
                favorites_list_sync,
                telegram_id,
                limit,
                offset,
            )
            return _response({
                "ok": True,
                "product_ids": product_ids,
                "pagination": {
                    "limit": limit,
                    "offset": offset,
                    "has_more": len(product_ids) == limit,
                },
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_favorites_list] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/shop-subscriptions/status", include_in_schema=False)
    async def shop_subscription_status(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter,
            f"shop-subscription-status:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited

        seller_id, validation_error = normalize_relation_id(
            data.get("seller_id"),
            "seller_id",
        )
        if validation_error:
            return _response(
                {"ok": False, "error": validation_error},
                status=400,
            )
        try:
            subscribed = await run_sync(
                shop_subscription_status_sync,
                telegram_id,
                seller_id,
            )
            return _response({
                "ok": True,
                "seller_id": seller_id,
                "subscribed": subscribed,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(
                f"[fastapi_shop_subscription_status] error: {type(error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/my-orders", include_in_schema=False)
    async def my_orders(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter,
            f"buyer-orders:{telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited

        limit = bounded_int(data.get("limit"), default=100, minimum=1, maximum=200)
        offset = bounded_int(data.get("offset"), default=0, minimum=0, maximum=10_000)
        try:
            rows = await run_sync(my_orders_sync, telegram_id, limit, offset)
            return _response({
                "ok": True,
                "orders": rows,
                "pagination": {
                    "limit": limit,
                    "offset": offset,
                    "has_more": len(rows) == limit,
                },
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_my_orders] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/seller-orders", include_in_schema=False)
    async def seller_orders(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        requested_seller_id, seller_id_error = normalize_optional_seller_id_hint(
            data.get("seller_id")
        )
        if seller_id_error:
            return _invalid_seller_id_response()
        limited = await _limited(
            limiter,
            f"seller-orders:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited

        limit = bounded_int(data.get("limit"), default=100, minimum=1, maximum=200)
        offset = bounded_int(data.get("offset"), default=0, minimum=0, maximum=10_000)
        try:
            seller, rows = await run_sync(
                seller_orders_sync,
                telegram_id,
                requested_seller_id,
                limit,
                offset,
            )
            if not seller:
                return _response({"ok": False, "error": "Seller not found"}, status=403)
            return _response({
                "ok": True,
                "seller_id": seller["id"],
                "orders": rows,
                "pagination": {
                    "limit": limit,
                    "offset": offset,
                    "has_more": len(rows) == limit,
                },
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_seller_orders] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/seller-product-variants", include_in_schema=False)
    async def seller_product_variants(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        requested_seller_id, seller_id_error = normalize_optional_seller_id_hint(
            data.get("seller_id")
        )
        if seller_id_error:
            return _invalid_seller_id_response()
        limited = await _limited(
            limiter,
            f"seller-variants:{telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited
        try:
            seller, variants = await run_sync(
                seller_product_variants_sync,
                telegram_id,
                requested_seller_id,
            )
            if not seller:
                return _response({"ok": False, "error": "Seller not found"}, status=403)
            return _response({
                "ok": True,
                "seller_id": str(seller["id"]),
                "variants": variants,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(
                f"[fastapi_seller_product_variants] error: {type(error).__name__}",
                flush=True,
            )
            return _response(
                {"ok": False, "error": "Inventory unavailable"},
                status=500,
            )

    @app.post("/seller-profile", include_in_schema=False)
    async def seller_profile(request: Request):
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
        if error:
            return _response({"ok": False, "error": error}, status=403)
        requested_seller_id, seller_id_error = normalize_optional_seller_id_hint(
            data.get("seller_id")
        )
        if seller_id_error:
            return _invalid_seller_id_response()
        limited = await _limited(
            limiter,
            f"seller-profile:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited
        try:
            seller, duplicate_count = await run_sync(
                seller_profile_sync,
                telegram_id,
                requested_seller_id,
            )
            if not seller:
                return _response({"ok": False, "error": "Seller not found"}, status=404)
            return _response({
                "ok": True,
                "seller": seller,
                "duplicate_count": duplicate_count,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_seller_profile] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
