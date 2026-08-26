#!/usr/bin/env python3
"""Static release gate for P3.6 Telegram Stars and legacy payment retirement."""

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
        raise SystemExit(f"P3.6 regression: missing {label}: {needle!r}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"P3.6 regression: forbidden {label}: {needle!r}")


def main() -> None:
    plans = py("bot/dz_seller_plans.py")
    stars = py("bot/dz_seller_stars_checkout.py")
    seller_runtime = py("bot/dz_seller_bot.py")
    seller_support = py("bot/dz_seller_support.py")
    webhook = py("bot/dz_seller_webhook.py")
    readiness = py("bot/readiness.py")
    marketplace_guard = py("bot/dz_payment_readiness.py")
    api_server = py("bot/api_server.py")
    platega_reconciliation = py("bot/platega_reconciliation.py")
    marketplace_bot = py("bot/bot.py")
    api = py("bot/api.py")
    profile = read("webapp/js/seller-workspace-profile.js")
    tariffs = read("webapp/js/dz-early-launch-tariffs.js")
    composition = read("webapp/js/frontend-composition.js")
    terms = read("webapp/terms.html")
    sql = read("sql/20260826_stage_p3_6a_telegram_stars_unified_ledger.sql")
    guard_sql = read("sql/20260826_stage_p3_6a_1_stars_duplicate_charge_guard.sql")
    truth_sql = read("sql/20260826_stage_p3_6a_2_financial_truth_hardening.sql")
    truth_fix_sql = read("sql/20260826_stage_p3_6a_2_1_reuse_flag_correction.sql")
    cleanup_sql = read("sql/20260826_stage_p3_6b_legacy_subscription_payment_cleanup.sql")

    require(plans, "stars_price=9000", "Business Stars authority")
    require(plans, "stars_price=18500", "Pro Stars authority")
    require(plans, 'stars_currency: str = "XTR"', "Stars currency authority")

    require(stars, 'STARS_CURRENCY = "XTR"', "XTR checkout")
    require(stars, "await self.bot.send_invoice(", "Telegram invoice")
    require(stars, "dz_finalize_telegram_stars_payment", "Stars finalizer")
    require(stars, "PreCheckoutQuery", "pre-checkout validation")
    require(stars, "successful_payment", "successful payment handling")
    require(stars, 'PAYLOAD_PREFIX = "dzstars:v1:"', "versioned invoice payload")
    require(stars, 'result.get("payment_recorded") is not True', "financial-record acknowledgement")
    require(stars, 'result.get("applied") is not True', "entitlement-pending branch")
    require(stars, "Повторно ничего не оплачивайте", "no-repeat pending-entitlement UX")
    forbid(stars, "subscription_period", "recurring Stars subscription")
    forbid(stars, "createInvoiceLink", "legacy invoice link")
    forbid(stars, "nevo_apply_subscription_payment", "legacy Stars RPC")

    require(webhook, "install_stars_checkout", "Stars webhook installation")
    require(webhook, 'payment_provider="telegram_stars"', "Stars readiness identity")
    forbid(webhook, "install_payment_checkout", "Platega checkout installation")

    require(seller_runtime, 'runtime_role="telegram-seller-webhook"', "webhook-only Seller runtime")
    forbid(seller_runtime, "start_polling", "Seller polling runtime")
    forbid(seller_runtime, "SELLER_RUNTIME_LEASE", "Seller polling lease")
    require(seller_support, 'Command("paysupport")', "payment support command")
    require(seller_support, "Telegram уже подтвердил оплату Stars", "payment support no-repeat warning")

    require(readiness, '"provider": "telegram_stars"', "payment readiness provider")
    forbid(readiness, "PLATEGA_SECRET", "Platega secret readiness dependency")
    forbid(readiness, "PLATEGA_MERCHANT", "Platega merchant readiness dependency")

    require(marketplace_guard, 'SELLER_BOT_URL = "https://t.me/dz_seller_bot"', "canonical seller payment surface")
    require(marketplace_guard, '"dz_checkout_business": ("Business", "9 000 ⭐")', "Marketplace Business redirect price")
    require(marketplace_guard, '"dz_checkout_pro": ("Pro", "18 500 ⭐")', "Marketplace Pro redirect price")
    require(marketplace_guard, '"subscribe_"', "legacy subscribe callback tombstone")
    require(marketplace_guard, '"confirm_subscribe_"', "legacy confirmation callback tombstone")
    require(marketplace_guard, 'marketplace_stars.legacy_pre_checkout_rejected', "legacy pre-checkout rejection")
    require(marketplace_guard, 'marketplace_stars.legacy_successful_payment_blocked', "legacy successful-payment tombstone")
    require(marketplace_guard, "_disable_legacy_storage_runtime(runtime)", "legacy storage runtime retirement")
    require(marketplace_guard, '"create_recurring_invoice_link": invoice_retired', "legacy invoice defense in depth")

    require(api_server, '"/subscription-invoice"', "cached invoice tombstone")
    require(api_server, '"/subscription-status"', "cached status tombstone")
    require(api_server, '"/subscription-renewal"', "cached renewal tombstone")
    require(api_server, "status=410", "permanent legacy API retirement")
    require(api_server, 'SELLER_BOT_URL = "https://t.me/dz_seller_bot"', "API seller redirect")
    require(api_server, "run_platega_reconciliation_loop", "Platega reconciliation startup")
    require(api_server, "reconciliation_task.cancel()", "Platega reconciliation shutdown")

    # Platega callbacks remain primary. The reconciliation worker is a bounded
    # provider-authoritative repair path for missed/delayed callbacks only.
    require(platega_reconciliation, 'eq("provider", "platega")', "Platega-only reconciliation")
    require(platega_reconciliation, 'eq("status", "pending")', "pending-only reconciliation")
    require(platega_reconciliation, 'PlategaConfig.from_env()', "backend provider credentials")
    require(platega_reconciliation, 'await client.get_transaction(transaction_id)', "authoritative provider status read")
    require(platega_reconciliation, 'authoritative.amount != local_amount', "amount verification")
    require(platega_reconciliation, 'authoritative.currency != local_currency', "currency verification")
    require(platega_reconciliation, 'provider_order_id != order_id', "provider payload/order binding")
    require(platega_reconciliation, 'provider_status == "PENDING"', "provider pending no-op")
    require(platega_reconciliation, '"CONFIRMED", "CANCELED", "CHARGEBACKED"', "terminal provider statuses")
    require(platega_reconciliation, '"dz_finalize_platega_transaction"', "atomic Platega finalizer")
    require(platega_reconciliation, '_DEFAULT_MIN_AGE_SECONDS = 1800', "30-minute stale threshold")
    require(platega_reconciliation, '_DEFAULT_INTERVAL_SECONDS = 3600', "bounded reconciliation interval")
    forbid(platega_reconciliation, '.update(', "direct payment-ledger mutation")

    # Active runtime must contain no retired Stars business engine. Historical SQL
    # migrations are intentionally excluded from this check.
    for source_name, source in (("Marketplace bot", marketplace_bot), ("API", api)):
        for needle in (
            "nevo_apply_subscription_payment",
            "subscription_payments",
            "TEST_SUBSCRIPTION_OFFER",
            '"stars": 1290',
            '"stars": 2490',
            '"stars": 12900',
            '"stars": 24900',
            "createInvoiceLink",
            "editUserStarSubscription",
        ):
            forbid(source, needle, f"{source_name} legacy payment engine")

    for retired in (
        "bot/dz_seller_payment_checkout.py",
        "bot/dz_subscription_checkout.py",
        "bot/dz_stars_technical_verification.py",
    ):
        if (ROOT / retired).exists():
            raise SystemExit(f"P3.6 regression: retired module still exists: {retired}")

    require(profile, "Тарифы и оплата", "canonical tariff entry")
    forbid(profile, "/subscription-invoice", "legacy Mini App invoice endpoint")
    forbid(profile, "/subscription-renewal", "legacy Mini App recurring endpoint")
    forbid(profile, "1290", "legacy Business Stars price")
    forbid(profile, "2490", "legacy Pro Stars price")
    forbid(profile, "yearly", "legacy yearly Stars offer")

    require(tariffs, "price: '9 000 ⭐'", "Business Mini App price")
    require(tariffs, "price: '18 500 ⭐'", "Pro Mini App price")
    require(tariffs, "Автопродление не включается", "one-time Mini App copy")
    require(terms, "Business — 9 000 ⭐ за 30 дней", "Business legal Stars price")
    require(terms, "Pro — 18 500 ⭐ за 30 дней", "Pro legal Stars price")
    require(terms, "автопродление не включается", "one-time legal copy")
    require(terms, "/paysupport", "legal payment support")

    require(sql, "payment_method in ('sbp', 'card', 'crypto', 'stars')", "Stars ledger method")
    require(sql, "seller_subscription_orders_telegram_stars_open_uidx", "one-open-order invariant")
    require(guard_sql, "DZ_ERROR:ORDER_ALREADY_PAID", "second-charge rejection")
    require(guard_sql, "external_transaction_id = normalized_charge_id", "same-charge idempotency")

    require(truth_sql, "expected_plan_amount := case order_snapshot.plan", "DB commercial contract")
    require(truth_sql, "when 'basic' then 9000.00", "DB Business Stars price")
    require(truth_sql, "when 'pro' then 18500.00", "DB Pro Stars price")
    require(truth_sql, "exception when others", "entitlement subtransaction")
    require(truth_sql, "'payment_recorded', true", "financial truth result")
    require(truth_sql, "'ENTITLEMENT_PENDING_REVIEW'", "pending-entitlement result")
    require(truth_fix_sql, "payment_reused boolean := false", "explicit charge reuse state")
    require(truth_fix_sql, "'reused', payment_reused", "correct pending reuse flag")

    require(cleanup_sql, "legacy_payment_rows <> 0", "legacy row fail-closed precondition")
    require(cleanup_sql, "legacy_stars_paid_rows <> 0", "stars_paid fail-closed precondition")
    require(cleanup_sql, "DROP FUNCTION public.nevo_apply_subscription_payment(", "legacy RPC drop")
    require(cleanup_sql, "DROP TABLE public.subscription_payments;", "legacy ledger drop")
    require(cleanup_sql, "DROP COLUMN stars_paid;", "legacy seller column drop")
    require(cleanup_sql, "to_regclass('public.shop_subscriptions')", "unrelated shop subscription preservation")
    forbid(cleanup_sql, " CASCADE;", "destructive cascade")

    combined = "\n".join((
        plans, stars, seller_runtime, seller_support, webhook, readiness,
        marketplace_guard, api_server, platega_reconciliation, profile, tariffs,
        composition, terms, sql, guard_sql, truth_sql, truth_fix_sql, cleanup_sql,
    ))
    for secret_marker in ("SUPABASE_SERVICE_ROLE_KEY=", "PLATEGA_SECRET="):
        forbid(combined, secret_marker, "embedded secret")

    # `sb_secret_` is also the documented prefix used by backend runtime code
    # to classify a configured Supabase secret key. The prefix alone is not a
    # credential. Reject only a concrete secret-looking value.
    if re.search(r"\\bsb_secret_[A-Za-z0-9_-]{20,}\\b", combined):
        raise SystemExit(
            "P3.6 regression: forbidden embedded Supabase secret value"
        )

    print("P3.6_TELEGRAM_STARS_REGRESSION_OK")


if __name__ == "__main__":
    main()
