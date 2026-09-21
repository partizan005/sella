"""DZ Control Plane — trusted backend for no-deploy marketplace content.

The Home Control Plane owns four server-owned hero identities and the discount
merchandising configuration. Browser code never reads or mutates Control Plane
tables directly: public data is serialized through /public/home, while
mutations require verified Telegram initData for the platform superadmin.
"""

from __future__ import annotations

import hashlib
import re
import tempfile
import uuid
from datetime import datetime, timezone

from aiohttp import web

import api
from home_promo_service import (
    HomePromoError,
    control_home_promo_sync,
    control_home_promos_sync,
    public_home_promos_sync,
    save_home_promo_sync,
)
from store_merchandising_service import (
    StoreMerchandisingError,
    list_store_controls_sync,
    save_store_merchandising_sync,
)


CONTROL_PLANE_VERSION = "LAUNCH4E5.0"
HOME_BANNER_LIMIT = 4
CONTROL_IMAGE_MAX_BYTES = 4 * 1024 * 1024
CONTROL_IMAGE_MIN_WIDTH = 1200
CONTROL_IMAGE_MIN_HEIGHT = 500
CONTROL_IMAGE_MAX_DIMENSION = 12000
CONTROL_IMAGE_MIN_RATIO = 1.4
CONTROL_IMAGE_MAX_RATIO = 3.6
KNOWN_HOME_CATEGORIES = {
    "clothes",
    "shoes",
    "beauty",
    "accessories",
    "perfume",
}


class ControlValidationError(ValueError):
    pass


def _response(payload: dict, *, status: int = 200) -> web.Response:
    return web.json_response(
        {
            **payload,
            "api_version": api.API_VERSION,
            "control_plane_version": CONTROL_PLANE_VERSION,
        },
        status=status,
    )


def _clean_text(value, *, maximum: int, minimum: int = 0) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < minimum or len(cleaned) > maximum:
        raise ControlValidationError("Invalid text length")
    return cleaned


def _normalize_uuid(value, field_name: str) -> str:
    try:
        return str(uuid.UUID(str(value or "").strip()))
    except (ValueError, AttributeError, TypeError) as error:
        raise ControlValidationError(f"Invalid {field_name}") from error


def _public_banner_payload(row: dict) -> dict:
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


def _control_banner_payload(row: dict) -> dict:
    return {
        **_public_banner_payload(row),
        "media_asset_id": (
            str(row.get("media_asset_id"))
            if row.get("media_asset_id") is not None
            else None
        ),
        "is_active": row.get("is_active") is True,
        "starts_at": row.get("starts_at"),
        "ends_at": row.get("ends_at"),
        "version": int(row.get("version") or 1),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _active_home_banners() -> list[dict]:
    now_iso = datetime.now(timezone.utc).isoformat()
    response = (
        api.supabase.table("home_banners")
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
        starts_at = api.parse_utc_datetime(row.get("starts_at"))
        ends_at = api.parse_utc_datetime(row.get("ends_at"))
        now = api.parse_utc_datetime(now_iso)
        if starts_at and now and starts_at > now:
            continue
        if ends_at and now and ends_at <= now:
            continue
        rows.append(row)
    return rows


async def public_home(request: web.Request) -> web.Response:
    """Return only the safe buyer-facing Home configuration.

    Dynamic hero content is applied only when all four canonical slots are
    available. Promo settings fail open to the current safe defaults, so a
    configuration fault never produces a blank Home screen.
    """
    try:
        if api.check_rate_limit(
            f"public-home:{api.client_ip(request)}",
            max_calls=180,
            window=60,
        ):
            return api.rate_limit_response()

        rows = _active_home_banners()
        banners = [_public_banner_payload(row) for row in rows]
        audiences = {
            str(banner.get("audience") or "").strip().lower()
            for banner in banners
            if str(banner.get("audience") or "").strip().lower() in {"men", "women", "kids", "all"}
        }
        complete = audiences == {"men", "women", "kids", "all"}
        promos = public_home_promos_sync(api.supabase)
        return _response({
            "ok": True,
            "banners": banners,
            "complete": complete,
            "fallback_required": "all" not in audiences,
            "promos": promos,
            "promo": promos.get("all"),
        })
    except Exception as error:
        print(f"[control_home_public] error: {type(error).__name__}", flush=True)
        return _response(
            {
                "ok": False,
                "error": "Home configuration temporarily unavailable",
                "fallback_required": True,
            },
            status=503,
        )


def _verify_superadmin(init_data: str, *, rate_scope: str):
    telegram_id, error = api.parse_and_verify_init_data(init_data)
    if error or str(telegram_id) != str(api.ADMIN_CHAT_ID):
        return None, _response({"ok": False, "error": "Forbidden"}, status=403)
    if api.check_rate_limit(
        f"{rate_scope}:{telegram_id}",
        max_calls=30,
        window=60,
    ):
        return None, api.rate_limit_response()
    return str(telegram_id), None


async def control_home_list(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        telegram_id, error_response = _verify_superadmin(
            data.get("init_data", ""),
            rate_scope="control-home-read",
        )
        if error_response:
            return error_response

        result = (
            api.supabase.table("home_banners")
            .select(
                "id,kicker,title,subtitle,image_url,media_asset_id,cta_label,"
                "target_type,target_value,audience,position,is_active,starts_at,ends_at,"
                "version,created_at,updated_at,archived_at"
            )
            .is_("archived_at", "null")
            .order("position")
            .order("created_at")
            .limit(20)
            .execute()
        )
        rows = [row for row in (result.data or []) if isinstance(row, dict)]
        audience_order = {"men": 0, "women": 1, "kids": 2, "all": 3}
        managed = sorted(
            [
                row for row in rows
                if str(row.get("audience") or "").strip().lower() in audience_order
            ],
            key=lambda row: (
                audience_order[str(row.get("audience") or "").strip().lower()],
                int(row.get("position") or 0),
            ),
        )[:HOME_BANNER_LIMIT]
        audiences = {
            str(row.get("audience") or "").strip().lower()
            for row in managed
        }
        promos = control_home_promos_sync(api.supabase)
        return _response({
            "ok": True,
            "banners": [_control_banner_payload(row) for row in managed],
            "slot_count": HOME_BANNER_LIMIT,
            "slots_complete": audiences == {"men", "women", "kids", "all"},
            "promos": promos,
            "promo": control_home_promo_sync(api.supabase, "all"),
            "telegram_id": telegram_id,
        })
    except Exception as error:
        print(f"[control_home_list] error: {type(error).__name__}", flush=True)
        return _response({"ok": False, "error": "Control data unavailable"}, status=500)


async def control_stores_list(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        if not isinstance(data, dict):
            return _response({"ok": False, "error": "Invalid JSON", "code": "INVALID_JSON"}, status=400)
        telegram_id, error_response = _verify_superadmin(
            data.get("init_data", ""),
            rate_scope="control-stores-read",
        )
        if error_response:
            return error_response
        payload = list_store_controls_sync(api.supabase)
        return _response({"ok": True, **payload, "telegram_id": telegram_id})
    except Exception as error:
        print(f"[control_stores_list] error: {type(error).__name__}", flush=True)
        return _response({"ok": False, "error": "Store control data unavailable"}, status=500)


async def control_stores_save(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        if not isinstance(data, dict):
            return _response({"ok": False, "error": "Invalid JSON", "code": "INVALID_JSON"}, status=400)
        telegram_id, error_response = _verify_superadmin(
            data.get("init_data", ""),
            rate_scope="control-stores-write",
        )
        if error_response:
            return error_response
        payload = save_store_merchandising_sync(
            api.supabase,
            telegram_id,
            data,
            api.client_ip(request),
        )
        return _response({"ok": True, **payload})
    except StoreMerchandisingError as error:
        payload = {"ok": False, "error": error.message}
        if error.code:
            payload["code"] = error.code
        return _response(payload, status=error.status)
    except Exception as error:
        print(f"[control_stores_save] error: {type(error).__name__}", flush=True)
        return _response({"ok": False, "error": "Store settings were not saved"}, status=500)


def _validate_target(target_type, target_value) -> tuple[str, str | None]:
    normalized_type = str(target_type or "none").strip().lower()
    if normalized_type not in {"none", "category", "product", "shop"}:
        raise ControlValidationError("Invalid target type")

    if normalized_type == "none":
        return "none", None

    value = _clean_text(target_value, maximum=160, minimum=1)
    if normalized_type == "category":
        value = value.lower()
        if value not in KNOWN_HOME_CATEGORIES:
            raise ControlValidationError("Unknown category")
    elif normalized_type == "product":
        normalized, relation_error = api._normalize_relation_id(value, "product_id")
        if relation_error:
            raise ControlValidationError("Invalid product")
        product = (
            api.supabase.table("products")
            .select("id,extra_fields")
            .eq("id", normalized)
            .limit(1)
            .execute()
        )
        row = product.data[0] if product.data else None
        if not row:
            raise ControlValidationError("Product not found")
        extra = row.get("extra_fields") if isinstance(row.get("extra_fields"), dict) else {}
        if extra.get("is_published") is False:
            raise ControlValidationError("Product is not published")
        value = normalized
    elif normalized_type == "shop":
        value = value.lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", value):
            raise ControlValidationError("Invalid shop")
        seller = (
            api.supabase.table("sellers")
            .select("id")
            .eq("slug", value)
            .eq("active", True)
            .limit(1)
            .execute()
        )
        if not seller.data:
            raise ControlValidationError("Shop not found")
    return normalized_type, value


def _resolve_banner_image(existing: dict, image_url, media_asset_id):
    requested_url = str(image_url or "").strip()
    current_url = str(existing.get("image_url") or "").strip()
    current_asset_id = (
        str(existing.get("media_asset_id"))
        if existing.get("media_asset_id") is not None
        else None
    )

    if not requested_url or not requested_url.startswith("https://"):
        raise ControlValidationError("Invalid image")

    if requested_url == current_url and (
        media_asset_id in (None, "", current_asset_id)
    ):
        return current_url, current_asset_id

    asset_id = _normalize_uuid(media_asset_id, "media_asset_id")
    asset_result = (
        api.supabase.table("control_media_assets")
        .select("id,kind,bucket,public_url,deleted_at")
        .eq("id", asset_id)
        .eq("kind", "home_banner")
        .eq("bucket", "products")
        .limit(1)
        .execute()
    )
    asset = asset_result.data[0] if asset_result.data else None
    if (
        not asset
        or asset.get("deleted_at") not in (None, "")
        or str(asset.get("public_url") or "") != requested_url
    ):
        raise ControlValidationError("Banner image is not registered")
    return requested_url, asset_id


async def control_home_save(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        telegram_id, error_response = _verify_superadmin(
            data.get("init_data", ""),
            rate_scope="control-home-write",
        )
        if error_response:
            return error_response

        banner_id = _normalize_uuid(data.get("id"), "id")
        try:
            expected_version = int(data.get("expected_version"))
        except (TypeError, ValueError) as error:
            raise ControlValidationError("Invalid version") from error
        if expected_version < 1:
            raise ControlValidationError("Invalid version")

        current_result = (
            api.supabase.table("home_banners")
            .select(
                "id,kicker,title,subtitle,image_url,media_asset_id,cta_label,"
                "target_type,target_value,audience,position,is_active,starts_at,ends_at,"
                "version,archived_at"
            )
            .eq("id", banner_id)
            .is_("archived_at", "null")
            .limit(1)
            .execute()
        )
        current = current_result.data[0] if current_result.data else None
        if not current:
            return _response({"ok": False, "error": "Banner not found"}, status=404)
        if int(current.get("version") or 1) != expected_version:
            return _response(
                {"ok": False, "error": "Banner changed on another device", "code": "VERSION_CONFLICT"},
                status=409,
            )
        audience = str(current.get("audience") or "").strip().lower()
        if audience not in {"men", "women", "kids", "all"}:
            return _response(
                {"ok": False, "error": "Banner audience is not configured", "code": "AUDIENCE_MISSING"},
                status=409,
            )
        requested_audience = str(data.get("audience") or "").strip().lower()
        if requested_audience and requested_audience != audience:
            return _response(
                {"ok": False, "error": "Audience is immutable", "code": "AUDIENCE_IMMUTABLE"},
                status=400,
            )

        kicker = _clean_text(data.get("kicker"), maximum=80)
        title = _clean_text(data.get("title"), maximum=160, minimum=1)
        subtitle = _clean_text(data.get("subtitle"), maximum=220)
        cta_label = _clean_text(data.get("cta_label") or "Смотреть", maximum=40, minimum=1)
        target_type, target_value = _validate_target(
            data.get("target_type"), data.get("target_value")
        )
        image_url, media_asset_id = _resolve_banner_image(
            current,
            data.get("image_url"),
            data.get("media_asset_id"),
        )

        changed_fields = []
        candidate = {
            "kicker": kicker,
            "title": title,
            "subtitle": subtitle,
            "cta_label": cta_label,
            "target_type": target_type,
            "target_value": target_value,
            "image_url": image_url,
            "media_asset_id": media_asset_id,
        }
        for field, value in candidate.items():
            if (current.get(field) or None) != (value or None):
                changed_fields.append(field)

        if not changed_fields:
            return _response({
                "ok": True,
                "unchanged": True,
                "banner": _control_banner_payload({**current, "version": expected_version}),
            })

        audit_request_id = api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="home_banner.update",
            entity_type="home_banner",
            entity_id=banner_id,
            outcome="requested",
            metadata={"audience": audience, "changed_fields": changed_fields, "position": current.get("position")},
            required=True,
        )
        if not audit_request_id:
            return api.audit_unavailable_response()

        now_iso = datetime.now(timezone.utc).isoformat()
        update_payload = {
            **candidate,
            "version": expected_version + 1,
            "updated_by_telegram_id": telegram_id,
            "updated_at": now_iso,
        }
        update_result = (
            api.supabase.table("home_banners")
            .update(update_payload)
            .eq("id", banner_id)
            .eq("version", expected_version)
            .is_("archived_at", "null")
            .execute()
        )
        saved = update_result.data[0] if update_result.data else None
        if not saved:
            api.record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="home_banner.update",
                entity_type="home_banner",
                entity_id=banner_id,
                outcome="failure",
                request_id=audit_request_id,
                metadata={"audience": audience, "error_code": "VERSION_CONFLICT"},
            )
            return _response(
                {"ok": False, "error": "Banner changed on another device", "code": "VERSION_CONFLICT"},
                status=409,
            )

        api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="home_banner.update",
            entity_type="home_banner",
            entity_id=banner_id,
            outcome="success",
            request_id=audit_request_id,
            metadata={"audience": audience, "changed_fields": changed_fields, "version": expected_version + 1},
        )

        confirmed = (
            api.supabase.table("home_banners")
            .select(
                "id,kicker,title,subtitle,image_url,media_asset_id,cta_label,"
                "target_type,target_value,audience,position,is_active,starts_at,ends_at,"
                "version,created_at,updated_at"
            )
            .eq("id", banner_id)
            .limit(1)
            .execute()
        )
        row = confirmed.data[0] if confirmed.data else saved
        return _response({"ok": True, "banner": _control_banner_payload(row)})

    except ControlValidationError as error:
        return _response({"ok": False, "error": str(error)}, status=400)
    except Exception as error:
        print(f"[control_home_save] error: {type(error).__name__}", flush=True)
        return _response({"ok": False, "error": "Banner was not saved"}, status=500)


async def control_home_promo_save(request: web.Request) -> web.Response:
    try:
        data = await request.json()
        if not isinstance(data, dict):
            return _response(
                {"ok": False, "error": "Invalid JSON", "code": "INVALID_JSON"},
                status=400,
            )
        telegram_id, error_response = _verify_superadmin(
            data.get("init_data", ""),
            rate_scope="control-home-promo-write",
        )
        if error_response:
            return error_response
        payload = save_home_promo_sync(
            api.supabase,
            telegram_id,
            data,
            api.client_ip(request),
        )
        return _response({"ok": True, **payload})
    except HomePromoError as error:
        payload = {"ok": False, "error": error.message}
        if error.code:
            payload["code"] = error.code
        return _response(payload, status=error.status)
    except Exception as error:
        print(f"[control_home_promo_save] error: {type(error).__name__}", flush=True)
        return _response(
            {"ok": False, "error": "Promo settings were not saved"},
            status=500,
        )


def _inspect_control_image(file_obj, size_bytes: int, mime_type: str):
    file_obj.seek(0)
    data = file_obj.read(size_bytes)
    if mime_type == "image/jpeg":
        dimensions = api._jpeg_dimensions(data)
        extension = "jpg"
    elif mime_type == "image/png":
        dimensions = api._png_dimensions(data)
        extension = "png"
    else:
        return None, "Unsupported image type"
    if not dimensions:
        return None, "Invalid image file"
    width, height = dimensions
    if (
        width < CONTROL_IMAGE_MIN_WIDTH
        or height < CONTROL_IMAGE_MIN_HEIGHT
        or width > CONTROL_IMAGE_MAX_DIMENSION
        or height > CONTROL_IMAGE_MAX_DIMENSION
    ):
        return None, "Баннер должен быть не меньше 1200×500 px"
    ratio = width / max(1, height)
    if ratio < CONTROL_IMAGE_MIN_RATIO or ratio > CONTROL_IMAGE_MAX_RATIO:
        return None, "Используйте горизонтальное изображение для баннера"
    file_obj.seek(0)
    return {
        "mime_type": mime_type,
        "extension": extension,
        "width": width,
        "height": height,
        "sha256": hashlib.sha256(data).hexdigest(),
    }, None


async def control_media_upload(request: web.Request) -> web.Response:
    spool = None
    uploaded_path = None
    try:
        telegram_id, error_response = _verify_superadmin(
            request.headers.get("X-Telegram-Init-Data", ""),
            rate_scope="control-media-upload",
        )
        if error_response:
            return error_response

        content_length = request.content_length
        if content_length and content_length > CONTROL_IMAGE_MAX_BYTES + (512 * 1024):
            return _response({"ok": False, "error": "File is too large"}, status=413)
        if not request.content_type.startswith("multipart/form-data"):
            return _response({"ok": False, "error": "Multipart upload required"}, status=415)

        reader = await request.multipart()
        file_part = await reader.next()
        if file_part is None or file_part.name != "file" or not file_part.filename:
            return _response({"ok": False, "error": "Exactly one file is required"}, status=400)

        declared_mime = api._normalized_content_type(file_part.headers.get("Content-Type", ""))
        if declared_mime not in {"image/jpeg", "image/png"}:
            return _response({"ok": False, "error": "Use JPEG or PNG"}, status=415)

        spool = tempfile.SpooledTemporaryFile(max_size=CONTROL_IMAGE_MAX_BYTES, mode="w+b")
        size_bytes = 0
        while True:
            chunk = await file_part.read_chunk(size=256 * 1024)
            if not chunk:
                break
            size_bytes += len(chunk)
            if size_bytes > CONTROL_IMAGE_MAX_BYTES:
                return _response({"ok": False, "error": "File is too large"}, status=413)
            spool.write(chunk)
        if size_bytes <= 0:
            return _response({"ok": False, "error": "Empty file"}, status=400)
        if await reader.next() is not None:
            return _response({"ok": False, "error": "Only one file part is allowed"}, status=400)

        metadata, validation_error = _inspect_control_image(spool, size_bytes, declared_mime)
        if not metadata:
            return _response({"ok": False, "error": validation_error}, status=400)

        audit_request_id = api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="control_media.upload",
            entity_type="control_media_asset",
            outcome="requested",
            metadata={
                "kind": "home_banner",
                "size_bytes": size_bytes,
                "width": metadata["width"],
                "height": metadata["height"],
            },
            required=True,
        )
        if not audit_request_id:
            return api.audit_unavailable_response()

        object_path = f"control/home-banners/{uuid.uuid4().hex}.{metadata['extension']}"
        await api._upload_storage_object(
            "products",
            object_path,
            spool,
            size_bytes,
            metadata["mime_type"],
        )
        uploaded_path = object_path
        public_url = api._storage_public_url("products", object_path)

        asset_result = (
            api.supabase.table("control_media_assets")
            .insert({
                "kind": "home_banner",
                "bucket": "products",
                "object_path": object_path,
                "public_url": public_url,
                "mime_type": metadata["mime_type"],
                "size_bytes": size_bytes,
                "sha256": metadata["sha256"],
                "width": metadata["width"],
                "height": metadata["height"],
                "created_by_telegram_id": telegram_id,
            })
            .execute()
        )
        asset = asset_result.data[0] if asset_result.data else None
        if not asset:
            raise RuntimeError("Control media registry insert returned no row")

        api.record_audit_event(
            request,
            actor_telegram_id=telegram_id,
            actor_role="superadmin",
            action="control_media.upload",
            entity_type="control_media_asset",
            entity_id=asset.get("id"),
            outcome="success",
            request_id=audit_request_id,
            metadata={
                "kind": "home_banner",
                "size_bytes": size_bytes,
                "width": metadata["width"],
                "height": metadata["height"],
            },
        )
        return _response({
            "ok": True,
            "asset_id": str(asset.get("id") or ""),
            "url": public_url,
            "width": metadata["width"],
            "height": metadata["height"],
            "size_bytes": size_bytes,
        })

    except Exception as error:
        if uploaded_path:
            try:
                await api._remove_storage_object("products", uploaded_path)
            except Exception:
                pass
        print(f"[control_media_upload] error: {type(error).__name__}", flush=True)
        return _response({"ok": False, "error": "Banner upload failed"}, status=500)
    finally:
        if spool is not None:
            spool.close()


def register_control_plane(app: web.Application) -> None:
    """Register Control Plane routes before aiohttp freezes the router."""
    app.router.add_get("/public/home", public_home)
    app.router.add_route("OPTIONS", "/public/home", lambda r: web.Response())

    app.router.add_post("/control/home/banners/list", control_home_list)
    app.router.add_route("OPTIONS", "/control/home/banners/list", lambda r: web.Response())
    app.router.add_post("/control/home/banners/save", control_home_save)
    app.router.add_route("OPTIONS", "/control/home/banners/save", lambda r: web.Response())
    app.router.add_post("/control/home/promo/save", control_home_promo_save)
    app.router.add_route("OPTIONS", "/control/home/promo/save", lambda r: web.Response())
    app.router.add_post("/control/stores/list", control_stores_list)
    app.router.add_route("OPTIONS", "/control/stores/list", lambda r: web.Response())
    app.router.add_post("/control/stores/save", control_stores_save)
    app.router.add_route("OPTIONS", "/control/stores/save", lambda r: web.Response())
    app.router.add_post("/control/media/upload", control_media_upload)
    app.router.add_route("OPTIONS", "/control/media/upload", lambda r: web.Response())
