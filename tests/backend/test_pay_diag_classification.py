from decimal import Decimal
from types import SimpleNamespace

from bot.pay_diag import classify_provider_record


def _provider(*, status="CANCELED", amount="100.00", currency="RUB", payload="11111111-1111-4111-8111-111111111111"):
    return SimpleNamespace(
        status=status,
        amount=Decimal(amount),
        currency=currency,
        payload=payload,
    )


def test_classification_reports_status_and_amount_mismatch_without_values():
    result = classify_provider_record(
        order_id="11111111-1111-4111-8111-111111111111",
        local_amount=Decimal("90.00"),
        local_currency="RUB",
        transaction=_provider(),
    )

    assert result == {
        "status": "canceled",
        "amount_mismatch": True,
        "currency_mismatch": False,
        "payload_mismatch": False,
    }


def test_classification_keeps_payload_mismatch_separate_from_money_checks():
    result = classify_provider_record(
        order_id="22222222-2222-4222-8222-222222222222",
        local_amount=Decimal("100.00"),
        local_currency="RUB",
        transaction=_provider(),
    )

    assert result["status"] == "canceled"
    assert result["amount_mismatch"] is False
    assert result["currency_mismatch"] is False
    assert result["payload_mismatch"] is True
