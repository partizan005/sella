"""Framework-neutral review and seller-analytics reads for DZ FastAPI.

All functions are synchronous by design and must be invoked from FastAPI through
``asyncio.to_thread``. Buyer identity and seller ownership are supplied only
after Telegram initData verification; seller analytics re-resolves ownership in
the same worker-thread operation immediately before reading shop data.
"""

from __future__ import annotations

from collections import defaultdict

from bot.fastapi_read_service import _fetch_product_variant_rows_sync, resolve_seller_for_user_sync
from bot.seller_pilot_onboarding import build_seller_activation_summary, latest_pilot10_success


COMPLETED_ORDER_STATUSES = ["✔️ Выполнен", "done", "Выполнен"]


def _public_seller_is_available(row) -> bool:
    return (
        isinstance(row, dict)
        and row.get("active") is True
        and str(row.get("status") or "").strip().lower() == "active"
    )


def _public_product_is_published(row) -> bool:
    if not isinstance(row, dict):
        return False
    extra = row.get("extra_fields")
    if not isinstance(extra, dict):
        extra = {}
    return extra.get("is_published") is not False


def _public_review_row(row) -> dict:
    return {
        "id": str(row.get("id") or ""),
        "stars": int(row.get("stars") or 0),
        "comment": row.get("comment") or None,
        "author_name": str(row.get("author_name") or "Покупатель DZ")[:80],
        "verified_purchase": bool(row.get("verified_purchase")),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def reviews_check_sync(client, buyer_telegram_id: str, targets):
    if not targets:
        return []
    order_ids = sorted({item[0] for item in targets})
    product_ids = sorted({item[1] for item in targets})
    result = (
        client.table("reviews")
        .select("id,source_order_id,product_id,stars,comment,created_at,updated_at")
        .eq("buyer_telegram_id", str(buyer_telegram_id))
        .eq("verified_purchase", True)
        .in_("source_order_id", order_ids)
        .in_("product_id", product_ids)
        .execute()
    )
    target_set = set(targets)
    reviews = []
    for row in result.data or []:
        key = (
            str(row.get("source_order_id") or ""),
            str(row.get("product_id") or ""),
        )
        if key not in target_set:
            continue
        reviews.append({
            "review_id": str(row.get("id") or ""),
            "order_id": key[0],
            "product_id": key[1],
            "stars": int(row.get("stars") or 0),
            "comment": row.get("comment") or None,
            "created_at": row.get("created_at"),
            "updated_at": row.get("updated_at"),
        })
    return reviews


def review_eligibility_sync(
    client,
    buyer_telegram_id: str,
    product_id: str,
    requested_order_id: str | None,
):
    product_result = (
        client.table("products")
        .select("id,name,seller_id")
        .eq("id", product_id)
        .limit(1)
        .execute()
    )
    product = product_result.data[0] if product_result.data else None
    if not product:
        return {"product_found": False}

    order_query = (
        client.table("orders")
        .select("id,seller_id,items,status,created_at")
        .eq("buyer_telegram_id", str(buyer_telegram_id))
        .in_("status", COMPLETED_ORDER_STATUSES)
    )
    if requested_order_id:
        order_query = order_query.eq("id", requested_order_id)
    orders_result = order_query.order("created_at", desc=True).limit(200).execute()

    product_name = str(product.get("name") or "").strip()
    product_seller_id = str(product.get("seller_id") or "")
    eligible_orders: list[str] = []
    for order in orders_result.data or []:
        if str(order.get("seller_id") or "") != product_seller_id:
            continue
        matched = False
        for item in order.get("items") or []:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id") or "").strip()
            legacy_name_match = (
                not item_id
                and str(item.get("name") or "").strip() == product_name
            )
            if item_id == product_id or legacy_name_match:
                matched = True
                break
        if matched:
            eligible_orders.append(str(order.get("id") or ""))

    if not eligible_orders:
        return {
            "product_found": True,
            "eligible": False,
            "already_reviewed": False,
            "can_create": False,
            "order_id": None,
            "review": None,
        }

    reviews_result = (
        client.table("reviews")
        .select("id,source_order_id,stars,comment,created_at,updated_at")
        .eq("buyer_telegram_id", str(buyer_telegram_id))
        .eq("product_id", product_id)
        .eq("verified_purchase", True)
        .in_("source_order_id", eligible_orders)
        .execute()
    )
    reviews_by_order = {
        str(row.get("source_order_id") or ""): row
        for row in (reviews_result.data or [])
    }

    target_order_id = None
    target_review = None
    for order_id in eligible_orders:
        if order_id not in reviews_by_order:
            target_order_id = order_id
            break
    if target_order_id is None:
        target_order_id = eligible_orders[0]
        target_review = reviews_by_order.get(target_order_id)

    review_payload = None
    if target_review:
        review_payload = {
            "review_id": str(target_review.get("id") or ""),
            "order_id": target_order_id,
            "product_id": product_id,
            "stars": int(target_review.get("stars") or 0),
            "comment": target_review.get("comment") or None,
            "created_at": target_review.get("created_at"),
            "updated_at": target_review.get("updated_at"),
        }

    return {
        "product_found": True,
        "eligible": True,
        "already_reviewed": bool(target_review),
        "can_create": target_review is None,
        "order_id": target_order_id,
        "review": review_payload,
    }


def public_reviews_sync(
    client,
    product_ids: list[str],
    seller_id: str | None,
    include_reviews: bool,
    limit: int,
    offset: int,
):
    summaries: dict[str, dict] = {}
    visible_product_ids = list(product_ids)
    if visible_product_ids:
        product_result = (
            client.table("products")
            .select(
                "id,seller_id,rating_avg,reviews_count,extra_fields,"
                "sellers(active,status)"
            )
            .in_("id", visible_product_ids)
            .execute()
        )
        visible_product_ids = []
        for product in product_result.data or []:
            if (
                not _public_product_is_published(product)
                or not _public_seller_is_available(product.get("sellers"))
            ):
                continue
            pid = str(product.get("id") or "")
            visible_product_ids.append(pid)
            summaries[pid] = {
                "product_id": pid,
                "seller_id": str(product.get("seller_id") or ""),
                "rating_avg": float(product.get("rating_avg") or 0),
                "reviews_count": int(product.get("reviews_count") or 0),
            }

    seller_summary = None
    if seller_id:
        seller_result = (
            client.table("sellers")
            .select("id,rating_avg,reviews_count,active,status")
            .eq("id", seller_id)
            .eq("active", True)
            .eq("status", "active")
            .limit(1)
            .execute()
        )
        if seller_result.data and _public_seller_is_available(seller_result.data[0]):
            seller = seller_result.data[0]
            seller_summary = {
                "seller_id": str(seller.get("id") or ""),
                "rating_avg": float(seller.get("rating_avg") or 0),
                "reviews_count": int(seller.get("reviews_count") or 0),
            }

    reviews = []
    single_product_id = (
        visible_product_ids[0] if len(visible_product_ids) == 1 else None
    )
    if single_product_id and include_reviews:
        review_result = (
            client.table("reviews")
            .select(
                "id,stars,comment,author_name,verified_purchase,created_at,updated_at"
            )
            .eq("product_id", single_product_id)
            .eq("verified_purchase", True)
            .eq("is_visible", True)
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        reviews = [_public_review_row(row) for row in (review_result.data or [])]

        distribution = {str(star): 0 for star in range(1, 6)}
        page_size = 1000
        page_offset = 0
        while page_offset < 50_000:
            stars_result = (
                client.table("reviews")
                .select("stars")
                .eq("product_id", single_product_id)
                .eq("verified_purchase", True)
                .eq("is_visible", True)
                .range(page_offset, page_offset + page_size - 1)
                .execute()
            )
            star_rows = stars_result.data or []
            for row in star_rows:
                star = int(row.get("stars") or 0)
                if 1 <= star <= 5:
                    distribution[str(star)] += 1
            if len(star_rows) < page_size:
                break
            page_offset += page_size
        if single_product_id in summaries:
            summaries[single_product_id]["distribution"] = distribution

    return {
        "summaries": summaries,
        "seller_summary": seller_summary,
        "reviews": reviews,
    }


def _is_cancelled_order_status(value) -> bool:
    normalized = str(value or "").strip().lower()
    return "cancel" in normalized or "отмен" in normalized


def seller_analytics_sync(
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
        return None

    seller_id = seller["id"]
    products_result = (
        client.table("products")
        .select("id,name,extra_fields,price,photo,photos,color_media,stock,sizes,colors,variant_inventory_status")
        .eq("seller_id", seller_id)
        .execute()
    )
    products = [row for row in (products_result.data or []) if isinstance(row, dict)]
    product_ids = [
        str(row.get("id")) for row in products if row.get("id") is not None
    ]
    variants = (
        _fetch_product_variant_rows_sync(
            client, product_ids=product_ids, seller_id=seller_id,
            include_unassigned=True,
        ) if product_ids else []
    )
    product_name_to_id = {
        str(product.get("name") or "").strip().lower(): str(product.get("id"))
        for product in products
        if product.get("id") is not None and str(product.get("name") or "").strip()
    }
    product_stats = {
        str(product_id): {
            "view": 0,
            "favorite": 0,
            "cart": 0,
            "order": 0,
            "units": 0,
        }
        for product_id in product_ids
    }

    if product_ids:
        try:
            events_result = (
                client.table("product_events")
                .select("product_id, event_type")
                .in_("product_id", product_ids)
                .execute()
            )
            for event in events_result.data or []:
                key = str(event.get("product_id"))
                event_type = str(event.get("event_type") or "").strip().lower()
                if key in product_stats and event_type in {"view", "favorite", "cart"}:
                    product_stats[key][event_type] += 1
        except Exception as error:
            print(
                f"[fastapi_seller_analytics] product_events failed: {type(error).__name__}",
                flush=True,
            )

        try:
            favorites_result = (
                client.table("favorites")
                .select("product_id")
                .in_("product_id", product_ids)
                .execute()
            )
            favorite_counts = defaultdict(int)
            for favorite in favorites_result.data or []:
                favorite_counts[str(favorite.get("product_id"))] += 1
            for key, count in favorite_counts.items():
                if key in product_stats:
                    product_stats[key]["favorite"] = count
        except Exception as error:
            print(
                f"[fastapi_seller_analytics] favorites failed: {type(error).__name__}",
                flush=True,
            )

    orders_result = (
        client.table("orders")
        .select("*")
        .eq("seller_id", seller_id)
        .order("created_at", desc=True)
        .execute()
    )
    orders = [row for row in (orders_result.data or []) if isinstance(row, dict)]

    for order in orders:
        if _is_cancelled_order_status(order.get("status")):
            continue
        seen_in_order = set()
        items = order.get("items") if isinstance(order.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            raw_product_id = item.get("id") or item.get("product_id")
            key = str(raw_product_id) if raw_product_id not in (None, "") else ""
            if key not in product_stats:
                key = product_name_to_id.get(
                    str(item.get("name") or "").strip().lower(),
                    "",
                )
            if key not in product_stats:
                continue
            try:
                qty = max(1, int(item.get("qty") or 1))
            except (TypeError, ValueError):
                qty = 1
            product_stats[key]["units"] += qty
            if key not in seen_in_order:
                product_stats[key]["order"] += 1
                seen_in_order.add(key)

    active_orders = [
        order for order in orders if not _is_cancelled_order_status(order.get("status"))
    ]
    revenue = 0
    for order in active_orders:
        try:
            revenue += int(float(order.get("total") or 0))
        except (TypeError, ValueError):
            pass

    summary = {
        "orders": len(orders),
        "active_orders": len(active_orders),
        "revenue": revenue,
        "views": sum(item["view"] for item in product_stats.values()),
        "favorites": sum(item["favorite"] for item in product_stats.values()),
        "carts": sum(item["cart"] for item in product_stats.values()),
    }

    pilot10_result = (
        client.table("audit_logs")
        .select("id,seller_id,action,outcome,metadata,created_at")
        .eq("seller_id", seller_id)
        .eq("action", "seller.change_plan")
        .eq("outcome", "success")
        .order("id", desc=True)
        .limit(50)
        .execute()
    )
    onboarding = build_seller_activation_summary(
        seller,
        products,
        orders,
        variants=variants,
        pilot10_event=latest_pilot10_success(pilot10_result.data or []),
    )

    return {
        "seller_id": seller_id,
        "orders": orders,
        "product_stats": product_stats,
        "summary": summary,
        "onboarding": onboarding,
    }
