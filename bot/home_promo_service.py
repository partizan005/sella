"""Server-authoritative DZ Home promo configuration by audience.

The Home discount percentage is never stored or accepted from the browser.
Only presentation/rule settings live here; the buyer runtime derives the
maximum real discount from current product prices for the active audience.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync


HOME_AUDIENCES = ("men", "women", "kids", "all")
PROMO_ID_BY_AUDIENCE = {
    "men": "discounts:men",
    "women": "discounts:women",
    "kids": "discounts:kids",
    "all": "discounts:all",
}
HOME_PROMO_FIELDS = (
    "id,audience,is_enabled,eyebrow,headline_prefix,subtitle,cta_label,"
    "min_discount_percent,min_product_count,product_limit,starts_at,ends_at,"
    "version,created_by_telegram_id,updated_by_telegram_id,created_at,updated_at"
)
DEFAULT_HOME_PROMO = {
    "is_enabled": True,
    "eyebrow": "Выгодно сейчас",
    "headline_prefix": "Скидки до",
    "subtitle": "На товары со сниженной ценой",
    "cta_label": "Смотреть",
    "min_discount_percent": 1,
    "min_product_count": 2,
    "product_limit": 8,
    "starts_at": None,
    "ends_at": None,
    "version": 1,
}


class HomePromoError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


def normalize_home_audience(value) -> str:
    normalized = str(value or "").strip().lower()
    if normalized not in HOME_AUDIENCES:
        raise HomePromoError(400, "Invalid audience")
    return normalized


def promo_id_for_audience(audience) -> str:
    return PROMO_ID_BY_AUDIENCE[normalize_home_audience(audience)]


def _default_row(audience: str) -> dict[str, Any]:
    normalized = normalize_home_audience(audience)
    return {
        "id": PROMO_ID_BY_AUDIENCE[normalized],
        "audience": normalized,
        **DEFAULT_HOME_PROMO,
    }


def _clean_text(value, *, maximum: int, minimum: int = 0) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < minimum or len(cleaned) > maximum:
        raise HomePromoError(400, "Invalid text length")
    return cleaned


def _normalize_bool(value, name: str) -> bool:
    if not isinstance(value, bool):
        raise HomePromoError(400, f"Invalid {name}")
    return value


def _normalize_int(value, *, minimum: int, maximum: int, name: str) -> int:
    if isinstance(value, bool):
        raise HomePromoError(400, f"Invalid {name}")
    try:
        normalized = int(value)
    except (TypeError, ValueError) as error:
        raise HomePromoError(400, f"Invalid {name}") from error
    if normalized < minimum or normalized > maximum:
        raise HomePromoError(400, f"Invalid {name}")
    return normalized


def _parse_datetime(value) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise HomePromoError(400, "Invalid campaign time") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _normalize_optional_datetime(value) -> str | None:
    parsed = _parse_datetime(value)
    return parsed.isoformat() if parsed else None


def _public_payload(row: dict[str, Any], *, fallback: bool) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    audience = str(row.get("audience") or "all").strip().lower()
    if audience not in HOME_AUDIENCES:
        audience = "all"
    starts_at = _parse_datetime(row.get("starts_at"))
    ends_at = _parse_datetime(row.get("ends_at"))
    enabled = row.get("is_enabled") is True
    if starts_at and starts_at > now:
        enabled = False
    if ends_at and ends_at <= now:
        enabled = False
    return {
        "audience": audience,
        "enabled": enabled,
        "eyebrow": str(row.get("eyebrow") or ""),
        "headline_prefix": str(row.get("headline_prefix") or "Скидки до"),
        "subtitle": str(row.get("subtitle") or ""),
        "cta_label": str(row.get("cta_label") or "Смотреть"),
        "min_discount_percent": int(row.get("min_discount_percent") or 1),
        "min_product_count": int(row.get("min_product_count") or 2),
        "product_limit": int(row.get("product_limit") or 8),
        "fallback": bool(fallback),
    }


def _control_payload(row: dict[str, Any]) -> dict[str, Any]:
    public = _public_payload(row, fallback=False)
    audience = public["audience"]
    return {
        "id": str(row.get("id") or PROMO_ID_BY_AUDIENCE[audience]),
        "audience": audience,
        "is_enabled": row.get("is_enabled") is True,
        "active_now": public["enabled"],
        "eyebrow": public["eyebrow"],
        "headline_prefix": public["headline_prefix"],
        "subtitle": public["subtitle"],
        "cta_label": public["cta_label"],
        "min_discount_percent": public["min_discount_percent"],
        "min_product_count": public["min_product_count"],
        "product_limit": public["product_limit"],
        "starts_at": _normalize_optional_datetime(row.get("starts_at")),
        "ends_at": _normalize_optional_datetime(row.get("ends_at")),
        "version": int(row.get("version") or 1),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def public_home_promos_sync(client) -> dict[str, dict[str, Any]]:
    try:
        result = client.table("home_promo_settings").select(HOME_PROMO_FIELDS).execute()
        rows = [row for row in (result.data or []) if isinstance(row, dict)]
        payload: dict[str, dict[str, Any]] = {}
        for row in rows:
            audience = str(row.get("audience") or "").strip().lower()
            if audience in HOME_AUDIENCES and audience not in payload:
                payload[audience] = _public_payload(row, fallback=False)
        if "all" not in payload:
            payload["all"] = _public_payload(_default_row("all"), fallback=True)
        return payload
    except Exception as error:
        print(f"[home_promo_public] fallback: {type(error).__name__}", flush=True)
        return {"all": _public_payload(_default_row("all"), fallback=True)}


def public_home_promo_sync(client, audience: str = "all") -> dict[str, Any]:
    normalized = normalize_home_audience(audience)
    promos = public_home_promos_sync(client)
    return promos.get(normalized) or promos["all"]


def control_home_promos_sync(client) -> list[dict[str, Any]]:
    try:
        result = client.table("home_promo_settings").select(HOME_PROMO_FIELDS).execute()
        rows = [row for row in (result.data or []) if isinstance(row, dict)]
        by_audience = {
            str(row.get("audience") or "").strip().lower(): row
            for row in rows
            if str(row.get("audience") or "").strip().lower() in HOME_AUDIENCES
        }
        return [
            _control_payload(by_audience[audience])
            for audience in HOME_AUDIENCES
            if audience in by_audience
        ]
    except Exception as error:
        print(f"[home_promo_control] unavailable: {type(error).__name__}", flush=True)
        return []


def control_home_promo_sync(client, audience: str = "all") -> dict[str, Any] | None:
    normalized = normalize_home_audience(audience)
    rows = control_home_promos_sync(client)
    by_audience = {row["audience"]: row for row in rows}
    return by_audience.get(normalized) or by_audience.get("all")


def save_home_promo_sync(
    client,
    actor_telegram_id: str,
    data: dict[str, Any],
    client_address: str | None,
) -> dict[str, Any]:
    promo_id = str(data.get("id") or PROMO_ID_BY_AUDIENCE["all"]).strip()
    if promo_id not in PROMO_ID_BY_AUDIENCE.values():
        raise HomePromoError(400, "Invalid promo id")

    try:
        expected_version = int(data.get("expected_version"))
    except (TypeError, ValueError) as error:
        raise HomePromoError(400, "Invalid version") from error
    if expected_version < 1:
        raise HomePromoError(400, "Invalid version")

    current_result = (
        client.table("home_promo_settings")
        .select(HOME_PROMO_FIELDS)
        .eq("id", promo_id)
        .limit(1)
        .execute()
    )
    current = current_result.data[0] if current_result.data else None
    if not isinstance(current, dict):
        raise HomePromoError(404, "Home promo settings not found")

    audience = normalize_home_audience(current.get("audience"))
    requested_audience = data.get("audience")
    if requested_audience not in (None, "") and normalize_home_audience(requested_audience) != audience:
        raise HomePromoError(400, "Audience is immutable", code="AUDIENCE_IMMUTABLE")

    if int(current.get("version") or 1) != expected_version:
        raise HomePromoError(
            409,
            "Promo settings changed on another device",
            code="VERSION_CONFLICT",
        )

    starts_at = _normalize_optional_datetime(data.get("starts_at"))
    ends_at = _normalize_optional_datetime(data.get("ends_at"))
    starts_dt = _parse_datetime(starts_at)
    ends_dt = _parse_datetime(ends_at)
    if starts_dt and ends_dt and ends_dt <= starts_dt:
        raise HomePromoError(400, "Campaign end must be later than start")

    candidate = {
        "is_enabled": _normalize_bool(data.get("is_enabled"), "is_enabled"),
        "eyebrow": _clean_text(data.get("eyebrow"), maximum=80),
        "headline_prefix": _clean_text(data.get("headline_prefix"), maximum=80, minimum=1),
        "subtitle": _clean_text(data.get("subtitle"), maximum=220),
        "cta_label": _clean_text(data.get("cta_label") or "Смотреть", maximum=40, minimum=1),
        "min_discount_percent": _normalize_int(
            data.get("min_discount_percent"), minimum=1, maximum=99, name="min_discount_percent"
        ),
        "min_product_count": _normalize_int(
            data.get("min_product_count"), minimum=1, maximum=50, name="min_product_count"
        ),
        "product_limit": _normalize_int(
            data.get("product_limit"), minimum=1, maximum=20, name="product_limit"
        ),
        "starts_at": starts_at,
        "ends_at": ends_at,
    }
    normalized_current = {
        **current,
        "starts_at": _normalize_optional_datetime(current.get("starts_at")),
        "ends_at": _normalize_optional_datetime(current.get("ends_at")),
    }
    changed_fields = [
        field for field, value in candidate.items()
        if normalized_current.get(field) != value
    ]
    if not changed_fields:
        return {"unchanged": True, "promo": _control_payload(current)}

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action="home_promo.update",
        entity_type="home_promo",
        entity_id=promo_id,
        outcome="requested",
        metadata={"audience": audience, "changed_fields": changed_fields},
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise HomePromoError(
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
        client.table("home_promo_settings")
        .update(update_payload)
        .eq("id", promo_id)
        .eq("version", expected_version)
        .execute()
    )
    saved = update_result.data[0] if update_result.data else None
    if not isinstance(saved, dict):
        append_audit_event_sync(
            client,
            actor_telegram_id=str(actor_telegram_id),
            actor_role="superadmin",
            action="home_promo.update",
            entity_type="home_promo",
            entity_id=promo_id,
            outcome="failure",
            request_id=audit_request_id,
            metadata={"audience": audience, "error_code": "VERSION_CONFLICT"},
            client_address=client_address,
            required=False,
        )
        raise HomePromoError(
            409,
            "Promo settings changed on another device",
            code="VERSION_CONFLICT",
        )

    append_audit_event_sync(
        client,
        actor_telegram_id=str(actor_telegram_id),
        actor_role="superadmin",
        action="home_promo.update",
        entity_type="home_promo",
        entity_id=promo_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={
            "audience": audience,
            "changed_fields": changed_fields,
            "version": expected_version + 1,
        },
        client_address=client_address,
        required=False,
    )

    confirmed = (
        client.table("home_promo_settings")
        .select(HOME_PROMO_FIELDS)
        .eq("id", promo_id)
        .limit(1)
        .execute()
    )
    row = confirmed.data[0] if confirmed.data else saved
    return {"unchanged": False, "promo": _control_payload(row)}
