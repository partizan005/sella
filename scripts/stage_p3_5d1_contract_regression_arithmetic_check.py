#!/usr/bin/env python3
"""Pure arithmetic guard for the provider-confirmed P3.5D.1 quote contract."""

from decimal import Decimal, ROUND_HALF_UP


CASES = (
    ("business_sbp", Decimal("9124.42"), Decimal("8.5"), Decimal("9900.00")),
    ("business_card", Decimal("9041.10"), Decimal("9.5"), Decimal("9900.00")),
    ("business_crypto", Decimal("9900.00"), Decimal("5"), Decimal("10395.00")),
    ("pro_sbp", Decimal("18423.96"), Decimal("8.5"), Decimal("19990.00")),
    ("pro_card", Decimal("18255.71"), Decimal("9.5"), Decimal("19990.00")),
    ("pro_crypto", Decimal("19990.00"), Decimal("5"), Decimal("20989.50")),
)


def main() -> None:
    for label, provider_amount, fee_percent, expected_customer_total in CASES:
        actual = (
            provider_amount * (Decimal("1") + fee_percent / Decimal("100"))
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if actual != expected_customer_total:
            raise SystemExit(
                f"P3.5D.1 arithmetic mismatch for {label}: {actual} != {expected_customer_total}"
            )
    print("P3.5D1_PROVIDER_ARITHMETIC_OK")


if __name__ == "__main__":
    main()
