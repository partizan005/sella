"""Framework-neutral DZ Control Plane mutations for FastAPI."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.category_control_service import (
    CategoryControlError,
    category_is_visible_sync,
    validate_category_image_dimensions,
)
from bot.fastapi_admin_read_service import _control_banner_payload
from bot.fastapi_media_inspection import _jpeg_dimensions, _png_dimensions

CONTROL_IMAGE_MAX_BYTES = 4 * 1024 * 1024
CONTROL_IMAGE_MIN_WIDTH = 1200
CONTROL_IMAGE_MIN_HEIGHT = 500
CONTROL_IMAGE_MAX_DIMENSION = 12000
CONTROL_IMAGE_MIN_RATIO = 1.4
CONTROL_IMAGE_MAX_RATIO = 3.6
CONTROL_MEDIA_KINDS = frozenset({"home_banner", "category_image"})
RELATION_ID_MAX_LENGTH = 100


class ControlMutationError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


@dataclass(frozen=True)
class ControlMediaContext:
    actor_telegram_id: str
    audit_request_id: str
    kind: str


def _clean_text(value, *, maximum: int, minimum: int = 0) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < minimum or len(cleaned) > maximum:
        raise ControlMutationError(400, "Invalid text length")
    return cleaned


def _normalize_uuid(value, field_name: str) -> str:
    try:
        return str(uuid.UUID(str(value or "").strip()))
    except (ValueError, AttributeError, TypeError) as error:
        raise ControlMutationError(400, f"Invalid {field_name}") from error


def _normalize_relation_id(value, field_name: str) -> str:
    normalized = str(value or "").strip()
    if not normalized or len(normalized) > RELATION_ID_MAX_LENGTH:
        raise ControlMutationError(400, f"Invalid {field_name}")
    if not all(char.isalnum() or char in "-_" for char in normalized):
        raise ControlMutationError(400, f"Invalid {field_name}")
    return normalized


def normalize_control_media_kind(value) -> str:
    kind = str(value or "home_banner").strip().lower() or "home_banner"
    if kind not in CONTROL_MEDIA_KINDS:
        raise ControlMutationError(
            400,
            "Invalid control media kind",
            code="INVALID_CONTROL_MEDIA_KIND",
        )
    return kind


def control_media_object_prefix(kind) -> str:
    normalized = normalize_control_media_kind(kind)
    return (
        "control/home-banners"
        if normalized == "home_banner"
        else "control/category-images"
    )


def validate_control_image_dimensions(kind, width: int, height: int) -> None:
    normalized = normalize_control_media_kind(kind)
    try:
        width_value = int(width)
        height_value = int(height)
    except (TypeError, ValueError) as error:
        raise ControlMutationError(400, "Invalid image dimensions") from error

    if normalized == "home_banner":
        if (
            width_value < CONTROL_IMAGE_MIN_WIDTH
            or height_value < CONTROL_IMAGE_MIN_HEIGHT
            or width_value > CONTROL_IMAGE_MAX_DIMENSION
            or height_value > CONTROL_IMAGE_MAX_DIMENSION
        ):
            raise ControlMutationError(400, "Баннер должен быть не меньше 1200×500 px")
        ratio = width_value / max(1, height_value)
        if ratio < CONTROL_IMAGE_MIN_RATIO or ratio > CONTROL_IMAGE_MAX_RATIO:
            raise ControlMutationError(400, "Используйте горизонтальное изображение для баннера")
        return

    try:
        validate_category_image_dimensions(width_value, height_value)
    except CategoryControlError as error:
        raise ControlMutationError(error.status, error.message, code=error.code) from error


def _validate_target_sync(client, target_type, target_value) -> tuple[str, str | None]:
    normalized_type = str(target_type or "none").strip().lower()
    if normalized_type not in {"none", "category", "product", "shop"}:
        raise ControlMutationError(400, "Invalid target type")
    if normalized_type == "none":
        return "none", None
    value = _clean_text(target_value, maximum=160, minimum=1)
    if normalized_type == "category":
        value = value.lower()
        if not category_is_visible_sync(client, value):
            raise ControlMutationError(400, "Unknown category")
    elif normalized_type == "product":
        value = _normalize_relation_id(value, "product_id")
        result = client.table("products").select("id,extra_fields").eq("id", value).limit(1).execute()
        row = result.data[0] if result.data else None
        if not row:
            raise ControlMutationError(400, "Product not found")
        extra = row.get("extra_fields") if isinstance(row.get("extra_fields"), dict) else {}
        if extra.get("is_published") is False:
            raise ControlMutationError(400, "Product is not published")
    elif normalized_type == "shop":
        value = value.lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", value):
            raise ControlMutationError(400, "Invalid shop")
        result = client.table("sellers").select("id").eq("slug", value).eq("active", True).limit(1).execute()
        if not result.data:
            raise ControlMutationError(400, "Shop not found")
    return normalized_type, value


def _resolve_banner_image_sync(client, existing: dict[str, Any], image_url, media_asset_id):
    requested_url = str(image_url or "").strip()
    current_url = str(existing.get("image_url") or "").strip()
    current_asset_id = str(existing.get("media_asset_id")) if existing.get("media_asset_id") is not None else None
    if not requested_url or not requested_url.startswith("https://"):
        raise ControlMutationError(400, "Invalid image")
    if requested_url == current_url and media_asset_id in (None, "", current_asset_id):
        return current_url, current_asset_id
    asset_id = _normalize_uuid(media_asset_id, "media_asset_id")
    result = client.table("control_media_assets").select("id,kind,bucket,public_url,deleted_at").eq("id", asset_id).eq("kind", "home_banner").eq("bucket", "products").limit(1).execute()
    asset = result.data[0] if result.data else None
    if not asset or asset.get("deleted_at") not in (None, "") or str(asset.get("public_url") or "") != requested_url:
        raise ControlMutationError(400, "Banner image is not registered")
    return requested_url, asset_id


def save_home_banner_sync(client, actor_telegram_id: str, data: dict[str, Any], client_address: str | None) -> dict[str, Any]:
    banner_id = _normalize_uuid(data.get("id"), "id")
    try:
        expected_version = int(data.get("expected_version"))
    except (TypeError, ValueError) as error:
        raise ControlMutationError(400, "Invalid version") from error
    if expected_version < 1:
        raise ControlMutationError(400, "Invalid version")
    current_result = client.table("home_banners").select("id,kicker,title,subtitle,image_url,media_asset_id,cta_label,target_type,target_value,audience,position,is_active,starts_at,ends_at,version,archived_at,created_at,updated_at").eq("id", banner_id).is_("archived_at", "null").limit(1).execute()
    current = current_result.data[0] if current_result.data else None
    if not current:
        raise ControlMutationError(404, "Banner not found")
    if int(current.get("version") or 1) != expected_version:
        raise ControlMutationError(409, "Banner changed on another device", code="VERSION_CONFLICT")
    audience = str(current.get("audience") or "").strip().lower()
    if audience not in {"men", "women", "kids", "all"}:
        raise ControlMutationError(409, "Banner audience is not configured", code="AUDIENCE_MISSING")
    requested_audience = str(data.get("audience") or "").strip().lower()
    if requested_audience and requested_audience != audience:
        raise ControlMutationError(400, "Audience is immutable", code="AUDIENCE_IMMUTABLE")
    candidate = {
        "kicker": _clean_text(data.get("kicker"), maximum=80),
        "title": _clean_text(data.get("title"), maximum=160, minimum=1),
        "subtitle": _clean_text(data.get("subtitle"), maximum=220),
        "cta_label": _clean_text(data.get("cta_label") or "Смотреть", maximum=40, minimum=1),
    }
    candidate["target_type"], candidate["target_value"] = _validate_target_sync(client, data.get("target_type"), data.get("target_value"))
    candidate["image_url"], candidate["media_asset_id"] = _resolve_banner_image_sync(client, current, data.get("image_url"), data.get("media_asset_id"))
    changed_fields = [field for field, value in candidate.items() if (current.get(field) or None) != (value or None)]
    if not changed_fields:
        return {"unchanged": True, "banner": _control_banner_payload({**current, "version": expected_version})}
    audit_request_id = append_audit_event_sync(client, actor_telegram_id=str(actor_telegram_id), actor_role="superadmin", action="home_banner.update", entity_type="home_banner", entity_id=banner_id, outcome="requested", metadata={"audience": audience, "changed_fields": changed_fields, "position": current.get("position")}, client_address=client_address, required=True)
    if not audit_request_id:
        raise ControlMutationError(503, "Журнал безопасности временно недоступен. Повторите позже.", code="AUDIT_UNAVAILABLE")
    update_payload = {**candidate, "version": expected_version + 1, "updated_by_telegram_id": str(actor_telegram_id), "updated_at": datetime.now(timezone.utc).isoformat()}
    update_result = client.table("home_banners").update(update_payload).eq("id", banner_id).eq("version", expected_version).is_("archived_at", "null").execute()
    saved = update_result.data[0] if update_result.data else None
    if not saved:
        append_audit_event_sync(client, actor_telegram_id=str(actor_telegram_id), actor_role="superadmin", action="home_banner.update", entity_type="home_banner", entity_id=banner_id, outcome="failure", request_id=audit_request_id, metadata={"audience": audience, "error_code": "VERSION_CONFLICT"}, client_address=client_address, required=False)
        raise ControlMutationError(409, "Banner changed on another device", code="VERSION_CONFLICT")
    append_audit_event_sync(client, actor_telegram_id=str(actor_telegram_id), actor_role="superadmin", action="home_banner.update", entity_type="home_banner", entity_id=banner_id, outcome="success", request_id=audit_request_id, metadata={"audience": audience, "changed_fields": changed_fields, "version": expected_version + 1}, client_address=client_address, required=False)
    confirmed = client.table("home_banners").select("id,kicker,title,subtitle,image_url,media_asset_id,cta_label,target_type,target_value,audience,position,is_active,starts_at,ends_at,version,created_at,updated_at").eq("id", banner_id).limit(1).execute()
    row = confirmed.data[0] if confirmed.data else saved
    return {"unchanged": False, "banner": _control_banner_payload(row)}


def inspect_control_image(file_obj, size_bytes: int, mime_type: str, kind: str = "home_banner"):
    normalized_kind = normalize_control_media_kind(kind)
    file_obj.seek(0)
    data = file_obj.read(size_bytes)
    if mime_type == "image/jpeg":
        dimensions, extension = _jpeg_dimensions(data), "jpg"
    elif mime_type == "image/png":
        dimensions, extension = _png_dimensions(data), "png"
    else:
        raise ControlMutationError(415, "Use JPEG or PNG")
    if not dimensions:
        raise ControlMutationError(400, "Invalid image file")
    width, height = dimensions
    validate_control_image_dimensions(normalized_kind, width, height)
    file_obj.seek(0)
    return {
        "kind": normalized_kind,
        "mime_type": mime_type,
        "extension": extension,
        "width": width,
        "height": height,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def prepare_control_media_upload_sync(
    client,
    actor_telegram_id: str,
    size_bytes: int,
    metadata: dict[str, Any],
    client_address: str | None,
    kind: str = "home_banner",
) -> ControlMediaContext:
    normalized_kind = normalize_control_media_kind(kind)
    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action="control_media.upload",
        entity_type="control_media_asset",
        outcome="requested",
        metadata={
            "kind": normalized_kind,
            "size_bytes": int(size_bytes),
            "width": int(metadata["width"]),
            "height": int(metadata["height"]),
        },
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise ControlMutationError(503, "Журнал безопасности временно недоступен. Повторите позже.", code="AUDIT_UNAVAILABLE")
    return ControlMediaContext(str(actor_telegram_id), str(audit_request_id), normalized_kind)


def register_control_media_asset_sync(client, context: ControlMediaContext, object_path: str, public_url: str, size_bytes: int, metadata: dict[str, Any], client_address: str | None) -> dict[str, Any]:
    kind = normalize_control_media_kind(context.kind)
    result = client.table("control_media_assets").insert({
        "kind": kind,
        "bucket": "products",
        "object_path": str(object_path),
        "public_url": str(public_url),
        "mime_type": metadata["mime_type"],
        "size_bytes": int(size_bytes),
        "sha256": metadata["sha256"],
        "width": int(metadata["width"]),
        "height": int(metadata["height"]),
        "created_by_telegram_id": context.actor_telegram_id,
    }).execute()
    asset = result.data[0] if result.data else None
    if not asset:
        raise RuntimeError("Control media registry insert returned no row")
    append_audit_event_sync(
        client,
        actor_telegram_id=context.actor_telegram_id,
        actor_role="superadmin",
        action="control_media.upload",
        entity_type="control_media_asset",
        entity_id=asset.get("id"),
        outcome="success",
        request_id=context.audit_request_id,
        metadata={
            "kind": kind,
            "size_bytes": int(size_bytes),
            "width": int(metadata["width"]),
            "height": int(metadata["height"]),
        },
        client_address=client_address,
        required=False,
    )
    return asset
