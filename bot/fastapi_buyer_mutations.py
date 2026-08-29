"""FastAPI adapters for low-risk buyer state mutations."""

from __future__ import annotations

import asyncio
import re
from typing import Any, Callable

from fastapi import FastAPI, Request

from bot.fastapi_account_read_service import normalize_relation_id
from bot.fastapi_buyer_mutation_service import (
    MutationServiceError,
    favorite_set_sync,
    heartbeat_touch_sync,
    notification_preferences_get_sync,
    notification_preferences_set_sync,
    shop_subscription_set_sync,
    track_product_event_sync,
)
from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_http_policy import client_ip
from bot.fastapi_rate_limit import FastAPIRateLimiter
from bot.fastapi_read_service import run_with_client_sync
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_safe_reads import (
    _invalid_json_response,
    _limited,
    _read_json_object,
    _response,
)
from bot.fastapi_security import parse_and_verify_init_data


_PRODUCT_EVENT_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,128}")


def _service_error_response(error: MutationServiceError):
    payload = {"ok": False, "error": error.message}
    if error.code:
        payload["code"] = error.code
    return _response(payload, status=error.status)


def register_fastapi_buyer_mutations(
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

    @app.post("/favorites/set", include_in_schema=False)
    async def favorite_set(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter, f"favorite-set:{telegram_id}", max_calls=60, window=60
        )
        if limited:
            return limited

        product_id, validation_error = normalize_relation_id(
            data.get("product_id"), "product_id"
        )
        if validation_error:
            return _response({"ok": False, "error": validation_error}, status=400)
        is_favorite = data.get("is_favorite")
        if type(is_favorite) is not bool:
            return _response({"ok": False, "error": "Invalid is_favorite"}, status=400)

        try:
            await run_sync(favorite_set_sync, telegram_id, product_id, is_favorite)
        except MutationServiceError as error:
            return _service_error_response(error)
        except Exception as error:
            print(f"[fastapi_favorite_set] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

        return _response({
            "ok": True,
            "product_id": product_id,
            "is_favorite": is_favorite,
            "api_version": API_VERSION,
        })

    @app.post("/shop-subscriptions/set", include_in_schema=False)
    async def shop_subscription_set(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter, f"shop-subscription-set:{telegram_id}", max_calls=40, window=60
        )
        if limited:
            return limited

        seller_id, validation_error = normalize_relation_id(data.get("seller_id"), "seller_id")
        if validation_error:
            return _response({"ok": False, "error": validation_error}, status=400)
        subscribed = data.get("subscribed")
        if type(subscribed) is not bool:
            return _response({"ok": False, "error": "Invalid subscribed"}, status=400)

        try:
            await run_sync(shop_subscription_set_sync, telegram_id, seller_id, subscribed)
        except MutationServiceError as error:
            return _service_error_response(error)
        except Exception as error:
            print(f"[fastapi_shop_subscription_set] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Internal error"}, status=500)

        return _response({
            "ok": True,
            "seller_id": seller_id,
            "subscribed": subscribed,
            "api_version": API_VERSION,
        })

    @app.post("/heartbeat", include_in_schema=False)
    async def heartbeat(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False}, status=403)

        decision = await limiter.check(
            f"heartbeat:{telegram_id}", max_calls=5, window=30
        )
        if decision.limited:
            return _response({"ok": True, "api_version": API_VERSION})

        try:
            await run_sync(heartbeat_touch_sync, str(telegram_id))
        except Exception as error:
            print(f"[fastapi_heartbeat] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Presence unavailable"}, status=503)
        return _response({"ok": True, "api_version": API_VERSION})

    @app.post("/notification-preferences", include_in_schema=False)
    async def notification_preferences(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)
        limited = await _limited(
            limiter, f"notification-preferences:{telegram_id}", max_calls=20, window=60
        )
        if limited:
            return limited

        has_mutation = "order_updates_enabled" in data
        if has_mutation and type(data.get("order_updates_enabled")) is not bool:
            return _response({"ok": False, "error": "Invalid preference"}, status=400)

        try:
            if has_mutation:
                enabled = data.get("order_updates_enabled") is True
                await run_sync(
                    notification_preferences_set_sync,
                    telegram_id,
                    enabled,
                    client_ip(request),
                )
                return _response({
                    "ok": True,
                    "order_updates_enabled": enabled,
                    "api_version": API_VERSION,
                })

            payload = await run_sync(notification_preferences_get_sync, telegram_id)
            return _response({"ok": True, **payload, "api_version": API_VERSION})
        except MutationServiceError as error:
            return _service_error_response(error)
        except Exception as error:
            print(
                f"[fastapi_notification_preferences] error: {type(error).__name__}",
                flush=True,
            )
            return _response({"ok": False, "error": "Internal error"}, status=500)

    @app.post("/track-event", include_in_schema=False)
    async def track_product_event(request: Request):
        data = await _read_json_object(request)
        if data is None:
            return _invalid_json_response()
        telegram_id, error = parse_and_verify_init_data(data.get("init_data", ""))
        if error:
            return _response({"ok": False, "error": "Auth required"}, status=403)

        event_type = str(data.get("event_type") or "").strip().lower()
        product_id = str(data.get("product_id") or "").strip()
        if event_type not in {"view", "favorite", "cart"}:
            return _response({"ok": False, "error": "Invalid event"}, status=400)
        if _PRODUCT_EVENT_ID_RE.fullmatch(product_id) is None:
            return _response({"ok": False, "error": "Invalid product"}, status=400)

        limited = await _limited(
            limiter, f"event-user:{telegram_id}", max_calls=120, window=60
        )
        if limited:
            return limited

        decision = await limiter.check(
            f"event:{telegram_id}:{product_id}:{event_type}",
            max_calls=1 if event_type == "view" else 20,
            window=10 if event_type == "view" else 60,
        )
        if decision.limited:
            return _response({"ok": True, "deduplicated": True})

        try:
            await run_sync(track_product_event_sync, telegram_id, product_id, event_type)
        except MutationServiceError as error:
            return _service_error_response(error)
        except Exception as error:
            print(f"[fastapi_track_product_event] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Event was not saved"}, status=500)
        return _response({"ok": True, "api_version": API_VERSION})
