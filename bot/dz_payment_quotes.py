"""Server-owned Platega payment quotes for DZ Seller subscriptions.

Stage P3.5D separates the public DZ tariff price from the provider base amount.
The buyer never supplies monetary values. Only the trusted backend resolves a
(plan, payment_method) pair to the exact Platega request amount and customer
charge snapshot confirmed by the provider.

Provider contract confirmed for the DZ merchant on 2026-08-26:
- SBP: paymentMethod=2, 8.5%, final customer charge capped at 20,000 RUB.
- Card: paymentMethod=11, 9.5%, final customer charge capped at 20,000 RUB.
- Crypto: paymentMethod=13, 5% payer-side fee, no payment limit.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from dz_seller_plans import PLAN_BUSINESS, PLAN_PRO, SellerPlanOffer


METHOD_SBP = "sbp"
METHOD_CARD = "card"
METHOD_CRYPTO = "crypto"
PLATEGA_FIAT_MAX_CUSTOMER_CHARGE_RUB = Decimal("20000.00")


@dataclass(frozen=True)
class PlategaPaymentQuote:
    method: str
    title: str
    provider_method_code: int
    provider_amount: Decimal
    customer_charge_amount: Decimal
    provider_fee_percent: Decimal
    recommended: bool = False


_QUOTES: dict[str, dict[str, PlategaPaymentQuote]] = {
    PLAN_BUSINESS: {
        METHOD_SBP: PlategaPaymentQuote(
            method=METHOD_SBP,
            title="СБП",
            provider_method_code=2,
            provider_amount=Decimal("9124.42"),
            customer_charge_amount=Decimal("9900.00"),
            provider_fee_percent=Decimal("8.5"),
            recommended=True,
        ),
        METHOD_CARD: PlategaPaymentQuote(
            method=METHOD_CARD,
            title="Банковская карта",
            provider_method_code=11,
            provider_amount=Decimal("9041.10"),
            customer_charge_amount=Decimal("9900.00"),
            provider_fee_percent=Decimal("9.5"),
        ),
        METHOD_CRYPTO: PlategaPaymentQuote(
            method=METHOD_CRYPTO,
            title="Криптовалюта",
            provider_method_code=13,
            provider_amount=Decimal("9900.00"),
            customer_charge_amount=Decimal("10395.00"),
            provider_fee_percent=Decimal("5"),
        ),
    },
    PLAN_PRO: {
        METHOD_SBP: PlategaPaymentQuote(
            method=METHOD_SBP,
            title="СБП",
            provider_method_code=2,
            provider_amount=Decimal("18423.96"),
            customer_charge_amount=Decimal("19990.00"),
            provider_fee_percent=Decimal("8.5"),
            recommended=True,
        ),
        METHOD_CARD: PlategaPaymentQuote(
            method=METHOD_CARD,
            title="Банковская карта",
            provider_method_code=11,
            provider_amount=Decimal("18255.71"),
            customer_charge_amount=Decimal("19990.00"),
            provider_fee_percent=Decimal("9.5"),
        ),
        METHOD_CRYPTO: PlategaPaymentQuote(
            method=METHOD_CRYPTO,
            title="Криптовалюта",
            provider_method_code=13,
            provider_amount=Decimal("19990.00"),
            customer_charge_amount=Decimal("20989.50"),
            provider_fee_percent=Decimal("5"),
        ),
    },
}


def _rounded_customer_amount(quote: PlategaPaymentQuote) -> Decimal:
    return (
        quote.provider_amount
        * (Decimal("1") + quote.provider_fee_percent / Decimal("100"))
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _validate_catalog() -> None:
    for plan_key, methods in _QUOTES.items():
        if not methods:
            raise RuntimeError(f"No Platega methods configured for {plan_key}")
        for method_key, quote in methods.items():
            if quote.method != method_key:
                raise RuntimeError(f"Invalid payment quote key for {plan_key}/{method_key}")
            if _rounded_customer_amount(quote) != quote.customer_charge_amount:
                raise RuntimeError(f"Invalid Platega quote arithmetic for {plan_key}/{method_key}")
            if (
                quote.method in {METHOD_SBP, METHOD_CARD}
                and quote.customer_charge_amount > PLATEGA_FIAT_MAX_CUSTOMER_CHARGE_RUB
            ):
                raise RuntimeError(
                    f"Platega fiat customer charge exceeds provider limit for {plan_key}/{method_key}"
                )


_validate_catalog()


def get_platega_payment_quote(
    offer: SellerPlanOffer,
    payment_method: str,
) -> PlategaPaymentQuote:
    method = str(payment_method or "").strip().lower()
    methods = _QUOTES.get(offer.key)
    if methods is None or method not in methods:
        raise ValueError("Unsupported Platega payment method for seller plan")

    quote = methods[method]
    if method in {METHOD_SBP, METHOD_CARD}:
        if quote.customer_charge_amount != offer.price_rub:
            raise RuntimeError("Fixed-price payment quote does not match DZ tariff price")
    elif method == METHOD_CRYPTO:
        if quote.provider_amount != offer.price_rub:
            raise RuntimeError("Crypto provider amount does not match DZ tariff price")
    return quote


def list_platega_payment_quotes(offer: SellerPlanOffer) -> tuple[PlategaPaymentQuote, ...]:
    methods = _QUOTES.get(offer.key)
    if methods is None:
        raise ValueError("Unsupported DZ Seller plan")
    return tuple(
        methods[key]
        for key in (METHOD_SBP, METHOD_CARD, METHOD_CRYPTO)
        if key in methods
    )
