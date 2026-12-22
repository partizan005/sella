"""Trusted DZ taxonomy read/write authority for SUPERADMIN-2B."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync


SAFE_CATEGORY_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
PRODUCT_TYPES = frozenset({"generic", "clothes", "shoes", "accessories", "beauty", "perfume"})
CATEGORY_FIELDS = (
    "code,title,summary,image_url,media_asset_id,position,is_visible,is_featured,product_type,"
    "version,created_by_telegram_id,updated_by_telegram_id,created_at,updated_at,archived_at"
)
SUBCATEGORY_FIELDS = (
    "category_code,title,position,is_visible,version,created_by_telegram_id,"
    "updated_by_telegram_id,created_at,updated_at,archived_at"
)
FALLBACK_CATEGORIES = (
    {
        "code": "clothes",
        "title": "Одежда",
        "summary": "Мужская · Женская · Верхняя",
        "image_url": "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2",
        "position": 10,
        "is_visible": True,
        "is_featured": False,
        "product_type": "clothes",
        "version": 1,
    },
    {
        "code": "shoes",
        "title": "Обувь",
        "summary": "Кроссовки · Ботинки · Сандалии",
        "image_url": "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2",
        "position": 20,
        "is_visible": True,
        "is_featured": False,
        "product_type": "shoes",
        "version": 1,
    },
    {
        "code": "beauty",
        "title": "Косметика",
        "summary": "Уход · Макияж · Для волос",
        "image_url": "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2",
        "position": 30,
        "is_visible": True,
        "is_featured": False,
        "product_type": "beauty",
        "version": 1,
    },
    {
        "code": "accessories",
        "title": "Аксессуары",
        "summary": "Сумки · Часы · Украшения",
        "image_url": "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2",
        "position": 40,
        "is_visible": True,
        "is_featured": False,
        "product_type": "accessories",
        "version": 1,
    },
    {
        "code": "perfume",
        "title": "Парфюм",
        "summary": "Женские · Мужские · Унисекс",
        "image_url": "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2",
        "position": 50,
        "is_visible": True,
        "is_featured": False,
        "product_type": "perfume",
        "version": 1,
    },
)

_TRANSLIT = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
})


class CategoryControlError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


def _clean_text(value, *, maximum: int, minimum: int = 0) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < minimum or len(text) > maximum:
        raise CategoryControlError(400, "Invalid text length")
    return text


def _normalize_int(value, *, minimum: int, maximum: int, name: str) -> int:
    if isinstance(value, bool):
        raise CategoryControlError(400, f"Invalid {name}")
    try:
        normalized = int(value)
    except (TypeError, ValueError) as error:
        raise CategoryControlError(400, f"Invalid {name}") from error
    if normalized < minimum or normalized > maximum:
        raise CategoryControlError(400, f"Invalid {name}")
    return normalized


def normalize_category_code(value) -> str:
    code = str(value or "").strip()
    if not SAFE_CATEGORY_CODE_RE.fullmatch(code):
        raise CategoryControlError(400, "Invalid category code", code="INVALID_CATEGORY_CODE")
    return code


def normalize_product_type(value) -> str:
    product_type = str(value or "generic").strip().lower()
    if product_type not in PRODUCT_TYPES:
        raise CategoryControlError(400, "Invalid product type", code="INVALID_PRODUCT_TYPE")
    return product_type


def validate_category_image_dimensions(width: int, height: int) -> None:
    try:
        width_value = int(width)
        height_value = int(height)
    except (TypeError, ValueError) as error:
        raise CategoryControlError(400, "Invalid category image") from error
    if not (256 <= width_value <= 6000 and 256 <= height_value <= 6000):
        raise CategoryControlError(400, "Изображение категории должно быть от 256 до 6000 px")
    if width_value > height_value * 2 or height_value > width_value * 2:
        raise CategoryControlError(400, "Используйте изображение категории с пропорциями от 1:2 до 2:1")


def _published(row: dict[str, Any]) -> bool:
    extra = row.get("extra_fields") if isinstance(row, dict) else None
    if not isinstance(extra, dict):
        extra = {}
    return extra.get("is_published") is not False


def _positive_size_stock(value) -> bool:
    if not isinstance(value, dict):
        return False
    for raw in value.values():
        try:
            if float(raw) > 0:
                return True
        except (TypeError, ValueError):
            continue
    return False


def _paged_rows(client, table: str, fields: str, *, page_size: int = 1000, max_rows: int = 50000):
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        response = (
            client.table(table)
            .select(fields)
            .range(offset, offset + page_size - 1)
            .execute()
        )
        page = [row for row in (response.data or []) if isinstance(row, dict)]
        rows.extend(page)
        if len(rows) > max_rows:
            raise RuntimeError(f"Too many {table} rows")
        if len(page) < page_size:
            break
        offset += page_size
    return rows


def _taxonomy_inventory_snapshot_sync(client) -> dict[str, Any]:
    """Compute buyer-eligible availability from canonical publication/seller/stock state."""
    seller_rows = _paged_rows(client, "sellers", "id,active,status")
    active_sellers = {
        str(row.get("id"))
        for row in seller_rows
        if row.get("id") is not None
        and row.get("active") is True
        and str(row.get("status") or "").strip().lower() == "active"
    }

    products = _paged_rows(
        client,
        "products",
        "id,seller_id,category,subcategory,stock,size_stock,extra_fields",
    )
    product_ids = [
        str(row.get("id"))
        for row in products
        if row.get("id") is not None
    ]
    variant_products: set[str] = set()
    positive_variant_products: set[str] = set()
    if product_ids:
        product_id_set = set(product_ids)
        for row in _paged_rows(client, "product_variant_catalog", "product_id,stock"):
            product_id = str(row.get("product_id") or "")
            if product_id not in product_id_set:
                continue
            variant_products.add(product_id)
            try:
                if float(row.get("stock") or 0) > 0:
                    positive_variant_products.add(product_id)
            except (TypeError, ValueError):
                pass

    category_products: dict[str, int] = {}
    subcategory_products: dict[tuple[str, str], int] = {}
    category_available: dict[str, int] = {}
    subcategory_available: dict[tuple[str, str], int] = {}

    for row in products:
        category = str(row.get("category") or "").strip()
        subcategory = str(row.get("subcategory") or "").strip()
        if not category:
            continue
        category_products[category] = category_products.get(category, 0) + 1
        if subcategory:
            key = (category, subcategory)
            subcategory_products[key] = subcategory_products.get(key, 0) + 1

        product_id = str(row.get("id") or "")
        seller_id = str(row.get("seller_id") or "")
        if seller_id not in active_sellers or not _published(row):
            continue
        if product_id in variant_products:
            available = product_id in positive_variant_products
        elif _positive_size_stock(row.get("size_stock")):
            available = True
        else:
            try:
                available = float(row.get("stock") or 0) > 0
            except (TypeError, ValueError):
                available = False
        if not available:
            continue
        category_available[category] = category_available.get(category, 0) + 1
        if subcategory:
            key = (category, subcategory)
            subcategory_available[key] = subcategory_available.get(key, 0) + 1

    return {
        "category_products": category_products,
        "subcategory_products": subcategory_products,
        "category_available": category_available,
        "subcategory_available": subcategory_available,
    }


def public_subcategory_payload(row: dict[str, Any], *, available_count: int = 0) -> dict[str, Any]:
    return {
        "title": str(row.get("title") or ""),
        "position": int(row.get("position") or 0),
        "available_product_count": max(0, int(available_count or 0)),
        "version": max(1, int(row.get("version") or 1)),
    }


def public_category_payload(
    row: dict[str, Any],
    *,
    available_count: int = 0,
    subcategories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "code": str(row.get("code") or ""),
        "title": str(row.get("title") or ""),
        "summary": str(row.get("summary") or ""),
        "image_url": str(row.get("image_url") or ""),
        "position": int(row.get("position") or 0),
        "is_featured": row.get("is_featured") is True,
        "product_type": normalize_product_type(row.get("product_type") or "generic"),
        "available_product_count": max(0, int(available_count or 0)),
        "subcategories": list(subcategories or []),
        "version": max(1, int(row.get("version") or 1)),
    }


def control_subcategory_payload(
    row: dict[str, Any],
    *,
    product_count: int = 0,
    available_count: int = 0,
) -> dict[str, Any]:
    payload = public_subcategory_payload(row, available_count=available_count)
    payload.update({
        "category_code": str(row.get("category_code") or ""),
        "is_visible": row.get("is_visible") is True,
        "product_count": max(0, int(product_count or 0)),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    })
    return payload


def control_category_payload(
    row: dict[str, Any],
    *,
    product_count: int = 0,
    available_count: int = 0,
    subcategories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload = public_category_payload(
        row,
        available_count=available_count,
        subcategories=subcategories,
    )
    payload.update({
        "media_asset_id": str(row.get("media_asset_id")) if row.get("media_asset_id") else None,
        "is_visible": row.get("is_visible") is True,
        "product_count": max(0, int(product_count or 0)),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    })
    return payload


def _active_subcategory_rows_sync(client, *, visible_only: bool) -> list[dict[str, Any]]:
    query = (
        client.table("marketplace_subcategories")
        .select(SUBCATEGORY_FIELDS)
        .is_("archived_at", "null")
    )
    if visible_only:
        query = query.eq("is_visible", True)
    response = query.order("category_code").order("position").order("title").execute()
    return [row for row in (response.data or []) if isinstance(row, dict)]


def list_public_categories_sync(client) -> tuple[list[dict[str, Any]], bool]:
    """Buyer taxonomy: admin-enabled AND at least one buyer-eligible product."""
    try:
        snapshot = _taxonomy_inventory_snapshot_sync(client)
        category_response = (
            client.table("marketplace_categories")
            .select(CATEGORY_FIELDS)
            .eq("is_visible", True)
            .is_("archived_at", "null")
            .order("position")
            .order("code")
            .execute()
        )
        subcategory_rows = _active_subcategory_rows_sync(client, visible_only=True)
        by_category: dict[str, list[dict[str, Any]]] = {}
        for row in subcategory_rows:
            code = str(row.get("category_code") or "")
            count = snapshot["subcategory_available"].get((code, str(row.get("title") or "")), 0)
            if count <= 0:
                continue
            by_category.setdefault(code, []).append(
                public_subcategory_payload(row, available_count=count)
            )

        result = []
        for row in category_response.data or []:
            if not isinstance(row, dict):
                continue
            code = str(row.get("code") or "")
            available_count = snapshot["category_available"].get(code, 0)
            if available_count <= 0:
                continue
            result.append(public_category_payload(
                row,
                available_count=available_count,
                subcategories=by_category.get(code, []),
            ))
        return result, False
    except Exception as error:
        print(f"[category_control] public taxonomy fallback: {type(error).__name__}", flush=True)
        return [public_category_payload(dict(row)) for row in FALLBACK_CATEGORIES], True


def public_visible_category_codes_sync(client) -> tuple[set[str], bool]:
    categories, fallback = list_public_categories_sync(client)
    if fallback:
        return set(), True
    return {
        str(row.get("code") or "").strip()
        for row in categories
        if str(row.get("code") or "").strip()
    }, False


def public_enabled_subcategory_keys_sync(client) -> set[tuple[str, str]]:
    """Manual visibility authority only; availability controls navigation separately."""
    rows = _active_subcategory_rows_sync(client, visible_only=True)
    return {
        (str(row.get("category_code") or ""), str(row.get("title") or ""))
        for row in rows
        if row.get("category_code") and row.get("title")
    }


def list_seller_taxonomy_sync(client) -> list[dict[str, Any]]:
    """Seller taxonomy: all admin-enabled rows, even when the storefront is empty."""
    category_response = (
        client.table("marketplace_categories")
        .select(CATEGORY_FIELDS)
        .eq("is_visible", True)
        .is_("archived_at", "null")
        .order("position")
        .order("code")
        .execute()
    )
    subcategory_rows = _active_subcategory_rows_sync(client, visible_only=True)
    by_category: dict[str, list[dict[str, Any]]] = {}
    for row in subcategory_rows:
        by_category.setdefault(str(row.get("category_code") or ""), []).append(
            public_subcategory_payload(row)
        )
    return [
        public_category_payload(
            row,
            subcategories=by_category.get(str(row.get("code") or ""), []),
        )
        for row in (category_response.data or [])
        if isinstance(row, dict)
    ]


def list_control_categories_sync(client) -> list[dict[str, Any]]:
    snapshot = _taxonomy_inventory_snapshot_sync(client)
    category_response = (
        client.table("marketplace_categories")
        .select(CATEGORY_FIELDS)
        .is_("archived_at", "null")
        .order("position")
        .order("code")
        .execute()
    )
    subcategory_rows = _active_subcategory_rows_sync(client, visible_only=False)
    by_category: dict[str, list[dict[str, Any]]] = {}
    for row in subcategory_rows:
        code = str(row.get("category_code") or "")
        title = str(row.get("title") or "")
        by_category.setdefault(code, []).append(control_subcategory_payload(
            row,
            product_count=snapshot["subcategory_products"].get((code, title), 0),
            available_count=snapshot["subcategory_available"].get((code, title), 0),
        ))
    return [
        control_category_payload(
            row,
            product_count=snapshot["category_products"].get(str(row.get("code") or ""), 0),
            available_count=snapshot["category_available"].get(str(row.get("code") or ""), 0),
            subcategories=by_category.get(str(row.get("code") or ""), []),
        )
        for row in (category_response.data or [])
        if isinstance(row, dict)
    ]


def _category_row_sync(client, code: str, *, require_visible: bool = False) -> dict[str, Any] | None:
    normalized = normalize_category_code(code)
    query = (
        client.table("marketplace_categories")
        .select(CATEGORY_FIELDS)
        .eq("code", normalized)
        .is_("archived_at", "null")
    )
    if require_visible:
        query = query.eq("is_visible", True)
    response = query.limit(1).execute()
    row = response.data[0] if response.data else None
    return row if isinstance(row, dict) else None


def category_is_visible_sync(client, code: str) -> bool:
    try:
        return bool(_category_row_sync(client, code, require_visible=True))
    except Exception as error:
        print(
            f"[category_control] visibility authority unavailable: {type(error).__name__}",
            flush=True,
        )
        return False


def require_assignable_category_sync(client, code) -> str:
    normalized = normalize_category_code(code)
    try:
        row = _category_row_sync(client, normalized, require_visible=True)
    except Exception as error:
        raise CategoryControlError(
            503,
            "Категория сейчас недоступна для публикации товара",
            code="CATEGORY_UNAVAILABLE",
        ) from error
    if not row:
        raise CategoryControlError(
            400,
            "Категория сейчас недоступна для публикации товара",
            code="CATEGORY_UNAVAILABLE",
        )
    return str(row.get("code") or "")


def category_product_type_sync(client, code) -> str:
    row = _category_row_sync(client, normalize_category_code(code))
    if not row:
        raise CategoryControlError(400, "Категория не найдена", code="CATEGORY_UNAVAILABLE")
    return normalize_product_type(row.get("product_type") or "generic")


def require_assignable_taxonomy_sync(client, category, subcategory) -> dict[str, Any]:
    code = normalize_category_code(category)
    try:
        category_row = _category_row_sync(client, code, require_visible=True)
    except Exception as error:
        raise CategoryControlError(
            503,
            "Категория сейчас недоступна для публикации товара",
            code="CATEGORY_UNAVAILABLE",
        ) from error
    if not category_row:
        raise CategoryControlError(
            400,
            "Категория сейчас недоступна для публикации товара",
            code="CATEGORY_UNAVAILABLE",
        )
    title = _clean_text(subcategory, maximum=50) if str(subcategory or "").strip() else ""
    if title:
        response = (
            client.table("marketplace_subcategories")
            .select(SUBCATEGORY_FIELDS)
            .eq("category_code", code)
            .eq("title", title)
            .eq("is_visible", True)
            .is_("archived_at", "null")
            .limit(1)
            .execute()
        )
        if not response.data:
            raise CategoryControlError(
                400,
                "Подкатегория сейчас недоступна для публикации товара",
                code="SUBCATEGORY_UNAVAILABLE",
            )
    return {
        "category": code,
        "subcategory": title or None,
        "product_type": normalize_product_type(category_row.get("product_type") or "generic"),
    }


def _resolve_category_image_sync(
    client,
    current: dict[str, Any] | None,
    image_url,
    media_asset_id,
) -> tuple[str, str | None]:
    requested_url = str(image_url or "").strip()
    if not requested_url.startswith("https://"):
        raise CategoryControlError(400, "Invalid category image")
    current_url = str((current or {}).get("image_url") or "")
    current_asset = str((current or {}).get("media_asset_id")) if (current or {}).get("media_asset_id") else None
    requested_asset = str(media_asset_id or "").strip() or None
    if current and requested_url == current_url and requested_asset in (None, current_asset):
        return current_url, current_asset
    if not requested_asset:
        raise CategoryControlError(400, "Category image is not registered")
    result = (
        client.table("control_media_assets")
        .select("id,kind,bucket,public_url,deleted_at")
        .eq("id", requested_asset)
        .eq("kind", "category_image")
        .eq("bucket", "products")
        .limit(1)
        .execute()
    )
    asset = result.data[0] if result.data else None
    if (
        not asset
        or asset.get("deleted_at") not in (None, "")
        or str(asset.get("public_url") or "") != requested_url
    ):
        raise CategoryControlError(400, "Category image is not registered")
    return requested_url, str(asset.get("id"))


def _audit_required(
    client,
    *,
    actor_telegram_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    metadata: dict[str, Any],
    client_address: str | None,
) -> str:
    request_id = append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        outcome="requested",
        metadata=metadata,
        client_address=client_address,
        required=True,
    )
    if not request_id:
        raise CategoryControlError(
            503,
            "Журнал безопасности временно недоступен. Повторите позже.",
            code="AUDIT_UNAVAILABLE",
        )
    return str(request_id)


def _audit_finish(
    client,
    *,
    actor_telegram_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    outcome: str,
    request_id: str,
    metadata: dict[str, Any],
    client_address: str | None,
) -> None:
    append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        outcome=outcome,
        request_id=request_id,
        metadata=metadata,
        client_address=client_address,
        required=False,
    )


def _slug_base(title: str) -> str:
    transliterated = title.casefold().translate(_TRANSLIT)
    base = re.sub(r"[^a-z0-9]+", "-", transliterated).strip("-")
    if len(base) < 2:
        base = "category"
    return base[:34].rstrip("-") or "category"


def _generate_category_code_sync(client, title: str) -> str:
    base = _slug_base(title)
    for suffix in range(1, 1000):
        candidate = base if suffix == 1 else f"{base[: max(2, 39 - len(str(suffix)))]}-{suffix}"
        response = (
            client.table("marketplace_categories")
            .select("code")
            .eq("code", candidate)
            .limit(1)
            .execute()
        )
        if not response.data:
            return candidate
    raise CategoryControlError(409, "Не удалось создать уникальный код категории", code="CATEGORY_CODE_CONFLICT")


def create_category_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    title = _clean_text(data.get("title"), maximum=80, minimum=1)
    summary = _clean_text(data.get("summary"), maximum=180)
    product_type = normalize_product_type(data.get("product_type") or "generic")
    position = _normalize_int(data.get("position", 1000), minimum=0, maximum=10000, name="position")
    is_visible = data.get("is_visible") is True
    is_featured = data.get("is_featured") is True
    if is_featured and not is_visible:
        raise CategoryControlError(400, "Featured category must be visible")
    image_url, media_asset_id = _resolve_category_image_sync(
        client, None, data.get("image_url"), data.get("media_asset_id")
    )

    existing = (
        client.table("marketplace_categories")
        .select("code,title")
        .is_("archived_at", "null")
        .execute()
    )
    if any(str(row.get("title") or "").casefold() == title.casefold() for row in (existing.data or [])):
        raise CategoryControlError(409, "Категория с таким названием уже существует", code="CATEGORY_TITLE_CONFLICT")

    code = _generate_category_code_sync(client, title)
    request_id = _audit_required(
        client,
        actor_telegram_id=actor_telegram_id,
        action="category.create",
        entity_type="marketplace_category",
        entity_id=code,
        metadata={"title": title, "product_type": product_type},
        client_address=client_address,
    )
    payload = {
        "code": code,
        "title": title,
        "summary": summary,
        "image_url": image_url,
        "media_asset_id": media_asset_id,
        "position": position,
        "is_visible": is_visible,
        "is_featured": is_featured,
        "product_type": product_type,
        "version": 1,
        "created_by_telegram_id": str(actor_telegram_id),
        "updated_by_telegram_id": str(actor_telegram_id),
    }
    try:
        result = client.table("marketplace_categories").insert(payload).execute()
    except Exception as error:
        _audit_finish(
            client,
            actor_telegram_id=actor_telegram_id,
            action="category.create",
            entity_type="marketplace_category",
            entity_id=code,
            outcome="failure",
            request_id=request_id,
            metadata={"error_code": "CATEGORY_CREATE_FAILED"},
            client_address=client_address,
        )
        raise CategoryControlError(409, "Категорию не удалось создать", code="CATEGORY_CREATE_FAILED") from error
    row = result.data[0] if result.data else payload
    _audit_finish(
        client,
        actor_telegram_id=actor_telegram_id,
        action="category.create",
        entity_type="marketplace_category",
        entity_id=code,
        outcome="success",
        request_id=request_id,
        metadata={"version": 1},
        client_address=client_address,
    )
    return {"category": control_category_payload(row)}


def save_category_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    code = normalize_category_code(data.get("code"))
    expected_version = _normalize_int(data.get("expected_version"), minimum=1, maximum=2_147_483_647, name="version")
    current = _category_row_sync(client, code)
    if not current:
        raise CategoryControlError(404, "Категория не найдена", code="CATEGORY_NOT_FOUND")
    if int(current.get("version") or 1) != expected_version:
        raise CategoryControlError(409, "Category changed on another device", code="VERSION_CONFLICT")

    position = _normalize_int(data.get("position"), minimum=0, maximum=10000, name="position")
    is_visible = data.get("is_visible") is True
    is_featured = data.get("is_featured") is True
    if is_featured and not is_visible:
        raise CategoryControlError(400, "Featured category must be visible")
    product_type = normalize_product_type(data.get("product_type") or current.get("product_type") or "generic")

    if product_type != normalize_product_type(current.get("product_type") or "generic"):
        count_result = (
            client.table("products")
            .select("id", count="exact")
            .eq("category", code)
            .limit(1)
            .execute()
        )
        if int(count_result.count or 0) > 0:
            raise CategoryControlError(
                409,
                "Тип товаров нельзя менять, пока в категории есть товары",
                code="CATEGORY_PRODUCT_TYPE_IN_USE",
            )

    candidate: dict[str, Any] = {
        "title": _clean_text(data.get("title"), maximum=80, minimum=1),
        "summary": _clean_text(data.get("summary"), maximum=180),
        "position": position,
        "is_visible": is_visible,
        "is_featured": is_featured,
        "product_type": product_type,
    }
    candidate["image_url"], candidate["media_asset_id"] = _resolve_category_image_sync(
        client, current, data.get("image_url"), data.get("media_asset_id")
    )
    changed_fields = [
        field for field, value in candidate.items()
        if current.get(field) != value
    ]
    if not changed_fields:
        return {"unchanged": True, "category": control_category_payload(current)}

    request_id = _audit_required(
        client,
        actor_telegram_id=actor_telegram_id,
        action="category.update",
        entity_type="marketplace_category",
        entity_id=code,
        metadata={"changed_fields": changed_fields, "version": expected_version},
        client_address=client_address,
    )
    update_payload = {
        **candidate,
        "version": expected_version + 1,
        "updated_by_telegram_id": str(actor_telegram_id),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    update_result = (
        client.table("marketplace_categories")
        .update(update_payload)
        .eq("code", code)
        .eq("version", expected_version)
        .is_("archived_at", "null")
        .execute()
    )
    saved = update_result.data[0] if update_result.data else None
    if not saved:
        _audit_finish(
            client,
            actor_telegram_id=actor_telegram_id,
            action="category.update",
            entity_type="marketplace_category",
            entity_id=code,
            outcome="failure",
            request_id=request_id,
            metadata={"error_code": "VERSION_CONFLICT"},
            client_address=client_address,
        )
        raise CategoryControlError(409, "Category changed on another device", code="VERSION_CONFLICT")
    _audit_finish(
        client,
        actor_telegram_id=actor_telegram_id,
        action="category.update",
        entity_type="marketplace_category",
        entity_id=code,
        outcome="success",
        request_id=request_id,
        metadata={"changed_fields": changed_fields, "version": expected_version + 1},
        client_address=client_address,
    )
    return {"unchanged": False, "category": control_category_payload(saved)}


def archive_category_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    code = normalize_category_code(data.get("code"))
    expected_version = _normalize_int(data.get("expected_version"), minimum=1, maximum=2_147_483_647, name="version")
    current = _category_row_sync(client, code)
    if not current:
        raise CategoryControlError(404, "Категория не найдена", code="CATEGORY_NOT_FOUND")
    if int(current.get("version") or 1) != expected_version:
        raise CategoryControlError(409, "Category changed on another device", code="VERSION_CONFLICT")
    count_result = (
        client.table("products")
        .select("id", count="exact")
        .eq("category", code)
        .limit(1)
        .execute()
    )
    if int(count_result.count or 0) > 0:
        raise CategoryControlError(
            409,
            "Сначала перенесите товары или просто скройте категорию",
            code="CATEGORY_HAS_PRODUCTS",
        )
    request_id = _audit_required(
        client,
        actor_telegram_id=actor_telegram_id,
        action="category.archive",
        entity_type="marketplace_category",
        entity_id=code,
        metadata={"version": expected_version},
        client_address=client_address,
    )
    now = datetime.now(timezone.utc).isoformat()
    result = (
        client.table("marketplace_categories")
        .update({
            "archived_at": now,
            "is_visible": False,
            "is_featured": False,
            "version": expected_version + 1,
            "updated_by_telegram_id": str(actor_telegram_id),
            "updated_at": now,
        })
        .eq("code", code)
        .eq("version", expected_version)
        .is_("archived_at", "null")
        .execute()
    )
    if not result.data:
        raise CategoryControlError(409, "Category changed on another device", code="VERSION_CONFLICT")
    _audit_finish(
        client,
        actor_telegram_id=actor_telegram_id,
        action="category.archive",
        entity_type="marketplace_category",
        entity_id=code,
        outcome="success",
        request_id=request_id,
        metadata={"version": expected_version + 1},
        client_address=client_address,
    )
    return {"archived": True, "code": code}


def _subcategory_row_sync(client, category_code: str, title: str, *, include_archived: bool = False):
    query = (
        client.table("marketplace_subcategories")
        .select(SUBCATEGORY_FIELDS)
        .eq("category_code", normalize_category_code(category_code))
        .eq("title", _clean_text(title, maximum=50, minimum=1))
    )
    if not include_archived:
        query = query.is_("archived_at", "null")
    response = query.limit(1).execute()
    row = response.data[0] if response.data else None
    return row if isinstance(row, dict) else None


def _subcategory_casefold_match_sync(client, category_code: str, title: str):
    response = (
        client.table("marketplace_subcategories")
        .select(SUBCATEGORY_FIELDS)
        .eq("category_code", normalize_category_code(category_code))
        .execute()
    )
    folded = title.casefold()
    for row in response.data or []:
        if isinstance(row, dict) and str(row.get("title") or "").casefold() == folded:
            return row
    return None


def create_subcategory_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    category_code = normalize_category_code(data.get("category_code"))
    if not _category_row_sync(client, category_code):
        raise CategoryControlError(404, "Категория не найдена", code="CATEGORY_NOT_FOUND")
    title = _clean_text(data.get("title"), maximum=50, minimum=1)
    position = _normalize_int(data.get("position", 1000), minimum=0, maximum=10000, name="position")
    is_visible = data.get("is_visible") is True
    existing = _subcategory_casefold_match_sync(client, category_code, title)
    if existing and existing.get("archived_at") in (None, ""):
        raise CategoryControlError(409, "Такая подкатегория уже существует", code="SUBCATEGORY_TITLE_CONFLICT")

    entity_id = f"{category_code}:{title}"
    request_id = _audit_required(
        client,
        actor_telegram_id=actor_telegram_id,
        action="subcategory.create",
        entity_type="marketplace_subcategory",
        entity_id=entity_id,
        metadata={"category_code": category_code, "title": title},
        client_address=client_address,
    )
    now = datetime.now(timezone.utc).isoformat()
    if existing:
        old_title = str(existing.get("title") or title)
        version = max(1, int(existing.get("version") or 1)) + 1
        result = (
            client.table("marketplace_subcategories")
            .update({
                "title": title,
                "position": position,
                "is_visible": is_visible,
                "version": version,
                "archived_at": None,
                "updated_by_telegram_id": str(actor_telegram_id),
                "updated_at": now,
            })
            .eq("category_code", category_code)
            .eq("title", old_title)
            .execute()
        )
    else:
        result = client.table("marketplace_subcategories").insert({
            "category_code": category_code,
            "title": title,
            "position": position,
            "is_visible": is_visible,
            "version": 1,
            "created_by_telegram_id": str(actor_telegram_id),
            "updated_by_telegram_id": str(actor_telegram_id),
        }).execute()
    row = result.data[0] if result.data else None
    if not row:
        raise CategoryControlError(409, "Подкатегорию не удалось создать", code="SUBCATEGORY_CREATE_FAILED")
    _audit_finish(
        client,
        actor_telegram_id=actor_telegram_id,
        action="subcategory.create",
        entity_type="marketplace_subcategory",
        entity_id=f"{category_code}:{title}",
        outcome="success",
        request_id=request_id,
        metadata={"version": int(row.get("version") or 1)},
        client_address=client_address,
    )
    return {"subcategory": control_subcategory_payload(row)}


def save_subcategory_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    category_code = normalize_category_code(data.get("category_code"))
    current_title = _clean_text(data.get("current_title"), maximum=50, minimum=1)
    expected_version = _normalize_int(data.get("expected_version"), minimum=1, maximum=2_147_483_647, name="version")
    current = _subcategory_row_sync(client, category_code, current_title)
    if not current:
        raise CategoryControlError(404, "Подкатегория не найдена", code="SUBCATEGORY_NOT_FOUND")
    if int(current.get("version") or 1) != expected_version:
        raise CategoryControlError(409, "Subcategory changed on another device", code="VERSION_CONFLICT")

    title = _clean_text(data.get("title"), maximum=50, minimum=1)
    position = _normalize_int(data.get("position"), minimum=0, maximum=10000, name="position")
    is_visible = data.get("is_visible") is True
    if title.casefold() != current_title.casefold():
        match = _subcategory_casefold_match_sync(client, category_code, title)
        if match and str(match.get("title") or "") != current_title:
            raise CategoryControlError(409, "Такая подкатегория уже существует", code="SUBCATEGORY_TITLE_CONFLICT")

    candidate = {"title": title, "position": position, "is_visible": is_visible}
    changed_fields = [key for key, value in candidate.items() if current.get(key) != value]
    if not changed_fields:
        return {"unchanged": True, "subcategory": control_subcategory_payload(current)}

    entity_id = f"{category_code}:{current_title}"
    request_id = _audit_required(
        client,
        actor_telegram_id=actor_telegram_id,
        action="subcategory.update",
        entity_type="marketplace_subcategory",
        entity_id=entity_id,
        metadata={"changed_fields": changed_fields, "version": expected_version},
        client_address=client_address,
    )
    result = (
        client.table("marketplace_subcategories")
        .update({
            **candidate,
            "version": expected_version + 1,
            "updated_by_telegram_id": str(actor_telegram_id),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        .eq("category_code", category_code)
        .eq("title", current_title)
        .eq("version", expected_version)
        .is_("archived_at", "null")
        .execute()
    )
    row = result.data[0] if result.data else None
    if not row:
        raise CategoryControlError(409, "Subcategory changed on another device", code="VERSION_CONFLICT")
    _audit_finish(
        client,
        actor_telegram_id=actor_telegram_id,
        action="subcategory.update",
        entity_type="marketplace_subcategory",
        entity_id=f"{category_code}:{title}",
        outcome="success",
        request_id=request_id,
        metadata={"changed_fields": changed_fields, "version": expected_version + 1},
        client_address=client_address,
    )
    return {"unchanged": False, "subcategory": control_subcategory_payload(row)}


def archive_subcategory_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    category_code = normalize_category_code(data.get("category_code"))
    title = _clean_text(data.get("title"), maximum=50, minimum=1)
    expected_version = _normalize_int(data.get("expected_version"), minimum=1, maximum=2_147_483_647, name="version")
    current = _subcategory_row_sync(client, category_code, title)
    if not current:
        raise CategoryControlError(404, "Подкатегория не найдена", code="SUBCATEGORY_NOT_FOUND")
    if int(current.get("version") or 1) != expected_version:
        raise CategoryControlError(409, "Subcategory changed on another device", code="VERSION_CONFLICT")
    count_result = (
        client.table("products")
        .select("id", count="exact")
        .eq("category", category_code)
        .eq("subcategory", title)
        .limit(1)
        .execute()
    )
    if int(count_result.count or 0) > 0:
        raise CategoryControlError(
            409,
            "Сначала перенесите товары или просто скройте подкатегорию",
            code="SUBCATEGORY_HAS_PRODUCTS",
        )

    entity_id = f"{category_code}:{title}"
    request_id = _audit_required(
        client,
        actor_telegram_id=actor_telegram_id,
        action="subcategory.archive",
        entity_type="marketplace_subcategory",
        entity_id=entity_id,
        metadata={"version": expected_version},
        client_address=client_address,
    )
    now = datetime.now(timezone.utc).isoformat()
    result = (
        client.table("marketplace_subcategories")
        .update({
            "archived_at": now,
            "is_visible": False,
            "version": expected_version + 1,
            "updated_by_telegram_id": str(actor_telegram_id),
            "updated_at": now,
        })
        .eq("category_code", category_code)
        .eq("title", title)
        .eq("version", expected_version)
        .is_("archived_at", "null")
        .execute()
    )
    if not result.data:
        raise CategoryControlError(409, "Subcategory changed on another device", code="VERSION_CONFLICT")
    _audit_finish(
        client,
        actor_telegram_id=actor_telegram_id,
        action="subcategory.archive",
        entity_type="marketplace_subcategory",
        entity_id=entity_id,
        outcome="success",
        request_id=request_id,
        metadata={"version": expected_version + 1},
        client_address=client_address,
    )
    return {"archived": True, "category_code": category_code, "title": title}
