#!/usr/bin/env python3
"""P3.6/P3.6C release gate for one-time Stars plus external Platega checkout."""

from __future__ import annotations

import ast
import re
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
        raise SystemExit(f"P3.6C regression: missing {label}: {needle!r}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"P3.6C regression: forbidden {label}: {needle!r}")


def require_order(text: str, needles: tuple[str, ...], label: str) -> None:
    positions = [text.find(needle) for needle in needles]
    if any(position < 0 for position in positions) or positions != sorted(positions):
        raise SystemExit(f"P3.6C regression: invalid order for {label}: {needles!r}")


def main() -> None:
    plans = py("bot/dz_seller_plans.py")
    stars = py("bot/dz_seller_stars_checkout.py")
    selector = py("bot/dz_seller_payment_selector.py")
    platega_checkout = py("bot/dz_seller_payment_checkout.py")
    platega_service = py("bot/dz_subscription_checkout.py")
    webhook_core = py("bot/dz_seller_webhook_core.py")
    webhook = py("bot/dz_seller_webhook.py")
    readiness = py("bot/readiness.py")
    api_server = py("bot/api_server.py")
    platega_reconciliation = py("bot/platega_reconciliation.py")
    marketplace_bot = py("bot/bot.py")
    api = py("bot/api.py")
    terms = read("webapp/terms.html")
    cleanup_sql = read(
        "sql/20260826_stage_p3_6b_legacy_subscription_payment_cleanup.sql"
    )

    # Commercial authority: one-time 30d, two independent providers.
    require(plans, "stars_price=9000", "Business Stars authority")
    require(plans, "stars_price=18500", "Pro Stars authority")
    require(plans, 'price_rub=Decimal("9900.00")', "Business RUB authority")
    require(plans, 'price_rub=Decimal("19990.00")', "Pro RUB authority")
    require(plans, 'billing_period: str = "monthly"', "monthly-only plan period")

    # Telegram Stars remains the canonical in-Telegram payment rail.
    require(stars, 'STARS_PROVIDER = "telegram_stars"', "Stars provider")
    require(stars, 'STARS_CURRENCY = "XTR"', "Stars currency")
    require(stars, "await self.bot.send_invoice(", "Telegram Stars invoice")
    require(stars, "PreCheckoutQuery", "pre-checkout validation")
    require(stars, "successful_payment", "successful payment handling")
    require(stars, '"dz_finalize_telegram_stars_payment"', "trusted Stars finalizer")
    require(stars, 'PAYLOAD_PREFIX = "dzstars:v1:"', "versioned Stars payload")
    require(stars, "Повторно ничего не оплачивайте", "no-repeat payment UX")
    forbid(stars, "subscription_period", "recurring Stars subscription")
    forbid(stars, "createInvoiceLink", "legacy invoice-link engine")
    forbid(stars, "nevo_apply_subscription_payment", "legacy Stars RPC")

    # Provider selector owns presentation only; money stays server-owned.
    require(selector, "_PLAN_CALLBACKS", "checkout selector callbacks")
    require(selector, 'callback_data=f"dzs_stars_{offer.key}"', "Stars selector route")
    require(selector, 'callback_data=f"dzs_provider_{offer.key}"', "Platega selector route")
    require(selector, "offer.stars_label", "Stars server-owned label")
    require(selector, "offer.price_label", "RUB server-owned label")
    forbid(selector, "PLATEGA_SECRET", "provider secret in selector")
    forbid(selector, "X-MerchantId", "merchant credential in selector")

    # External Platega checkout is trusted-backend only and fail-closed.
    require(
        platega_checkout,
        'DZ_PLATEGA_PAYMENTS_ENABLED_ENV = "DZ_PLATEGA_PAYMENTS_ENABLED"',
        "Platega release switch",
    )
    require(platega_checkout, "PlategaConfig.from_env()", "backend-only Platega credentials")
    require(platega_checkout, "FixedMethodPlategaClient", "fixed-method provider client")
    require(
        platega_checkout,
        'callback_data=f"{_METHOD_PAY_PREFIX}{plan_key}_{quote.method}"',
        "server-owned payment-method choice",
    )
    require(
        platega_checkout,
        "CheckoutReconciliationRequiredError",
        "ambiguous-state fail-closed path",
    )
    require(platega_service, 'eq("provider", "platega")', "Platega-only open-order lookup")
    require(
        platega_service,
        "await self._platega.get_transaction(transaction_id)",
        "authoritative existing-payment read",
    )
    require(platega_service, "provider_order_id != order_id", "provider payload/order binding")
    require(platega_service, "await self._platega.create_fixed_payment(", "fixed Platega create")
    require(platega_service, '"dz_attach_platega_transaction"', "atomic Platega attachment")
    require(platega_service, '"dz_finalize_platega_transaction"', "atomic Platega finalizer")
    require(platega_service, "blind retry is blocked", "ambiguous create no-retry contract")

    # Shared webhook core owns payment middleware registration for both aiohttp
    # and FastAPI transports. Platega must run before selector/Stars so current
    # provider callbacks are consumed before Stars' compatibility fallback.
    require(webhook_core, "install_payment_checkout", "Platega installation")
    require(webhook_core, "install_payment_selector", "provider selector installation")
    require(webhook_core, "install_stars_checkout", "Stars installation")
    require_order(
        webhook_core,
        (
            "install_payment_checkout(seller_runtime=seller_runtime)",
            "install_payment_selector(",
            "install_stars_checkout(seller_runtime=seller_runtime)",
        ),
        "shared seller payment middleware registration",
    )
    require(webhook, 'external_payment_provider="platega"', "dual-provider runtime telemetry")

    # Core readiness stays tied to Stars; Platega has an independent state.
    require(readiness, '"provider": "telegram_stars"', "Stars readiness identity")
    require(
        webhook,
        'app["dz_seller_platega_checkout_status"]',
        "independent Platega runtime state",
    )

    # Existing Platega callback/reconciliation remains provider-authoritative.
    require(api_server, "run_platega_reconciliation_loop", "Platega reconciliation startup")
    require(platega_reconciliation, 'eq("provider", "platega")', "Platega-only reconciliation")
    require(platega_reconciliation, 'eq("status", "pending")', "pending-only reconciliation")
    require(
        platega_reconciliation,
        "await client.get_transaction(transaction_id)",
        "authoritative reconciliation read",
    )
    require(
        platega_reconciliation,
        '"dz_finalize_platega_transaction"',
        "reconciliation finalizer",
    )
    forbid(platega_reconciliation, ".update(", "direct reconciliation ledger mutation")

    # The retired recurring/legacy storage engine must stay physically dead.
    for source_name, source in (("Marketplace bot", marketplace_bot), ("API", api)):
        for needle in (
            "nevo_apply_subscription_payment",
            "subscription_payments",
            "TEST_SUBSCRIPTION_OFFER",
            "createInvoiceLink",
            "editUserStarSubscription",
        ):
            forbid(source, needle, f"{source_name} legacy payment engine")

    if (ROOT / "bot/dz_stars_technical_verification.py").exists():
        raise SystemExit(
            "P3.6C regression: retired Stars technical verification module returned"
        )

    require(api_server, '"/subscription-invoice"', "legacy invoice tombstone")
    require(api_server, '"/subscription-status"', "legacy status tombstone")
    require(api_server, '"/subscription-renewal"', "legacy renewal tombstone")
    require(api_server, "status=410", "permanent legacy API retirement")

    require(cleanup_sql, "DROP TABLE public.subscription_payments;", "legacy ledger cleanup")
    require(cleanup_sql, "DROP COLUMN stars_paid;", "legacy seller column cleanup")
    forbid(cleanup_sql, " CASCADE;", "destructive cascade")

    # Legal surface already describes both channels.
    require(terms, "Business — 9 000 ⭐ за 30 дней", "Business Stars terms")
    require(terms, "Pro — 18 500 ⭐ за 30 дней", "Pro Stars terms")
    require(terms, "Business — 9 900 ₽ за 30 дней", "Business RUB terms")
    require(terms, "Pro — 19 990 ₽ за 30 дней", "Pro RUB terms")
    require(terms, "внешний платёжный канал", "external payment legal boundary")
    require(terms, "автопродление не включается", "one-time legal contract")

    combined = "\n".join(
        (
            plans,
            stars,
            selector,
            platega_checkout,
            platega_service,
            webhook_core,
            webhook,
            readiness,
            api_server,
            platega_reconciliation,
            marketplace_bot,
            api,
            terms,
            cleanup_sql,
        )
    )
    for secret_assignment in (
        "SUPABASE_SERVICE_ROLE_KEY=",
        "PLATEGA_SECRET=",
        "PLATEGA_MERCHANT_ID=",
    ):
        forbid(combined, secret_assignment, "embedded secret assignment")

    if re.search(r"\bsb_secret_[A-Za-z0-9_-]{20,}\b", combined):
        raise SystemExit("P3.6C regression: embedded Supabase secret value")

    print("P3.6C_DUAL_PROVIDER_REGRESSION_OK")


if __name__ == "__main__":
    main()
