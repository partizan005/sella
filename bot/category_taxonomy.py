"""DZ P2.17A — trusted marketplace category taxonomy Control Plane.

The current buyer/seller navigation still has five route-compatible category
codes. P2.17A moves their presentation metadata into server-owned taxonomy
without changing products.category or allowing the browser to become an
authority. New category codes stay disabled until generic category routing is
implemented in a later Stage.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import re
import tempfile
import uuid

from aiohttp import web


CATEGORY_VERSION = "P2.17A.0"
PUBLIC_ROUTE = "/public/categories"
ROUTE_COMPATIBLE_CODES = (
    "clothes",
    "shoes",
    "beauty",
    "accessories",
    "perfume",
)
MAX_CATEGORIES = len(ROUTE_COMPATIBLE_CODES)
CATEGORY_IMAGE_MAX_BYTES = 4 * 1024 * 1024
CATEGORY_IMAGE_MIN_DIMENSION = 256
CATEGORY_IMAGE_MAX_DIMENSION = 6000


class CategoryValidationError(ValueError):
    pass


def _response(payload: dict, *, api_version: str, status: int = 200) -> web.Response:
    return web.json_response(
        {
            **payload,
            "api_version": api_version,
            "category_version": CATEGORY_VERSION,
        },
        status=status,
    )


def _clean_text(value, *, maximum: int, minimum: int = 0) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < minimum or len(text) > maximum:
        raise CategoryValidationError("Invalid text length")
    return text


def _normalize_code(value) -> str:
    code = _clean_text(value, maximum=40, minimum=2).lower()
    if code not in ROUTE_COMPATIBLE_CODES:
        raise CategoryValidationError("Category code is not route-compatible")
    return code


def _normalize_position(value) -> int:
    try:
        position = int(value)
    except (TypeError, ValueError) as error:
        raise CategoryValidationError("Invalid position") from error
    if position < 0 or position > 10000:
        raise CategoryValidationError("Invalid position")
    return position


def _normalize_bool(value, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise CategoryValidationError(f"Invalid {field_name}")
    return value


def _public_payload(row: dict) -> dict:
    return {
        "code": str(row.get("code") or ""),
        "title": str(row.get("title") or ""),
        "summary": str(row.get("summary") or ""),
        "image_url": str(row.get("image_url") or ""),
        "position": int(row.get("position") or 0),
        "is_featured": row.get("is_featured") is True,
    }


def _control_payload(row: dict, product_count: int = 0) -> dict:
    return {
        **_public_payload(row),
        "media_asset_id": (
            str(row.get("media_asset_id"))
            if row.get("media_asset_id") is not None
            else None
        ),
        "is_visible": row.get("is_visible") is True,
        "version": int(row.get("version") or 1),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
        "product_count": max(0, int(product_count or 0)),
    }


def _verify_superadmin(
    init_data: str,
    *,
    parse_and_verify_init_data,
    admin_chat_id,
    check_rate_limit,
    rate_limit_response,
    rate_scope: str,
):
    telegram_id, error = parse_and_verify_init_data(init_data)
    if error or str(telegram_id) != str(admin_chat_id):
        return None, web.json_response({"ok": False, "error": "Forbidden"}, status=403)
    if check_rate_limit(
        f"{rate_scope}:{telegram_id}",
        max_calls=30,
        window=60,
    ):
        return None, rate_limit_response()
    return str(telegram_id), None


def _product_counts(supabase) -> dict[str, int]:
    counts = {code: 0 for code in ROUTE_COMPATIBLE_CODES}
    result = (
        supabase.table("products")
        .select("category")
        .in_("category", list(ROUTE_COMPATIBLE_CODES))
        .limit(10000)
        .execute()
    )
    for row in result.data or []:
        if not isinstance(row, dict):
            continue
        code = str(row.get("category") or "").strip().lower()
        if code in counts:
            counts[code] += 1
    return counts


def _resolve_image(supabase, current: dict, image_url, media_asset_id) -> tuple[str, str | None]:
    requested_url = str(image_url or "").strip()
    current_url = str(current.get("image_url") or "").strip()
    current_asset = str(current.get("media_asset_id")) if current.get("media_asset_id") else None

    if not requested_url.startswith("https://"):
        raise CategoryValidationError("Invalid image")
    if requested_url == current_url and media_asset_id in (None, "", current_asset):
        return current_url, current_asset

    try:
        asset_id = str(uuid.UUID(str(media_asset_id or "").strip()))
    except (ValueError, AttributeError, TypeError) as error:
        raise CategoryValidationError("Invalid media asset") from error

    result = (
        supabase.table("control_media_assets")
        .select("id,kind,bucket,public_url,deleted_at")
        .eq("id", asset_id)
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
        raise CategoryValidationError("Category image is not registered")
    return requested_url, asset_id


def _inspect_category_image(api_module, file_obj, size_bytes: int, mime_type: str) -> dict:
    file_obj.seek(0)
    data = file_obj.read(size_bytes)
    if mime_type == "image/jpeg":
        dimensions = api_module._jpeg_dimensions(data)
        extension = "jpg"
    elif mime_type == "image/png":
        dimensions = api_module._png_dimensions(data)
        extension = "png"
    else:
        raise CategoryValidationError("Only JPEG or PNG is allowed")

    if not dimensions:
        raise CategoryValidationError("Invalid image")
    width, height = dimensions
    if not (
        CATEGORY_IMAGE_MIN_DIMENSION <= width <= CATEGORY_IMAGE_MAX_DIMENSION
        and CATEGORY_IMAGE_MIN_DIMENSION <= height <= CATEGORY_IMAGE_MAX_DIMENSION
    ):
        raise CategoryValidationError("Category image dimensions are unsupported")
    if width > height * 2 or height > width * 2:
        raise CategoryValidationError("Category image ratio must be between 1:2 and 2:1")

    return {
        "extension": extension,
        "mime_type": mime_type,
        "width": width,
        "height": height,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def register_category_taxonomy(
    app: web.Application,
    *,
    api_module,
    supabase,
    parse_and_verify_init_data,
    admin_chat_id,
    check_rate_limit,
    rate_limit_response,
    record_audit_event,
    audit_unavailable_response,
    api_version: str,
) -> None:
    async def public_categories(request: web.Request) -> web.Response:
        subject = str(request.get("nevo_telegram_id") or "anonymous").strip()
        if check_rate_limit(f"buyer-categories:{subject}", max_calls=90, window=60):
            return rate_limit_response()
        try:
            result = (
                supabase.table("marketplace_categories")
                .select("code,title,summary,image_url,position,is_visible,is_featured,archived_at")
                .eq("is_visible", True)
                .is_("archived_at", "null")
                .order("position")
                .order("code")
                .limit(MAX_CATEGORIES)
                .execute()
            )
            rows = [
                row for row in (result.data or [])
                if isinstance(row, dict) and str(row.get("code") or "") in ROUTE_COMPATIBLE_CODES
            ]
            return _response(
                {
                    "ok": True,
                    "categories": [_public_payload(row) for row in rows],
                    "schema_ready": True,
                    "new_code_creation": False,
                },
                api_version=api_version,
            )
        except Exception as error:
            print(f"[category_taxonomy_public] unavailable: {type(error).__name__}", flush=True)
            return _response(
                {
                    "ok": True,
                    "categories": [],
                    "schema_ready": False,
                    "new_code_creation": False,
                },
                api_version=api_version,
            )

    async def control_list(request: web.Request) -> web.Response:
        try:
            data = await request.json()
            telegram_id, error_response = _verify_superadmin(
                data.get("init_data", ""),
                parse_and_verify_init_data=parse_and_verify_init_data,
                admin_chat_id=admin_chat_id,
                check_rate_limit=check_rate_limit,
                rate_limit_response=rate_limit_response,
                rate_scope="control-categories-read",
            )
            if error_response:
                return error_response
            try:
                result = (
                    supabase.table("marketplace_categories")
                    .select(
                        "code,title,summary,image_url,media_asset_id,position,is_visible,"
                        "is_featured,version,created_at,updated_at,archived_at"
                    )
                    .is_("archived_at", "null")
                    .order("position")
                    .order("code")
                    .limit(MAX_CATEGORIES)
                    .execute()
                )
            except Exception as error:
                print(f"[control_categories_list] schema unavailable: {type(error).__name__}", flush=True)
                return _response(
                    {
                        "ok": False,
                        "error": "Categories schema is not ready",
                        "code": "CATEGORY_SCHEMA_NOT_READY",
                    },
                    api_version=api_version,
                    status=503,
                )
            counts = _product_counts(supabase)
            rows = [row for row in (result.data or []) if isinstance(row, dict)]
            return _response(
                {
                    "ok": True,
                    "categories": [
                        _control_payload(row, counts.get(str(row.get("code") or ""), 0))
                        for row in rows
                    ],
                    "new_code_creation": False,
                    "route_compatible_codes": list(ROUTE_COMPATIBLE_CODES),
                    "telegram_id": telegram_id,
                },
                api_version=api_version,
            )
        except Exception as error:
            print(f"[control_categories_list] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Control data unavailable"}, api_version=api_version, status=500)

    async def control_save(request: web.Request) -> web.Response:
        try:
            data = await request.json()
            telegram_id, error_response = _verify_superadmin(
                data.get("init_data", ""),
                parse_and_verify_init_data=parse_and_verify_init_data,
                admin_chat_id=admin_chat_id,
                check_rate_limit=check_rate_limit,
                rate_limit_response=rate_limit_response,
                rate_scope="control-categories-write",
            )
            if error_response:
                return error_response

            code = _normalize_code(data.get("code"))
            try:
                expected_version = int(data.get("expected_version"))
            except (TypeError, ValueError) as error:
                raise CategoryValidationError("Invalid version") from error
            if expected_version < 1:
                raise CategoryValidationError("Invalid version")

            current_result = (
                supabase.table("marketplace_categories")
                .select(
                    "code,title,summary,image_url,media_asset_id,position,is_visible,"
                    "is_featured,version,created_at,updated_at,archived_at"
                )
                .eq("code", code)
                .is_("archived_at", "null")
                .limit(1)
                .execute()
            )
            current = current_result.data[0] if current_result.data else None
            if not current:
                return _response({"ok": False, "error": "Category not found"}, api_version=api_version, status=404)
            if int(current.get("version") or 1) != expected_version:
                return _response(
                    {"ok": False, "error": "Category changed on another device", "code": "VERSION_CONFLICT"},
                    api_version=api_version,
                    status=409,
                )

            title = _clean_text(data.get("title"), maximum=80, minimum=1)
            summary = _clean_text(data.get("summary"), maximum=180)
            position = _normalize_position(data.get("position", 0))
            is_visible = _normalize_bool(data.get("is_visible"), "is_visible")
            is_featured = _normalize_bool(data.get("is_featured"), "is_featured")
            image_url, media_asset_id = _resolve_image(
                supabase,
                current,
                data.get("image_url"),
                data.get("media_asset_id"),
            )

            candidate = {
                "title": title,
                "summary": summary,
                "image_url": image_url,
                "media_asset_id": media_asset_id,
                "position": position,
                "is_visible": is_visible,
                "is_featured": is_featured,
            }
            changed_fields = [
                key for key, value in candidate.items()
                if (current.get(key) or None) != (value or None)
            ]
            if not changed_fields:
                return _response(
                    {"ok": True, "unchanged": True, "category": _control_payload(current, _product_counts(supabase).get(code, 0))},
                    api_version=api_version,
                )

            audit_id = record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="marketplace_category.update",
                entity_type="marketplace_category",
                entity_id=code,
                outcome="requested",
                metadata={"changed_fields": changed_fields},
                required=True,
            )
            if not audit_id:
                return audit_unavailable_response()

            now_iso = datetime.now(timezone.utc).isoformat()
            update_result = (
                supabase.table("marketplace_categories")
                .update({
                    **candidate,
                    "version": expected_version + 1,
                    "updated_by_telegram_id": telegram_id,
                    "updated_at": now_iso,
                })
                .eq("code", code)
                .eq("version", expected_version)
                .is_("archived_at", "null")
                .execute()
            )
            updated = update_result.data[0] if update_result.data else None
            if not updated:
                return _response(
                    {"ok": False, "error": "Category changed on another device", "code": "VERSION_CONFLICT"},
                    api_version=api_version,
                    status=409,
                )
            record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="marketplace_category.update",
                entity_type="marketplace_category",
                entity_id=code,
                outcome="success",
                metadata={"changed_fields": changed_fields, "version": expected_version + 1},
                required=True,
            )
            return _response(
                {"ok": True, "category": _control_payload(updated, _product_counts(supabase).get(code, 0))},
                api_version=api_version,
            )
        except CategoryValidationError as error:
            return _response({"ok": False, "error": str(error)}, api_version=api_version, status=400)
        except Exception as error:
            print(f"[control_categories_save] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Category was not saved"}, api_version=api_version, status=500)

    async def control_archive(request: web.Request) -> web.Response:
        try:
            data = await request.json()
            telegram_id, error_response = _verify_superadmin(
                data.get("init_data", ""),
                parse_and_verify_init_data=parse_and_verify_init_data,
                admin_chat_id=admin_chat_id,
                check_rate_limit=check_rate_limit,
                rate_limit_response=rate_limit_response,
                rate_scope="control-categories-write",
            )
            if error_response:
                return error_response
            code = _normalize_code(data.get("code"))
            expected_version = int(data.get("expected_version") or 0)
            if expected_version < 1:
                raise CategoryValidationError("Invalid version")
            in_use = (
                supabase.table("products").select("id").eq("category", code).limit(1).execute()
            )
            if in_use.data:
                return _response(
                    {"ok": False, "error": "Category still has products", "code": "CATEGORY_IN_USE"},
                    api_version=api_version,
                    status=409,
                )
            audit_id = record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="marketplace_category.archive",
                entity_type="marketplace_category",
                entity_id=code,
                outcome="requested",
                metadata={"expected_version": expected_version},
                required=True,
            )
            if not audit_id:
                return audit_unavailable_response()
            result = (
                supabase.table("marketplace_categories")
                .update({
                    "archived_at": datetime.now(timezone.utc).isoformat(),
                    "is_visible": False,
                    "version": expected_version + 1,
                    "updated_by_telegram_id": telegram_id,
                })
                .eq("code", code)
                .eq("version", expected_version)
                .is_("archived_at", "null")
                .execute()
            )
            if not result.data:
                return _response(
                    {"ok": False, "error": "Category changed on another device", "code": "VERSION_CONFLICT"},
                    api_version=api_version,
                    status=409,
                )
            record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="marketplace_category.archive",
                entity_type="marketplace_category",
                entity_id=code,
                outcome="success",
                metadata={"version": expected_version + 1},
                required=True,
            )
            return _response({"ok": True, "archived": True, "code": code}, api_version=api_version)
        except (CategoryValidationError, ValueError) as error:
            return _response({"ok": False, "error": str(error)}, api_version=api_version, status=400)
        except Exception as error:
            print(f"[control_categories_archive] error: {type(error).__name__}", flush=True)
            return _response({"ok": False, "error": "Category was not archived"}, api_version=api_version, status=500)

    async def control_media_upload(request: web.Request) -> web.Response:
        spool = None
        uploaded_path = None
        try:
            telegram_id, error_response = _verify_superadmin(
                request.headers.get("X-Telegram-Init-Data", ""),
                parse_and_verify_init_data=parse_and_verify_init_data,
                admin_chat_id=admin_chat_id,
                check_rate_limit=check_rate_limit,
                rate_limit_response=rate_limit_response,
                rate_scope="control-category-media-write",
            )
            if error_response:
                return error_response
            reader = await request.multipart()
            field = await reader.next()
            if field is None or field.name != "file":
                raise CategoryValidationError("Image file is required")
            mime_type = str(field.headers.get("Content-Type") or "").lower().strip()
            spool = tempfile.SpooledTemporaryFile(max_size=CATEGORY_IMAGE_MAX_BYTES + 1)
            size_bytes = 0
            while True:
                chunk = await field.read_chunk(size=64 * 1024)
                if not chunk:
                    break
                size_bytes += len(chunk)
                if size_bytes > CATEGORY_IMAGE_MAX_BYTES:
                    raise CategoryValidationError("Image is too large")
                spool.write(chunk)
            if size_bytes <= 0:
                raise CategoryValidationError("Image is empty")
            metadata = _inspect_category_image(api_module, spool, size_bytes, mime_type)

            audit_id = record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="marketplace_category.media_upload",
                entity_type="control_media_asset",
                entity_id=None,
                outcome="requested",
                metadata={"size_bytes": size_bytes, "mime_type": metadata["mime_type"]},
                required=True,
            )
            if not audit_id:
                return audit_unavailable_response()

            object_path = f"control/categories/{uuid.uuid4().hex}.{metadata['extension']}"
            spool.seek(0)
            await api_module._upload_storage_object(
                "products",
                object_path,
                spool,
                size_bytes,
                metadata["mime_type"],
            )
            uploaded_path = object_path
            public_url = api_module._storage_public_url("products", object_path)
            asset_result = (
                supabase.table("control_media_assets")
                .insert({
                    "kind": "category_image",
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
                raise RuntimeError("Media registration failed")
            record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="marketplace_category.media_upload",
                entity_type="control_media_asset",
                entity_id=str(asset.get("id") or ""),
                outcome="success",
                metadata={"width": metadata["width"], "height": metadata["height"]},
                required=True,
            )
            return _response(
                {
                    "ok": True,
                    "asset": {
                        "id": str(asset.get("id") or ""),
                        "public_url": public_url,
                        "width": metadata["width"],
                        "height": metadata["height"],
                    },
                },
                api_version=api_version,
            )
        except CategoryValidationError as error:
            return _response({"ok": False, "error": str(error)}, api_version=api_version, status=400)
        except Exception as error:
            print(f"[control_category_media_upload] error: {type(error).__name__}", flush=True)
            if uploaded_path:
                try:
                    supabase.storage.from_("products").remove([uploaded_path])
                except Exception:
                    pass
            return _response({"ok": False, "error": "Image was not uploaded"}, api_version=api_version, status=500)
        finally:
            if spool is not None:
                spool.close()

    app.router.add_get(PUBLIC_ROUTE, public_categories)
    app.router.add_post("/control/categories/list", control_list)
    app.router.add_post("/control/categories/save", control_save)
    app.router.add_post("/control/categories/archive", control_archive)
    app.router.add_post("/control/categories/media/upload", control_media_upload)
