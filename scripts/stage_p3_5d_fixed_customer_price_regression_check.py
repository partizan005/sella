#!/usr/bin/env python3
"""Static contract gate for retained external Platega reconciliation.

P3.6 removes Platega as an in-Telegram digital checkout. This gate preserves the
approved RUB/provider arithmetic and callback authority needed for historical
transactions and a possible future external web checkout, without requiring the
retired Seller payment UI/service modules.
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
        raise SystemExit(f"P3.5D regression: missing {label}: {needle!r}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"P3.5D regression: forbidden {label}: {needle!r}")


def main() -> None:
    plans = py("bot/dz_seller_plans.py")
    quotes = py("bot/dz_payment_quotes.py")
    fixed = py("bot/platega_fixed_method.py")
    provider = py("bot/platega_provider.py")
    webhook = py("bot/platega_webhook.py")
    seller_webhook = py("bot/dz_seller_webhook.py")
    sql = read("sql/20260826_stage_p3_5d_fixed_customer_price_ledger.sql")

    require(plans, 'Decimal("9900.00")', "Business RUB product price")
    require(plans, 'Decimal("19990.00")', "Pro RUB product price")
    require(plans, 'price_label="9 900 ₽"', "Business RUB label")
    forbid(plans, 'Decimal("10000.00")', "regressed Business 10,000 price")
    forbid(plans, 'Decimal("9990.00")', "older Business 9,990 price")

    expected_quotes = {
        "SBP Business": 'provider_amount=Decimal("9124.42")',
        "SBP Pro": 'provider_amount=Decimal("18423.96")',
        "card Business": 'provider_amount=Decimal("9041.10")',
        "card Pro": 'provider_amount=Decimal("18255.71")',
        "crypto Business provider amount": 'provider_amount=Decimal("9900.00")',
        "crypto Business total": 'customer_charge_amount=Decimal("10395.00")',
        "crypto Pro provider amount": 'provider_amount=Decimal("19990.00")',
        "crypto Pro total": 'customer_charge_amount=Decimal("20989.50")',
        "SBP method": "provider_method_code=2",
        "card method": "provider_method_code=11",
        "crypto method": "provider_method_code=13",
    }
    for label, needle in expected_quotes.items():
        require(quotes, needle, label)

    require(quotes, 'PLATEGA_FIAT_MAX_CUSTOMER_CHARGE_RUB = Decimal("20000.00")', "fiat-only cap")
    require(quotes, "quote.method in {METHOD_SBP, METHOD_CARD}", "fiat-only cap enforcement")
    require(quotes, "Crypto: paymentMethod=13, 5% payer-side fee, no payment limit.", "crypto no-limit contract")
    forbid(quotes, "PLATEGA_MAX_CUSTOMER_CHARGE_RUB", "global payment cap")
    forbid(quotes, "Crypto is intentionally unavailable for Pro", "Pro crypto suppression")

    require(fixed, 'PLATEGA_FIXED_CREATE_PATH = "/transaction/process"', "fixed external endpoint")
    require(fixed, 'body["paymentMethod"] = normalized_method', "provider method authority")
    require(fixed, 'data.get("redirect")', "provider redirect response")
    require(fixed, 'data.get("usdtRate")', "provider USDT rate response")

    require(provider, 'PLATEGA_BASE_URL = "https://app.platega.io"', "Platega HTTPS origin")
    require(provider, 'PLATEGA_STATUS_PATH_PREFIX = "/transaction/"', "provider status lookup")
    require(provider, "allow_redirects=False", "no silent provider redirects")
    require(provider, "performs exactly one POST attempt", "no blind create retries")

    require(webhook, "await client.get_transaction(transaction_id)", "server-to-server reconciliation")
    require(webhook, "authoritative.amount != callback_amount", "callback amount verification")
    require(webhook, '"dz_finalize_platega_transaction"', "provider-neutral ledger finalization")
    require(webhook, "hmac.compare_digest", "callback credential comparison")

    for column in ("payment_method", "provider_method_code", "customer_charge_amount", "provider_fee_percent"):
        require(sql, column, f"ledger column {column}")
    require(sql, "payment_snapshot.amount <> round(p_amount::numeric, 2)", "provider amount finalization")
    require(sql, "payment.payment_method = 'crypto'", "crypto entitlement rule")

    require(seller_webhook, "install_payment_checkout" not in seller_webhook, "Platega Seller checkout retired")
    require(seller_webhook, "install_stars_checkout", "Telegram Stars Seller checkout")

    for retired in ("bot/dz_subscription_checkout.py", "bot/dz_seller_payment_checkout.py"):
        if (ROOT / retired).exists():
            raise SystemExit(f"P3.5D regression: retired in-Telegram Platega module still exists: {retired}")

    combined = "\n".join((plans, quotes, fixed, provider, webhook, seller_webhook, sql))
    for secret_marker in ("PLATEGA_SECRET=", "SUPABASE_SERVICE_ROLE_KEY=", "sb_secret_"):
        forbid(combined, secret_marker, "embedded secret")

    print("P3.5D_EXTERNAL_PLATEGA_CONTRACT_REGRESSION_OK")


if __name__ == "__main__":
    main()
