"""Framework-neutral DZ Control Plane and superadmin reads for FastAPI.

Only synchronous Supabase SDK operations live here. FastAPI adapters must call
these functions through ``asyncio.to_thread``. No mutation or authorization
state is accepted from the browser.
"""

from __future__ import annotations

import os

from bot.dz_db_contract import ONLINE_USER_COUNT_RPC
from bot.home_promo_service import control_home_promo_sync, control_home_promos_sync
from bot.seller_pilot_onboarding import (
    build_seller_activation_summary,
    founding_seller_numbers,
    latest_pilot10_success,
)
from bot.fastapi_read_service import _fetch_product_variant_rows_sync


HOME_BANNER_LIMIT = 4
SELLER_FIELDS = (
    "id,telegram_id,shop_name,name,username,logo,description,status,"
    "active,plan,plan_expires_at,created_at,slug,phone,"
    "delivery_info,return_policy,pickup_city,pickup_address"
)


def online_window_seconds() -> int:
    try:
        value = int(os.getenv("ONLINE_WINDOW_SECONDS", "45"))
    except (TypeError, ValueError):
        return 45
    return max(20, min(value, 3600))


def _scalar_int(response) -> int:
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    try:
        return max(0, int(data or 0))
    except (TypeError, ValueError):
        return 0


def _control_banner_payload(row: dict) -> dict:
    return {
        "id": str(row.get("id") or ""),
        "kicker": str(row.get("kicker") or ""),
        "title": str(row.get("title") or ""),
        "subtitle": str(row.get("subtitle") or ""),
        "image_url": str(row.get("image_url") or ""),
        "cta_label": str(row.get("cta_label") or "Смотреть"),
        "target_type": str(row.get("target_type") or "none"),
        "target_value": row.get("target_value"),
        "audience": str(row.get("audience") or "all"),
        "position": int(row.get("position") or 0),
        "media_asset_id": (
            str(row.get("media_asset_id"))
            if row.get("media_asset_id") is not None
            else None
        ),
        "is_active": row.get("is_active") is True,
        "starts_at": row.get("starts_at"),
        "ends_at": row.get("ends_at"),
        "version": int(row.get("version") or 1),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def control_home_list_sync(client) -> dict:
    result = (
        client.table("home_banners")
        .select(
            "id,kicker,title,subtitle,image_url,media_asset_id,cta_label,"
            "target_type,target_value,audience,position,is_active,starts_at,ends_at,"
            "version,created_at,updated_at,archived_at"
        )
        .is_("archived_at", "null")
        .order("position")
        .order("created_at")
        .limit(20)
        .execute()
    )
    rows = [row for row in (result.data or []) if isinstance(row, dict)]
    audience_order = {"men": 0, "women": 1, "kids": 2, "all": 3}
    managed = sorted(
        [
            row for row in rows
            if str(row.get("audience") or "").strip().lower() in audience_order
        ],
        key=lambda row: (
            audience_order[str(row.get("audience") or "").strip().lower()],
            int(row.get("position") or 0),
        ),
    )[:HOME_BANNER_LIMIT]
    audiences = {
        str(row.get("audience") or "").strip().lower()
        for row in managed
    }
    promos = control_home_promos_sync(client)
    return {
        "banners": [_control_banner_payload(row) for row in managed],
        "slot_count": HOME_BANNER_LIMIT,
        "slots_complete": audiences == {"men", "women", "kids", "all"},
        "promos": promos,
        # Rollout compatibility for older Superadmin bundles.
        "promo": control_home_promo_sync(client, "all"),
    }


def _preview_product(row: dict) -> dict:
    extra = row.get("extra_fields")
    published = not (isinstance(extra, dict) and extra.get("is_published") is False)
    return {
        "id": row.get("id"),
        "name": str(row.get("name") or "Товар"),
        "brand": str(row.get("brand") or ""),
        "price": row.get("price"),
        "stock": int(row.get("stock") or 0),
        "photo": str(row.get("photo") or ""),
        "published": published,
        "created_at": row.get("created_at"),
    }


def _preview_order(row: dict) -> dict:
    return {
        "id": str(row.get("id") or ""),
        "status": str(row.get("status") or ""),
        "total": row.get("total"),
        "created_at": row.get("created_at"),
    }


def _preview_sort_key(row: dict) -> str:
    return str(row.get("created_at") or "")


def _seller_preview_payload(
    seller: dict,
    products: list[dict],
    orders: list[dict],
) -> dict:
    safe_products = [_preview_product(row) for row in products if isinstance(row, dict)]
    safe_orders = [_preview_order(row) for row in orders if isinstance(row, dict)]
    safe_products.sort(key=_preview_sort_key, reverse=True)
    safe_orders.sort(key=_preview_sort_key, reverse=True)

    active_orders = [
        row for row in safe_orders
        if "cancel" not in str(row.get("status") or "").lower()
        and "отмен" not in str(row.get("status") or "").lower()
    ]
    revenue = 0.0
    for row in active_orders:
        try:
            revenue += float(row.get("total") or 0)
        except (TypeError, ValueError):
            pass

    return {
        "metrics": {
            "products": len(safe_products),
            "published_products": sum(1 for row in safe_products if row["published"]),
            "stock_units": sum(max(0, int(row.get("stock") or 0)) for row in safe_products),
            "orders": len(safe_orders),
            "active_orders": len(active_orders),
            "revenue": round(revenue, 2),
        },
        "products": safe_products[:8],
        "orders": safe_orders[:5],
        "fulfillment": {
            "delivery_info": str(seller.get("delivery_info") or ""),
            "pickup_city": str(seller.get("pickup_city") or ""),
            "pickup_address": str(seller.get("pickup_address") or ""),
            "return_policy": str(seller.get("return_policy") or ""),
        },
    }


def superadmin_data_sync(client, section: str) -> dict:
    if section == "online":
        response = client.rpc(
            ONLINE_USER_COUNT_RPC,
            {"p_window_seconds": online_window_seconds()},
        ).execute()
        return {
            "count": _scalar_int(response),
            "window_seconds": online_window_seconds(),
        }

    if section == "audit":
        result = (
            client.table("audit_logs")
            .select(
                "id,created_at,actor_telegram_id,actor_role,seller_id,"
                "action,entity_type,entity_id,outcome,request_id,metadata"
            )
            .order("id", desc=True)
            .limit(100)
            .execute()
        )
        return {"events": result.data or []}

    if section == "overview":
        sellers_result = client.table("sellers").select(SELLER_FIELDS).execute()
        orders_result = (
            client.table("orders")
            .select("id,seller_id,total,status")
            .execute()
        )
        sellers = sellers_result.data or []
        orders = orders_result.data or []
        active_sellers = sum(
            1
            for seller in sellers
            if str(seller.get("status") or "").lower() == "active"
        )
        pending_count = sum(
            1
            for seller in sellers
            if str(seller.get("status") or "").lower() == "pending"
        )
        total_revenue = 0.0
        seller_order_counts: dict[str, int] = {}
        for order in orders:
            status = str(order.get("status") or "").lower()
            if "отмен" not in status and "cancel" not in status:
                try:
                    total_revenue += float(order.get("total") or 0)
                except (TypeError, ValueError):
                    pass
            seller_id = order.get("seller_id")
            if seller_id is not None:
                key = str(seller_id)
                seller_order_counts[key] = seller_order_counts.get(key, 0) + 1

        top_sellers = []
        for seller in sellers:
            if str(seller.get("status") or "").lower() != "active":
                continue
            top_sellers.append({
                "id": seller.get("id"),
                "shop_name": seller.get("shop_name"),
                "name": seller.get("name"),
                "plan": seller.get("plan") or "free",
                "order_count": seller_order_counts.get(str(seller.get("id")), 0),
            })
        top_sellers.sort(key=lambda item: item.get("order_count", 0), reverse=True)
        return {
            "stats": {
                "active_sellers": active_sellers,
                "orders": len(orders),
                "revenue": round(total_revenue, 2),
                "pending": pending_count,
            },
            "top_sellers": top_sellers[:5],
        }

    if section == "sellers":
        result = (
            client.table("sellers")
            .select(SELLER_FIELDS)
            .order("created_at", desc=True)
            .execute()
        )
        sellers = [row for row in (result.data or []) if isinstance(row, dict)]
        seller_ids = [
            row.get("id")
            for row in sellers
            if row.get("id") is not None
        ]

        products_by_seller: dict[str, list[dict]] = {}
        variants_by_product: dict[str, list[dict]] = {}
        orders_by_seller: dict[str, list[dict]] = {}
        pilot_rows: list[dict] = []
        if seller_ids:
            products_result = (
                client.table("products")
                .select("id,seller_id,name,brand,price,stock,photo,photos,color_media,sizes,colors,variant_inventory_status,extra_fields,created_at")
                .in_("seller_id", seller_ids)
                .execute()
            )
            for product in products_result.data or []:
                key = str(product.get("seller_id") or "")
                products_by_seller.setdefault(key, []).append(product)
            product_ids = [str(product["id"]) for product in (products_result.data or []) if product.get("id") is not None]
            if product_ids:
                for variant in _fetch_product_variant_rows_sync(
                    client, product_ids=product_ids, include_unassigned=True,
                ):
                    variants_by_product.setdefault(str(variant.get("product_id")), []).append(variant)

            orders_result = (
                client.table("orders")
                .select("id,seller_id,total,status,created_at")
                .in_("seller_id", seller_ids)
                .execute()
            )
            for order in orders_result.data or []:
                key = str(order.get("seller_id") or "")
                orders_by_seller.setdefault(key, []).append(order)

            pilot_result = (
                client.table("audit_logs")
                .select("id,seller_id,action,outcome,metadata,created_at")
                .eq("action", "seller.change_plan")
                .eq("outcome", "success")
                .order("id")
                .execute()
            )
            existing_seller_ids = {str(seller_id) for seller_id in seller_ids}
            pilot_rows = [
                row for row in (pilot_result.data or [])
                if isinstance(row, dict)
                and str(row.get("seller_id") or "") in existing_seller_ids
            ]

        founding_numbers = founding_seller_numbers(pilot_rows)
        pilot_by_seller: dict[str, list[dict]] = {}
        for row in pilot_rows:
            key = str(row.get("seller_id") or "")
            pilot_by_seller.setdefault(key, []).append(row)

        decorated = []
        for seller in sellers:
            key = str(seller.get("id") or "")
            item = dict(seller)
            item["onboarding"] = build_seller_activation_summary(
                seller,
                products_by_seller.get(key, []),
                orders_by_seller.get(key, []),
                variants=[
                    variant for product in products_by_seller.get(key, [])
                    for variant in variants_by_product.get(str(product.get("id")), [])
                ],
                pilot10_event=latest_pilot10_success(
                    pilot_by_seller.get(key, [])
                ),
                founding_number=founding_numbers.get(key),
            )
            item["preview"] = _seller_preview_payload(
                seller,
                products_by_seller.get(key, []),
                orders_by_seller.get(key, []),
            )
            decorated.append(item)
        return {"sellers": decorated}

    if section == "pending":
        result = (
            client.table("sellers")
            .select(SELLER_FIELDS)
            .eq("status", "pending")
            .order("created_at", desc=False)
            .execute()
        )
        pending = result.data or []
        ids = sorted({
            str(seller.get("telegram_id") or "").strip()
            for seller in pending
            if str(seller.get("telegram_id") or "").strip()
        })
        flagged: dict[str, list[str]] = {}
        if ids:
            history = (
                client.table("sellers")
                .select("telegram_id,status,shop_name")
                .in_("telegram_id", ids)
                .in_("status", ["blocked", "rejected"])
                .execute()
            )
            for row in history.data or []:
                key = str(row.get("telegram_id") or "")
                flagged.setdefault(key, []).append(str(row.get("status") or ""))
        return {"sellers": pending, "flagged": flagged}

    if section == "orders":
        result = (
            client.table("orders")
            .select(
                "id,seller_id,buyer_name,buyer_phone,items,total,status,"
                "created_at,delivery_method,payment_method"
            )
            .order("created_at", desc=True)
            .limit(50)
            .execute()
        )
        return {"orders": result.data or []}

    raise ValueError("Unhandled superadmin section")
