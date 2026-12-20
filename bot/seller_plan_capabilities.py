"""Canonical seller plan capabilities and effective-entitlement helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


PLAN_FREE = "free"
PLAN_START = "basic"
PLAN_GROWTH = "pro"
PLAN_LEGACY_VIP = "vip"


@dataclass(frozen=True)
class SellerPlanCapability:
    key: str
    public_name: str
    product_limit: int | None
    ai_description: bool
    public: bool
    features: tuple[str, ...]

    @property
    def effective_product_limit(self) -> int | None:
        return None if self.product_limit is None else int(self.product_limit)

    def as_public_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.public_name,
            "product_limit": self.product_limit,
            "unlimited_products": self.product_limit is None,
            "ai_description": self.ai_description,
            "features": list(self.features),
        }


_CORE_FEATURES = (
    "Размеры, цвета, варианты SKU и точные остатки",
    "Управление заказами и статусами",
    "Доставка и самовывоз",
    "Базовая аналитика магазина",
    "Публичная витрина и ссылка на магазин",
    "0% комиссии DZ с продаж на текущих тарифах",
)

SELLER_PLAN_CAPABILITIES = {
    PLAN_FREE: SellerPlanCapability(
        key=PLAN_FREE,
        public_name="Free",
        product_limit=5,
        ai_description=False,
        public=True,
        features=("До 5 активных товаров",) + _CORE_FEATURES,
    ),
    PLAN_START: SellerPlanCapability(
        key=PLAN_START,
        public_name="Start",
        product_limit=30,
        ai_description=False,
        public=True,
        features=("До 30 активных товаров",) + _CORE_FEATURES,
    ),
    PLAN_GROWTH: SellerPlanCapability(
        key=PLAN_GROWTH,
        public_name="Growth",
        product_limit=None,
        ai_description=True,
        public=True,
        features=(
            "Без лимита активных товаров по тарифу",
            *_CORE_FEATURES,
            "AI-помощник для подготовки описаний товаров",
        ),
    ),
    PLAN_LEGACY_VIP: SellerPlanCapability(
        key=PLAN_LEGACY_VIP,
        public_name="Legacy VIP",
        product_limit=None,
        ai_description=True,
        public=False,
        features=(),
    ),
}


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


def get_seller_plan_capability(plan: str | None) -> SellerPlanCapability:
    normalized = str(plan or PLAN_FREE).strip().lower()
    return SELLER_PLAN_CAPABILITIES.get(
        normalized,
        SELLER_PLAN_CAPABILITIES[PLAN_FREE],
    )


def seller_effective_plan(
    seller: dict[str, Any] | None,
    *,
    now: datetime | None = None,
) -> str:
    plan = str((seller or {}).get("plan") or PLAN_FREE).strip().lower()
    if plan not in SELLER_PLAN_CAPABILITIES:
        return PLAN_FREE
    if plan == PLAN_FREE:
        return PLAN_FREE

    expires_at = _parse_utc_datetime((seller or {}).get("plan_expires_at"))
    anchor = now if now is not None else datetime.now(timezone.utc)
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=timezone.utc)
    if expires_at and expires_at <= anchor.astimezone(timezone.utc):
        return PLAN_FREE
    return plan


def seller_effective_capability(
    seller: dict[str, Any] | None,
    *,
    now: datetime | None = None,
) -> SellerPlanCapability:
    return get_seller_plan_capability(seller_effective_plan(seller, now=now))


def seller_product_limit(seller: dict[str, Any] | None) -> int | None:
    return seller_effective_capability(seller).effective_product_limit


def seller_ai_enabled(seller: dict[str, Any] | None, *, now: datetime | None = None) -> bool:
    return seller_effective_capability(seller, now=now).ai_description


def public_seller_plan_catalog() -> list[dict[str, Any]]:
    return [
        SELLER_PLAN_CAPABILITIES[key].as_public_dict()
        for key in (PLAN_FREE, PLAN_START, PLAN_GROWTH)
    ]


def decorate_seller_entitlement(
    seller: dict[str, Any] | None,
    *,
    now: datetime | None = None,
    entitlement: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not seller:
        return seller

    result = dict(seller)
    raw_plan = str(result.get("plan") or PLAN_FREE).strip().lower()
    fallback_plan = seller_effective_plan(result, now=now)
    capability = get_seller_plan_capability(fallback_plan)

    attached = result.pop("__entitlement", None)
    server = entitlement if isinstance(entitlement, dict) else (
        attached if isinstance(attached, dict) else {}
    )
    free_mode = bool(server.get("free_mode", False))
    effective_plan = str(server.get("effective_plan") or fallback_plan).strip().lower()
    if effective_plan not in SELLER_PLAN_CAPABILITIES:
        effective_plan = fallback_plan
    if free_mode:
        product_limit = server["product_limit"] if "product_limit" in server else None
        if product_limit is not None:
            try:
                product_limit = max(0, int(product_limit))
            except (TypeError, ValueError):
                product_limit = None
        ai_enabled = bool(server.get("ai_enabled", True))
        ai_daily_limit = server.get("ai_daily_limit")
        plan_name = "Бесплатный режим"
    else:
        product_limit = (
            server["product_limit"]
            if "product_limit" in server
            else capability.product_limit
        )
        if product_limit is not None:
            try:
                product_limit = max(0, int(product_limit))
            except (TypeError, ValueError):
                product_limit = capability.product_limit
        ai_enabled = bool(server.get("ai_enabled", capability.ai_description))
        ai_daily_limit = server.get("ai_daily_limit")
        plan_name = get_seller_plan_capability(effective_plan).public_name

    result["free_mode"] = free_mode
    result["effective_plan"] = effective_plan
    result["effective_plan_name"] = plan_name
    result["effective_plan_expired"] = (
        not free_mode
        and raw_plan != PLAN_FREE
        and effective_plan == PLAN_FREE
    )
    result["effective_product_limit"] = product_limit
    result["unlimited_products"] = product_limit is None
    result["effective_ai_enabled"] = ai_enabled
    result["effective_ai_daily_limit"] = ai_daily_limit
    result["plan_catalog"] = public_seller_plan_catalog()
    for entry in result["plan_catalog"]:
        entry["free_mode"] = free_mode
        if free_mode:
            entry["product_limit"] = None
            entry["unlimited_products"] = True
    return result
