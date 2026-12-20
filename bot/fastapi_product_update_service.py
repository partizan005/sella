"""Update-product authority for DZ FastAPI."""

from __future__ import annotations

from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.category_control_service import (
    CategoryControlError,
    category_product_type_sync,
    require_assignable_taxonomy_sync,
)
from bot.fastapi_product_color_media import (
    preserved_product_color_media,
    validated_product_color_media,
)
from bot.fastapi_product_size_policy import validate_product_size_payload
from bot.fastapi_read_service import resolve_seller_for_user_sync
from bot.product_media_policy import (
    missing_required_color_media,
    required_color_media_on_update,
)
from bot.fastapi_product_mutation_common import (
    ProductMutationError, ProductUpdateResult, _actor_role, _audit_unavailable,
    _normalize_csv_options, _product_plan_limit_from_error,
    _published_product_count_sync, _replace_product_variants_sync,
    _validated_general_product_media, _validated_product_cover,
    _variant_rpc_error, normalize_variant_inventory, product_limit_for_seller,
)
from bot.seller_entitlement import seller_effective_product_limit_sync


def _load_product_variants_sync(client, product_id, seller_id) -> list[dict[str, Any]]:
    """Read previous exact variant stock from the trusted database state."""
    response = (
        client.table("product_variants")
        .select("product_id,seller_id,color,stock")
        .eq("product_id", product_id)
        .eq("seller_id", seller_id)
        .execute()
    )
    return [row for row in (response.data or []) if isinstance(row, dict)]


def update_product_sync(
    client,
    telegram_id: str,
    requested_seller_id,
    data: dict[str, Any],
    client_address: str | None,
) -> ProductUpdateResult:
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller:
        raise ProductMutationError(403, "Seller not found")
    if seller.get("status") != "active":
        raise ProductMutationError(403, "Seller not active")
    seller_id = seller["id"]
    product_id = data.get("id")
    if not product_id:
        raise ProductMutationError(400, "Missing id")

    check = (
        client.table("products")
        .select(
            "id,price,previous_price,price_drop_sent,extra_fields,launch_protected,category,subcategory,"
            "photo,photos,video_url,color_media,stock,size_stock,sizes,colors"
        )
        .eq("id", product_id)
        .eq("seller_id", seller_id)
        .execute()
    )
    if not check.data:
        raise ProductMutationError(403, "Not found or not yours")
    existing_product = check.data[0]
    old_price = existing_product.get("price")
    existing_prev = existing_product.get("previous_price")
    existing_price_drop_sent = bool(existing_product.get("price_drop_sent", False))

    existing_category = str(existing_product.get("category") or "").strip()[:50]
    existing_subcategory = str(existing_product.get("subcategory") or "").strip()[:50] or None
    requested_category = str(
        data.get("category") if data.get("category") not in (None, "") else existing_category
    ).strip()[:50]
    requested_subcategory = (
        str(data.get("subcategory") or "").strip()[:50] or None
        if "subcategory" in data
        else existing_subcategory
    )
    if not requested_category:
        raise ProductMutationError(400, "Category required", code="CATEGORY_REQUIRED")
    taxonomy_changed = (
        requested_category != existing_category
        or requested_subcategory != existing_subcategory
    )
    try:
        if taxonomy_changed:
            taxonomy = require_assignable_taxonomy_sync(
                client,
                requested_category,
                requested_subcategory,
            )
            category = taxonomy["category"]
            subcategory = taxonomy["subcategory"]
            product_type = taxonomy["product_type"]
        else:
            category = existing_category
            subcategory = existing_subcategory
            product_type = category_product_type_sync(client, category)
    except CategoryControlError as error:
        raise ProductMutationError(
            error.status,
            error.message,
            code=error.code or "CATEGORY_UNAVAILABLE",
        ) from error

    if "variants" in data:
        size_payload = dict(data)
        size_payload["category"] = category
        size_payload["product_type"] = product_type
        size_error = validate_product_size_payload(size_payload)
        if size_error:
            raise ProductMutationError(400, size_error, code="INVALID_SIZE_SCHEME")

    name = (data.get("name") or "").strip()[:200]
    if not name:
        raise ProductMutationError(400, "Name required")
    try:
        price = int(data.get("price"))
        assert 1 <= price <= 10_000_000
    except (TypeError, ValueError, AssertionError) as error:
        raise ProductMutationError(400, "Invalid price") from error

    try:
        price_was_reduced = old_price is not None and float(price) < float(old_price)
    except (TypeError, ValueError):
        price_was_reduced = False

    previous_price = data.get("previous_price")
    if previous_price is not None and previous_price != "":
        try:
            previous_price = float(previous_price)
            if previous_price <= price or previous_price > 10_000_000:
                previous_price = None
        except (TypeError, ValueError):
            previous_price = None
    else:
        try:
            previous_price = float(old_price) if old_price and price < float(old_price) else existing_prev
        except (TypeError, ValueError):
            previous_price = existing_prev

    replace_inventory = "variants" in data
    previous_variants: list[dict[str, Any]] | None = None
    if replace_inventory:
        size_options = _normalize_csv_options(data.get("sizes"))
        color_options = _normalize_csv_options(data.get("colors"))
        normalized_sizes = ",".join(size_options) or None
        normalized_colors = ",".join(color_options) or None
        try:
            legacy_stock = max(0, int(data.get("stock"))) if data.get("stock") is not None else 0
        except (TypeError, ValueError):
            legacy_stock = 0
        variants, _stock, _size_stock = normalize_variant_inventory(
            size_options,
            color_options,
            data.get("variants"),
            legacy_stock=legacy_stock,
            legacy_size_stock=data.get("size_stock"),
        )
        previous_variants = _load_product_variants_sync(client, product_id, seller_id)
    else:
        normalized_sizes = existing_product.get("sizes") or None
        normalized_colors = existing_product.get("colors") or None
        color_options = _normalize_csv_options(existing_product.get("colors"))
        variants = None

    extra_fields = data.get("extra_fields")
    if extra_fields is not None and not isinstance(extra_fields, dict):
        extra_fields = None
    existing_extra_fields = existing_product.get("extra_fields")
    if not isinstance(existing_extra_fields, dict):
        existing_extra_fields = {}
    was_published = existing_extra_fields.get("is_published") is not False
    will_be_published = not isinstance(extra_fields, dict) or extra_fields.get("is_published") is not False
    launch_protected = existing_product.get("launch_protected") is True
    if will_be_published and not was_published and not launch_protected:
        limit = seller_effective_product_limit_sync(client, seller)
        if limit is not None and _published_product_count_sync(
            client, seller_id, exclude_product_id=product_id
        ) >= limit:
            raise ProductMutationError(403, f"Plan publish limit reached: {limit}")

    specs = data.get("specs")
    if specs is not None and not isinstance(specs, dict):
        specs = None

    photos, video_url = _validated_general_product_media(
        seller_id,
        data.get("photos") or [],
        data.get("video_url", existing_product.get("video_url")),
        existing=existing_product,
    )
    if "color_media" in data:
        color_media = validated_product_color_media(
            seller_id,
            data.get("color_media"),
            color_options,
            existing=existing_product,
        )
    else:
        color_media = preserved_product_color_media(existing_product, color_options)

    if replace_inventory:
        required_color_media = required_color_media_on_update(
            previous_variants,
            variants,
            color_options,
        )
        missing_color_media = missing_required_color_media(
            required_color_media,
            color_media,
            color_options,
        )
        if missing_color_media:
            raise ProductMutationError(
                400,
                f"Добавьте фото для цвета: {', '.join(missing_color_media)}",
                code="COLOR_MEDIA_REQUIRED",
            )

    photo = _validated_product_cover(
        seller_id,
        data.get("photo"),
        photos,
        color_media,
        existing=existing_product,
        allow_default=False,
    )
    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=_actor_role(telegram_id),
        seller_id=seller_id,
        action="product.update",
        entity_type="product",
        entity_id=product_id,
        outcome="requested",
        metadata={
            "old_price": old_price,
            "new_price": price,
            "inventory_replaced": replace_inventory,
            "published_before": was_published,
            "published_after": will_be_published,
            "category_before": existing_category,
            "category_after": category,
            "subcategory_before": existing_subcategory,
            "subcategory_after": subcategory,
        },
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        _audit_unavailable()

    if replace_inventory:
        try:
            _replace_product_variants_sync(
                client,
                product_id,
                seller_id,
                normalized_sizes,
                normalized_colors,
                variants,
            )
        except Exception as variant_error:
            _variant_rpc_error(variant_error)

    update_data = {
        "name": name,
        "price": price,
        "previous_price": previous_price,
        "price_drop_sent": False if price_was_reduced else existing_price_drop_sent,
        "category": category,
        "subcategory": subcategory,
        "brand": data.get("brand") or None,
        "description": str(data.get("description") or "").strip()[:2000] or None,
        "specs": specs,
        "extra_fields": extra_fields,
        "is_halal": bool(data.get("is_halal", False)),
        "video_url": video_url,
        "photo": photo,
        "photos": photos,
        "color_media": color_media,
    }
    try:
        (
            client.table("products")
            .update(update_data)
            .eq("id", product_id)
            .eq("seller_id", seller_id)
            .execute()
        )
    except Exception as product_error:
        enforced_limit = _product_plan_limit_from_error(product_error)
        if enforced_limit is None:
            raise
        append_audit_event_sync(
            client,
            actor_telegram_id=telegram_id,
            actor_role=_actor_role(telegram_id),
            seller_id=seller_id,
            action="product.update",
            entity_type="product",
            entity_id=product_id,
            outcome="failure",
            request_id=audit_request_id,
            metadata={"error_code": "PRODUCT_PLAN_LIMIT"},
            client_address=client_address,
            required=False,
        )
        raise ProductMutationError(
            403,
            f"Plan publish limit reached: {enforced_limit}",
            code="PRODUCT_PLAN_LIMIT",
        ) from product_error

    append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=_actor_role(telegram_id),
        seller_id=seller_id,
        action="product.update",
        entity_type="product",
        entity_id=product_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={
            "old_price": old_price,
            "new_price": price,
            "inventory_replaced": replace_inventory,
            "price_reduced": price_was_reduced,
            "category_before": existing_category,
            "category_after": category,
        },
        client_address=client_address,
        required=False,
    )
    return ProductUpdateResult(
        product_id=str(product_id),
        seller_id=str(seller_id),
        product_name=name,
        old_price=old_price,
        new_price=price,
        price_reduced=price_was_reduced,
    )


def mark_price_drop_sent_sync(client, seller_id: str, product_id: str) -> None:
    (
        client.table("products")
        .update({"price_drop_sent": True})
        .eq("id", product_id)
        .eq("seller_id", seller_id)
        .execute()
    )