"""FastAPI mutation adapters for the returns and exchange domain."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import (
    normalize_optional_seller_id_hint,
    resolve_seller_for_user_sync,
    run_with_client_sync,
)
from bot.fastapi_return_notifications import (
    dispatch_return_notification,
    enrich_new_request_notification_sync,
)
from bot.fastapi_return_service import (
    ReturnServiceError,
    buyer_return_action_sync,
    create_return_request_sync,
    seller_has_normal_return_authority,
    seller_return_action_sync,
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


def _spawn_background(app: FastAPI, coroutine) -> None:
    task = asyncio.create_task(coroutine)
    tasks = getattr(app.state, "dz_return_notification_tasks", None)
    if tasks is None:
        tasks = set()
        app.state.dz_return_notification_tasks = tasks
    tasks.add(task)
    task.add_done_callback(tasks.discard)


def _service_error(error: ReturnServiceError):
    return _response(
        {"ok": False, "error": error.message, "code": error.code},
        status=error.status,
    )


def _public_result(result: dict) -> dict:
    payload = dict(result)
    payload.pop("notification", None)
    return payload


def register_fastapi_return_mutations(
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

    async def run_sync(operation, *args, **kwargs):
        def invoke(client):
            return operation(client, *args, **kwargs)

        return await asyncio.to_thread(
            run_with_client_sync,
            invoke,
            supabase_client,
            client_factory,
        )

    def notify(result: dict) -> None:
        notification = result.get("notification") if isinstance(result, dict) else None
        if isinstance(notification, dict) and notification.get("target_telegram_id"):
            _spawn_background(app, dispatch_return_notification(notification))

    @app.post("/returns/create", include_in_schema=False)
    async def returns_create(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        buyer_id = str(telegram_id)
        limited = await _limited(
            limiter,
            f"returns-create:{buyer_id}",
            max_calls=10,
            window=60,
        )
        if limited:
            return limited
        try:
            result = await run_sync(
                create_return_request_sync,
                buyer_telegram_id=buyer_id,
                order_id=data.get("order_id"),
                item_index=data.get("item_index"),
                quantity=data.get("quantity"),
                request_type=data.get("request_type"),
                reason_code=data.get("reason_code"),
                reason_text=data.get("reason_text"),
                idempotency_key=data.get("idempotency_key"),
                exchange_size=data.get("exchange_size"),
                exchange_color=data.get("exchange_color"),
            )
        except ReturnServiceError as error:
            return _service_error(error)
        except Exception as error:
            print(f"[fastapi_returns_create] error={type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

        notification = result.get("notification") if isinstance(result, dict) else None
        request_id = result.get("request_id") if isinstance(result, dict) else None
        if isinstance(notification, dict) and request_id:
            try:
                result["notification"] = await run_sync(
                    enrich_new_request_notification_sync,
                    notification,
                    request_id,
                )
            except Exception as error:
                print(
                    f"[fastapi_returns_create] notification_enrich error={type(error).__name__}",
                    flush=True,
                )
        notify(result)
        return _response({**_public_result(result), "api_version": API_VERSION})

    @app.post("/returns/action", include_in_schema=False)
    async def returns_action(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, auth_error = parse_and_verify_init_data(data.get("init_data", ""))
        if auth_error or not telegram_id:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        buyer_id = str(telegram_id)
        limited = await _limited(
            limiter,
            f"returns-action:{buyer_id}",
            max_calls=20,
            window=60,
        )
        if limited:
            return limited
        try:
            result = await run_sync(
                buyer_return_action_sync,
                buyer_id,
                data.get("return_request_id"),
                data.get("action"),
            )
        except ReturnServiceError as error:
            return _service_error(error)
        except Exception as error:
            print(f"[fastapi_returns_action] error={type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
        notify(result)
        return _response({**_public_result(result), "api_version": API_VERSION})

    @app.post("/seller-returns/action", include_in_schema=False)
    async def seller_returns_action(request: Request):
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
                f"seller-returns-action:{seller_id}",
                max_calls=20,
                window=60,
            )
            if limited:
                return limited
            result = await run_sync(
                seller_return_action_sync,
                seller_id,
                str(telegram_id),
                data.get("return_request_id"),
                data.get("action"),
                data.get("restock_disposition"),
                data.get("note"),
            )
        except ReturnServiceError as error:
            return _service_error(error)
        except Exception as error:
            print(f"[fastapi_seller_returns_action] error={type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)
        notify(result)
        return _response({**_public_result(result), "api_version": API_VERSION})
