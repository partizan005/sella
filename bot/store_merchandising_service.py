"""Framework-neutral store merchandising authority for DZ Control Plane.

The buyer receives only visibility/featured/position. Version and audit metadata
remain server-side. Seller/product availability is still owned by the existing
catalog policy; merchandising never unpublishes products.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync


DEFAULT_STORE_MERCHANDISING = {
    "visible": True,
    "featured": False,
    "position": 1000,
}
STORE_POSITION_MIN = 0
STORE_POSITION_MAX = 1_000_000
STORE_CONTROL_SELLER_FIELDS = "id,shop_name,slug,logo,active,status"
STORE_CONTROL_PRODUCT_FIELDS = "seller_id,extra_fields"
STORE_MERCHANDISING_FIELDS = "seller_id,is_visible,is_featured,position,version"


class StoreMerchandisingError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


def public_product_is_published(row) -> bool:
    """Canonical legacy-compatible publication rule used by buyer/control reads."""
    if not isinstance(row, dict):
        return False
    extra = row.get("extra_fields")
    if not isinstance(extra, dict):
        extra = {}
    return extra.get("is_published") is not False


def _normalize_seller_id(value) -> int:
    if isinstance(value, bool):
        raise StoreMerchandisingError(400, "Invalid seller_id")
    if isinstance(value, int):
        normalized = value
    elif isinstance(value, str) and value.strip().isdigit():
        normalized = int(value.strip())
    else:
        raise StoreMerchandisingError(400, "Invalid seller_id")
    if normalized <= 0 or normalized > 9_223_372_036_854_775_807:
        raise StoreMerchandisingError(400, "Invalid seller_id")
    return normalized


def _normalize_int(value, field_name: str, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        raise StoreMerchandisingError(400, f"Invalid {field_name}")
    try:
        normalized = int(value)
    except (TypeError, ValueError) as error:
        raise StoreMerchandisingError(400, f"Invalid {field_name}") from error
    if isinstance(value, float) and value != normalized:
        raise StoreMerchandisingError(400, f"Invalid {field_name}")
    if normalized < minimum or normalized > maximum:
        raise StoreMerchandisingError(400, f"Invalid {field_name}")
    return normalized


def _public_row(row: dict[str, Any]) -> dict[str, Any] | None:
    try:
        seller_id = _normalize_seller_id(row.get("seller_id"))
    except StoreMerchandisingError:
        return None
    visible = row.get("is_visible")
    featured = row.get("is_featured")
    position = row.get("position")
    if not isinstance(visible, bool) or not isinstance(featured, bool):
        return None
    if isinstance(position, bool) or not isinstance(position, int):
        return None
    if not STORE_POSITION_MIN <= position <= STORE_POSITION_MAX:
        return None
    if featured and not visible:
        return None
    return {
        "seller_id": seller_id,
        "visible": visible,
        "featured": featured,
        "position": position,
    }


def _control_row(row: dict[str, Any]) -> dict[str, Any] | None:
    public = _public_row(row)
    version = row.get("version")
    if not public or isinstance(version, bool) or not isinstance(version, int) or version < 1:
        return None
    return {
        "seller_id": public["seller_id"],
        "is_visible": public["visible"],
        "is_featured": public["featured"],
        "position": public["position"],
        "version": version,
    }


def _default_control(seller_id: int) -> dict[str, Any]:
    return {
        "seller_id": seller_id,
        "is_visible": True,
        "is_featured": False,
        "position": 1000,
        "version": 0,
    }


def public_store_merchandising_map_sync(client, seller_ids) -> dict[str, dict[str, Any]]:
    normalized_ids = []
    seen = set()
    for raw_id in seller_ids or []:
        try:
            seller_id = _normalize_seller_id(raw_id)
        except StoreMerchandisingError:
            continue
        if seller_id not in seen:
            normalized_ids.append(seller_id)
            seen.add(seller_id)
    result = {
        str(seller_id): dict(DEFAULT_STORE_MERCHANDISING)
        for seller_id in normalized_ids
    }
    if not normalized_ids:
        return result
    response = (
        client.table("store_merchandising")
        .select("seller_id,is_visible,is_featured,position")
        .in_("seller_id", normalized_ids)
        .execute()
    )
    for raw_row in response.data or []:
        if not isinstance(raw_row, dict):
            continue
        row = _public_row(raw_row)
        if not row or row["seller_id"] not in seen:
            continue
        result[str(row["seller_id"])] = {
            "visible": row["visible"],
            "featured": row["featured"],
            "position": row["position"],
        }
    return result


def _control_merchandising_map_sync(client, seller_ids) -> dict[int, dict[str, Any]]:
    normalized_ids = []
    seen = set()
    for raw_id in seller_ids or []:
        try:
            seller_id = _normalize_seller_id(raw_id)
        except StoreMerchandisingError:
            continue
        if seller_id not in seen:
            normalized_ids.append(seller_id)
            seen.add(seller_id)
    result = {seller_id: _default_control(seller_id) for seller_id in normalized_ids}
    if not normalized_ids:
        return result
    response = (
        client.table("store_merchandising")
        .select(STORE_MERCHANDISING_FIELDS)
        .in_("seller_id", normalized_ids)
        .execute()
    )
    for raw_row in response.data or []:
        if not isinstance(raw_row, dict):
            continue
        row = _control_row(raw_row)
        if row and row["seller_id"] in seen:
            result[row["seller_id"]] = row
    return result


def list_store_controls_sync(client) -> dict[str, list[dict[str, Any]]]:
    sellers_response = (
        client.table("sellers")
        .select(STORE_CONTROL_SELLER_FIELDS)
        .eq("active", True)
        .eq("status", "active")
        .order("shop_name")
        .execute()
    )
    sellers = [
        row for row in (sellers_response.data or [])
        if isinstance(row, dict)
        and row.get("active") is True
        and str(row.get("status") or "").strip().lower() == "active"
        and row.get("id") is not None
    ]
    seller_ids = []
    clean_sellers = []
    for seller in sellers:
        try:
            seller_id = _normalize_seller_id(seller.get("id"))
        except StoreMerchandisingError:
            continue
        seller_ids.append(seller_id)
        clean_sellers.append((seller_id, seller))

    product_counts = {seller_id: 0 for seller_id in seller_ids}
    if seller_ids:
        products_response = (
            client.table("products")
            .select(STORE_CONTROL_PRODUCT_FIELDS)
            .in_("seller_id", seller_ids)
            .execute()
        )
        for product in products_response.data or []:
            if not public_product_is_published(product):
                continue
            try:
                seller_id = _normalize_seller_id(product.get("seller_id"))
            except (AttributeError, StoreMerchandisingError):
                continue
            if seller_id in product_counts:
                product_counts[seller_id] += 1

    merchandising = _control_merchandising_map_sync(client, seller_ids)
    stores = []
    for seller_id, seller in clean_sellers:
        control = merchandising.get(seller_id, _default_control(seller_id))
        stores.append({
            "seller_id": seller_id,
            "shop_name": str(seller.get("shop_name") or "").strip(),
            "slug": str(seller.get("slug") or "").strip(),
            "logo": str(seller.get("logo") or "").strip() or None,
            "product_count": product_counts.get(seller_id, 0),
            "merchandising": {
                "is_visible": control["is_visible"],
                "is_featured": control["is_featured"],
                "position": control["position"],
                "version": control["version"],
            },
        })
    stores.sort(key=lambda item: (item["shop_name"].casefold(), item["seller_id"]))
    return {"stores": stores}


def _saved_control_payload(seller_id: int, visible: bool, featured: bool, position: int, version: int):
    return {
        "seller_id": seller_id,
        "is_visible": visible,
        "is_featured": featured,
        "position": position,
        "version": version,
    }


def save_store_merchandising_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    seller_id = _normalize_seller_id(data.get("seller_id"))
    seller_response = (
        client.table("sellers")
        .select("id")
        .eq("id", seller_id)
        .limit(1)
        .execute()
    )
    if not seller_response.data:
        raise StoreMerchandisingError(404, "Seller not found")

    visible = data.get("is_visible")
    featured = data.get("is_featured")
    if not isinstance(visible, bool):
        raise StoreMerchandisingError(400, "Invalid is_visible")
    if not isinstance(featured, bool):
        raise StoreMerchandisingError(400, "Invalid is_featured")
    position = _normalize_int(
        data.get("position"),
        "position",
        minimum=STORE_POSITION_MIN,
        maximum=STORE_POSITION_MAX,
    )
    expected_version = _normalize_int(
        data.get("expected_version"),
        "expected_version",
        minimum=0,
        maximum=2_147_483_647,
    )
    if featured and not visible:
        raise StoreMerchandisingError(400, "Featured store must be visible")

    current_response = (
        client.table("store_merchandising")
        .select(STORE_MERCHANDISING_FIELDS)
        .eq("seller_id", seller_id)
        .limit(1)
        .execute()
    )
    current_raw = current_response.data[0] if current_response.data else None
    current = _control_row(current_raw) if isinstance(current_raw, dict) else None
    if current_raw is not None and current is None:
        raise StoreMerchandisingError(500, "Invalid merchandising state")

    if current is None:
        if expected_version != 0:
            raise StoreMerchandisingError(
                409,
                "Store settings changed on another device",
                code="VERSION_CONFLICT",
            )
        baseline = _default_control(seller_id)
    else:
        if expected_version != current["version"]:
            raise StoreMerchandisingError(
                409,
                "Store settings changed on another device",
                code="VERSION_CONFLICT",
            )
        baseline = current

    candidate = {
        "is_visible": visible,
        "is_featured": featured,
        "position": position,
    }
    changed_fields = [
        field for field in ("is_visible", "is_featured", "position")
        if baseline.get(field) != candidate[field]
    ]
    if not changed_fields:
        return {
            "unchanged": True,
            "store": _saved_control_payload(
                seller_id,
                baseline["is_visible"],
                baseline["is_featured"],
                baseline["position"],
                baseline["version"],
            ),
        }

    actor = str(actor_telegram_id or "").strip()
    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=actor,
        actor_role="superadmin",
        action="store_merchandising.update",
        entity_type="store_merchandising",
        entity_id=seller_id,
        seller_id=seller_id,
        outcome="requested",
        metadata={"changed_fields": changed_fields},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise StoreMerchandisingError(
            503,
            "Журнал безопасности временно недоступен. Повторите позже.",
            code="AUDIT_UNAVAILABLE",
        )

    if current is None:
        next_version = 1
        insert_payload = {
            "seller_id": seller_id,
            **candidate,
            "version": next_version,
            "created_by_telegram_id": actor,
            "updated_by_telegram_id": actor,
        }
        try:
            saved_response = client.table("store_merchandising").insert(insert_payload).execute()
            saved = saved_response.data[0] if saved_response.data else None
        except Exception:
            retry = (
                client.table("store_merchandising")
                .select("seller_id,version")
                .eq("seller_id", seller_id)
                .limit(1)
                .execute()
            )
            append_audit_event_sync(
                client,
                actor_telegram_id=actor,
                actor_role="superadmin",
                action="store_merchandising.update",
                entity_type="store_merchandising",
                entity_id=seller_id,
                seller_id=seller_id,
                outcome="failure",
                request_id=audit_request_id,
                metadata={"changed_fields": changed_fields},
                client_address=client_address,
                required=False,
            )
            if retry.data:
                raise StoreMerchandisingError(
                    409,
                    "Store settings changed on another device",
                    code="VERSION_CONFLICT",
                )
            raise
        if not saved:
            raise RuntimeError("Store merchandising insert returned no row")
    else:
        next_version = current["version"] + 1
        update_payload = {
            **candidate,
            "version": next_version,
            "updated_by_telegram_id": actor,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        saved_response = (
            client.table("store_merchandising")
            .update(update_payload)
            .eq("seller_id", seller_id)
            .eq("version", expected_version)
            .execute()
        )
        saved = saved_response.data[0] if saved_response.data else None
        if not saved:
            append_audit_event_sync(
                client,
                actor_telegram_id=actor,
                actor_role="superadmin",
                action="store_merchandising.update",
                entity_type="store_merchandising",
                entity_id=seller_id,
                seller_id=seller_id,
                outcome="failure",
                request_id=audit_request_id,
                metadata={"changed_fields": changed_fields},
                client_address=client_address,
                required=False,
            )
            raise StoreMerchandisingError(
                409,
                "Store settings changed on another device",
                code="VERSION_CONFLICT",
            )

    append_audit_event_sync(
        client,
        actor_telegram_id=actor,
        actor_role="superadmin",
        action="store_merchandising.update",
        entity_type="store_merchandising",
        entity_id=seller_id,
        seller_id=seller_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={"changed_fields": changed_fields},
        client_address=client_address,
        required=False,
    )
    return {
        "unchanged": False,
        "store": _saved_control_payload(
            seller_id,
            visible,
            featured,
            position,
            next_version,
        ),
    }
