"""Authoritative DZ Seller subscription catalog for trusted backend flows."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


PLAN_BUSINESS = "business"
PLAN_PRO = "pro"
SELLER_SUBSCRIPTION_TERMS_VERSION = "2026-08-26-v5"


@dataclass(frozen=True)
class SellerPlanOffer:
    key: str
    title: str
    internal_plan: str
    price_rub: Decimal
    price_label: str
    stars_price: int
    stars_label: str
    access_days: int
    billing_period: str = "monthly"
    currency: str = "RUB"
    stars_currency: str = "XTR"


SELLER_PLAN_OFFERS = {
    PLAN_BUSINESS: SellerPlanOffer(
        key=PLAN_BUSINESS,
        title="Business",
        internal_plan="basic",
        price_rub=Decimal("9900.00"),
        price_label="9 900 ₽",
        stars_price=9000,
        stars_label="9 000 ⭐",
        access_days=30,
    ),
    PLAN_PRO: SellerPlanOffer(
        key=PLAN_PRO,
        title="Pro",
        internal_plan="pro",
        price_rub=Decimal("19990.00"),
        price_label="19 990 ₽",
        stars_price=18500,
        stars_label="18 500 ⭐",
        access_days=30,
    ),
}


def get_seller_plan_offer(plan_key: str) -> SellerPlanOffer:
    normalized = str(plan_key or "").strip().lower()
    offer = SELLER_PLAN_OFFERS.get(normalized)
    if offer is None:
        raise ValueError("Unsupported DZ Seller plan")
    return offer
