#!/usr/bin/env python3
"""Regression gate for P3.6D Seller payment-method UX separation."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELECTOR_PATH = ROOT / "bot/dz_seller_payment_selector.py"
PLANS_PATH = ROOT / "bot/dz_seller_plans.py"

selector = SELECTOR_PATH.read_text(encoding="utf-8")
plans = PLANS_PATH.read_text(encoding="utf-8")
ast.parse(selector, filename=str(SELECTOR_PATH))
ast.parse(plans, filename=str(PLANS_PATH))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"P3.6D regression: {message}")


# Presentation must clearly identify two independent payment methods.
for marker in (
    "Способ 1 · Telegram Stars",
    "Способ 2 · Platega",
    "Это два разных способа оплаты одного и того же тарифа",
    "Доступ одинаковый:",
    'f"Оплатить Stars · {offer.stars_label}"',
    'f"Оплатить через Platega · {offer.price_label}"',
):
    require(marker in selector, f"payment-method separation marker missing: {marker!r}")

# Routing remains provider-specific and server-owned.
require(
    'callback_data=f"dzs_stars_{offer.key}"' in selector,
    "Stars callback route changed",
)
require(
    'callback_data=f"dzs_provider_{offer.key}"' in selector,
    "Platega callback route changed",
)
require("offer.stars_label" in selector, "Stars price no longer comes from plan authority")
require("offer.price_label" in selector, "RUB price no longer comes from plan authority")

# Selector must not become a second price authority.
for forbidden in ("9000", "18500", "9900", "19990", "Decimal("):
    require(forbidden not in selector, f"hardcoded commercial authority leaked into selector: {forbidden}")

# Provider credentials remain backend-only and never enter presentation code.
for forbidden in (
    "PLATEGA_SECRET",
    "PLATEGA_MERCHANT_ID",
    "X-Secret",
    "X-MerchantId",
    "SUPABASE_SERVICE_ROLE_KEY",
):
    require(forbidden not in selector, f"secret/provider credential leaked into selector: {forbidden}")

# Canonical plan authority remains unchanged by this UX-only stage.
for marker in (
    'price_rub=Decimal("9900.00")',
    'price_rub=Decimal("19990.00")',
    "stars_price=9000",
    "stars_price=18500",
    "access_days=30",
):
    require(marker in plans, f"commercial contract changed during UX stage: {marker!r}")

print(
    "P3.6D_PAYMENT_METHOD_UX_OK: Telegram Stars and Platega are presented as "
    "separate payment methods for the same 30-day tariff, provider callbacks stay "
    "isolated, prices remain server-authoritative, and no credentials reach UI code."
)
