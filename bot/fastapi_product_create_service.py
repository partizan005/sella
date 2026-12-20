"""Create-product authority for DZ FastAPI."""

from __future__ import annotations

from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.category_control_service import CategoryControlError, require_assignable_taxonomy_sync
from bot.fastapi_product_color_media import validated_product_color_media
from bot.fastapi_product_size_policy import validate_product_size_payload
from bot.fastapi_read_service import resolve_seller_for_user_sync
from bot.product_media_policy import (
    missing_required_color_media,
    required_color_media_on_create,
)
from bot.fastapi_product_mutation_common import (
    ProductCreateResult, ProductMutationError, _actor_role, _audit_unavailable,
    _normalize_csv_options, _product_plan_limit_from_error,
    _replace_product_variants_sync, _validated_general_product_media,
    _validated_product_cover, _variant_rpc_error,
    normalize_variant_inventory, product_limit_for_seller,
)
from bot.seller_entitlement import seller_effective_product_limit_sync


def add_product_sync(
    client,
    telegram_id: str,
    requested_seller_id,
    data: dict[str, Any],
    actual_username: str,
    client_address: str | None,
) -> ProductCreateResult:
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller:
        raise ProductMutationError(403, "Seller not found")
    if seller.get("status") != "active":
        raise ProductMutationError(403, "Seller not active")
    seller_id = seller["id"]

    try:
        taxonomy = require_assignable_taxonomy_sync(
            client,
            str(data.get("category") or "").strip()[:50],
            data.get("subcategory"),
        )
    except CategoryControlError as error:
        raise ProductMutationError(
            error.status,
            error.message,
            code=error.code or "CATEGORY_UNAVAILABLE",
        ) from error
    category = taxonomy["category"]
    subcategory = taxonomy["subcategory"]
    product_type = taxonomy["product_type"]

    size_payload = dict(data)
    size_payload["category"] = category
    size_payload["product_type"] = product_type
    size_error = validate_product_size_payload(size_payload)
    if size_error:
        raise ProductMutationError(400, size_error, code="INVALID_SIZE_SCHEME")

    actual_username = str(actual_username or "").strip()[:64]
    if actual_username and actual_username != seller.get("username"):
        try:
            client.table("sellers").update({"username": actual_username}).eq("id", seller_id).execute()
            seller["username"] = actual_username
        except Exception:
            pass

    limit = seller_effective_product_limit_sync(client, seller)
    if limit is not None:
        count_res = (
            client.table("products")
            .select("id", count="exact")
            .eq("seller_id", seller_id)
            .execute()
        )
        if int(count_res.count or 0) >= limit:
            raise ProductMutationError(403, f"Plan limit reached: {limit}")

    name = (data.get("name") or "").strip()[:200]
    if not name:
        raise ProductMutationError(400, "Name required")
    try:
        price = int(data.get("price"))
        assert 1 <= price <= 10_000_000
    except (TypeError, ValueError, AssertionError) as error:
        raise ProductMutationError(400, "Invalid price") from error

    brand = str(data.get("brand") or "").strip()[:100] or None
    description = str(data.get("description") or "").strip()[:2000] or None
    size_options = _normalize_csv_options(data.get("sizes"))
    color_options = _normalize_csv_options(data.get("colors"))
    sizes = ",".join(size_options) or None
    colors = ",".join(color_options) or None

    previous_price = data.get("previous_price")
    if previous_price is not None and previous_price != "":
        try:
            previous_price = float(previous_price)
            if previous_price <= price or previous_price > 10_000_000:
                previous_price = None
        except (TypeError, ValueError):
            previous_price = None
    else:
        previous_price = None

    try:
        legacy_stock = max(0, int(data.get("stock") or 0))
    except (TypeError, ValueError):
        legacy_stock = 0
    variants, stock, size_stock = normalize_variant_inventory(
        size_options,
        color_options,
        data.get("variants"),
        legacy_stock=legacy_stock,
        legacy_size_stock=data.get("size_stock"),
    )

    specs = data.get("specs") or None
    if specs is not None and not isinstance(specs, dict):
        specs = None
    extra_fields = data.get("extra_fields") or None
    if extra_fields is not None and not isinstance(extra_fields, dict):
        extra_fields = None

    photos, video_url = _validated_general_product_media(
        seller_id,
        data.get("photos") or [],
        data.get("video_url"),
    )
    color_media = validated_product_color_media(
        seller_id,
        data.get("color_media", {}),
        color_options,
    )
    required_color_media = required_color_media_on_create(variants, color_options)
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
        allow_default=True,
    )

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=_actor_role(telegram_id),
        seller_id=seller_id,
        action="product.create",
        entity_type="product",
        outcome="requested",
        metadata={
            "category": category,
            "price": price,
            "size_options": len(size_options),
            "color_options": len(color_options),
            "has_video": bool(video_url),
        },
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        _audit_unavailable()

    try:
        result = client.table("products").insert({
            "name": name,
            "price": price,
            "previous_price": previous_price,
            "category": category,
            "subcategory": subcategory,
            "brand": brand,
            "description": description,
            "sizes": sizes,
            "colors": colors,
            "specs": specs,
            "size_stock": size_stock,
            "extra_fields": extra_fields,
            "stock": stock,
            "is_halal": bool(data.get("is_halal", False)),
            "photo": photo,
            "photos": photos,
            "video_url": video_url,
            "color_media": color_media,
            "icon": "🛍",
            "seller_id": seller_id,
            "seller_telegram_id": seller["telegram_id"],
            "seller_username": seller.get("username", ""),
        }).execute()
    except Exception as product_error:
        enforced_limit = _product_plan_limit_from_error(product_error)
        if enforced_limit is None:
            raise
        append_audit_event_sync(
            client,
            actor_telegram_id=telegram_id,
            actor_role=_actor_role(telegram_id),
            seller_id=seller_id,
            action="product.create",
            entity_type="product",
            outcome="failure",
            request_id=audit_request_id,
            metadata={"error_code": "PRODUCT_PLAN_LIMIT"},
            client_address=client_address,
            required=False,
        )
        raise ProductMutationError(
            403,
            f"Plan limit reached: {enforced_limit}",
            code="PRODUCT_PLAN_LIMIT",
        ) from product_error

    product_id = result.data[0]["id"] if result.data else None
    if not product_id:
        raise RuntimeError("Product insert returned no id")
    try:
        _replace_product_variants_sync(client, product_id, seller_id, sizes, colors, variants)
    except Exception as variant_error:
        client.table("products").delete().eq("id", product_id).eq("seller_id", seller_id).execute()
        _variant_rpc_error(variant_error)

    append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=_actor_role(telegram_id),
        seller_id=seller_id,
        action="product.create",
        entity_type="product",
        entity_id=product_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={"category": category, "price": price},
        client_address=client_address,
        required=False,
    )
    return ProductCreateResult(product_id=str(product_id), seller_id=str(seller_id))