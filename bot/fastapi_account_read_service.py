"""Framework-neutral buyer/seller account reads for the DZ FastAPI migration.

Only synchronous Supabase SDK operations live here. FastAPI adapters must call
these functions through ``asyncio.to_thread``. Seller-scoped reads re-resolve
ownership inside the same worker-thread operation immediately before querying
shop data.
"""

from __future__ import annotations

from bot.fastapi_read_service import (
    _fetch_product_variant_rows_sync,
    resolve_seller_for_user_sync,
)


BUYER_ORDER_FIELDS = (
    "id,checkout_id,seller_id,items,total,status,created_at,"
    "buyer_name,buyer_phone,buyer_address,delivery_method,payment_method,"
    "completed_at,"
    "reservation_expires_at,inventory_state,reservation_confirmed_at,"
    "inventory_released_at,inventory_release_reason"
)
SELLER_ORDER_FIELDS = BUYER_ORDER_FIELDS
RELATION_ID_MAX_LENGTH = 100


def bounded_int(value, *, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(minimum, min(maximum, parsed))


def normalize_relation_id(value, field_name: str):
    """Preserve the existing alnum/underscore/hyphen relation-id contract."""
    normalized = str(value or "").strip()
    if not normalized or len(normalized) > RELATION_ID_MAX_LENGTH:
        return None, f"Invalid {field_name}"
    if not all(char.isalnum() or char in "-_" for char in normalized):
        return None, f"Invalid {field_name}"
    return normalized, None


def favorites_list_sync(client, telegram_id: str, limit: int, offset: int):
    result = (
        client.table("favorites")
        .select("product_id")
        .eq("telegram_id", str(telegram_id))
        .order("product_id")
        .range(offset, offset + limit - 1)
        .execute()
    )
    return [
        str(row.get("product_id"))
        for row in (result.data or [])
        if row.get("product_id") is not None
    ]


def shop_subscription_status_sync(client, telegram_id: str, seller_id: str) -> bool:
    result = (
        client.table("shop_subscriptions")
        .select("id")
        .eq("telegram_id", str(telegram_id))
        .eq("seller_id", seller_id)
        .limit(1)
        .execute()
    )
    return bool(result.data)


def my_orders_sync(client, telegram_id: str, limit: int, offset: int):
    result = (
        client.table("orders")
        .select(BUYER_ORDER_FIELDS)
        .eq("buyer_telegram_id", str(telegram_id))
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    rows = [dict(row) for row in (result.data or []) if isinstance(row, dict)]

    seller_ids = list({
        row.get("seller_id")
        for row in rows
        if row.get("seller_id") is not None
    })
    seller_details: dict[str, dict[str, str]] = {}
    if seller_ids:
        sellers_result = (
            client.table("sellers")
            .select("id,shop_name,telegram_id")
            .in_("id", seller_ids)
            .execute()
        )
        seller_details = {
            str(item.get("id")): {
                "shop_name": str(item.get("shop_name") or "Магазин"),
                "telegram_id": str(item.get("telegram_id") or ""),
            }
            for item in (sellers_result.data or [])
            if isinstance(item, dict)
        }
    for row in rows:
        seller = seller_details.get(str(row.get("seller_id")), {})
        row["shop_name"] = seller.get("shop_name", "Магазин")
        row["seller_telegram_id"] = seller.get("telegram_id", "")
    return rows


def seller_orders_sync(
    client,
    telegram_id: str,
    requested_seller_id: str | None,
    limit: int,
    offset: int,
):
    seller, _ = resolve_seller_for_user_sync(
        client,
        telegram_id,
        requested_seller_id,
    )
    if not seller:
        return None, []

    result = (
        client.table("orders")
        .select(SELLER_ORDER_FIELDS)
        .eq("seller_id", seller["id"])
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    rows = [dict(row) for row in (result.data or []) if isinstance(row, dict)]
    shop_name = str(seller.get("shop_name") or "Магазин")
    for row in rows:
        row["shop_name"] = shop_name
    return seller, rows


def seller_product_variants_sync(
    client,
    telegram_id: str,
    requested_seller_id: str | None,
):
    seller, _ = resolve_seller_for_user_sync(
        client,
        telegram_id,
        requested_seller_id,
    )
    if not seller:
        return None, []

    seller_id = str(seller["id"])
    variants = _fetch_product_variant_rows_sync(
        client,
        seller_id=seller_id,
        include_unassigned=True,
        max_rows=50_000,
    )
    return seller, variants


def seller_profile_sync(
    client,
    telegram_id: str,
    requested_seller_id: str | None,
):
    return resolve_seller_for_user_sync(
        client,
        telegram_id,
        requested_seller_id,
    )
