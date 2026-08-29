"""Framework-neutral seller/media authority and validation for DZ AI descriptions."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from bot.fastapi_media_inspection import PRODUCT_IMAGE_MAX_BYTES
from bot.fastapi_media_policy import owned_media_url, parse_storage_public_url
from bot.fastapi_read_service import resolve_seller_for_user_sync


SUPPORTED_GEMINI_MODELS = frozenset({"gemini-3.6-flash", "gemini-3.5-flash"})
DEFAULT_GEMINI_MODEL = "gemini-3.6-flash"
AI_PROVIDER_RESPONSE_MAX_BYTES = 256 * 1024
AI_DESCRIPTION_REQUEST_MAX_BYTES = 16 * 1024
AI_IMAGE_RESPONSE_MAX_BYTES = PRODUCT_IMAGE_MAX_BYTES


class AIDescriptionError(RuntimeError):
    def __init__(
        self,
        status: int,
        message: str,
        *,
        code: str | None = None,
        provider_code: str | None = None,
    ):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code
        self.provider_code = str(provider_code)[:80] if provider_code else None


@dataclass(frozen=True)
class AIDescriptionContext:
    seller_id: str
    photo_url: str
    asset: dict[str, Any]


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


def seller_effective_plan(seller: dict[str, Any] | None, *, now: datetime | None = None) -> str:
    plan = str((seller or {}).get("plan") or "free").strip().lower()
    if plan not in {"free", "basic", "pro", "vip"}:
        return "free"
    if plan != "free":
        expires_at = _parse_utc_datetime((seller or {}).get("plan_expires_at"))
        anchor = now if now is not None else datetime.now(timezone.utc)
        if anchor.tzinfo is None:
            anchor = anchor.replace(tzinfo=timezone.utc)
        if expires_at and expires_at <= anchor.astimezone(timezone.utc):
            return "free"
    return plan


def select_gemini_model(configured: str | None) -> str:
    candidate = str(configured or DEFAULT_GEMINI_MODEL).strip()[:80] or DEFAULT_GEMINI_MODEL
    return candidate if candidate in SUPPORTED_GEMINI_MODELS else DEFAULT_GEMINI_MODEL


def clean_ai_field(value, max_length: int) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[: int(max_length)]


def description_is_complete(value) -> bool:
    value = str(value or "").strip()
    if not 160 <= len(value) <= 420:
        return False
    if not re.search(r'[.!?…]["»)]?\s*$', value):
        return False
    sentence_marks = re.findall(r'[.!?…](?:["»)]|\s|$)', value)
    return 2 <= len(sentence_marks) <= 3


def extract_interaction_text(provider_result: dict[str, Any]):
    status = str(provider_result.get("status") or "").strip().lower()
    chunks: list[str] = []
    steps = provider_result.get("steps")
    if isinstance(steps, list):
        for step in steps:
            if not isinstance(step, dict) or step.get("type") != "model_output":
                continue
            content = step.get("content")
            if not isinstance(content, list):
                continue
            for part in content:
                if not isinstance(part, dict) or part.get("type") != "text":
                    continue
                text = part.get("text")
                if isinstance(text, str) and text.strip():
                    chunks.append(text.strip())
    return "\n".join(chunks).strip(), status


def validate_registered_ai_asset(asset: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(asset, dict):
        raise AIDescriptionError(
            409,
            "Обложка есть, но её нужно один раз подготовить для AI",
            code="AI_COVER_REVERIFY_REQUIRED",
        )
    try:
        expected_size = int(asset.get("size_bytes") or 0)
        width = int(asset.get("width") or 0)
        height = int(asset.get("height") or 0)
    except (TypeError, ValueError) as error:
        raise AIDescriptionError(
            400,
            "Для AI загрузите фото заново",
            code="AI_PHOTO_REUPLOAD_REQUIRED",
        ) from error
    sha256 = str(asset.get("sha256") or "").lower()
    if (
        asset.get("mime_type") != "image/jpeg"
        or expected_size <= 0
        or expected_size > AI_IMAGE_RESPONSE_MAX_BYTES
        or (width, height) != (900, 1200)
        or re.fullmatch(r"[0-9a-f]{64}", sha256) is None
    ):
        raise AIDescriptionError(
            400,
            "Для AI загрузите фото заново",
            code="AI_PHOTO_REUPLOAD_REQUIRED",
        )
    return {
        **asset,
        "size_bytes": expected_size,
        "width": width,
        "height": height,
        "sha256": sha256,
    }


def resolve_ai_seller_sync(client, telegram_id: str, requested_seller_id=None) -> dict[str, Any]:
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller or seller.get("status") != "active":
        raise AIDescriptionError(403, "Seller not active")
    return seller


def prepare_ai_description_for_seller_sync(
    client,
    seller: dict[str, Any],
    photo_url: str,
) -> AIDescriptionContext:
    if seller_effective_plan(seller) not in {"pro", "vip"}:
        raise AIDescriptionError(403, "AI description requires Pro")
    seller_id = str(seller["id"])
    photo_url = str(photo_url or "").strip()[:1024]
    if not photo_url:
        raise AIDescriptionError(400, "Добавьте первое фото-обложку", code="AI_COVER_REQUIRED")
    if not owned_media_url(photo_url, seller_id, "product_image"):
        raise AIDescriptionError(
            400,
            "Эта обложка загружена в старом формате. Замените первое фото",
            code="AI_COVER_REPLACE_REQUIRED",
        )
    parsed = parse_storage_public_url(photo_url)
    if not parsed:
        raise AIDescriptionError(400, "Invalid media url", code="AI_COVER_REPLACE_REQUIRED")
    bucket, object_path = parsed
    result = (
        client.table("media_assets")
        .select(
            "id,seller_id,bucket,object_path,kind,mime_type,size_bytes,"
            "sha256,width,height,duration_seconds,deleted_at"
        )
        .eq("seller_id", seller_id)
        .eq("bucket", bucket)
        .eq("object_path", object_path)
        .eq("kind", "product_image")
        .limit(1)
        .execute()
    )
    asset = result.data[0] if result.data else None
    if not asset or asset.get("deleted_at") not in (None, ""):
        raise AIDescriptionError(
            409,
            "Обложка есть, но её нужно один раз подготовить для AI",
            code="AI_COVER_REVERIFY_REQUIRED",
        )
    return AIDescriptionContext(
        seller_id=seller_id,
        photo_url=photo_url,
        asset=validate_registered_ai_asset(asset),
    )


def prepare_ai_description_sync(
    client,
    telegram_id: str,
    requested_seller_id,
    photo_url: str,
) -> AIDescriptionContext:
    """Compatibility composition used by unit tests; HTTP path rate-limits before plan/media work."""
    seller = resolve_ai_seller_sync(client, telegram_id, requested_seller_id)
    return prepare_ai_description_for_seller_sync(client, seller, photo_url)


def provider_error_mapping(status: int, provider_code: str, provider_message: str):
    code_lower = str(provider_code or "").lower()
    message_lower = str(provider_message or "").lower()
    if status == 429 or code_lower in {"rate_limit_exceeded", "resource_exhausted"}:
        return "Лимит AI временно исчерпан. Повторите чуть позже", "AI_RATE_LIMITED"
    if status in {401, 403} or code_lower in {"authentication", "permission_denied"}:
        return "AI сервис требует обновления доступа", "AI_ACCESS_REQUIRED"
    if code_lower == "failed_precondition" and any(
        token in message_lower for token in ("free tier", "billing", "country", "region")
    ):
        return "Для Gemini API нужно включить billing в Google AI Studio", "AI_BILLING_REQUIRED"
    if code_lower == "failed_precondition":
        return "Gemini API недоступен для текущей конфигурации проекта", "AI_PROVIDER_PRECONDITION"
    if code_lower in {"image_other", "content_blocked"}:
        return "AI не принял это изображение. Попробуйте другое фото", "AI_PROVIDER_IMAGE_REJECTED"
    if status == 404 or code_lower in {"not_found", "model_not_found"}:
        return "AI-модель временно недоступна. Повторите позже", "AI_MODEL_UNAVAILABLE"
    if status == 400 or code_lower in {"invalid_request", "invalid_argument", "parameter_unknown"}:
        return "Gemini отклонил формат запроса. Повторите позже", "AI_PROVIDER_INVALID_REQUEST"
    return "AI временно недоступен. Повторите позже", "AI_PROVIDER_UNAVAILABLE"
