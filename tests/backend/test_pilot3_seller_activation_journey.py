from __future__ import annotations

from bot.seller_pilot_onboarding import (
    build_seller_activation_summary,
    founding_seller_numbers,
)


def _seller(**overrides):
    base = {
        "shop_name": "Pilot Shop",
        "description": "Одежда и аксессуары для повседневной жизни",
        "logo": "https://example.com/logo.jpg",
        "phone": "",
        "delivery_info": "",
        "pickup_city": "",
        "pickup_address": "",
        "return_policy": "",
    }
    base.update(overrides)
    return base


def _ready_product(**overrides):
    product = {"id": 1, "price": 2500, "stock": 2,
               "photo": "https://example.com/item.jpg",
               "variant_inventory_status": "ready",
               "extra_fields": {"is_published": True}}
    product.update(overrides)
    return product


def _pilot_event(event_id=1, seller_id="8", created_at="2026-09-21T19:03:30+00:00"):
    return {
        "id": event_id,
        "seller_id": seller_id,
        "action": "seller.change_plan",
        "outcome": "success",
        "created_at": created_at,
        "metadata": {
            "plan": "pro",
            "access_days": 90,
            "grant_reason": "pilot10",
        },
    }


def test_activation_starts_with_actionable_profile_gaps():
    summary = build_seller_activation_summary(_seller(), [], [])

    assert summary["version"] == "PILOT3.0"
    assert summary["stage"] == "launch"
    assert summary["launch_done"] == 1
    assert summary["launch_total"] == 5
    assert summary["progress"] == 20
    assert summary["next_action"] == {
        "type": "workspace",
        "view": "profile",
        "label": "Добавьте контакт",
    }


def test_first_published_product_completes_launch_and_moves_to_acquisition():
    summary = build_seller_activation_summary(
        _seller(
            phone="+79990000000",
            pickup_city="Каспийск",
            pickup_address="ул. Пример, 1",
            return_policy="Обмен и возврат по правилам магазина",
        ),
        [_ready_product()],
        [],
    )

    assert summary["launch_complete"] is True
    assert summary["progress"] == 100
    assert summary["stage"] == "live"
    assert summary["milestones"]["first_product"] is True
    assert summary["next_action"]["type"] == "share"


def test_hidden_product_does_not_complete_catalog_step():
    summary = build_seller_activation_summary(
        _seller(
            phone="+79990000000",
            delivery_info="Доставка по городу",
            return_policy="Обмен и возврат товара в течение 14 дней",
        ),
        [_ready_product(extra_fields={"is_published": False})],
        [],
    )

    assert summary["launch_complete"] is False
    assert summary["milestones"]["first_product"] is False
    assert summary["next_action"]["view"] == "products"


def test_first_order_and_completed_order_advance_success_milestones():
    seller = _seller(
        phone="+79990000000",
        delivery_info="Ozon Доставка",
        return_policy="Обмен и возврат товара в течение 14 дней",
    )
    products = [_ready_product()]

    pending = build_seller_activation_summary(
        seller,
        products,
        [{"id": "A", "status": "📦 В сборке"}],
    )
    assert pending["stage"] == "first_order"
    assert pending["milestones"]["first_order"] is True
    assert pending["milestones"]["first_completed_order"] is False
    assert pending["next_action"]["view"] == "orders"

    completed = build_seller_activation_summary(
        seller,
        products,
        [{"id": "A", "status": "✔️ Выполнен"}],
    )
    assert completed["stage"] == "operating"
    assert completed["milestones"]["first_completed_order"] is True
    assert completed["next_action"] is None


def test_cancelled_order_does_not_count_as_first_order():
    summary = build_seller_activation_summary(
        _seller(
            phone="+79990000000",
            delivery_info="Доставка",
            return_policy="Обмен и возврат товара в течение 14 дней",
        ),
        [_ready_product()],
        [{"id": "A", "status": "Отменён продавцом"}],
    )

    assert summary["stage"] == "live"
    assert summary["milestones"]["first_order"] is False


def test_founding_seller_status_is_derived_from_audit_not_frontend():
    event = _pilot_event()
    summary = build_seller_activation_summary(
        _seller(),
        [],
        [],
        pilot10_event=event,
        founding_number=1,
    )

    assert summary["founding_seller"] is True
    assert summary["founding_seller_number"] == 1
    assert summary["founding_granted_at"] == event["created_at"]


def test_founding_numbers_follow_first_success_per_unique_seller():
    rows = [
        _pilot_event(1, "8", "2026-09-21T19:00:00+00:00"),
        _pilot_event(2, "8", "2026-09-21T19:01:00+00:00"),
        _pilot_event(3, "9", "2026-09-21T19:02:00+00:00"),
    ]

    assert founding_seller_numbers(rows) == {"8": 1, "9": 2}
