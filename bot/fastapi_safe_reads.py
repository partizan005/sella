"""FastAPI HTTP adapters for DZ safe reads.

Transport/auth/rate-limit concerns stay here; the framework-neutral read logic
lives in ``fastapi_read_service.py``. Every synchronous Supabase operation is
invoked through ``asyncio.to_thread``.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any, Callable

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter, RateLimitDecision
from bot.fastapi_read_service import (
    ADMIN_CHAT_ID,
    CONTROL_PLANE_VERSION,
    normalize_optional_seller_id_hint,
    public_catalog_sync,
    public_home_sync,
    public_product_media_sync,
    run_with_client_sync,
    seller_products_sync,
    session_context_sync,
    verify_seller_sync,
)
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_security import parse_and_verify_init_data


POSTGRES_BIGINT_MAX = 9_223_372_036_854_775_807


def _response(payload: dict[str, Any], *, status: int = 200) -> JSONResponse:
    return JSONResponse(payload, status_code=status)


def _invalid_json_response() -> JSONResponse:
    return _response(
        {
            "ok": False,
            "error": "Invalid JSON",
            "code": "INVALID_JSON",
            "api_version": API_VERSION,
        },
        status=400,
    )


def _invalid_seller_id_response() -> JSONResponse:
    return _response(
        {
            "ok": False,
            "error": "Invalid seller_id",
            "code": "INVALID_SELLER_ID",
            "api_version": API_VERSION,
        },
        status=400,
    )


def _invalid_product_id_response() -> JSONResponse:
    return _response(
        {
            "ok": False,
            "error": "Invalid product_id",
            "code": "INVALID_PRODUCT_ID",
            "api_version": API_VERSION,
        },
        status=400,
    )


def _normalize_public_product_id(value) -> str | None:
    raw = str(value or "").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,18}", raw):
        return None
    try:
        parsed = int(raw)
    except (TypeError, ValueError):
        return None
    if parsed > POSTGRES_BIGINT_MAX:
        return None
    return raw


def _rate_limit_response(decision: RateLimitDecision) -> JSONResponse:
    retry_after = max(1, int(decision.retry_after))
    response = _response(
        {
            "ok": False,
            "error": "Слишком много запросов. Повторите немного позже.",
            "code": "RATE_LIMITED",
            "retry_after": retry_after,
            "api_version": API_VERSION,
        },
        status=429,
    )
    response.headers["Retry-After"] = str(retry_after)
    return response


async def _read_json_object(request: Request) -> dict[str, Any] | None:
    try:
        payload = await request.json()
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


async def _limited(limiter, key: str, *, max_calls: int, window: int):
    decision = await limiter.check(key, max_calls=max_calls, window=window)
    return _rate_limit_response(decision) if decision.limited else None


def register_fastapi_safe_reads(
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

    @app.get("/public-catalog", include_in_schema=False)
    async def public_catalog(request: Request):
        limited = await _limited(
            limiter,
            f"public-catalog:{client_ip(request)}",
            max_calls=180,
            window=60,
        )
        if limited:
            return limited
        shop_slug = str(request.query_params.get("shop") or "").strip().lower()
        if len(shop_slug) > 120 or (
            shop_slug and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", shop_slug)
        ):
            return _response({"ok": False, "error": "Invalid shop"}, status=400)
        try:
            payload = await run_sync(public_catalog_sync, shop_slug)
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except Exception as error:
            print(f"[fastapi_public_catalog] error: {type(error).__name__}", flush=True)
            return _response(
                {
                    "ok": False,
                    "error": "Catalog temporarily unavailable",
                    "api_version": API_VERSION,
                },
                status=500,
            )

    @app.get("/public/product-media", include_in_schema=False)
    async def public_product_media(request: Request):
        product_id = _normalize_public_product_id(
            request.query_params.get("product_id")
        )
        if product_id is None:
            return _invalid_product_id_response()
        limited = await _limited(
            limiter,
            f"public-product-media:{client_ip(request)}",
            max_calls=180,
            window=60,
        )
        if limited:
            return limited
        try:
            payload = await run_sync(public_product_media_sync, product_id)
            if payload is None:
                return _response(
                    {
                        "ok": False,
                        "error": "Product unavailable",
                        "code": "PRODUCT_MEDIA_NOT_FOUND",
                        "api_version": API_VERSION,
                    },
                    status=404,
                )
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except Exception as error:
            print(
                f"[fastapi_public_product_media] error: {type(error).__name__}",
                flush=True,
            )
            return _response(
                {
                    "ok": False,
                    "error": "Product media temporarily unavailable",
                    "api_version": API_VERSION,
                },
                status=500,
            )

    @app.get("/public/home", include_in_schema=False)
    async def public_home(request: Request):
        limited = await _limited(
            limiter,
            f"public-home:{client_ip(request)}",
            max_calls=180,
            window=60,
        )
        if limited:
            return limited
        try:
            payload = await run_sync(public_home_sync)
            return _response({
                "ok": True,
                **payload,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_public_home] error: {type(error).__name__}", flush=True)
            return _response(
                {
                    "ok": False,
                    "error": "Home configuration temporarily unavailable",
                    "fallback_required": True,
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=503,
            )

    @app.post("/session-context", include_in_schema=False)
    async def session_context(request: Request):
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
            return _response(
                {"ok": False, "error": error, "api_version": API_VERSION},
                status=403,
            )
        limited = await _limited(
            limiter,
            f"session-context:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited
        try:
            seller, duplicate_count = await run_sync(session_context_sync, telegram_id)
            return _response({
                "ok": True,
                "telegram_id": str(telegram_id),
                "is_superadmin": str(telegram_id) == ADMIN_CHAT_ID,
                "seller": seller,
                "duplicate_count": duplicate_count,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_session_context] error: {type(error).__name__}", flush=True)
            return _response(
                {"ok": False, "error": "Internal error", "api_version": API_VERSION},
                status=500,
            )

    @app.post("/verify-seller", include_in_schema=False)
    async def verify_seller(request: Request):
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
            return _response(
                {"ok": False, "error": error, "api_version": API_VERSION},
                status=403,
            )
        limited = await _limited(
            limiter,
            f"verify-seller:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited
        requested_seller_id, seller_id_error = normalize_optional_seller_id_hint(
            data.get("seller_id")
        )
        if seller_id_error:
            return _invalid_seller_id_response()
        try:
            seller, duplicate_count = await run_sync(
                verify_seller_sync,
                telegram_id,
                requested_seller_id,
            )
            if not seller:
                return _response(
                    {
                        "ok": False,
                        "error": "Seller not found",
                        "telegram_id": telegram_id,
                        "api_version": API_VERSION,
                    },
                    status=404,
                )
            return _response({
                "ok": True,
                "telegram_id": telegram_id,
                "seller": seller,
                "duplicate_count": duplicate_count,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_verify_seller] error: {type(error).__name__}", flush=True)
            return _response(
                {"ok": False, "error": "Internal error", "api_version": API_VERSION},
                status=500,
            )

    @app.post("/seller-products", include_in_schema=False)
    async def seller_products(request: Request):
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
                verify_seller_sync,
                telegram_id,
                requested_seller_id,
            )
            if not seller:
                return _response({"ok": False, "error": "Seller not found"}, status=403)
            limited = await _limited(
                limiter,
                f"seller-products:{seller['id']}",
                max_calls=60,
                window=60,
            )
            if limited:
                return limited
            confirmed_seller, products, variants = await run_sync(
                seller_products_sync,
                telegram_id,
                requested_seller_id,
            )
            if not confirmed_seller:
                return _response({"ok": False, "error": "Seller not found"}, status=403)
            return _response({
                "ok": True,
                "products": products,
                "variants": variants,
                "api_version": API_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_seller_products] error: {type(error).__name__}", flush=True)
            return _response(
                {
                    "ok": False,
                    "error": "Seller products temporarily unavailable",
                    "api_version": API_VERSION,
                },
                status=500,
            )
