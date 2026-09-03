"""Framework-neutral seller media authority for DZ FastAPI."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.dz_db_contract import REGISTER_MEDIA_ASSET_RPC
from bot.fastapi_media_inspection import (
    SELLER_MEDIA_DAILY_MAX_BYTES,
    SELLER_MEDIA_TOTAL_MAX_BYTES,
)
from bot.fastapi_media_policy import owned_media_url, parse_storage_public_url
from bot.fastapi_read_service import ADMIN_CHAT_ID, resolve_seller_for_user_sync
from bot.product_color_media import iter_color_media_urls


class MediaMutationError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


@dataclass(frozen=True)
class MediaUploadContext:
    seller_id: str
    actor_telegram_id: str
    actor_role: str
    audit_request_id: str
    kind: str


@dataclass(frozen=True)
class MediaRegistrationResult:
    asset_id: str


@dataclass(frozen=True)
class MediaDeleteContext:
    seller_id: str
    actor_telegram_id: str
    actor_role: str
    audit_request_id: str
    bucket: str
    object_path: str
    entity_id: str


def _actor_role(telegram_id: str) -> str:
    return "superadmin" if str(telegram_id) == str(ADMIN_CHAT_ID) else "seller"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso_datetime(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        return None


def _rpc_json_payload(response):
    data = getattr(response, "data", response)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data if isinstance(data, dict) else {}


def resolve_media_seller_sync(client, telegram_id: str, requested_seller_id=None):
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    return seller


def _media_usage_for_seller_sync(client, seller_id: str) -> tuple[int, int]:
    result = (
        client.table("media_assets")
        .select("size_bytes,created_at,deleted_at")
        .eq("seller_id", str(seller_id))
        .execute()
    )
    now = _utc_now()
    day_start = now - timedelta(hours=24)
    total = 0
    daily = 0
    for row in result.data or []:
        if row.get("deleted_at") not in (None, ""):
            continue
        try:
            size = max(0, int(row.get("size_bytes") or 0))
        except (TypeError, ValueError):
            size = 0
        total += size
        created = _parse_iso_datetime(row.get("created_at"))
        if created and created >= day_start:
            daily += size
    return total, daily


def prepare_media_upload_sync(
    client,
    telegram_id: str,
    requested_seller_id,
    kind: str,
    size_bytes: int,
    metadata: dict[str, Any],
    client_address: str | None,
) -> MediaUploadContext:
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller:
        raise MediaMutationError(404, "Seller not found")
    if kind != "shop_logo" and seller.get("status") != "active":
        raise MediaMutationError(403, "Seller not active")
    seller_id = str(seller["id"])
    if kind == "product_video":
        raise MediaMutationError(
            410,
            "Загрузка видео для товаров временно отключена.",
            code="PRODUCT_VIDEO_UPLOAD_DISABLED",
        )

    try:
        total_usage, daily_usage = _media_usage_for_seller_sync(client, seller_id)
    except Exception as error:
        raise MediaMutationError(
            503,
            "Media storage migration is not applied",
            code="MEDIA_REGISTRY_UNAVAILABLE",
        ) from error
    if daily_usage + int(size_bytes) > SELLER_MEDIA_DAILY_MAX_BYTES:
        raise MediaMutationError(413, "Daily media limit reached", code="MEDIA_DAILY_LIMIT")
    if total_usage + int(size_bytes) > SELLER_MEDIA_TOTAL_MAX_BYTES:
        raise MediaMutationError(413, "Seller storage limit reached", code="MEDIA_TOTAL_LIMIT")

    actor_role = _actor_role(telegram_id)
    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=actor_role,
        seller_id=seller_id,
        action="media.upload",
        entity_type="media_asset",
        outcome="requested",
        metadata={"kind": kind, "size_bytes": int(size_bytes)},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise MediaMutationError(
            503,
            "Журнал безопасности временно недоступен. Повторите позже.",
            code="AUDIT_UNAVAILABLE",
        )
    return MediaUploadContext(
        seller_id=seller_id,
        actor_telegram_id=str(telegram_id),
        actor_role=actor_role,
        audit_request_id=str(audit_request_id),
        kind=str(kind),
    )


def register_media_asset_sync(
    client,
    context: MediaUploadContext,
    bucket: str,
    object_path: str,
    size_bytes: int,
    metadata: dict[str, Any],
    client_address: str | None,
) -> MediaRegistrationResult:
    seller, _ = resolve_seller_for_user_sync(
        client,
        context.actor_telegram_id,
        context.seller_id,
    )
    if not seller or str(seller.get("id") or "") != context.seller_id:
        raise MediaMutationError(403, "Seller authority changed", code="SELLER_AUTHORITY_CHANGED")
    if context.kind != "shop_logo" and seller.get("status") != "active":
        raise MediaMutationError(403, "Seller not active")
    response = client.rpc(
        REGISTER_MEDIA_ASSET_RPC,
        {
            "p_seller_id": context.seller_id,
            "p_bucket": str(bucket),
            "p_object_path": str(object_path),
            "p_kind": context.kind,
            "p_mime_type": metadata.get("mime_type"),
            "p_size_bytes": int(size_bytes),
            "p_sha256": metadata.get("sha256"),
            "p_width": metadata.get("width"),
            "p_height": metadata.get("height"),
            "p_duration_seconds": metadata.get("duration_seconds"),
            "p_daily_limit_bytes": SELLER_MEDIA_DAILY_MAX_BYTES,
            "p_total_limit_bytes": SELLER_MEDIA_TOTAL_MAX_BYTES,
        },
    ).execute()
    registration = _rpc_json_payload(response)
    if registration.get("ok") is not True:
        code = str(registration.get("code") or "MEDIA_QUOTA_FAILED")
        append_audit_event_sync(
            client,
            actor_telegram_id=context.actor_telegram_id,
            actor_role=context.actor_role,
            seller_id=context.seller_id,
            action="media.upload",
            entity_type="media_asset",
            outcome="failure",
            request_id=context.audit_request_id,
            metadata={"kind": context.kind, "error_code": code},
            client_address=client_address,
            required=False,
        )
        if code == "MEDIA_DAILY_LIMIT":
            raise MediaMutationError(413, "Daily media limit reached", code=code)
        if code == "MEDIA_TOTAL_LIMIT":
            raise MediaMutationError(413, "Seller storage limit reached", code=code)
        raise MediaMutationError(503, "Media storage unavailable", code=code)

    asset_id = registration.get("asset_id")
    if not asset_id:
        raise RuntimeError("Media registration returned no asset ID")
    append_audit_event_sync(
        client,
        actor_telegram_id=context.actor_telegram_id,
        actor_role=context.actor_role,
        seller_id=context.seller_id,
        action="media.upload",
        entity_type="media_asset",
        entity_id=asset_id,
        outcome="success",
        request_id=context.audit_request_id,
        metadata={"kind": context.kind, "size_bytes": int(size_bytes), "bucket": str(bucket)},
        client_address=client_address,
        required=False,
    )
    return MediaRegistrationResult(asset_id=str(asset_id))


def _media_url_is_referenced_sync(client, seller_id: str, url: str) -> bool:
    seller_result = (
        client.table("sellers")
        .select("logo")
        .eq("id", seller_id)
        .limit(1)
        .execute()
    )
    if seller_result.data and str(seller_result.data[0].get("logo") or "") == url:
        return True

    products = (
        client.table("products")
        .select("photo,photos,video_url,color_media")
        .eq("seller_id", seller_id)
        .execute()
    )
    for product in products.data or []:
        if str(product.get("photo") or "") == url:
            return True
        if str(product.get("video_url") or "") == url:
            return True
        photos = product.get("photos") if isinstance(product.get("photos"), list) else []
        if url in [str(item) for item in photos]:
            return True
        if url in iter_color_media_urls(product.get("color_media")):
            return True
    return False


def prepare_media_delete_sync(
    client,
    telegram_id: str,
    requested_seller_id,
    url: str,
    client_address: str | None,
) -> MediaDeleteContext:
    seller, _ = resolve_seller_for_user_sync(client, telegram_id, requested_seller_id)
    if not seller:
        raise MediaMutationError(404, "Seller not found")
    seller_id = str(seller["id"])
    normalized_url = str(url or "").strip()
    parsed = parse_storage_public_url(normalized_url)
    if not parsed or not owned_media_url(normalized_url, seller_id):
        raise MediaMutationError(400, "Invalid media url")
    if _media_url_is_referenced_sync(client, seller_id, normalized_url):
        raise MediaMutationError(409, "Media is still in use")
    bucket, object_path = parsed
    entity_id = hashlib.sha256(object_path.encode("utf-8")).hexdigest()[:24]
    actor_role = _actor_role(telegram_id)
    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=telegram_id,
        actor_role=actor_role,
        seller_id=seller_id,
        action="media.delete",
        entity_type="media_asset",
        entity_id=entity_id,
        outcome="requested",
        metadata={"bucket": bucket},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise MediaMutationError(
            503,
            "Журнал безопасности временно недоступен. Повторите позже.",
            code="AUDIT_UNAVAILABLE",
        )
    return MediaDeleteContext(
        seller_id=seller_id,
        actor_telegram_id=str(telegram_id),
        actor_role=actor_role,
        audit_request_id=str(audit_request_id),
        bucket=str(bucket),
        object_path=str(object_path),
        entity_id=entity_id,
    )


def finalize_media_delete_sync(
    client,
    context: MediaDeleteContext,
    client_address: str | None,
) -> None:
    (
        client.table("media_assets")
        .update({"deleted_at": _utc_now().isoformat()})
        .eq("seller_id", context.seller_id)
        .eq("bucket", context.bucket)
        .eq("object_path", context.object_path)
        .execute()
    )
    append_audit_event_sync(
        client,
        actor_telegram_id=context.actor_telegram_id,
        actor_role=context.actor_role,
        seller_id=context.seller_id,
        action="media.delete",
        entity_type="media_asset",
        entity_id=context.entity_id,
        outcome="success",
        request_id=context.audit_request_id,
        metadata={"bucket": context.bucket},
        client_address=client_address,
        required=False,
    )


def build_media_object_path(seller_id: str, kind: str) -> tuple[str, str]:
    import uuid
    from bot.fastapi_media_inspection import MEDIA_KINDS
    config = MEDIA_KINDS[kind]
    return (
        str(config["bucket"]),
        f"sellers/{seller_id}/{config['folder']}/{uuid.uuid4().hex}.{config['extension']}",
    )


def storage_public_url(bucket: str, object_path: str) -> str:
    import urllib.parse
    from bot.fastapi_data import SUPABASE_URL
    return (
        f"{SUPABASE_URL}/storage/v1/object/public/"
        f"{urllib.parse.quote(str(bucket), safe='')}/"
        f"{urllib.parse.quote(str(object_path), safe='/')}"
    )


async def upload_storage_object(
    bucket: str,
    object_path: str,
    file_obj,
    size_bytes: int,
    mime_type: str,
) -> None:
    import asyncio
    import urllib.parse
    import httpx
    from bot.fastapi_data import SUPABASE_URL, resolve_supabase_server_key

    key, mode = resolve_supabase_server_key()
    if mode not in {"secret", "legacy-service-role"} or not key:
        raise RuntimeError("Supabase server key unavailable")
    bucket_part = urllib.parse.quote(str(bucket), safe="")
    path_part = urllib.parse.quote(str(object_path), safe="/")
    url = f"{SUPABASE_URL}/storage/v1/object/{bucket_part}/{path_part}"
    headers = {
        "apikey": key,
        "Content-Type": str(mime_type),
        "Content-Length": str(int(size_bytes)),
        "x-upsert": "false",
    }
    if mode == "legacy-service-role":
        headers["Authorization"] = f"Bearer {key}"

    file_obj.seek(0)

    async def chunks():
        remaining = int(size_bytes)
        while remaining > 0:
            chunk = await asyncio.to_thread(file_obj.read, min(256 * 1024, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
        if remaining != 0:
            raise RuntimeError("Media stream size mismatch")

    async with httpx.AsyncClient(timeout=120.0, follow_redirects=False) as client:
        response = await client.post(url, headers=headers, content=chunks())
        if response.status_code not in {200, 201}:
            body = response.text[:300]
            raise RuntimeError(
                f"Storage upload failed ({response.status_code}): {body}"
            )
    file_obj.seek(0)


def _remove_storage_object_sync(client, bucket: str, object_path: str) -> None:
    client.storage.from_(bucket).remove([object_path])


async def remove_storage_object(
    bucket: str,
    object_path: str,
    *,
    supabase_client=None,
    client_factory=None,
) -> None:
    import asyncio
    from bot.fastapi_data import create_server_supabase_client
    from bot.fastapi_read_service import run_with_client_sync

    factory = client_factory or create_server_supabase_client
    await asyncio.to_thread(
        run_with_client_sync,
        _remove_storage_object_sync,
        supabase_client,
        factory,
        str(bucket),
        str(object_path),
    )