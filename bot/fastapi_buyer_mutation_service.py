"""Framework-neutral buyer state mutations for the DZ FastAPI migration.

All functions in this module are synchronous because supabase-py is synchronous.
FastAPI adapters must execute them only through ``asyncio.to_thread``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.dz_db_contract import TOUCH_ONLINE_USER_RPC


NOTIFICATION_PREFERENCES_TABLE = "buyer_notification_preferences"


class MutationServiceError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


def _result_data(response: Any):
    return getattr(response, "data", response)


def favorite_set_sync(client, telegram_id: str, product_id: str, is_favorite: bool):
    if is_favorite:
        product_result = (
            client.table("products").select("id,extra_fields")
            .eq("id", product_id).limit(1).execute()
        )
        product = product_result.data[0] if product_result.data else None
        if not product:
            raise MutationServiceError(404, "Product not found")
        extra_fields = product.get("extra_fields")
        if isinstance(extra_fields, dict) and extra_fields.get("is_published") is False:
            raise MutationServiceError(409, "Product unavailable")

        existing_result = (
            client.table("favorites").select("id")
            .eq("telegram_id", str(telegram_id)).eq("product_id", product_id)
            .limit(1).execute()
        )
        if not existing_result.data:
            try:
                client.table("favorites").insert({
                    "telegram_id": str(telegram_id),
                    "product_id": product_id,
                }).execute()
            except Exception:
                concurrent_result = (
                    client.table("favorites").select("id")
                    .eq("telegram_id", str(telegram_id)).eq("product_id", product_id)
                    .limit(1).execute()
                )
                if not concurrent_result.data:
                    raise
    else:
        (
            client.table("favorites").delete()
            .eq("telegram_id", str(telegram_id)).eq("product_id", product_id)
            .execute()
        )
    return bool(is_favorite)


def shop_subscription_set_sync(client, telegram_id: str, seller_id: str, subscribed: bool):
    if subscribed:
        seller_result = (
            client.table("sellers").select("id,status,active")
            .eq("id", seller_id).limit(1).execute()
        )
        seller = seller_result.data[0] if seller_result.data else None
        if not seller:
            raise MutationServiceError(404, "Seller not found")
        status = str(seller.get("status") or "").lower()
        if status not in {"", "active"} or seller.get("active") is False:
            raise MutationServiceError(409, "Seller unavailable")

        existing_result = (
            client.table("shop_subscriptions").select("id")
            .eq("telegram_id", str(telegram_id)).eq("seller_id", seller_id)
            .limit(1).execute()
        )
        if not existing_result.data:
            try:
                client.table("shop_subscriptions").insert({
                    "telegram_id": str(telegram_id),
                    "seller_id": seller_id,
                }).execute()
            except Exception:
                concurrent_result = (
                    client.table("shop_subscriptions").select("id")
                    .eq("telegram_id", str(telegram_id)).eq("seller_id", seller_id)
                    .limit(1).execute()
                )
                if not concurrent_result.data:
                    raise
    else:
        (
            client.table("shop_subscriptions").delete()
            .eq("telegram_id", str(telegram_id)).eq("seller_id", seller_id)
            .execute()
        )
    return bool(subscribed)


def heartbeat_touch_sync(client, user_id: str):
    response = client.rpc(
        TOUCH_ONLINE_USER_RPC,
        {"p_user_id": str(user_id)},
    ).execute()
    return _result_data(response)


def notification_preferences_get_sync(client, telegram_id: str):
    try:
        response = (
            client.table(NOTIFICATION_PREFERENCES_TABLE)
            .select("order_updates_enabled,updated_at")
            .eq("telegram_id", str(telegram_id)).limit(1).execute()
        )
    except Exception as error:
        raise MutationServiceError(503, "NOTIFICATION_PREFERENCES_UNAVAILABLE") from error
    row = response.data[0] if response.data else {}
    return {
        "order_updates_enabled": row.get("order_updates_enabled") is not False,
        "updated_at": row.get("updated_at"),
    }


def notification_preferences_set_sync(
    client,
    telegram_id: str,
    enabled: bool,
    client_address: str | None,
):
    payload = {
        "telegram_id": str(telegram_id),
        "order_updates_enabled": bool(enabled),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        client.table(NOTIFICATION_PREFERENCES_TABLE).upsert(
            payload,
            on_conflict="telegram_id",
        ).execute()
    except Exception as error:
        raise MutationServiceError(503, "NOTIFICATION_PREFERENCES_UNAVAILABLE") from error

    append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role="buyer",
        action="buyer.notifications.update",
        entity_type="notification_preference",
        entity_id=telegram_id,
        metadata={"order_updates_enabled": bool(enabled)},
        client_address=client_address,
        required=False,
    )
    return bool(enabled)


def track_product_event_sync(client, telegram_id: str, product_id: str, event_type: str):
    product_result = (
        client.table("products").select("id")
        .eq("id", product_id).limit(1).execute()
    )
    if not product_result.data:
        raise MutationServiceError(404, "Product not found")

    client.table("product_events").insert({
        "product_id": product_id,
        "event_type": event_type,
        "telegram_id": str(telegram_id),
    }).execute()
