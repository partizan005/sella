"""FastAPI HTTP adapters for authoritative DZ order mutations."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_order_mutation_service import (
    OrderMutationError,
    checkout_create_sync,
    order_status_update_sync,
)
from bot.fastapi_order_notifications import (
    dispatch_checkout_notifications,
    dispatch_order_status_notification,
    send_seller_admin_notification,
)
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import ADMIN_CHAT_ID, run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


def _service_error_response(error: OrderMutationError):
    payload: dict[str, Any] = {"ok": False, "error": error.message}
    if error.code:
        payload["code"] = error.code
    if error.current_status is not None:
        payload["current_status"] = error.current_status
    if error.inventory_state is not None:
        payload["inventory_state"] = error.inventory_state
    if error.reload:
        payload["reload"] = True
    return _response(payload, status=error.status)


def _spawn_background(app: FastAPI, coroutine) -> None:
    tasks = getattr(app.state, "dz_order_notification_tasks", None)
    if tasks is None:
        tasks = set()
        app.state.dz_order_notification_tasks = tasks
    task = asyncio.create_task(coroutine)
    tasks.add(task)
    task.add_done_callback(tasks.discard)


def register_fastapi_order_mutations(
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

    @app.post("/send-order", include_in_schema=False)
    async def send_order(request: Request):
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
            return _response({"ok": False, "error": "Auth required"}, status=403)
        telegram_id = str(telegram_id)
        limited = await _limited(
            limiter,
            f"checkout:{telegram_id}",
            max_calls=5,
            window=60,
        )
        if limited:
            return limited
        try:
            result = await run_sync(checkout_create_sync, telegram_id, data)
        except OrderMutationError as service_error:
            return _service_error_response(service_error)
        except Exception as internal_error:
            print(f"[fastapi_send_order] error: {type(internal_error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

        if not result.reused:
            _spawn_background(
                app,
                dispatch_checkout_notifications(
                    result,
                    supabase_client=supabase_client,
                    client_factory=client_factory,
                ),
            )
        return _response({
            "ok": True,
            "reused": result.reused,
            "checkout_id": result.checkout_id,
            "reservation_expires_at": result.reservation_expires_at,
            "reservation_hours": result.reservation_hours,
            "orders": [
                {
                    "order_id": order.order_id,
                    "seller_id": order.seller_id,
                    "shop_name": order.shop_name,
                    "total": order.total,
                    "telegram_id": order.telegram_id,
                    "inventory_state": order.inventory_state,
                    "reservation_expires_at": order.reservation_expires_at,
                }
                for order in result.orders
            ],
            "total": result.total,
            "order_id": result.order_id,
        })

    @app.post("/notify-seller", include_in_schema=False)
    async def notify_seller(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        caller_telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        if str(caller_telegram_id) != str(ADMIN_CHAT_ID):
            return _response({"ok": False, "error": "Forbidden"}, status=403)
        limited = await _limited(
            limiter,
            f"admin-notify:{caller_telegram_id}",
            max_calls=10,
            window=60,
        )
        if limited:
            return limited
        target = str(data.get("telegram_id") or "").strip()
        notify_type = str(data.get("type") or "").strip().lower()
        if not target or not notify_type:
            return _response({"ok": False, "error": "Missing params"}, status=400)
        if notify_type not in {"approved", "rejected"}:
            return _response({"ok": False, "error": "Unknown type"}, status=400)
        try:
            await send_seller_admin_notification(
                target,
                notify_type,
                supabase_client=supabase_client,
                client_factory=client_factory,
            )
        except Exception as internal_error:
            request_id = uuid.uuid4().hex
            print(
                f"[fastapi_notify_seller] request_id={request_id} error_type={type(internal_error).__name__}",
                flush=True,
            )
            return _response(
                {"ok": False, "error": "Internal error", "request_id": request_id},
                status=500,
            )
        return _response({"ok": True, "api_version": API_VERSION})

    @app.post("/update-order-status", include_in_schema=False)
    async def update_order_status(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        caller_telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        caller_telegram_id = str(caller_telegram_id)
        limited = await _limited(
            limiter,
            f"order-status:{caller_telegram_id}",
            max_calls=30,
            window=60,
        )
        if limited:
            return limited
        try:
            result = await run_sync(
                order_status_update_sync,
                caller_telegram_id,
                data.get("seller_id"),
                data.get("order_id"),
                data.get("status"),
                client_ip(request),
            )
        except OrderMutationError as service_error:
            return _service_error_response(service_error)
        except Exception as internal_error:
            print(f"[fastapi_update_order_status] error: {type(internal_error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

        if (
            not result.unchanged
            and result.buyer_telegram_id
            and result.status not in {"pending", "📦 В сборке"}
        ):
            _spawn_background(
                app,
                dispatch_order_status_notification(
                    result,
                    supabase_client=supabase_client,
                    client_factory=client_factory,
                ),
            )
        payload = {
            "ok": True,
            "status": result.status,
            "inventory_state": result.inventory_state,
            "reservation_expires_at": result.reservation_expires_at,
        }
        if result.unchanged:
            payload.update({"unchanged": True, "message": "Status already set"})
        return _response(payload)
