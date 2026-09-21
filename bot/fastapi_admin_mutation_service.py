"""Framework-neutral superadmin seller mutations for DZ FastAPI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from bot.audit_log_service import append_audit_event_sync


SELLER_ACTIONS = frozenset({"approve", "reject", "block", "unblock", "delete", "change_plan"})
SELLER_PLANS = frozenset({"free", "basic", "pro", "vip"})
FREE_PRODUCT_LIMIT = 5
DEFAULT_ADMIN_PLAN_ACCESS_DAYS = 365
MIN_ADMIN_PLAN_ACCESS_DAYS = 1
MAX_ADMIN_PLAN_ACCESS_DAYS = 3660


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


def hide_products_over_limit_sync(client, seller_id, limit: int = FREE_PRODUCT_LIMIT) -> int:
    """Hide published products beyond the newest plan allowance without deleting rows."""
    try:
        result = (
            client.table("products")
            .select("id,extra_fields,created_at")
            .eq("seller_id", seller_id)
            .order("created_at", desc=True)
            .execute()
        )
        published_seen = 0
        hidden_count = 0
        for product in result.data or []:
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


def seller_action_sync(
    client,
    admin_telegram_id: str,
    action: str,
    target_telegram_id: str,
    plan,
    client_address: str | None,
    access_days=None,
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
            "plan": plan,
            "access_days": access_days,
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

    hidden_products = 0
    applied_access_days = None
    sellers = client.table("sellers")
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
        normalized_plan = str(plan or "").strip().lower()
        if normalized_plan not in SELLER_PLANS:
            raise AdminMutationError(400, "Invalid plan")
        update_data: dict[str, Any] = {"plan": normalized_plan, "active": True}
        if normalized_plan in {"basic", "pro", "vip"}:
            applied_access_days = _normalize_plan_access_days(access_days)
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
            hidden_products = hide_products_over_limit_sync(client, seller_id, FREE_PRODUCT_LIMIT)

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
            "plan": plan,
            "access_days": applied_access_days,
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
