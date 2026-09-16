"""Trusted DZ category taxonomy read/write service for LAUNCH-3A.2."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync


SAFE_CATEGORY_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
CATEGORY_FIELDS = (
    "code,title,summary,image_url,media_asset_id,position,is_visible,is_featured,"
    "version,created_by_telegram_id,updated_by_telegram_id,created_at,updated_at,archived_at"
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
        "version": 1,
    },
)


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


def normalize_category_code(value) -> str:
    code = str(value or "").strip()
    if not SAFE_CATEGORY_CODE_RE.fullmatch(code):
        raise CategoryControlError(400, "Invalid category code", code="INVALID_CATEGORY_CODE")
    return code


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


def public_category_payload(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "code": str(row.get("code") or ""),
        "title": str(row.get("title") or ""),
        "summary": str(row.get("summary") or ""),
        "image_url": str(row.get("image_url") or ""),
        "position": int(row.get("position") or 0),
        "is_featured": row.get("is_featured") is True,
        "version": max(1, int(row.get("version") or 1)),
    }


def control_category_payload(row: dict[str, Any]) -> dict[str, Any]:
    payload = public_category_payload(row)
    payload.update({
        "media_asset_id": str(row.get("media_asset_id")) if row.get("media_asset_id") else None,
        "is_visible": row.get("is_visible") is True,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    })
    return payload


def list_public_categories_sync(client) -> tuple[list[dict[str, Any]], bool]:
    """Return visible taxonomy; fallback only when the authority is unavailable.

    A successful empty result is authoritative. This is important when the
    superadmin intentionally hides every category: the client must not revive
    the historical five-category fallback behind their back.
    """
    try:
        response = (
            client.table("marketplace_categories")
            .select(CATEGORY_FIELDS)
            .eq("is_visible", True)
            .is_("archived_at", "null")
            .order("position")
            .order("code")
            .execute()
        )
        rows = [row for row in (response.data or []) if isinstance(row, dict)]
        return [public_category_payload(row) for row in rows], False
    except Exception as error:
        print(f"[category_control] public taxonomy fallback: {type(error).__name__}", flush=True)
        return [public_category_payload(dict(row)) for row in FALLBACK_CATEGORIES], True


def public_visible_category_codes_sync(client) -> tuple[set[str], bool]:
    """Return authoritative buyer-visible codes.

    Presentation metadata may fall back to the historical five when taxonomy
    reads fail, but business visibility must never use that fallback as an
    authorization decision. Authority loss therefore yields an empty set.
    """
    categories, fallback = list_public_categories_sync(client)
    if fallback:
        return set(), True
    return {
        str(row.get("code") or "").strip()
        for row in categories
        if str(row.get("code") or "").strip()
    }, False


def list_control_categories_sync(client) -> list[dict[str, Any]]:
    response = (
        client.table("marketplace_categories")
        .select(CATEGORY_FIELDS)
        .is_("archived_at", "null")
        .order("position")
        .order("code")
        .execute()
    )
    return [
        control_category_payload(row)
        for row in (response.data or [])
        if isinstance(row, dict)
    ]


def category_is_visible_sync(client, code: str) -> bool:
    """Check category visibility from live authority only; fail closed on loss."""
    normalized = normalize_category_code(code)
    try:
        result = (
            client.table("marketplace_categories")
            .select("code")
            .eq("code", normalized)
            .eq("is_visible", True)
            .is_("archived_at", "null")
            .limit(1)
            .execute()
        )
        return bool(result.data)
    except Exception as error:
        print(
            f"[category_control] visibility authority unavailable: {type(error).__name__}",
            flush=True,
        )
        return False


def require_assignable_category_sync(client, code) -> str:
    """Validate seller category assignment against server taxonomy authority."""
    normalized = normalize_category_code(code)
    if not category_is_visible_sync(client, normalized):
        raise CategoryControlError(
            400,
            "Категория сейчас недоступна для публикации товара",
            code="CATEGORY_UNAVAILABLE",
        )
    return normalized


def _resolve_category_image_sync(
    client,
    current: dict[str, Any],
    image_url,
    media_asset_id,
) -> tuple[str, str | None]:
    requested_url = str(image_url or "").strip()
    if not requested_url.startswith("https://"):
        raise CategoryControlError(400, "Invalid category image")
    current_url = str(current.get("image_url") or "")
    current_asset = str(current.get("media_asset_id")) if current.get("media_asset_id") else None
    requested_asset = str(media_asset_id or "").strip() or None
    if requested_url == current_url and requested_asset in (None, current_asset):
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


def save_category_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    """Edit an existing category; creation remains disabled until separately approved."""
    code = normalize_category_code(data.get("code"))
    try:
        expected_version = int(data.get("expected_version"))
    except (TypeError, ValueError) as error:
        raise CategoryControlError(400, "Invalid version") from error
    if expected_version < 1:
        raise CategoryControlError(400, "Invalid version")

    current_result = (
        client.table("marketplace_categories")
        .select(CATEGORY_FIELDS)
        .eq("code", code)
        .is_("archived_at", "null")
        .limit(1)
        .execute()
    )
    current = current_result.data[0] if current_result.data else None
    if not current:
        raise CategoryControlError(
            404,
            "Создание новых категорий сейчас отключено",
            code="CATEGORY_CREATE_DEFERRED",
        )
    if int(current.get("version") or 1) != expected_version:
        raise CategoryControlError(
            409,
            "Category changed on another device",
            code="VERSION_CONFLICT",
        )

    try:
        position = int(data.get("position"))
    except (TypeError, ValueError) as error:
        raise CategoryControlError(400, "Invalid position") from error
    if not 0 <= position <= 10000:
        raise CategoryControlError(400, "Invalid position")

    is_visible = data.get("is_visible") is True
    is_featured = data.get("is_featured") is True
    if is_featured and not is_visible:
        raise CategoryControlError(400, "Featured category must be visible")

    candidate: dict[str, Any] = {
        "title": _clean_text(data.get("title"), maximum=80, minimum=1),
        "summary": _clean_text(data.get("summary"), maximum=180),
        "position": position,
        "is_visible": is_visible,
        "is_featured": is_featured,
    }
    candidate["image_url"], candidate["media_asset_id"] = _resolve_category_image_sync(
        client,
        current,
        data.get("image_url"),
        data.get("media_asset_id"),
    )
    changed_fields = [
        field
        for field, value in candidate.items()
        if (current.get(field) or None) != (value or None)
    ]
    if not changed_fields:
        return {"unchanged": True, "category": control_category_payload(current)}

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action="category.update",
        entity_type="marketplace_category",
        entity_id=code,
        outcome="requested",
        metadata={"changed_fields": changed_fields, "version": expected_version},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise CategoryControlError(
            503,
            "Журнал безопасности временно недоступен. Повторите позже.",
            code="AUDIT_UNAVAILABLE",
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
        append_audit_event_sync(
            client,
            actor_telegram_id=str(actor_telegram_id),
            actor_role="superadmin",
            action="category.update",
            entity_type="marketplace_category",
            entity_id=code,
            outcome="failure",
            request_id=audit_request_id,
            metadata={"error_code": "VERSION_CONFLICT"},
            client_address=client_address,
            required=False,
        )
        raise CategoryControlError(
            409,
            "Category changed on another device",
            code="VERSION_CONFLICT",
        )

    append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action="category.update",
        entity_type="marketplace_category",
        entity_id=code,
        outcome="success",
        request_id=audit_request_id,
        metadata={"changed_fields": changed_fields, "version": expected_version + 1},
        client_address=client_address,
        required=False,
    )
    confirmed = (
        client.table("marketplace_categories")
        .select(CATEGORY_FIELDS)
        .eq("code", code)
        .limit(1)
        .execute()
    )
    row = confirmed.data[0] if confirmed.data else saved
    return {"unchanged": False, "category": control_category_payload(row)}