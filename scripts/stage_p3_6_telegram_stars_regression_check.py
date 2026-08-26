#!/usr/bin/env python3
"""Static release gate for P3.6 Telegram Stars.

This gate does not call Telegram or payment providers. It verifies that the
canonical DZ Seller / Mini App flow uses one-time Telegram Stars with server
owned prices, and that every legacy marketplace Stars entry point fails closed
or redirects to the canonical DZ Seller checkout.
"""

from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def py(path: str) -> str:
    text = read(path)
    ast.parse(text, filename=path)
    return text


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"P3.6 regression: missing {label}: {needle!r}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"P3.6 regression: forbidden {label}: {needle!r}")


def main() -> None:
    plans = py("bot/dz_seller_plans.py")
    stars = py("bot/dz_seller_stars_checkout.py")
    webhook = py("bot/dz_seller_webhook.py")
    readiness = py("bot/readiness.py")
    bootstrap = py("bot/dz_stars_technical_verification.py")
    marketplace_guard = py("bot/dz_payment_readiness.py")
    profile = read("webapp/js/seller-workspace-profile.js")
    tariffs = read("webapp/js/dz-early-launch-tariffs.js")
    composition = read("webapp/js/frontend-composition.js")
    terms = read("webapp/terms.html")
    sql = read("sql/20260826_stage_p3_6a_telegram_stars_unified_ledger.sql")
    guard_sql = read("sql/20260826_stage_p3_6a_1_stars_duplicate_charge_guard.sql")

    require(plans, "stars_price=9000", "Business Stars authority")
    require(plans, "stars_price=18500", "Pro Stars authority")
    require(plans, 'stars_currency: str = "XTR"', "Stars currency authority")

    require(stars, 'STARS_CURRENCY = "XTR"', "XTR checkout")
    require(stars, "await self.bot.send_invoice(", "Telegram invoice")
    require(stars, "dz_finalize_telegram_stars_payment", "atomic Stars finalizer")
    require(stars, "PreCheckoutQuery", "pre-checkout validation")
    require(stars, "successful_payment", "successful payment handling")
    require(stars, 'PAYLOAD_PREFIX = "dzstars:v1:"', "versioned invoice payload")
    forbid(stars, "subscription_period", "recurring Stars subscription")
    forbid(stars, "createInvoiceLink", "legacy recurring invoice link")
    forbid(stars, "PLATEGA", "Platega dependency in Stars checkout")

    require(webhook, "install_stars_checkout", "Stars webhook installation")
    require(webhook, 'payment_provider="telegram_stars"', "Stars readiness identity")
    forbid(webhook, "install_payment_checkout", "Platega checkout installation")
    forbid(webhook, "PaymentCheckoutConfigurationError", "Platega checkout configuration")

    require(readiness, '"provider": "telegram_stars"', "provider-neutral payment readiness")
    forbid(readiness, "PLATEGA_SECRET", "Platega secret readiness dependency")
    forbid(readiness, "PLATEGA_MERCHANT", "Platega merchant readiness dependency")

    require(bootstrap, 'Command("paysupport")', "Stars payment support")
    require(bootstrap, '("dz_seller_bot", "__main__")', "polling rollback Stars bootstrap")
    forbid(bootstrap, "SMOKE_AMOUNT", "legacy 1-Star smoke")
    forbid(bootstrap, "nevo_apply_subscription_payment", "legacy Stars RPC")

    require(marketplace_guard, 'SELLER_BOT_URL = "https://t.me/dz_seller_bot"', "canonical seller payment surface")
    require(marketplace_guard, '"dz_checkout_business": ("Business", "9 000 ⭐")', "marketplace Business redirect price")
    require(marketplace_guard, '"dz_checkout_pro": ("Pro", "18 500 ⭐")', "marketplace Pro redirect price")
    require(marketplace_guard, '"subscribe_"', "legacy subscribe callback block")
    require(marketplace_guard, '"confirm_subscribe_"', "legacy confirmation callback block")
    require(marketplace_guard, 'marketplace_stars.legacy_pre_checkout_rejected', "legacy pre-checkout rejection")
    require(marketplace_guard, 'marketplace_stars.legacy_successful_payment_blocked', "legacy successful-payment block")
    require(marketplace_guard, 'upper() == "XTR"', "XTR-specific legacy guard")
    forbid(marketplace_guard, "9 990 ₽", "stale Business RUB price")
    forbid(marketplace_guard, "1290", "legacy Business Stars price")
    forbid(marketplace_guard, "2490", "legacy Pro Stars price")
    forbid(marketplace_guard, "Платёжный модуль подключается", "obsolete payment-readiness copy")

    require(profile, "const BUILD = '16.2J.0';", "retired Seller Workspace payment build")
    require(profile, "Тарифы и оплата", "canonical tariff entry")
    forbid(profile, "/subscription-invoice", "legacy Mini App invoice endpoint")
    forbid(profile, "/subscription-renewal", "legacy Mini App recurring endpoint")
    forbid(profile, "1290", "legacy Business Stars price")
    forbid(profile, "2490", "legacy Pro Stars price")
    forbid(profile, "yearly", "legacy yearly Stars offer")

    require(tariffs, "price: '9 000 ⭐'", "Business Mini App price")
    require(tariffs, "price: '18 500 ⭐'", "Pro Mini App price")
    require(tariffs, "Автопродление не включается", "one-time Mini App copy")
    require(composition, "const BUILD = '17.6.4';", "frontend composition build")
    require(composition, "seller-workspace-profile.js?v=16.2J.0", "Seller Workspace payment cache bust")
    require(composition, "const DZ_EARLY_LAUNCH_BUILD = '16.EL.7';", "tariff sheet cache bust")

    require(terms, "Business — 9 000 ⭐ за 30 дней", "Business legal Stars price")
    require(terms, "Pro — 18 500 ⭐ за 30 дней", "Pro legal Stars price")
    require(terms, "автопродление не включается", "one-time legal copy")
    require(terms, "/paysupport", "legal payment support")

    require(sql, "payment_method in ('sbp', 'card', 'crypto', 'stars')", "Stars ledger method")
    require(sql, "seller_subscription_orders_telegram_stars_open_uidx", "one-open-order invariant")
    require(sql, "dz_finalize_telegram_stars_payment", "Stars finalizer migration")
    require(sql, "grant execute on function public.dz_finalize_telegram_stars_payment", "service-role grant")
    require(guard_sql, "DZ_ERROR:ORDER_ALREADY_PAID", "second-charge rejection")
    require(guard_sql, "external_transaction_id = normalized_charge_id", "same-charge idempotency")

    combined = "\n".join((
        plans,
        stars,
        webhook,
        readiness,
        bootstrap,
        marketplace_guard,
        profile,
        tariffs,
        composition,
        terms,
        sql,
        guard_sql,
    ))
    for secret_marker in ("SUPABASE_SERVICE_ROLE_KEY=", "PLATEGA_SECRET=", "sb_secret_"):
        forbid(combined, secret_marker, "embedded secret")

    print("P3.6_TELEGRAM_STARS_REGRESSION_OK")


if __name__ == "__main__":
    main()
