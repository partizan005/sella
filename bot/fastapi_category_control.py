"""FastAPI adapters for DZ taxonomy authority."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.category_control_service import (
    CategoryControlError,
    archive_category_sync,
    archive_subcategory_sync,
    create_category_sync,
    create_subcategory_sync,
    list_control_categories_sync,
    list_public_categories_sync,
    list_seller_taxonomy_sync,
    save_category_sync,
    save_subcategory_sync,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import (
    ADMIN_CHAT_ID,
    CONTROL_PLANE_VERSION,
    resolve_seller_for_user_sync,
    run_with_client_sync,
)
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

    async def authorize_superadmin(init_data: str, *, scope: str):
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
            print(f"[fastapi_public_categories] error: {type(error).__name__}", flush=True)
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

    @app.post("/seller/taxonomy", include_in_schema=False)
    async def seller_taxonomy(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error or not telegram_id:
            return _response({"ok": False, "error": "Forbidden"}, status=403)
        limited = await _limited(
            limiter,
            f"seller-taxonomy:{telegram_id}",
            max_calls=60,
            window=60,
        )
        if limited:
            return limited
        seller, _ = await run_sync(
            resolve_seller_for_user_sync,
            str(telegram_id),
            data.get("seller_id"),
        )
        if not seller or str(seller.get("status") or "") != "active":
            return _response({"ok": False, "error": "Seller not active"}, status=403)
        try:
            categories = await run_sync(list_seller_taxonomy_sync)
            return _response({
                "ok": True,
                "categories": categories,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except Exception as taxonomy_error:
            print(f"[fastapi_seller_taxonomy] error: {type(taxonomy_error).__name__}", flush=True)
            return _response(
                {"ok": False, "error": "Seller taxonomy unavailable", "api_version": API_VERSION},
                status=503,
            )

    @app.post("/control/categories/list", include_in_schema=False)
    async def control_categories_list(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize_superadmin(
            data.get("init_data", ""),
            scope="control-categories-read",
        )
        if denied:
            return denied
        try:
            categories = await run_sync(list_control_categories_sync)
            return _response({
                "ok": True,
                "categories": categories,
                "telegram_id": telegram_id,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except Exception as error:
            print(f"[fastapi_control_categories_list] error: {type(error).__name__}", flush=True)
            return _response(
                {
                    "ok": False,
                    "error": "Category control data unavailable",
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=500,
            )

    async def run_control_mutation(request: Request, operation, *, scope: str, failure: str):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, denied = await authorize_superadmin(
            data.get("init_data", ""),
            scope=scope,
        )
        if denied:
            return denied
        try:
            payload = await run_sync(
                operation,
                telegram_id,
                data,
                client_ip(request),
            )
            return _response({
                "ok": True,
                **payload,
                "api_version": API_VERSION,
                "control_plane_version": CONTROL_PLANE_VERSION,
            })
        except CategoryControlError as error:
            return _category_error(error)
        except Exception as error:
            print(f"[{scope}] error: {type(error).__name__}", flush=True)
            return _response(
                {
                    "ok": False,
                    "error": failure,
                    "api_version": API_VERSION,
                    "control_plane_version": CONTROL_PLANE_VERSION,
                },
                status=500,
            )

    @app.post("/control/categories/create", include_in_schema=False)
    async def control_categories_create(request: Request):
        return await run_control_mutation(
            request,
            create_category_sync,
            scope="control-categories-create",
            failure="Category was not created",
        )

    @app.post("/control/categories/save", include_in_schema=False)
    async def control_categories_save(request: Request):
        return await run_control_mutation(
            request,
            save_category_sync,
            scope="control-categories-write",
            failure="Category was not saved",
        )

    @app.post("/control/categories/archive", include_in_schema=False)
    async def control_categories_archive(request: Request):
        return await run_control_mutation(
            request,
            archive_category_sync,
            scope="control-categories-archive",
            failure="Category was not archived",
        )

    @app.post("/control/subcategories/create", include_in_schema=False)
    async def control_subcategories_create(request: Request):
        return await run_control_mutation(
            request,
            create_subcategory_sync,
            scope="control-subcategories-create",
            failure="Subcategory was not created",
        )

    @app.post("/control/subcategories/save", include_in_schema=False)
    async def control_subcategories_save(request: Request):
        return await run_control_mutation(
            request,
            save_subcategory_sync,
            scope="control-subcategories-write",
            failure="Subcategory was not saved",
        )

    @app.post("/control/subcategories/archive", include_in_schema=False)
    async def control_subcategories_archive(request: Request):
        return await run_control_mutation(
            request,
            archive_subcategory_sync,
            scope="control-subcategories-archive",
            failure="Subcategory was not archived",
        )
