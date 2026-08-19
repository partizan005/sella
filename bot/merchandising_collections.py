"""DZ P2.12C — trusted merchandising collections Control Plane.

Collections are curated by the verified platform superadmin and serialized to
buyers as metadata plus ordered product IDs only. Product/catalog/inventory
authority remains the established /public-catalog response.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
import uuid

from aiohttp import web


COLLECTIONS_PUBLIC_ROUTE = "/public/collections"
COLLECTIONS_VERSION = "P2.12C.0"
COLLECTION_SURFACE = "home"
MAX_ACTIVE_COLLECTIONS = 4
MAX_TOTAL_COLLECTIONS = 20
MAX_PRODUCT_IDS = 24
MIN_ACTIVE_PRODUCT_IDS = 2


class CollectionValidationError(ValueError):
    pass


def _response(payload: dict, *, api_version: str, status: int = 200) -> web.Response:
    return web.json_response(
        {
            **payload,
            "api_version": api_version,
            "collections_version": COLLECTIONS_VERSION,
        },
        status=status,
    )


def _clean_text(value, *, maximum: int, minimum: int = 0) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < minimum or len(cleaned) > maximum:
        raise CollectionValidationError("Invalid text length")
    return cleaned


def _normalize_uuid(value, field_name: str) -> str:
    try:
        return str(uuid.UUID(str(value or "").strip()))
    except (ValueError, AttributeError, TypeError) as error:
        raise CollectionValidationError(f"Invalid {field_name}") from error


def _normalize_key(value) -> str:
    key = _clean_text(value, maximum=80, minimum=2).lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", key):
        raise CollectionValidationError("Invalid collection key")
    return key


def _normalize_position(value) -> int:
    try:
        position = int(value)
    except (TypeError, ValueError) as error:
        raise CollectionValidationError("Invalid position") from error
    if position < 0 or position > 10000:
        raise CollectionValidationError("Invalid position")
    return position


def _normalize_bool(value, field_name: str) -> bool:
    if isinstance(value, bool):
        return value
    raise CollectionValidationError(f"Invalid {field_name}")


def _optional_timestamp(value, field_name: str) -> str | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise CollectionValidationError(f"Invalid {field_name}") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _timestamp(value) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _normalize_product_ids(value) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise CollectionValidationError("product_ids must be a list")
    if len(value) > MAX_PRODUCT_IDS:
        raise CollectionValidationError("Too many products in collection")

    normalized: list[int] = []
    seen: set[int] = set()
    for raw in value:
        if isinstance(raw, bool):
            raise CollectionValidationError("Invalid product ID")
        try:
            product_id = int(str(raw).strip())
        except (TypeError, ValueError) as error:
            raise CollectionValidationError("Invalid product ID") from error
        if product_id <= 0:
            raise CollectionValidationError("Invalid product ID")
        if product_id in seen:
            continue
        seen.add(product_id)
        normalized.append(product_id)
    return normalized


def _public_payload(row: dict) -> dict:
    product_ids = row.get("product_ids") if isinstance(row.get("product_ids"), list) else []
    return {
        "id": str(row.get("id") or ""),
        "key": str(row.get("key") or ""),
        "title": str(row.get("title") or ""),
        "subtitle": str(row.get("subtitle") or ""),
        "position": int(row.get("position") or 0),
        "product_ids": [str(value) for value in product_ids if value is not None],
    }


def _control_payload(row: dict) -> dict:
    return {
        **_public_payload(row),
        "surface": str(row.get("surface") or COLLECTION_SURFACE),
        "is_active": row.get("is_active") is True,
        "starts_at": row.get("starts_at"),
        "ends_at": row.get("ends_at"),
        "version": int(row.get("version") or 1),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _active_now(row: dict, now: datetime) -> bool:
    if row.get("is_active") is not True or row.get("archived_at") not in (None, ""):
        return False
    starts_at = _timestamp(row.get("starts_at"))
    ends_at = _timestamp(row.get("ends_at"))
    if starts_at and starts_at > now:
        return False
    if ends_at and ends_at <= now:
        return False
    return True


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


def _validate_products(supabase, product_ids: list[int]) -> None:
    if not product_ids:
        return
    result = (
        supabase.table("products")
        .select("id,extra_fields")
        .in_("id", product_ids)
        .limit(MAX_PRODUCT_IDS)
        .execute()
    )
    eligible: set[int] = set()
    for row in result.data or []:
        if not isinstance(row, dict):
            continue
        try:
            product_id = int(row.get("id"))
        except (TypeError, ValueError):
            continue
        extra = row.get("extra_fields") if isinstance(row.get("extra_fields"), dict) else {}
        if extra.get("is_published") is False:
            continue
        eligible.add(product_id)
    if any(product_id not in eligible for product_id in product_ids):
        raise CollectionValidationError("One or more products are unavailable")


def _validate_window(starts_at: str | None, ends_at: str | None) -> None:
    start = _timestamp(starts_at)
    end = _timestamp(ends_at)
    if start and end and end <= start:
        raise CollectionValidationError("End time must be after start time")


def _count_other_active(supabase, current_id: str | None) -> int:
    result = (
        supabase.table("merchandising_collections")
        .select("id")
        .eq("surface", COLLECTION_SURFACE)
        .eq("is_active", True)
        .is_("archived_at", "null")
        .limit(MAX_ACTIVE_COLLECTIONS + 2)
        .execute()
    )
    count = 0
    for row in result.data or []:
        if not isinstance(row, dict):
            continue
        if current_id and str(row.get("id") or "") == current_id:
            continue
        count += 1
    return count


def _ensure_key_available(supabase, key: str, current_id: str | None) -> None:
    result = (
        supabase.table("merchandising_collections")
        .select("id")
        .eq("surface", COLLECTION_SURFACE)
        .eq("key", key)
        .is_("archived_at", "null")
        .limit(2)
        .execute()
    )
    for row in result.data or []:
        if not isinstance(row, dict):
            continue
        if current_id and str(row.get("id") or "") == current_id:
            continue
        raise CollectionValidationError("Collection key already exists")


def register_merchandising_collections(
    app: web.Application,
    *,
    supabase,
    parse_and_verify_init_data,
    admin_chat_id,
    check_rate_limit,
    rate_limit_response,
    record_audit_event,
    audit_unavailable_response,
    api_version: str,
) -> None:
    async def public_collections(request: web.Request) -> web.Response:
        subject = str(request.get("nevo_telegram_id") or "anonymous").strip()
        if check_rate_limit(
            f"buyer-collections:{subject}",
            max_calls=60,
            window=60,
        ):
            return rate_limit_response()
        try:
            result = (
                supabase.table("merchandising_collections")
                .select(
                    "id,key,title,subtitle,product_ids,position,is_active,starts_at,"
                    "ends_at,archived_at"
                )
                .eq("surface", COLLECTION_SURFACE)
                .eq("is_active", True)
                .is_("archived_at", "null")
                .order("position")
                .order("created_at")
                .limit(MAX_ACTIVE_COLLECTIONS)
                .execute()
            )
            now = datetime.now(timezone.utc)
            rows = [
                row for row in (result.data or [])
                if isinstance(row, dict) and _active_now(row, now)
            ][:MAX_ACTIVE_COLLECTIONS]
            return _response(
                {
                    "ok": True,
                    "collections": [_public_payload(row) for row in rows],
                    "catalog_authority": "/public-catalog",
                    "schema_ready": True,
                },
                api_version=api_version,
            )
        except Exception as error:
            print(f"[merchandising_collections_public] unavailable: {type(error).__name__}", flush=True)
            # Fail soft for the buyer. Collections are optional presentation and
            # must never make Home unavailable if release ordering is incomplete.
            return _response(
                {
                    "ok": True,
                    "collections": [],
                    "catalog_authority": "/public-catalog",
                    "schema_ready": False,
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
                rate_scope="control-collections-read",
            )
            if error_response:
                return error_response
            try:
                result = (
                    supabase.table("merchandising_collections")
                    .select(
                        "id,key,surface,title,subtitle,product_ids,position,is_active,"
                        "starts_at,ends_at,version,created_at,updated_at,archived_at"
                    )
                    .eq("surface", COLLECTION_SURFACE)
                    .is_("archived_at", "null")
                    .order("position")
                    .order("created_at")
                    .limit(MAX_TOTAL_COLLECTIONS)
                    .execute()
                )
            except Exception as error:
                print(f"[control_collections_list] schema unavailable: {type(error).__name__}", flush=True)
                return _response(
                    {
                        "ok": False,
                        "error": "Collections schema is not ready",
                        "code": "COLLECTION_SCHEMA_NOT_READY",
                    },
                    api_version=api_version,
                    status=503,
                )
            rows = [row for row in (result.data or []) if isinstance(row, dict)]
            return _response(
                {
                    "ok": True,
                    "collections": [_control_payload(row) for row in rows],
                    "max_active": MAX_ACTIVE_COLLECTIONS,
                    "max_products": MAX_PRODUCT_IDS,
                    "telegram_id": telegram_id,
                },
                api_version=api_version,
            )
        except Exception as error:
            print(f"[control_collections_list] error: {type(error).__name__}", flush=True)
            return _response(
                {"ok": False, "error": "Control data unavailable"},
                api_version=api_version,
                status=500,
            )

    async def control_save(request: web.Request) -> web.Response:
        try:
            data = await request.json()
            telegram_id, error_response = _verify_superadmin(
                data.get("init_data", ""),
                parse_and_verify_init_data=parse_and_verify_init_data,
                admin_chat_id=admin_chat_id,
                check_rate_limit=check_rate_limit,
                rate_limit_response=rate_limit_response,
                rate_scope="control-collections-write",
            )
            if error_response:
                return error_response

            raw_id = str(data.get("id") or "").strip()
            collection_id = _normalize_uuid(raw_id, "id") if raw_id else None
            try:
                expected_version = int(data.get("expected_version") or 0)
            except (TypeError, ValueError) as error:
                raise CollectionValidationError("Invalid version") from error
            if collection_id and expected_version < 1:
                raise CollectionValidationError("Invalid version")
            if not collection_id and expected_version != 0:
                raise CollectionValidationError("Invalid version")

            key = _normalize_key(data.get("key"))
            title = _clean_text(data.get("title"), maximum=80, minimum=1)
            subtitle = _clean_text(data.get("subtitle"), maximum=180)
            position = _normalize_position(data.get("position", 0))
            is_active = _normalize_bool(data.get("is_active"), "is_active")
            product_ids = _normalize_product_ids(data.get("product_ids"))
            starts_at = _optional_timestamp(data.get("starts_at"), "starts_at")
            ends_at = _optional_timestamp(data.get("ends_at"), "ends_at")
            _validate_window(starts_at, ends_at)
            if is_active and len(product_ids) < MIN_ACTIVE_PRODUCT_IDS:
                raise CollectionValidationError("Active collection needs at least two products")
            _validate_products(supabase, product_ids)
            _ensure_key_available(supabase, key, collection_id)
            if is_active and _count_other_active(supabase, collection_id) >= MAX_ACTIVE_COLLECTIONS:
                raise CollectionValidationError("Too many active Home collections")

            current = None
            if collection_id:
                current_result = (
                    supabase.table("merchandising_collections")
                    .select(
                        "id,key,surface,title,subtitle,product_ids,position,is_active,"
                        "starts_at,ends_at,version,created_at,updated_at,archived_at"
                    )
                    .eq("id", collection_id)
                    .eq("surface", COLLECTION_SURFACE)
                    .is_("archived_at", "null")
                    .limit(1)
                    .execute()
                )
                current = current_result.data[0] if current_result.data else None
                if not current:
                    return _response(
                        {"ok": False, "error": "Collection not found"},
                        api_version=api_version,
                        status=404,
                    )
                if int(current.get("version") or 1) != expected_version:
                    return _response(
                        {
                            "ok": False,
                            "error": "Collection changed on another device",
                            "code": "VERSION_CONFLICT",
                        },
                        api_version=api_version,
                        status=409,
                    )
            else:
                total_result = (
                    supabase.table("merchandising_collections")
                    .select("id")
                    .eq("surface", COLLECTION_SURFACE)
                    .is_("archived_at", "null")
                    .limit(MAX_TOTAL_COLLECTIONS + 1)
                    .execute()
                )
                if len(total_result.data or []) >= MAX_TOTAL_COLLECTIONS:
                    raise CollectionValidationError("Too many collections")

            candidate = {
                "key": key,
                "surface": COLLECTION_SURFACE,
                "title": title,
                "subtitle": subtitle,
                "product_ids": product_ids,
                "position": position,
                "is_active": is_active,
                "starts_at": starts_at,
                "ends_at": ends_at,
            }
            changed_fields = list(candidate.keys())
            if current:
                changed_fields = [
                    field for field, value in candidate.items()
                    if current.get(field) != value
                ]
                if not changed_fields:
                    return _response(
                        {"ok": True, "unchanged": True, "collection": _control_payload(current)},
                        api_version=api_version,
                    )

            action = "merchandising_collection.create" if not current else "merchandising_collection.update"
            audit_request_id = record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action=action,
                entity_type="merchandising_collection",
                entity_id=collection_id,
                outcome="requested",
                metadata={
                    "key": key,
                    "changed_fields": changed_fields,
                    "product_count": len(product_ids),
                    "position": position,
                    "is_active": is_active,
                },
                required=True,
            )
            if not audit_request_id:
                return audit_unavailable_response()

            now_iso = datetime.now(timezone.utc).isoformat()
            try:
                if current:
                    update_payload = {
                        **candidate,
                        "version": expected_version + 1,
                        "updated_by_telegram_id": telegram_id,
                        "updated_at": now_iso,
                    }
                    saved_result = (
                        supabase.table("merchandising_collections")
                        .update(update_payload)
                        .eq("id", collection_id)
                        .eq("version", expected_version)
                        .is_("archived_at", "null")
                        .execute()
                    )
                    saved = saved_result.data[0] if saved_result.data else None
                    if not saved:
                        record_audit_event(
                            request,
                            actor_telegram_id=telegram_id,
                            actor_role="superadmin",
                            action=action,
                            entity_type="merchandising_collection",
                            entity_id=collection_id,
                            outcome="failure",
                            request_id=audit_request_id,
                            metadata={"error_code": "VERSION_CONFLICT"},
                        )
                        return _response(
                            {
                                "ok": False,
                                "error": "Collection changed on another device",
                                "code": "VERSION_CONFLICT",
                            },
                            api_version=api_version,
                            status=409,
                        )
                else:
                    insert_payload = {
                        **candidate,
                        "version": 1,
                        "created_by_telegram_id": telegram_id,
                        "updated_by_telegram_id": telegram_id,
                        "created_at": now_iso,
                        "updated_at": now_iso,
                    }
                    saved_result = (
                        supabase.table("merchandising_collections")
                        .insert(insert_payload)
                        .execute()
                    )
                    saved = saved_result.data[0] if saved_result.data else None
                    if not saved:
                        raise RuntimeError("Collection insert returned no row")
                    collection_id = str(saved.get("id") or "")
            except Exception as error:
                record_audit_event(
                    request,
                    actor_telegram_id=telegram_id,
                    actor_role="superadmin",
                    action=action,
                    entity_type="merchandising_collection",
                    entity_id=collection_id,
                    outcome="failure",
                    request_id=audit_request_id,
                    metadata={"error_code": type(error).__name__},
                )
                raise

            record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action=action,
                entity_type="merchandising_collection",
                entity_id=collection_id,
                outcome="success",
                request_id=audit_request_id,
                metadata={
                    "key": key,
                    "changed_fields": changed_fields,
                    "product_count": len(product_ids),
                    "version": int(saved.get("version") or 1),
                },
            )
            return _response(
                {"ok": True, "collection": _control_payload(saved)},
                api_version=api_version,
            )

        except CollectionValidationError as error:
            return _response(
                {"ok": False, "error": str(error)},
                api_version=api_version,
                status=400,
            )
        except Exception as error:
            print(f"[control_collections_save] error: {type(error).__name__}", flush=True)
            return _response(
                {"ok": False, "error": "Collection was not saved"},
                api_version=api_version,
                status=500,
            )

    async def control_archive(request: web.Request) -> web.Response:
        try:
            data = await request.json()
            telegram_id, error_response = _verify_superadmin(
                data.get("init_data", ""),
                parse_and_verify_init_data=parse_and_verify_init_data,
                admin_chat_id=admin_chat_id,
                check_rate_limit=check_rate_limit,
                rate_limit_response=rate_limit_response,
                rate_scope="control-collections-write",
            )
            if error_response:
                return error_response
            collection_id = _normalize_uuid(data.get("id"), "id")
            try:
                expected_version = int(data.get("expected_version"))
            except (TypeError, ValueError) as error:
                raise CollectionValidationError("Invalid version") from error
            if expected_version < 1:
                raise CollectionValidationError("Invalid version")

            current_result = (
                supabase.table("merchandising_collections")
                .select("id,key,version,archived_at")
                .eq("id", collection_id)
                .eq("surface", COLLECTION_SURFACE)
                .is_("archived_at", "null")
                .limit(1)
                .execute()
            )
            current = current_result.data[0] if current_result.data else None
            if not current:
                return _response(
                    {"ok": False, "error": "Collection not found"},
                    api_version=api_version,
                    status=404,
                )
            if int(current.get("version") or 1) != expected_version:
                return _response(
                    {
                        "ok": False,
                        "error": "Collection changed on another device",
                        "code": "VERSION_CONFLICT",
                    },
                    api_version=api_version,
                    status=409,
                )

            audit_request_id = record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="merchandising_collection.archive",
                entity_type="merchandising_collection",
                entity_id=collection_id,
                outcome="requested",
                metadata={"key": current.get("key")},
                required=True,
            )
            if not audit_request_id:
                return audit_unavailable_response()

            now_iso = datetime.now(timezone.utc).isoformat()
            result = (
                supabase.table("merchandising_collections")
                .update({
                    "is_active": False,
                    "archived_at": now_iso,
                    "updated_at": now_iso,
                    "updated_by_telegram_id": telegram_id,
                    "version": expected_version + 1,
                })
                .eq("id", collection_id)
                .eq("version", expected_version)
                .is_("archived_at", "null")
                .execute()
            )
            saved = result.data[0] if result.data else None
            if not saved:
                record_audit_event(
                    request,
                    actor_telegram_id=telegram_id,
                    actor_role="superadmin",
                    action="merchandising_collection.archive",
                    entity_type="merchandising_collection",
                    entity_id=collection_id,
                    outcome="failure",
                    request_id=audit_request_id,
                    metadata={"error_code": "VERSION_CONFLICT"},
                )
                return _response(
                    {
                        "ok": False,
                        "error": "Collection changed on another device",
                        "code": "VERSION_CONFLICT",
                    },
                    api_version=api_version,
                    status=409,
                )

            record_audit_event(
                request,
                actor_telegram_id=telegram_id,
                actor_role="superadmin",
                action="merchandising_collection.archive",
                entity_type="merchandising_collection",
                entity_id=collection_id,
                outcome="success",
                request_id=audit_request_id,
                metadata={"key": current.get("key"), "version": expected_version + 1},
            )
            return _response({"ok": True, "archived": True}, api_version=api_version)

        except CollectionValidationError as error:
            return _response(
                {"ok": False, "error": str(error)},
                api_version=api_version,
                status=400,
            )
        except Exception as error:
            print(f"[control_collections_archive] error: {type(error).__name__}", flush=True)
            return _response(
                {"ok": False, "error": "Collection was not archived"},
                api_version=api_version,
                status=500,
            )

    app.router.add_get(COLLECTIONS_PUBLIC_ROUTE, public_collections)
    app.router.add_route("OPTIONS", COLLECTIONS_PUBLIC_ROUTE, lambda request: web.Response())
    app.router.add_post("/control/merchandising/collections/list", control_list)
    app.router.add_route("OPTIONS", "/control/merchandising/collections/list", lambda request: web.Response())
    app.router.add_post("/control/merchandising/collections/save", control_save)
    app.router.add_route("OPTIONS", "/control/merchandising/collections/save", lambda request: web.Response())
    app.router.add_post("/control/merchandising/collections/archive", control_archive)
    app.router.add_route("OPTIONS", "/control/merchandising/collections/archive", lambda request: web.Response())
