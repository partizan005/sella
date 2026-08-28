from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_order_mutations as order_mutations
from bot.fastapi_order_mutation_service import CheckoutResult, CreatedOrder, OrderMutationError, OrderTransitionResult


class AllowLimiter:
    def __init__(self):
        self.calls = []

    async def check(self, key, **kwargs):
        self.calls.append((key, dict(kwargs)))
        return SimpleNamespace(limited=False, retry_after=60)


class DummyClient:
    pass


def checkout_result(*, reused=False):
    return CheckoutResult(
        reused=reused,
        checkout_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        reservation_expires_at="2026-08-29T12:00:00Z",
        reservation_hours=24,
        orders=(CreatedOrder(
            order_id="o1", seller_id="s1", shop_name="DZ Shop", telegram_id="222",
            total=1000, items=[{"name": "Футболка", "qty": 1, "price": 1000, "size": "M", "color": "Black"}],
            pickup_city="Каспийск", pickup_address="ул. Пример, 1",
            reservation_expires_at="2026-08-29T12:00:00Z", inventory_state="reserved",
        ),),
        total=1000,
        order_id="o1",
        buyer_telegram_id="111",
        buyer_name="Покупатель",
        buyer_phone="+79990000000",
        delivery_method="pickup",
        payment_method="ask_seller",
        delivery_address="",
    )


def build_client(monkeypatch, *, telegram_id="111"):
    app = FastAPI()
    limiter = AllowLimiter()
    order_mutations.register_fastapi_order_mutations(
        app,
        supabase_client=DummyClient(),
        rate_limiter=limiter,
    )
    monkeypatch.setattr(order_mutations, "parse_and_verify_init_data", lambda _value: (telegram_id, None))
    return TestClient(app), limiter


def payload():
    return {
        "init_data": "signed",
        "buyer_name": "Покупатель",
        "buyer_phone": "+79990000000",
        "delivery_method": "pickup",
        "payment_method": "ask_seller",
        "items": [{"id": "p1", "qty": 1, "size": "M", "color": "Black"}],
    }


def test_send_order_uses_pre_auth_and_checkout_rate_limits(monkeypatch):
    client, limiter = build_client(monkeypatch)
    monkeypatch.setattr(order_mutations, "checkout_create_sync", lambda *_args: checkout_result())
    spawned = []
    monkeypatch.setattr(order_mutations, "_spawn_background", lambda _app, coro: (spawned.append(coro), coro.close()))

    response = client.post("/send-order", json=payload())
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["order_id"] == "o1"
    assert [key for key, _ in limiter.calls] == ["auth-ip:testclient", "checkout:111"]
    assert len(spawned) == 1


def test_send_order_reused_checkout_does_not_repeat_notifications(monkeypatch):
    client, _ = build_client(monkeypatch)
    monkeypatch.setattr(order_mutations, "checkout_create_sync", lambda *_args: checkout_result(reused=True))
    spawned = []
    monkeypatch.setattr(order_mutations, "_spawn_background", lambda _app, coro: (spawned.append(coro), coro.close()))
    response = client.post("/send-order", json=payload())
    assert response.status_code == 200
    assert response.json()["reused"] is True
    assert spawned == []


def test_send_order_service_error_is_returned_without_internal_details(monkeypatch):
    client, _ = build_client(monkeypatch)
    def fail(*_args):
        raise OrderMutationError(409, "Один из товаров уже закончился", code="INSUFFICIENT_STOCK")
    monkeypatch.setattr(order_mutations, "checkout_create_sync", fail)
    response = client.post("/send-order", json=payload())
    assert response.status_code == 409
    assert response.json() == {"ok": False, "error": "Один из товаров уже закончился", "code": "INSUFFICIENT_STOCK"}


def test_notify_seller_is_superadmin_only(monkeypatch):
    client, limiter = build_client(monkeypatch, telegram_id="111")
    called = []
    monkeypatch.setattr(order_mutations, "send_seller_admin_notification", lambda *_args, **_kwargs: called.append(1))
    response = client.post("/notify-seller", json={"init_data": "signed", "telegram_id": "222", "type": "approved"})
    assert response.status_code == 403
    assert response.json()["error"] == "Forbidden"
    assert called == []
    assert limiter.calls == []


def test_notify_seller_safe_failure_does_not_leak_provider_error(monkeypatch):
    client, limiter = build_client(monkeypatch, telegram_id=order_mutations.ADMIN_CHAT_ID)
    async def fail(*_args, **_kwargs):
        raise RuntimeError("telegram secret provider stack")
    monkeypatch.setattr(order_mutations, "send_seller_admin_notification", fail)
    response = client.post("/notify-seller", json={"init_data": "signed", "telegram_id": "222", "type": "approved"})
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "Internal error"
    assert "request_id" in body
    assert "secret" not in str(body).lower()
    assert limiter.calls == [(f"admin-notify:{order_mutations.ADMIN_CHAT_ID}", {"max_calls": 10, "window": 60})]


def test_update_order_status_passes_seller_hint_only_to_authority_service(monkeypatch):
    client, limiter = build_client(monkeypatch, telegram_id="222")
    captured = []
    def transition(_client, caller, seller_hint, order_id, status, address):
        captured.append((caller, seller_hint, order_id, status, address))
        return OrderTransitionResult(
            order_id="o1", seller_id="s1", seller_shop_name="DZ Shop",
            buyer_telegram_id="111", buyer_address="ул. Пример, 1", delivery_method="pickup",
            status="📦 В сборке", inventory_state="confirmed", reservation_expires_at=None,
        )
    monkeypatch.setattr(order_mutations, "order_status_update_sync", transition)
    spawned = []
    monkeypatch.setattr(order_mutations, "_spawn_background", lambda _app, coro: (spawned.append(coro), coro.close()))
    response = client.post("/update-order-status", json={
        "init_data": "signed", "seller_id": "s1", "order_id": "o1", "status": "📦 В сборке",
    })
    assert response.status_code == 200
    assert captured == [("222", "s1", "o1", "📦 В сборке", "testclient")]
    assert limiter.calls == [("order-status:222", {"max_calls": 30, "window": 60})]
    assert spawned == []  # internal assembly status does not notify buyer


def test_update_order_status_external_status_spawns_notification(monkeypatch):
    client, _ = build_client(monkeypatch, telegram_id="222")
    monkeypatch.setattr(order_mutations, "order_status_update_sync", lambda *_args: OrderTransitionResult(
        order_id="o1", seller_id="s1", seller_shop_name="DZ Shop",
        buyer_telegram_id="111", buyer_address="ул. Пример, 1", delivery_method="pickup",
        status="✔️ Выполнен", inventory_state="confirmed", reservation_expires_at=None,
    ))
    spawned = []
    monkeypatch.setattr(order_mutations, "_spawn_background", lambda _app, coro: (spawned.append(coro), coro.close()))
    response = client.post("/update-order-status", json={"init_data": "signed", "order_id": "o1", "status": "✔️ Выполнен"})
    assert response.status_code == 200
    assert len(spawned) == 1
