"""Framework-neutral superadmin seller mutations for DZ FastAPI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync
from bot.seller_plan_capabilities import get_seller_plan_capability


SELLER_ACTIONS = frozenset({"approve", "reject", "block", "unblock", "delete", "change_plan"})
SELLER_PLANS = frozenset({"free", "basic", "pro", "vip"})
FREE_PRODUCT_LIMIT = get_seller_plan_capability("free").effective_product_limit
DEFAULT_ADMIN_PLAN_ACCESS_DAYS = 365
MIN_ADMIN_PLAN_ACCESS_DAYS = 1
MAX_ADMIN_PLAN_ACCESS_DAYS = 3660
PILOT10_GRANT_REASON = "pilot10"
PILOT10_MAX_SELLERS = 10
PILOT10_PLAN = "pro"
PILOT10_ACCESS_DAYS = 90


def _normalize_plan_access_days(value) -> int:
    if value in (None, ""):
        return DEFAULT_ADMIN_PLAN_ACCESS_DAYS
    try:
        days = int(value)
    except (TypeError, ValueError) as error:
        raise AdminMutationError(400, "Invalid access_days") from error
    if not MIN_ADMIN_PLAN_ACCESS_DAYS <= days <= MAX_ADMIN_PLAN_ACCESS_DAYS:
        raise AdminMutationError(400, "Invalid access_days")
    return days


def _normalize_grant_reason(value) -> str | None:
    normalized = str(value or "").strip().lower()
    if not normalized:
        return None
    if normalized != PILOT10_GRANT_REASON:
        raise AdminMutationError(400, "Invalid grant_reason")
    return normalized


class AdminMutationError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


@dataclass(frozen=True)
class SellerActionResult:
    seller_id: str
    action: str
    hidden_products: int = 0


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def hide_products_over_limit_sync(
    client,
    seller_id,
    limit: int = FREE_PRODUCT_LIMIT,
    *,
    raise_on_error: bool = False,
) -> int:
    """Hide published products beyond the newest plan allowance without deleting rows."""
    try:
        result = (
            client.table("products")
            .select("id,extra_fields,created_at,launch_protected")
            .eq("seller_id", seller_id)
            .order("created_at", desc=True)
            .execute()
        )
        published_seen = 0
        hidden_count = 0
        for product in result.data or []:
            if product.get("launch_protected") is True:
                continue
            extra = product.get("extra_fields")
            if not isinstance(extra, dict):
                extra = {}
            if extra.get("is_published") is False:
                continue
            published_seen += 1
            if published_seen <= int(limit):
                continue
            (
                client.table("products")
                .update({"extra_fields": {**extra, "is_published": False}})
                .eq("id", product["id"])
                .eq("seller_id", seller_id)
                .execute()
            )
            hidden_count += 1
        return hidden_count
    except Exception as error:
        print(
            "[fastapi_seller_action] product hide failed "
            f"seller_id={seller_id} error_type={type(error).__name__}",
            flush=True,
        )
        if raise_on_error:
            raise
        return 0


def _seller_target_sync(client, telegram_id: str):
    result = (
        client.table("sellers")
        .select("id,shop_name,status,telegram_id")
        .eq("telegram_id", str(telegram_id))
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def _pilot10_active_reservations_sync(client) -> list[tuple[int, str, str]]:
    try:
        sellers_result = client.table("sellers").select("id").execute()
        existing_seller_ids = {
            str(row.get("id") or "").strip()
            for row in (sellers_result.data or [])
            if str(row.get("id") or "").strip()
        }
        result = (
            client.table("audit_logs")
            .select("id,seller_id,outcome,request_id,metadata")
            .eq("action", "seller.change_plan")
            .order("id")
            .execute()
        )
    except Exception as error:
        raise AdminMutationError(
            503,
            "Pilot-10 audit state unavailable",
            code="PILOT10_AUDIT_UNAVAILABLE",
        ) from error

    requests: dict[str, dict[str, Any]] = {}
    for row in result.data or []:
        metadata = row.get("metadata")
        if not isinstance(metadata, dict):
            continue
        if str(metadata.get("grant_reason") or "").strip().lower() != PILOT10_GRANT_REASON:
            continue
        request_id = str(row.get("request_id") or "").strip()
        seller_id = str(row.get("seller_id") or "").strip()
        if not request_id or not seller_id or seller_id not in existing_seller_ids:
            continue
        entry = requests.setdefault(
            request_id,
            {
                "first_id": int(row.get("id") or 0),
                "seller_id": seller_id,
                "outcomes": set(),
            },
        )
        entry["first_id"] = min(entry["first_id"], int(row.get("id") or 0))
        entry["outcomes"].add(str(row.get("outcome") or "").strip().lower())

    active: list[tuple[int, str, str]] = []
    for request_id, entry in requests.items():
        outcomes = entry["outcomes"]
        if "success" in outcomes or ("requested" in outcomes and "failure" not in outcomes):
            active.append((entry["first_id"], entry["seller_id"], request_id))
    active.sort(key=lambda item: (item[0], item[1], item[2]))
    return active


def _validate_pilot10_reservation_sync(
    client,
    *,
    seller_id: str,
    request_id: str,
) -> None:
    active = _pilot10_active_reservations_sync(client)
    prior_for_seller = [
        item for item in active
        if item[1] == seller_id and item[2] != request_id
    ]
    if prior_for_seller:
        raise AdminMutationError(
            409,
            "Pilot-10 already granted to this seller",
            code="PILOT10_ALREADY_GRANTED",
        )

    first_by_seller: dict[str, tuple[int, str, str]] = {}
    for item in active:
        first_by_seller.setdefault(item[1], item)
    reserved = sorted(first_by_seller.values(), key=lambda item: (item[0], item[1]))
    first_ten = {item[1] for item in reserved[:PILOT10_MAX_SELLERS]}
    if seller_id not in first_ten:
        raise AdminMutationError(
            409,
            "Pilot-10 seller limit reached",
            code="PILOT10_FULL",
        )


def seller_action_sync(
    client,
    admin_telegram_id: str,
    action: str,
    target_telegram_id: str,
    plan,
    client_address: str | None,
    access_days=None,
    grant_reason=None,
    now: datetime | None = None,
) -> SellerActionResult:
    """Execute one server-authorized seller action after a required audit record."""
    normalized_action = str(action or "").strip().lower()
    if normalized_action not in SELLER_ACTIONS:
        raise AdminMutationError(400, "Unknown action")
    target_telegram_id = str(target_telegram_id or "").strip()
    if not target_telegram_id:
        raise AdminMutationError(400, "Missing telegram_id")

    seller = _seller_target_sync(client, target_telegram_id)
    if not seller:
        raise AdminMutationError(404, "Seller not found")
    seller_id = str(seller["id"])

    normalized_plan = None
    applied_access_days = None
    normalized_grant_reason = _normalize_grant_reason(grant_reason)
    if normalized_action != "change_plan" and normalized_grant_reason:
        raise AdminMutationError(400, "grant_reason is only valid for change_plan")

    if normalized_action == "change_plan":
        normalized_plan = str(plan or "").strip().lower()
        if normalized_plan not in SELLER_PLANS:
            raise AdminMutationError(400, "Invalid plan")
        if normalized_plan in {"basic", "pro", "vip"}:
            applied_access_days = _normalize_plan_access_days(access_days)
        elif normalized_grant_reason:
            raise AdminMutationError(400, "Free plan cannot use grant_reason")

        if normalized_grant_reason == PILOT10_GRANT_REASON:
            if normalized_plan != PILOT10_PLAN or applied_access_days != PILOT10_ACCESS_DAYS:
                raise AdminMutationError(
                    400,
                    "Pilot-10 requires Growth for 90 days",
                    code="PILOT10_INVALID_GRANT",
                )

    audit_request_id = append_audit_event_sync(
        client,
        actor_telegram_id=str(admin_telegram_id),
        actor_role="superadmin",
        seller_id=seller_id,
        action=f"seller.{normalized_action}",
        entity_type="seller",
        entity_id=seller_id,
        outcome="requested",
        metadata={
            "target_status": normalized_action,
            "plan": normalized_plan if normalized_action == "change_plan" else plan,
            "access_days": applied_access_days,
            "grant_reason": normalized_grant_reason,
        },
        client_address=client_address,
        required=True,
    )
    if not audit_request_id:
        raise AdminMutationError(
            503,
            "Журнал безопасности временно недоступен. Повторите позже.",
            code="AUDIT_UNAVAILABLE",
        )

    if normalized_grant_reason == PILOT10_GRANT_REASON:
        try:
            _validate_pilot10_reservation_sync(
                client,
                seller_id=seller_id,
                request_id=audit_request_id,
            )
        except AdminMutationError as error:
            append_audit_event_sync(
                client,
                actor_telegram_id=str(admin_telegram_id),
                actor_role="superadmin",
                seller_id=seller_id,
                action=f"seller.{normalized_action}",
                entity_type="seller",
                entity_id=seller_id,
                outcome="failure",
                request_id=audit_request_id,
                metadata={
                    "plan": normalized_plan,
                    "access_days": applied_access_days,
                    "grant_reason": normalized_grant_reason,
                    "error_code": error.code,
                },
                client_address=client_address,
                required=False,
            )
            raise

    hidden_products = 0
    sellers = client.table("sellers")
    try:
        if normalized_action == "approve":
            sellers.update({"status": "active", "active": True}).eq("id", seller_id).execute()
        elif normalized_action == "reject":
            sellers.update({"status": "rejected", "active": False}).eq("id", seller_id).execute()
        elif normalized_action == "block":
            sellers.update({"status": "blocked", "active": False}).eq("id", seller_id).execute()
        elif normalized_action == "unblock":
            sellers.update({"status": "active", "active": True}).eq("id", seller_id).execute()
        elif normalized_action == "delete":
            client.table("products").delete().eq("seller_id", seller_id).execute()
            client.table("sellers").delete().eq("id", seller_id).execute()
        elif normalized_action == "change_plan":
            update_data: dict[str, Any] = {"plan": normalized_plan, "active": True}
            if normalized_plan in {"basic", "pro", "vip"}:
                anchor = now if now is not None else _utc_now()
                if anchor.tzinfo is None:
                    anchor = anchor.replace(tzinfo=timezone.utc)
                update_data["plan_expires_at"] = (
                    anchor.astimezone(timezone.utc)
                    + timedelta(days=applied_access_days)
                ).isoformat()
            else:
                update_data["plan_expires_at"] = None
    
            client.table("sellers").update(update_data).eq("id", seller_id).execute()
            if normalized_plan == "free":
                hidden_products = hide_products_over_limit_sync(
                    client,
                    seller_id,
                    FREE_PRODUCT_LIMIT,
                )
    except Exception as error:
        if normalized_grant_reason == PILOT10_GRANT_REASON:
            append_audit_event_sync(
                client,
                actor_telegram_id=str(admin_telegram_id),
                actor_role="superadmin",
                seller_id=seller_id,
                action=f"seller.{normalized_action}",
                entity_type="seller",
                entity_id=seller_id,
                outcome="failure",
                request_id=audit_request_id,
                metadata={
                    "plan": normalized_plan,
                    "access_days": applied_access_days,
                    "grant_reason": normalized_grant_reason,
                    "error_code": type(error).__name__,
                },
                client_address=client_address,
                required=False,
            )
        raise

    append_audit_event_sync(
        client,
        actor_telegram_id=str(admin_telegram_id),
        actor_role="superadmin",
        seller_id=seller_id,
        action=f"seller.{normalized_action}",
        entity_type="seller",
        entity_id=seller_id,
        outcome="success",
        request_id=audit_request_id,
        metadata={
            "plan": normalized_plan if normalized_action == "change_plan" else plan,
            "access_days": applied_access_days,
            "grant_reason": normalized_grant_reason,
            "hidden_products": hidden_products,
        },
        client_address=client_address,
        required=False,
    )
    return SellerActionResult(
        seller_id=seller_id,
        action=normalized_action,
        hidden_products=hidden_products,
    )


def set_seller_free_mode_sync(
    client,
    admin_telegram_id: str,
    enabled,
    reason=None,
    ai_daily_limit=None,
    ai_daily_global_limit=None,
) -> dict[str, Any]:
    """Enable or disable the temporary DZ seller free mode via the audited SQL RPC."""
    actor = str(admin_telegram_id or "").strip()
    if not actor.isdigit():
        raise AdminMutationError(400, "Invalid admin id")
    if not isinstance(enabled, bool):
        raise AdminMutationError(400, "enabled must be boolean")
    normalized_reason = None
    if reason is not None:
        normalized_reason = str(reason).strip()
        if len(normalized_reason) > 200:
            raise AdminMutationError(400, "reason is too long")
        normalized_reason = normalized_reason or None
    params: dict[str, Any] = {
        "p_enabled": enabled,
        "p_actor_telegram_id": actor,
        "p_reason": normalized_reason,
    }
    if ai_daily_limit is not None:
        try:
            params["p_ai_daily_limit_per_seller"] = int(ai_daily_limit)
        except (TypeError, ValueError) as error:
            raise AdminMutationError(400, "Invalid ai_daily_limit") from error
    if ai_daily_global_limit is not None:
        try:
            params["p_ai_daily_global_limit"] = int(ai_daily_global_limit)
        except (TypeError, ValueError) as error:
            raise AdminMutationError(400, "Invalid ai_daily_global_limit") from error
    try:
        response = client.rpc("dz_admin_set_seller_free_mode", params).execute()
    except Exception as error:
        text = str(error)
        if "ERROR:" in text:
            code = text.split("ERROR:", 1)[1].split('"', 1)[0].split("'", 1)[0].strip()
            raise AdminMutationError(400, code or "Free mode update rejected") from error
        raise
    data = getattr(response, "data", response)
    if isinstance(data, list):
        data = data[0] if data else {}
    return data if isinstance(data, dict) else {}
