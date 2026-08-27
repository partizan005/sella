"""FastAPI adapters for review reads and seller analytics.

Transport, Telegram authentication and distributed rate limiting stay here.
Synchronous Supabase work is always delegated to the framework-neutral service
through ``asyncio.to_thread``.
"""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_account_read_service import bounded_int, normalize_relation_id
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import (
    normalize_optional_seller_id_hint,
    resolve_seller_for_user_sync,
    run_with_client_sync,
)
from bot.fastapi_review_read_service import (
    public_reviews_sync,
    review_eligibility_sync,
    reviews_check_sync,
    seller_analytics_sync,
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


def register_fastapi_review_reads(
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

    @app.post("/reviews/check", include_in_schema=False)
    async def reviews_check(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        buyer_telegram_id, auth_error = parse_and_verify_init_data(
            data.get("init_data", "")
        )
        if auth_error or not buyer_telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter,
            f"reviews-check:{buyer_telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited

        raw_targets = data.get("items") or []
        if not isinstance(raw_targets, list):
            return _response({"ok": False, "error": "Invalid items"}, status=400)
        targets = []
        seen = set()
        for raw in raw_targets[:100]:
            if not isinstance(raw, dict):
                continue
            order_id, order_error = normalize_relation_id(
                raw.get("order_id"), "order_id"
            )
            product_id, product_error = normalize_relation_id(
                raw.get("product_id"), "product_id"
            )
            if order_error or product_error:
                continue
            key = (order_id, product_id)
            if key in seen:
                continue
            seen.add(key)
            targets.append(key)

        try:
            reviews = await run_sync(
                reviews_check_sync,
                str(buyer_telegram_id),
                targets,
            )
            return _response({
                "ok": True,
                "reviews": reviews,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_reviews_check] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/reviews/eligibility", include_in_schema=False)
    async def review_eligibility(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        buyer_telegram_id, auth_error = parse_and_verify_init_data(
            data.get("init_data", "")
        )
        if auth_error or not buyer_telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter,
            f"review-eligibility:{buyer_telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited

        product_id, product_error = normalize_relation_id(
            data.get("product_id"), "product_id"
        )
        if product_error:
            return _response({"ok": False, "error": "Missing product_id"}, status=400)
        requested_order_id = None
        if data.get("order_id") not in (None, ""):
            requested_order_id, order_error = normalize_relation_id(
                data.get("order_id"), "order_id"
            )
            if order_error:
                return _response({"ok": False, "error": "Invalid order_id"}, status=400)

        try:
            payload = await run_sync(
                review_eligibility_sync,
                str(buyer_telegram_id),
                product_id,
                requested_order_id,
            )
            if payload.get("product_found") is False:
                return _response({"ok": False, "error": "Product not found"}, status=404)
            payload = dict(payload)
            payload.pop("product_found", None)
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except Exception as error:
            print(
                f"[fastapi_review_eligibility] error: {type(error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/reviews/public", include_in_schema=False)
    async def public_reviews(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        limited = await _limited(
            limiter,
            f"reviews-public:{client_ip(request)}",
            max_calls=120,
            window=60,
        )
        if limited:
            return limited

        raw_product_ids = data.get("product_ids")
        if raw_product_ids is None and data.get("product_id") not in (None, ""):
            raw_product_ids = [data.get("product_id")]
        if raw_product_ids is None:
            raw_product_ids = []
        if not isinstance(raw_product_ids, list):
            return _response({"ok": False, "error": "Invalid product_ids"}, status=400)

        product_ids = []
        seen = set()
        for raw_id in raw_product_ids[:100]:
            product_id, product_error = normalize_relation_id(raw_id, "product_id")
            if product_error or product_id in seen:
                continue
            seen.add(product_id)
            product_ids.append(product_id)

        seller_id = None
        if data.get("seller_id") not in (None, ""):
            seller_id, seller_error = normalize_relation_id(
                data.get("seller_id"), "seller_id"
            )
            if seller_error:
                return _response({"ok": False, "error": "Invalid seller_id"}, status=400)

        default_include = len(product_ids) == 1
        include_reviews = bool(data.get("include_reviews", default_include))
        limit = bounded_int(data.get("limit"), default=50, minimum=1, maximum=100)
        offset = bounded_int(data.get("offset"), default=0, minimum=0, maximum=10_000)
        try:
            payload = await run_sync(
                public_reviews_sync,
                product_ids,
                seller_id,
                include_reviews,
                limit,
                offset,
            )
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except Exception as error:
            print(f"[fastapi_public_reviews] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/seller-analytics", include_in_schema=False)
    async def seller_analytics(request: Request):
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

        try:
            seller, _ = await run_sync(
                resolve_seller_for_user_sync,
                str(telegram_id),
                requested_seller_id,
            )
            if not seller:
                return _response({"ok": False, "error": "Seller not found"}, status=404)
            limited = await _limited(
                limiter,
                f"seller-analytics:{seller['id']}",
                max_calls=30,
                window=60,
            )
            if limited:
                return limited
            payload = await run_sync(
                seller_analytics_sync,
                str(telegram_id),
                requested_seller_id,
            )
            if payload is None:
                return _response({"ok": False, "error": "Seller not found"}, status=404)
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except Exception as error:
            print(f"[fastapi_seller_analytics] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
