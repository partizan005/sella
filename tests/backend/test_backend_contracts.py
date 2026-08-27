from __future__ import annotations

import json

import pytest

from bot.dz_seller_plans import (
    PLAN_BUSINESS,
    PLAN_PRO,
    get_seller_plan_offer,
)


def test_checkout_rpc_errors_map_known_stock_failure_to_conflict(api_module):
    status, message = api_module._checkout_rpc_error(
        RuntimeError("NEVO_ERROR:INSUFFICIENT_STOCK:sku")
    )

    assert status == 409
    assert "закончился" in message or "меньше" in message


def test_checkout_rpc_errors_preserve_buyer_reservation_limit(api_module):
    status, message = api_module._checkout_rpc_error(
        RuntimeError("NEVO_ERROR:BUYER_ACTIVE_RESERVATION_LIMIT:5")
    )

    assert status == 429
    assert "активных резерв" in message


def test_unknown_checkout_rpc_error_fails_closed(api_module):
    status, message = api_module._checkout_rpc_error(RuntimeError("unexpected"))

    assert status == 500
    assert "безопасно оформить" in message


def test_terminal_order_transition_maps_to_reload_conflict(api_module):
    status, message, code = api_module._order_transition_rpc_error(
        RuntimeError("NEVO_ERROR:ORDER_STATUS_TERMINAL:done")
    )

    assert status == 409
    assert code == "ORDER_STATUS_CONFLICT"
    assert "другом устройстве" in message


def test_product_plan_limit_is_parsed_without_trusting_other_errors(api_module):
    assert api_module._product_plan_limit_from_error(
        RuntimeError("NEVO_ERROR:PRODUCT_PLAN_LIMIT:30")
    ) == 30
    assert api_module._product_plan_limit_from_error(RuntimeError("random")) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12345", "12345"),
        ("abc_DEF-123", "abc_DEF-123"),
        ("  order-1  ", "order-1"),
    ],
)
def test_relation_ids_accept_only_canonical_public_shapes(api_module, value, expected):
    normalized, error = api_module._normalize_relation_id(value, "order_id")

    assert error is None
    assert normalized == expected


@pytest.mark.parametrize("value", ["", "bad/id", "space id", "x" * 101])
def test_relation_ids_reject_untrusted_shapes(api_module, value):
    normalized, error = api_module._normalize_relation_id(value, "order_id")

    assert normalized is None
    assert error == "Invalid order_id"


def test_authoritative_seller_plan_catalog_has_expected_prices_and_terms():
    business = get_seller_plan_offer(PLAN_BUSINESS)
    pro = get_seller_plan_offer(PLAN_PRO)

    assert business.internal_plan == "basic"
    assert business.price_label == "9 900 ₽"
    assert business.stars_price == 9000
    assert business.access_days == 30
    assert business.currency == "RUB"
    assert business.stars_currency == "XTR"

    assert pro.internal_plan == "pro"
    assert pro.price_label == "19 990 ₽"
    assert pro.stars_price == 18500
    assert pro.access_days == 30


def test_unknown_seller_plan_is_rejected():
    with pytest.raises(ValueError, match="Unsupported DZ Seller plan"):
        get_seller_plan_offer("vip")


@pytest.mark.asyncio
async def test_health_live_has_no_database_dependency(api_module):
    response = await api_module.health_live(None)
    payload = json.loads(response.text)

    assert response.status == 200
    assert payload == {"ok": True}
