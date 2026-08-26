#!/usr/bin/env python3
"""Static regression gate for Stage P3.5D / P3.5D.1.

The check intentionally needs no provider credentials or network access. It
verifies the approved DZ pricing contract, fixed-method routing, buyer-facing
disclosure, legacy pending-payment reconciliation and the SQL separation between
DZ product price and provider transaction amount.
"""

from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"P3.5D regression: missing {label}: {needle!r}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"P3.5D regression: forbidden {label}: {needle!r}")


def parse_python(path: str) -> str:
    text = read(path)
    ast.parse(text, filename=path)
    return text


def main() -> None:
    plans = parse_python("bot/dz_seller_plans.py")
    quotes = parse_python("bot/dz_payment_quotes.py")
    fixed = parse_python("bot/platega_fixed_method.py")
    checkout = parse_python("bot/dz_subscription_checkout.py")
    ui = parse_python("bot/dz_seller_payment_checkout.py")
    seller_bot = parse_python("bot/dz_seller_bot.py")
    webhook = parse_python("bot/platega_webhook.py")
    sql = read("sql/20260826_stage_p3_5d_fixed_customer_price_ledger.sql")
    tariffs = read("webapp/js/dz-early-launch-tariffs.js")
    composition = read("webapp/js/frontend-composition.js")
    terms = read("webapp/terms.html")
    vercel = read("vercel.json")

    # Approved commercial authority: Business 9,900; Pro 19,990.
    require(plans, 'Decimal("9900.00")', "Business product price")
    require(plans, 'Decimal("19990.00")', "Pro product price")
    require(plans, 'price_label="9 900 ₽"', "Business public label")
    require(plans, 'SELLER_SUBSCRIPTION_TERMS_VERSION = "2026-08-26-v4"', "terms snapshot")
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

    # Platega confirmed the 20k final-charge limit for fiat methods only and
    # explicitly confirmed that crypto has no payment limit.
    require(
        quotes,
        'PLATEGA_FIAT_MAX_CUSTOMER_CHARGE_RUB = Decimal("20000.00")',
        "fiat-only provider final-charge cap",
    )
    require(
        quotes,
        "quote.method in {METHOD_SBP, METHOD_CARD}",
        "fiat-only cap enforcement",
    )
    require(quotes, "Crypto: paymentMethod=13, 5% payer-side fee, no payment limit.", "crypto no-limit contract")
    forbid(quotes, "PLATEGA_MAX_CUSTOMER_CHARGE_RUB", "global payment cap")
    forbid(quotes, "Crypto is intentionally unavailable for Pro", "Pro crypto suppression")

    require(fixed, 'PLATEGA_FIXED_CREATE_PATH = "/transaction/process"', "fixed endpoint")
    require(fixed, 'body["paymentMethod"] = normalized_method', "provider method authority")
    require(fixed, 'data.get("redirect")', "fixed-method redirect response")
    require(fixed, 'data.get("usdtRate")', "fixed-method USDT rate response")

    require(checkout, "payment_method: str", "method-aware checkout input")
    require(checkout, "get_platega_payment_quote", "server quote resolution")
    require(checkout, "create_fixed_payment", "fixed-method provider create")
    require(checkout, '"p_customer_charge_amount"', "ledger customer total snapshot")
    require(checkout, '"p_provider_fee_percent"', "ledger fee snapshot")
    forbid(checkout, "self._platega.create_payment(", "generic provider checkout")

    require(checkout, "await self._platega.get_transaction(transaction_id)", "provider reconciliation GET")
    require(checkout, 'provider_status == "CANCELED"', "canceled reconciliation")
    require(checkout, 'provider_status == "CONFIRMED"', "confirmed reconciliation")
    require(checkout, 'provider_status == "CHARGEBACKED"', "chargeback reconciliation")
    require(checkout, "CheckoutAlreadyConfirmedError", "confirmed-payment handoff")
    require(checkout, "authoritative.amount != local_amount", "reconciliation amount match")
    require(checkout, "provider_order_id != order_id", "reconciliation order payload match")

    require(ui, '_METHOD_SELECT_PREFIX = "dzs_provider_"', "method-selection callback")
    require(ui, '_METHOD_PAY_PREFIX = "dzs_pay_"', "method-create callback")
    require(ui, "Рекомендуем", "SBP recommendation")
    require(ui, "Комиссия провайдера", "crypto fee disclosure")
    require(ui, "customer_charge_amount", "buyer final total rendering")
    require(ui, "except CheckoutAlreadyConfirmedError", "confirmed-payment UX")
    require(ui, "quotes.get(METHOD_CRYPTO)", "crypto disclosure rendering")
    forbid(ui, 'text="Другой способ оплаты"', "method switch after provider create")

    require(seller_bot, "get_seller_plan_offer", "canonical seller-bot pricing")
    require(seller_bot, 'SELLER_BOT_BUILD = "P3.5D"', "seller build marker")
    forbid(seller_bot, '"price_rub": 9990', "stale seller-bot Business price")
    forbid(seller_bot, 'Business · 9 990 ₽', "stale seller-bot Business label")

    for column in (
        "payment_method",
        "provider_method_code",
        "customer_charge_amount",
        "provider_fee_percent",
    ):
        require(sql, column, f"ledger column {column}")
    require(sql, "payment_snapshot.amount <> round(p_amount::numeric, 2)", "provider amount finalization")
    require(sql, "payment.customer_charge_amount = order_snapshot.price_amount", "fixed-price entitlement")
    require(sql, "payment.payment_method = 'crypto'", "crypto entitlement rule")

    require(webhook, "authoritative = await client.get_transaction(transaction_id)", "provider callback verification")
    require(webhook, "authoritative.amount != callback_amount", "callback/provider amount match")

    require(tariffs, "price: '9 900 ₽'", "Mini App Business price")
    require(tariffs, "const BUILD = '16.EL.6';", "tariff asset build")
    require(tariffs, "https://t.me/dz_seller_bot", "Mini App seller checkout destination")
    forbid(tariffs, "price: '10 000 ₽'", "regressed Mini App Business price")
    forbid(tariffs, "Платёжный модуль подключается", "obsolete Mini App payment copy")

    require(composition, "const DZ_EARLY_LAUNCH_BUILD = '16.EL.6';", "tariff asset cache version")
    require(composition, "const BUILD = '17.6.2';", "composition build version")
    require(vercel, '"source": "/js/(.*)"', "JavaScript cache policy")
    require(vercel, '"value": "no-store, max-age=0, must-revalidate"', "no-store asset policy")

    require(terms, "Business — 9 900 ₽ за 30 дней", "legal Business price")
    require(terms, "Pro — 19 990 ₽ за 30 дней", "legal Pro price")
    require(terms, "Platega добавляет комиссию 5%", "legal crypto fee disclosure")
    require(terms, "для оплаты криптовалютой такого лимита нет", "legal crypto no-limit disclosure")
    forbid(terms, "Business — 10 000 ₽ за 30 дней", "regressed legal Business price")
    forbid(terms, "криптовалюта может быть недоступна", "stale crypto suppression copy")

    combined = "\n".join((
        plans, quotes, fixed, checkout, ui, seller_bot, webhook, sql,
        tariffs, composition, terms,
    ))
    for secret_marker in ("PLATEGA_SECRET=", "SUPABASE_SERVICE_ROLE_KEY=", "sb_secret_"):
        forbid(combined, secret_marker, "embedded secret")

    print("P3.5D_FIXED_CUSTOMER_PRICE_REGRESSION_OK")


if __name__ == "__main__":
    main()
