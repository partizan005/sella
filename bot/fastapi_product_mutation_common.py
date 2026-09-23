"""Framework-neutral seller product mutations for DZ FastAPI.

Seller identity is re-resolved inside every synchronous worker-thread operation
immediately before writes. PostgreSQL remains authoritative for final product
quota and reservation guards, while exact SKU replacement stays delegated to
the canonical DZ database contract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.dz_db_contract import DB_ERROR_PREFIX, REPLACE_PRODUCT_VARIANTS_RPC
from bot.fastapi_media_policy import owned_media_url
from bot.fastapi_read_service import ADMIN_CHAT_ID, resolve_seller_for_user_sync
from bot.fastapi_runtime_config import MAX_PRODUCT_VARIANTS
from bot.fastapi_product_size_policy import validate_product_size_payload
from bot.product_color_media import iter_color_media_urls
from bot.seller_plan_capabilities import (
    SELLER_PLAN_CAPABILITIES,
    seller_effective_plan,
    seller_product_limit,
)


PRODUCT_LIMITS = {
    key: capability.effective_product_limit
    for key, capability in SELLER_PLAN_CAPABILITIES.items()
}


class ProductMutationError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


@dataclass(frozen=True)
class ProductCreateResult:
    product_id: str
    seller_id: str


@dataclass(frozen=True)
class ProductUpdateResult:
    product_id: str
    seller_id: str
    product_name: str
    old_price: float | int | None
    new_price: int
    price_reduced: bool


@dataclass(frozen=True)
class ProductDeleteResult:
    product_id: str
    seller_id: str
    media_urls: tuple[str, ...]
    audit_request_id: str
    actor_telegram_id: str


def _actor_role(telegram_id: str) -> str:
    return "superadmin" if str(telegram_id) == str(ADMIN_CHAT_ID) else "seller"


def _audit_unavailable():
    raise ProductMutationError(
        503,
        "Журнал безопасности временно недоступен. Повторите позже.",
        code="AUDIT_UNAVAILABLE",
    )


def product_limit_for_seller(seller: dict[str, Any] | None) -> int:
    return seller_product_limit(seller)


def _normalize_csv_options(value, *, max_items=50, max_length=50) -> list[str]:
    raw_values = value if isinstance(value, (list, tuple)) else str(value or "").split(",")
    result: list[str] = []
    seen: set[str] = set()
    for raw in raw_values:
        item = str(raw or "").strip()[:max_length]
        key = item.casefold()
        if not item or key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) >= max_items:
            break
    return result


def _normalize_size_stock(size_options: list[str], raw_size_stock) -> dict[str, int] | None:
    if not size_options:
        return None
    source = raw_size_stock if isinstance(raw_size_stock, dict) else {}
    folded_source = {
        str(key or "").strip().casefold(): value
        for key, value in source.items()
        if str(key or "").strip()
    }
    result: dict[str, int] = {}
    for size in size_options:
        try:
            quantity = int(folded_source.get(size.casefold(), 0) or 0)
        except (TypeError, ValueError):
            quantity = 0
        result[size] = max(0, min(quantity, 1_000_000))
    return result


def _normalize_variant_price_override(raw_value):
    if raw_value is None or raw_value == "":
        return None
    if isinstance(raw_value, bool):
        raise ProductMutationError(400, "Цена варианта должна быть целым числом")
    raw_text = str(raw_value).strip()
    if not raw_text or not raw_text.isdigit():
        raise ProductMutationError(400, "Цена варианта должна быть целым числом")
    value = int(raw_text)
    if value < 1 or value > 10_000_000:
        raise ProductMutationError(400, "Цена варианта вне допустимого диапазона")
    return value


def normalize_variant_inventory(
    size_options: list[str],
    color_options: list[str],
    raw_variants,
    *,
    legacy_stock=0,
    legacy_size_stock=None,
):
    sizes = list(size_options or [])
    colors = list(color_options or [])
    combinations = [
        (size, color)
        for size in (sizes or [None])
        for color in (colors or [None])
    ]
    if len(combinations) > MAX_PRODUCT_VARIANTS:
        raise ProductMutationError(
            400,
            f"Слишком много вариантов товара: максимум {MAX_PRODUCT_VARIANTS}",
            code="TOO_MANY_VARIANTS",
        )

    size_lookup = {value.casefold(): value for value in sizes}
    color_lookup = {value.casefold(): value for value in colors}
    source: dict[tuple[str, str], dict[str, int | None]] = {}

    if isinstance(raw_variants, list):
        for raw in raw_variants:
            if not isinstance(raw, dict):
                raise ProductMutationError(400, "Некорректная матрица остатков")
            raw_size = str(raw.get("size") or "").strip()
            raw_color = str(raw.get("color") or "").strip()
            size = size_lookup.get(raw_size.casefold()) if sizes else None
            color = color_lookup.get(raw_color.casefold()) if colors else None
            if sizes and not size:
                raise ProductMutationError(400, "В матрице указан неизвестный размер")
            if not sizes and raw_size:
                raise ProductMutationError(400, "У товара нет размеров")
            if colors and not color:
                raise ProductMutationError(400, "В матрице указан неизвестный цвет")
            if not colors and raw_color:
                raise ProductMutationError(400, "У товара нет цветов")
            try:
                stock = int(raw.get("stock", 0) or 0)
            except (TypeError, ValueError) as error:
                raise ProductMutationError(
                    400, "Количество варианта должно быть целым числом"
                ) from error
            if stock < 0 or stock > 1_000_000:
                raise ProductMutationError(400, "Количество варианта вне допустимого диапазона")
            key = ((size or "").casefold(), (color or "").casefold())
            if key in source:
                raise ProductMutationError(400, "В матрице есть повторяющийся вариант")
            source[key] = {
                "stock": stock,
                "price_override": _normalize_variant_price_override(
                    raw.get("price_override")
                ),
            }
    elif colors:
        raise ProductMutationError(400, "Распределите остатки по каждому цвету")
    elif sizes:
        legacy_map = _normalize_size_stock(sizes, legacy_size_stock) or {}
        source = {
            (size.casefold(), ""): {
                "stock": int(legacy_map.get(size, 0) or 0),
                "price_override": None,
            }
            for size in sizes
        }
    else:
        try:
            general_stock = max(0, min(int(legacy_stock or 0), 1_000_000))
        except (TypeError, ValueError):
            general_stock = 0
        source[("", "")] = {"stock": general_stock, "price_override": None}

    variants = []
    for size, color in combinations:
        key = ((size or "").casefold(), (color or "").casefold())
        entry = source.get(key) or {"stock": 0, "price_override": None}
        variants.append({
            "size": size,
            "color": color,
            "stock": int(entry.get("stock", 0) or 0),
            "price_override": entry.get("price_override"),
        })

    total_stock = sum(item["stock"] for item in variants)
    size_stock = None
    stock = total_stock
    if sizes:
        size_stock = {
            size: sum(
                item["stock"]
                for item in variants
                if item.get("size") == size
            )
            for size in sizes
        }
        stock = 0
    return variants, stock, size_stock

def _existing_product_image_urls(existing: dict[str, Any] | None) -> set[str]:
    existing = existing or {}
    urls: set[str] = set()
    legacy = existing.get("photos") if isinstance(existing.get("photos"), list) else []
    urls.update(str(url).strip() for url in legacy if str(url or "").strip())
    if existing.get("photo"):
        urls.add(str(existing["photo"]).strip())
    urls.update(iter_color_media_urls(existing.get("color_media")))
    return urls


def _validated_general_product_media(
    seller_id,
    photos,
    video_url,
    *,
    existing: dict[str, Any] | None = None,
):
    """Validate optional 0..5 general photos plus legacy-compatible video URL."""
    existing = existing or {}
    existing_images = _existing_product_image_urls(existing)
    existing_video = str(existing.get("video_url") or "")

    if not isinstance(photos, list):
        raise ProductMutationError(400, "Invalid photos")
    if len(photos) > 5:
        raise ProductMutationError(400, "Maximum 5 product photos")

    normalized_photos: list[str] = []
    for raw_url in photos:
        url = str(raw_url or "").strip()
        if not url or url in normalized_photos:
            continue
        if not owned_media_url(url, seller_id, "product_image") and url not in existing_images:
            raise ProductMutationError(400, "Invalid product photo")
        normalized_photos.append(url)
    if len(normalized_photos) > 5:
        raise ProductMutationError(400, "Maximum 5 product photos")

    normalized_video = str(video_url or "").strip() or None
    if (
        normalized_video
        and not owned_media_url(normalized_video, seller_id, "product_video")
        and normalized_video != existing_video
    ):
        raise ProductMutationError(400, "Invalid product video")
    return normalized_photos, normalized_video


def _validated_product_cover(
    seller_id,
    photo,
    photos,
    color_media,
    *,
    existing: dict[str, Any] | None = None,
    allow_default: bool = False,
):
    """Validate one global cover against the product's final retained image union."""
    retained: list[str] = []
    for raw_url in list(photos or []) + list(iter_color_media_urls(color_media)):
        url = str(raw_url or "").strip()
        if url and url not in retained:
            retained.append(url)

    cover = str(photo or "").strip()
    if not cover and allow_default and retained:
        cover = retained[0]
    if not cover:
        raise ProductMutationError(
            400,
            "Выберите обложку товара",
            code="PRODUCT_COVER_REQUIRED",
        )
    if cover not in retained:
        raise ProductMutationError(
            400,
            "Обложка должна быть одним из фото товара",
            code="INVALID_PRODUCT_COVER",
        )

    # Gallery validators are the primary ownership authority. Keep this final
    # defense for direct helper callers while allowing already-accepted legacy
    # product media that remains retained on an update.
    if not owned_media_url(cover, seller_id, "product_image"):
        existing_images = _existing_product_image_urls(existing)
        if cover not in existing_images:
            raise ProductMutationError(
                400,
                "Invalid cover photo",
                code="INVALID_PRODUCT_COVER",
            )
    return cover


def _validated_product_media(
    seller_id,
    photo,
    photos,
    video_url,
    *,
    color_media=None,
    existing: dict[str, Any] | None = None,
    allow_default: bool = False,
):
    """Compatibility wrapper around the separated gallery/cover validators."""
    normalized_photos, normalized_video = _validated_general_product_media(
        seller_id,
        photos,
        video_url,
        existing=existing,
    )
    cover = _validated_product_cover(
        seller_id,
        photo,
        normalized_photos,
        color_media or {},
        existing=existing,
        allow_default=allow_default,
    )
    return cover, normalized_photos, normalized_video


def _rpc_json_payload(response):
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data if isinstance(data, dict) else {}


def _replace_product_variants_sync(client, product_id, seller_id, sizes, colors, variants):
    response = client.rpc(
        REPLACE_PRODUCT_VARIANTS_RPC,
        {
            "p_product_id": str(product_id),
            "p_seller_id": str(seller_id),
            "p_sizes": sizes,
            "p_colors": colors,
            "p_variants": variants,
        },
    ).execute()
    return _rpc_json_payload(response)


def _product_plan_limit_from_error(error) -> int | None:
    marker = re.escape(DB_ERROR_PREFIX)
    match = re.search(rf"{marker}PRODUCT_PLAN_LIMIT:(\d+)", str(error or ""))
    return int(match.group(1)) if match else None


def _variant_rpc_error(error):
    raw = str(error or "")
    if f"{DB_ERROR_PREFIX}INVALID_VARIANT_PRICE" in raw:
        raise ProductMutationError(
            400,
            "Некорректная цена варианта",
            code="INVALID_VARIANT_PRICE",
        ) from error
    if f"{DB_ERROR_PREFIX}RESERVED_VARIANT_CANNOT_BE_REMOVED" in raw:
        raise ProductMutationError(
            409,
            "Этот размер или цвет используется в активном заказе",
            code="ACTIVE_VARIANT_RESERVATION",
        ) from error
    if REPLACE_PRODUCT_VARIANTS_RPC in raw or "product_variants" in raw:
        raise ProductMutationError(
            503,
            "Миграция матрицы вариантов не применена",
            code="VARIANT_MATRIX_UNAVAILABLE",
        ) from error
    raise error


def _published_product_count_sync(client, seller_id, exclude_product_id=None) -> int:
    result = (
        client.table("products")
        .select("id,extra_fields")
        .eq("seller_id", seller_id)
        .execute()
    )
    count = 0
    for product in result.data or []:
        if exclude_product_id is not None and str(product.get("id")) == str(exclude_product_id):
            continue
        extra = product.get("extra_fields")
        if not isinstance(extra, dict) or extra.get("is_published") is not False:
            count += 1
    return count


def resolve_product_write_seller_sync(client, telegram_id: str, requested_seller_id=None):
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    return seller
