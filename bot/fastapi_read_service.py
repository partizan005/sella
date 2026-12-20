"""Framework-neutral read service for the DZ FastAPI migration.

This module owns seller resolution, public catalog sanitization, Home banner
selection and exact SKU reads. It accepts an already-created server Supabase
client and contains no FastAPI/aiohttp transport code.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from bot.category_control_service import (
    CategoryControlError,
    category_is_visible_sync,
    public_enabled_subcategory_keys_sync,
    public_visible_category_codes_sync,
)
from bot.product_color_media import sanitize_stored_color_media
from bot.seller_entitlement import (
    apply_seller_entitlement,
    seller_effective_entitlement_sync,
)
from bot.seller_plan_capabilities import decorate_seller_entitlement
from bot.home_promo_service import public_home_promos_sync
from bot.store_merchandising_service import (
    DEFAULT_STORE_MERCHANDISING,
    public_product_is_published,
    public_store_merchandising_map_sync,
)


ADMIN_CHAT_ID = "8730894327"
CONTROL_PLANE_VERSION = "LAUNCH4E5.0"
HOME_BANNER_LIMIT = 4
PUBLIC_PRODUCT_FIELDS = (
    "id,created_at,name,price,previous_price,description,category,subcategory,"
    "icon,sizes,colors,specs,photo,photos,brand,stock,stock_status,size_stock,"
    "extra_fields,is_halal,video_url,seller_id,seller_telegram_id,"
    "seller_username,article"
)
PUBLIC_PRODUCT_MEDIA_FIELDS = "id,seller_id,category,subcategory,colors,color_media,extra_fields"
PUBLIC_SELLER_FIELDS = (
    "id,shop_name,slug,description,logo,instagram,delivery_info,return_policy,"
    "active,status,plan_expires_at,pickup_city,pickup_address,rating,"
    "rating_avg,reviews_count"
)
PUBLIC_PRODUCT_MEDIA_SELLER_FIELDS = "id,active,status"
PUBLIC_SELLER_KEYS = frozenset({
    "id", "shop_name", "slug", "description", "logo", "instagram",
    "delivery_info", "return_policy", "active", "status", "plan_expires_at",
    "pickup_city", "pickup_address", "rating", "rating_avg", "reviews_count",
})
VARIANT_FIELDS = "id,product_id,size,color,stock,is_unassigned,stock_pool_id,price_override"


# Keep the historical private name for existing callers/tests while the actual
# publication rule now has one owner shared with store Control Plane counts.
_public_product_is_published = public_product_is_published


def run_with_client_sync(
    operation: Callable[..., Any],
    injected_client: Any | None,
    client_factory: Callable[[], Any],
    *args,
):
    """Create/use the synchronous SDK client inside the worker-thread call."""
    client = injected_client if injected_client is not None else client_factory()
    return operation(client, *args)


def normalize_optional_seller_id_hint(value):
    if value is None:
        return None, None
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None, "Invalid seller_id"
    normalized = str(value).strip()
    return normalized or None, None


def _seller_priority(seller: dict[str, Any]):
    status = str(seller.get("status") or "").strip().lower()
    active = seller.get("active") is True
    status_rank = {
        "active": 4,
        "pending": 3,
        "rejected": 1,
        "blocked": 0,
    }.get(status, 2 if active else 1)
    completeness = sum(
        1
        for key in ("shop_name", "slug", "phone", "description")
        if str(seller.get(key) or "").strip()
    )
    return (
        status_rank,
        1 if active else 0,
        completeness,
        str(seller.get("created_at") or ""),
        str(seller.get("id") or ""),
    )


def _pick_canonical_seller(rows):
    candidates = [row for row in (rows or []) if isinstance(row, dict)]
    return max(candidates, key=_seller_priority) if candidates else None


def resolve_seller_for_user_sync(client, telegram_id, requested_seller_id=None):
    telegram_id = str(telegram_id or "").strip()
    requested_seller_id = str(requested_seller_id or "").strip()
    if requested_seller_id:
        result = (
            client.table("sellers")
            .select("*")
            .eq("id", requested_seller_id)
            .limit(1)
            .execute()
        )
        seller = result.data[0] if result.data else None
        if seller and (
            telegram_id == ADMIN_CHAT_ID
            or str(seller.get("telegram_id") or "") == telegram_id
        ):
            return seller, 1
        return None, 0

    result = (
        client.table("sellers")
        .select("*")
        .eq("telegram_id", telegram_id)
        .execute()
    )
    rows = result.data or []
    return _pick_canonical_seller(rows), len(rows)


def _public_seller_payload(row):
    if not isinstance(row, dict):
        return None
    return {key: row.get(key) for key in PUBLIC_SELLER_KEYS}


def _public_seller_is_available(row) -> bool:
    return (
        isinstance(row, dict)
        and row.get("active") is True
        and str(row.get("status") or "").strip().lower() == "active"
    )


def _product_color_options(row) -> list[str]:
    return [
        value.strip()
        for value in str((row or {}).get("colors") or "").split(",")
        if value.strip()
    ]


def _fetch_product_variant_rows_sync(
    client,
    *,
    product_ids=None,
    seller_id=None,
    include_unassigned=False,
    max_rows=50_000,
):
    normalized_ids = [str(value) for value in (product_ids or []) if str(value)]
    rows = []
    page_size = 1000
    offset = 0
    while True:
        source_name = "product_variants" if include_unassigned else "product_variant_catalog"
        query = client.table(source_name).select(VARIANT_FIELDS)
        if normalized_ids:
            query = query.in_("product_id", normalized_ids)
        if seller_id not in (None, ""):
            query = query.eq("seller_id", str(seller_id))
        if not include_unassigned:
            query = query.eq("is_unassigned", False)
        response = (
            query.order("product_id")
            .order("id")
            .range(offset, offset + page_size - 1)
            .execute()
        )
        page = response.data or []
        rows.extend(page)
        if len(rows) > max_rows:
            raise RuntimeError("Too many product variant rows")
        if len(page) < page_size:
            break
        offset += page_size
    return rows


def _parse_utc_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _public_banner_payload(row: dict[str, Any]) -> dict[str, Any]:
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
    }


def _attach_public_merchandising_sync(client, sellers_by_id, selected_shop, selected_seller_id):
    merchandising_ids = set(sellers_by_id)
    if selected_seller_id:
        merchandising_ids.add(str(selected_seller_id))
    merchandising = {
        seller_id: dict(DEFAULT_STORE_MERCHANDISING)
        for seller_id in merchandising_ids
    }
    if merchandising_ids:
        try:
            merchandising.update(
                public_store_merchandising_map_sync(client, sorted(merchandising_ids))
            )
        except Exception as error:
            # Merchandising is promotional configuration, not product/business
            # availability authority. Catalog remains available on config faults.
            print(
                f"[public_catalog] merchandising unavailable: {type(error).__name__}",
                flush=True,
            )
    for seller_id, seller in sellers_by_id.items():
        seller["merchandising"] = dict(
            merchandising.get(seller_id, DEFAULT_STORE_MERCHANDISING)
        )
    if selected_shop is not None and selected_seller_id:
        selected_shop["merchandising"] = dict(
            merchandising.get(str(selected_seller_id), DEFAULT_STORE_MERCHANDISING)
        )


def public_catalog_sync(client, shop_slug: str):
    selected_shop = None
    selected_seller_id = None
    if shop_slug:
        shop_response = (
            client.table("sellers")
            .select(PUBLIC_SELLER_FIELDS)
            .eq("slug", shop_slug)
            .eq("active", True)
            .eq("status", "active")
            .limit(1)
            .execute()
        )
        if not shop_response.data or not _public_seller_is_available(shop_response.data[0]):
            return {"products": [], "variants": [], "shop": None}
        selected_shop = _public_seller_payload(shop_response.data[0])
        selected_seller_id = str(shop_response.data[0].get("id") or "")

    visible_category_codes, _taxonomy_fallback = public_visible_category_codes_sync(client)

    products_query = client.table("products").select(PUBLIC_PRODUCT_FIELDS)
    if selected_seller_id:
        products_query = products_query.eq("seller_id", selected_seller_id)
    products_response = products_query.order("created_at", desc=True).execute()
    enabled_subcategory_keys = public_enabled_subcategory_keys_sync(client)
    products = [
        row for row in (products_response.data or [])
        if _public_product_is_published(row)
        and str(row.get("category") or "").strip() in visible_category_codes
        and (
            not str(row.get("subcategory") or "").strip()
            or (
                str(row.get("category") or "").strip(),
                str(row.get("subcategory") or "").strip(),
            ) in enabled_subcategory_keys
        )
    ]

    seller_ids = sorted({
        str(row.get("seller_id") or "").strip()
        for row in products
        if str(row.get("seller_id") or "").strip()
    })
    sellers_by_id = {}
    if seller_ids:
        sellers_response = (
            client.table("sellers")
            .select(PUBLIC_SELLER_FIELDS)
            .in_("id", seller_ids)
            .eq("active", True)
            .eq("status", "active")
            .execute()
        )
        sellers_by_id = {
            str(row.get("id")): _public_seller_payload(row)
            for row in (sellers_response.data or [])
            if _public_seller_is_available(row) and row.get("id") is not None
        }

    _attach_public_merchandising_sync(
        client,
        sellers_by_id,
        selected_shop,
        selected_seller_id,
    )
    products = [p for p in products if str(p.get("seller_id")) in sellers_by_id]
    for product in products:
        product["sellers"] = sellers_by_id.get(str(product.get("seller_id")))
    product_ids = [
        str(row.get("id")) for row in products if row.get("id") is not None
    ]
    variants = (
        _fetch_product_variant_rows_sync(
            client, product_ids=product_ids, include_unassigned=False
        )
        if product_ids else []
    )
    return {"products": products, "variants": variants, "shop": selected_shop}


def public_product_media_sync(client, product_id: str):
    product_response = (
        client.table("products")
        .select(PUBLIC_PRODUCT_MEDIA_FIELDS)
        .eq("id", str(product_id))
        .limit(1)
        .execute()
    )
    if not product_response.data:
        return None
    product = product_response.data[0]
    if not _public_product_is_published(product):
        return None
    try:
        category = str(product.get("category") or "").strip()
        if not category_is_visible_sync(client, category):
            return None
        subcategory = str(product.get("subcategory") or "").strip()
        if subcategory and (category, subcategory) not in public_enabled_subcategory_keys_sync(client):
            return None
    except CategoryControlError:
        return None

    seller_id = str(product.get("seller_id") or "").strip()
    if not seller_id:
        return None
    seller_response = (
        client.table("sellers")
        .select(PUBLIC_PRODUCT_MEDIA_SELLER_FIELDS)
        .eq("id", seller_id)
        .limit(1)
        .execute()
    )
    if not seller_response.data or not _public_seller_is_available(seller_response.data[0]):
        return None

    return {
        "product_id": str(product.get("id") or product_id),
        "color_media": sanitize_stored_color_media(
            product.get("color_media"),
            _product_color_options(product),
        ),
    }


def public_home_sync(client):
    now = datetime.now(timezone.utc)
    response = (
        client.table("home_banners")
        .select(
            "id,kicker,title,subtitle,image_url,cta_label,target_type,"
            "target_value,audience,position,is_active,starts_at,ends_at,archived_at"
        )
        .eq("is_active", True)
        .is_("archived_at", "null")
        .order("position")
        .order("created_at")
        .limit(20)
        .execute()
    )
    rows = []
    for row in response.data or []:
        starts_at = _parse_utc_datetime(row.get("starts_at"))
        ends_at = _parse_utc_datetime(row.get("ends_at"))
        if starts_at and starts_at > now:
            continue
        if ends_at and ends_at <= now:
            continue
        rows.append(row)
    banners = [_public_banner_payload(row) for row in rows]
    buyer_category_codes, _taxonomy_fallback = public_visible_category_codes_sync(client)
    for banner in banners:
        if banner.get("target_type") != "category":
            continue
        target_visible = str(banner.get("target_value") or "").strip() in buyer_category_codes
        if not target_visible:
            # Keep campaign presentation live, but never ship a CTA to a category
            # that is hidden or currently has no buyer-eligible inventory.
            banner["target_type"] = "none"
            banner["target_value"] = None
    audiences = {
        str(banner.get("audience") or "").strip().lower()
        for banner in banners
        if str(banner.get("audience") or "").strip().lower() in {"men", "women", "kids", "all"}
    }
    complete = audiences == {"men", "women", "kids", "all"}
    promos = public_home_promos_sync(client)
    return {
        "banners": banners,
        "complete": complete,
        "fallback_required": "all" not in audiences,
        "promos": promos,
        # Rollout compatibility for clients still expecting the old singleton.
        "promo": promos.get("all"),
    }


def session_context_sync(client, telegram_id):
    return resolve_seller_for_user_sync(client, telegram_id)


def verify_seller_sync(client, telegram_id, requested_seller_id):
    seller, duplicate_count = resolve_seller_for_user_sync(
        client,
        telegram_id,
        requested_seller_id,
    )
    if seller:
        seller = apply_seller_entitlement(
            seller,
            seller_effective_entitlement_sync(client, seller),
        )
    return decorate_seller_entitlement(seller), duplicate_count


def seller_products_sync(client, telegram_id, requested_seller_id):
    # Re-check ownership after the rate-limit decision so a concurrent ownership
    # change cannot turn a previously authorized routing hint into a data leak.
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller:
        return None, [], []
    seller_id = seller["id"]
    products_response = (
        client.table("products")
        .select("*")
        .eq("seller_id", seller_id)
        .order("created_at", desc=True)
        .execute()
    )
    products = [
        row for row in (products_response.data or []) if isinstance(row, dict)
    ]
    product_ids = [
        str(row.get("id")) for row in products if row.get("id") is not None
    ]
    variants = (
        _fetch_product_variant_rows_sync(
            client, product_ids=product_ids, include_unassigned=True
        )
        if product_ids else []
    )
    return seller, products, variants