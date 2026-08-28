"""FastAPI HTTP adapters for authoritative DZ seller product mutations."""

from __future__ import annotations

import asyncio
import json
import urllib.parse
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_product_mutation_service import (
    ProductMutationError,
    add_product_sync,
    delete_product_sync,
    finalize_delete_audit_sync,
    mark_price_drop_sent_sync,
    resolve_product_write_seller_sync,
    update_product_sync,
)
from bot.fastapi_product_side_effects import (
    cleanup_deleted_product_media,
    send_price_drop_notifications,
)
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import run_with_client_sync
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


def _service_error_response(error: ProductMutationError):
    payload: dict[str, Any] = {"ok": False, "error": error.message}
    if error.code:
        payload["code"] = error.code
    return _response(payload, status=error.status)


def _extract_username_from_verified_init_data(init_data: str) -> str:
    try:
        parsed = dict(urllib.parse.parse_qsl(str(init_data or "")))
        user = json.loads(parsed.get("user", "{}"))
        return str(user.get("username") or "").strip()[:64]
    except Exception:
        return ""


def register_fastapi_product_mutations(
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

    async def authorize_seller_write(data: dict[str, Any], request: Request):
        init_data = data.get("init_data", "")
        telegram_id, error = parse_and_verify_init_data(init_data)
        if error:
            return None, None, _response({"ok": False, "error": "Auth required"}, status=403)
        telegram_id = str(telegram_id)
        try:
            seller = await run_sync(
                resolve_product_write_seller_sync,
                telegram_id,
                data.get("seller_id"),
            )
        except Exception as internal_error:
            print(
                "[fastapi_product_authority] error: "
                f"{type(internal_error).__name__}",
                flush=True,
            )
            return None, None, _response({"ok": False, "error": "Internal error"}, status=500)
        if not seller:
            return telegram_id, None, _response({"ok": False, "error": "Seller not found"}, status=403)
        limited = await _limited(
            limiter,
            f"seller-product-write:{seller['id']}",
            max_calls=30,
            window=60,
        )
        if limited:
            return telegram_id, seller, limited
        return telegram_id, seller, None

    @app.post("/add-product", include_in_schema=False)
    async def add_product(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, _seller, denied = await authorize_seller_write(data, request)
        if denied:
            return denied
        try:
            result = await run_sync(
                add_product_sync,
                telegram_id,
                data.get("seller_id"),
                data,
                _extract_username_from_verified_init_data(data.get("init_data", "")),
                client_ip(request),
            )
        except ProductMutationError as service_error:
            return _service_error_response(service_error)
        except Exception as internal_error:
            print(
                f"[fastapi_add_product] error: {type(internal_error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)
        return _response({"ok": True, "id": result.product_id})

    @app.post("/update-product", include_in_schema=False)
    async def update_product(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, _seller, denied = await authorize_seller_write(data, request)
        if denied:
            return denied
        try:
            result = await run_sync(
                update_product_sync,
                telegram_id,
                data.get("seller_id"),
                data,
                client_ip(request),
            )
        except ProductMutationError as service_error:
            return _service_error_response(service_error)
        except Exception as internal_error:
            print(
                f"[fastapi_update_product] error: {type(internal_error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)

        notification_result = None
        if result.price_reduced:
            try:
                notification_result = await send_price_drop_notifications(
                    result.product_id,
                    result.product_name,
                    result.old_price,
                    result.new_price,
                    supabase_client=supabase_client,
                    client_factory=client_factory,
                )
                should_mark_sent = (
                    notification_result["recipients"] == 0
                    or notification_result["sent"] > 0
                )
                if should_mark_sent:
                    try:
                        await run_sync(
                            mark_price_drop_sent_sync,
                            result.seller_id,
                            result.product_id,
                        )
                    except Exception as mark_error:
                        print(
                            "[fastapi_update_product] price-drop mark failed: "
                            f"{type(mark_error).__name__}",
                            flush=True,
                        )
            except Exception as side_effect_error:
                print(
                    "[fastapi_update_product] price-drop side effect failed: "
                    f"{type(side_effect_error).__name__}",
                    flush=True,
                )
                notification_result = {"recipients": 0, "sent": 0, "failed": 0}

        return _response({
            "ok": True,
            "price_drop": result.price_reduced,
            "notifications": notification_result,
        })

    @app.post("/delete-product", include_in_schema=False)
    async def delete_product(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, _seller, denied = await authorize_seller_write(data, request)
        if denied:
            return denied
        try:
            result = await run_sync(
                delete_product_sync,
                telegram_id,
                data.get("seller_id"),
                data.get("id"),
                client_ip(request),
            )
        except ProductMutationError as service_error:
            return _service_error_response(service_error)
        except Exception as internal_error:
            print(
                f"[fastapi_delete_product] error: {type(internal_error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)

        try:
            cleanup_failed = await cleanup_deleted_product_media(
                result.seller_id,
                result.media_urls,
                supabase_client=supabase_client,
                client_factory=client_factory,
            )
        except Exception as side_effect_error:
            cleanup_failed = len(result.media_urls)
            print(
                "[fastapi_delete_product] cleanup side effect failed: "
                f"{type(side_effect_error).__name__}",
                flush=True,
            )
        try:
            await run_sync(
                finalize_delete_audit_sync,
                result,
                cleanup_failed,
                client_ip(request),
            )
        except Exception as audit_error:
            print(
                "[fastapi_delete_product] success audit failed: "
                f"{type(audit_error).__name__}",
                flush=True,
            )
        return _response({"ok": True, "media_cleanup_failed": cleanup_failed})
