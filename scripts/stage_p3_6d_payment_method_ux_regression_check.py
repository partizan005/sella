#!/usr/bin/env python3
"""P3.6D.1 regression gate for tariff/payment-method UX separation."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SELECTOR_PATH = ROOT / "bot/dz_seller_payment_selector.py"
STARS_PATH = ROOT / "bot/dz_seller_stars_checkout.py"
PLANS_PATH = ROOT / "bot/dz_seller_plans.py"

selector = SELECTOR_PATH.read_text(encoding="utf-8")
stars = STARS_PATH.read_text(encoding="utf-8")
plans = PLANS_PATH.read_text(encoding="utf-8")

ast.parse(selector, filename=str(SELECTOR_PATH))
ast.parse(stars, filename=str(STARS_PATH))
ast.parse(plans, filename=str(PLANS_PATH))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"P3.6D.1 regression: {message}")


# Tariff selection must not imply a payment currency.
for marker in (
    'f"{business.title} \u00b7 {business.access_days} \u0434\u043d\u0435\u0439"',
    'f"{pro.title} \u00b7 {pro.access_days} \u0434\u043d\u0435\u0439"',
    'f"<b>\u0414\u043e\u0441\u0442\u0443\u043f \u043d\u0430 {offer.access_days} \u0434\u043d\u0435\u0439</b>',
    '\u0412\u044b\u0431\u0440\u0430\u0442\u044c \u0441\u043f\u043e\u0441\u043e\u0431 \u043e\u043f\u043b\u0430\u0442\u044b',
    '\u0414\u043b\u044f \u0442\u0430\u0440\u0438\u0444\u043e\u0432 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u044b \u0440\u0430\u0437\u043d\u044b\u0435 \u0441\u043f\u043e\u0441\u043e\u0431\u044b \u043e\u043f\u043b\u0430\u0442\u044b.',
):
    require(marker in stars, f"currency-neutral tariff marker missing: {marker!r}")

for forbidden in (
    'f"{business.title} \u00b7 {business.stars_label}',
    'f"{pro.title} \u00b7 {pro.stars_label}',
    'f"<b>{offer.stars_label} \u00b7 \u0434\u043e\u0441\u0442\u0443\u043f',
    '\u041e\u0444\u043e\u0440\u043c\u0438\u0442\u044c \u0434\u043e\u0441\u0442\u0443\u043f',
):
    require(
        forbidden not in stars,
        f"payment currency/action leaked before provider selection: {forbidden!r}",
    )


# Provider-choice screen must clearly separate methods.
for marker in (
    "<b>Telegram Stars</b>",
    "\u0421\u0411\u041f \u00b7 \u043a\u0430\u0440\u0442\u0430 \u00b7 \u043a\u0440\u0438\u043f\u0442\u043e\u0432\u0430\u043b\u044e\u0442\u0430",
    "Platega",
    "\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0441\u043f\u043e\u0441\u043e\u0431 \u043e\u043f\u043b\u0430\u0442\u044b.",
    "\u0414\u043e\u0441\u0442\u0443\u043f \u043f\u043e \u0442\u0430\u0440\u0438\u0444\u0443 \u043e\u0434\u0438\u043d\u0430\u043a\u043e\u0432\u044b\u0439 \u0432 \u043e\u0431\u043e\u0438\u0445 \u0432\u0430\u0440\u0438\u0430\u043d\u0442\u0430\u0445.",
    'f"<b>\u0414\u043e\u0441\u0442\u0443\u043f: {offer.access_days} \u0434\u043d\u0435\u0439</b>',
    'f"\u041e\u043f\u043b\u0430\u0442\u0438\u0442\u044c {offer.stars_label}"',
    'f"\u041e\u043f\u043b\u0430\u0442\u0438\u0442\u044c {offer.price_label}"',
):
    require(marker in selector, f"provider UX marker missing: {marker!r}")


# Provider routes stay independent.
require(
    'callback_data=f"dzs_stars_{offer.key}"' in selector,
    "Stars callback route changed",
)
require(
    'callback_data=f"dzs_provider_{offer.key}"' in selector,
    "Platega callback route changed",
)


# Prices remain backend-owned.
require(
    "offer.stars_label" in selector,
    "Stars price no longer comes from plan authority",
)
require(
    "offer.price_label" in selector,
    "RUB price no longer comes from plan authority",
)

for forbidden in ("9000", "18500", "9900", "19900", "19990", "Decimal("):
    require(
        forbidden not in selector,
        f"hardcoded price leaked into selector: {forbidden}",
    )


# No provider credentials may enter presentation code.
for forbidden in (
    "PLATEGA_SECRET",
    "PLATEGA_MERCHANT_ID",
    "X-Secret",
    "X-MerchantId",
    "SUPABASE_SERVICE_ROLE_KEY",
):
    require(
        forbidden not in selector,
        f"credential leaked into selector: {forbidden}",
    )


# PILOT-1 commercial authority is server-owned and intentionally renamed.
for marker in (
    'title="Start"',
    'price_rub=Decimal("9900.00")',
    'title="Growth"',
    'price_rub=Decimal("19900.00")',
    "stars_price=9000",
    "stars_price=18500",
    "access_days=30",
):
    require(
        marker in plans,
        f"PILOT-1 commercial contract marker missing: {marker!r}",
    )

require(
    selector.index('f"Оплатить {offer.price_label}"')
    < selector.index('f"Оплатить {offer.stars_label}"'),
    "RUB/Platega option must be presented before Stars when Platega is enabled",
)
require(
    "if self.platega_enabled:" in selector,
    "RUB/Platega payment option must stay feature-gated",
)


print(
    "P3.6D_1_PAYMENT_METHOD_UX_OK: tariff selection stays currency-neutral; "
    "PILOT-1 Start/Growth prices remain server-authoritative; Platega/RUB is "
    "feature-gated and presented before the Stars alternative."
)
