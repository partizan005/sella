from __future__ import annotations

from bot.fastapi_admin_read_service import _seller_preview_payload


def test_seller_preview_payload_is_read_only_and_pii_minimized():
    seller = {
        "delivery_info": "Доставка по городу",
        "pickup_city": "Каспийск",
        "pickup_address": "ул. Пример, 1",
        "return_policy": "14 дней",
    }
    products = [
        {
            "id": 1,
            "name": "Куртка",
            "brand": "DZ",
            "price": 9900,
            "stock": 4,
            "photo": "https://example.com/1.jpg",
            "extra_fields": {"is_published": True, "secret": "must-not-leak"},
            "created_at": "2026-09-22T05:00:00+00:00",
        },
        {
            "id": 2,
            "name": "Футболка",
            "brand": "DZ",
            "price": 4900,
            "stock": 2,
            "photo": "",
            "extra_fields": {"is_published": False},
            "created_at": "2026-09-21T05:00:00+00:00",
        },
    ]
    orders = [
        {
            "id": "A-1",
            "status": "Выполнен",
            "total": 9900,
            "created_at": "2026-09-22T05:30:00",
            "buyer_name": "Should not leak",
            "buyer_phone": "+79990000000",
        },
        {
            "id": "A-2",
            "status": "Отменён",
            "total": 4900,
            "created_at": "2026-09-21T05:30:00",
            "buyer_name": "Also hidden",
            "buyer_phone": "+79991111111",
        },
    ]

    payload = _seller_preview_payload(seller, products, orders)

    assert payload["metrics"] == {
        "products": 2,
        "published_products": 1,
        "stock_units": 6,
        "orders": 2,
        "active_orders": 1,
        "revenue": 9900.0,
    }
    assert payload["products"][0]["name"] == "Куртка"
    assert payload["products"][1]["published"] is False
    assert "extra_fields" not in payload["products"][0]
    assert payload["orders"][0] == {
        "id": "A-1",
        "status": "Выполнен",
        "total": 9900,
        "created_at": "2026-09-22T05:30:00",
    }
    assert "buyer_name" not in payload["orders"][0]
    assert "buyer_phone" not in payload["orders"][0]
    assert payload["fulfillment"]["return_policy"] == "14 дней"


def test_seller_preview_caps_recent_rows():
    products = [
        {"id": index, "name": str(index), "created_at": f"2026-09-{index + 1:02d}T00:00:00+00:00"}
        for index in range(12)
    ]
    orders = [
        {"id": str(index), "status": "Новый", "created_at": f"2026-09-{index + 1:02d}T00:00:00"}
        for index in range(8)
    ]

    payload = _seller_preview_payload({}, products, orders)

    assert len(payload["products"]) == 8
    assert len(payload["orders"]) == 5
