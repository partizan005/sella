from __future__ import annotations

import pytest

from bot.fastapi_order_mutation_service import (
    OrderMutationError,
    checkout_create_sync,
    order_status_update_sync,
)


class Result:
    def __init__(self, data=None, count=None):
        self.data = data
        self.count = count


class Query:
    def __init__(self, client, table):
        self.client = client
        self.table = table
        self.filters = []
        self.ids = None
        self.action = "select"
        self.columns = "*"

    def select(self, columns="*", **kwargs):
        self.columns = columns
        return self

    def eq(self, key, value):
        self.filters.append((key, str(value)))
        return self

    def in_(self, key, values):
        assert key in {"id", "product_id"}
        self.ids = {str(v) for v in values}
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def range(self, *_args, **_kwargs):
        return self

    def execute(self):
        return self.client.execute_query(self)


class RPC:
    def __init__(self, client, name, params):
        self.client = client
        self.name = name
        self.params = dict(params)

    def execute(self):
        self.client.rpc_calls.append((self.name, dict(self.params)))
        if self.name == "dz_append_audit_log":
            if self.client.fail_audit:
                raise RuntimeError("audit unavailable")
            return Result("audit-id")
        if self.name == "dz_create_checkout_reservation":
            if self.client.checkout_error:
                raise RuntimeError(self.client.checkout_error)
            return Result(self.client.checkout_rpc_result)
        if self.name == "dz_transition_order_status":
            if self.client.transition_error:
                raise RuntimeError(self.client.transition_error)
            return Result(self.client.transition_rpc_result)
        raise AssertionError(f"unexpected RPC {self.name}")


class FakeClient:
    def __init__(self):
        self.products = {
            "p1": {
                "id": "p1", "name": "Футболка", "price": 1000,
                "seller_id": "s1", "stock": 0, "size_stock": None,
                "photo": None, "sizes": "M,L", "colors": "Black",
                "extra_fields": {"is_published": True},
            }
        }
        self.variants = [
            {"id": "v1", "product_id": "p1", "size": "M", "color": "Black", "stock": 4, "is_unassigned": False, "stock_pool_id": None, "price_override": None},
            {"id": "v2", "product_id": "p1", "size": "L", "color": "Black", "stock": 2, "is_unassigned": False, "stock_pool_id": None, "price_override": None},
        ]
        self.sellers = {
            "s1": {
                "id": "s1", "telegram_id": "222", "shop_name": "DZ Shop",
                "active": True, "status": "active", "plan": "free",
                "plan_expires_at": None, "pickup_city": "Каспийск",
                "pickup_address": "ул. Пример, 1", "created_at": "2026-01-01T00:00:00Z",
            }
        }
        self.orders = {
            "o1": {
                "id": "o1", "seller_id": "s1", "buyer_telegram_id": "111",
                "status": "pending", "inventory_state": "reserved",
                "delivery_method": "pickup", "buyer_address": "ул. Пример, 1",
            }
        }
        self.rpc_calls = []
        self.fail_audit = False
        self.checkout_error = None
        self.transition_error = None
        self.checkout_rpc_result = {
            "ok": True,
            "reused": False,
            "total": 2000,
            "reservation_expires_at": "2026-08-29T12:00:00Z",
            "orders": [{
                "order_id": "o-new", "seller_id": "s1", "total": 2000,
                "items": [{"id": "p1", "name": "Футболка", "qty": 2, "price": 1000, "size": "M", "color": "Black"}],
                "inventory_state": "reserved", "reservation_expires_at": "2026-08-29T12:00:00Z",
            }],
        }
        self.transition_rpc_result = {"ok": True, "inventory_state": "confirmed", "reservation_expires_at": None}

    def table(self, name):
        return Query(self, name)

    def rpc(self, name, params):
        return RPC(self, name, params)

    @staticmethod
    def _filter(filters, key):
        for k, v in filters:
            if k == key:
                return v
        return None

    def execute_query(self, q):
        if q.table == "products":
            rows = list(self.products.values())
            if q.ids is not None:
                rows = [r for r in rows if str(r["id"]) in q.ids]
            return Result([dict(r) for r in rows])
        if q.table in {"product_variant_catalog", "product_variants"}:
            rows = list(self.variants)
            if q.ids is not None:
                rows = [r for r in rows if str(r["product_id"]) in q.ids]
            return Result([dict(r) for r in rows])
        if q.table == "sellers":
            sid = self._filter(q.filters, "id")
            tid = self._filter(q.filters, "telegram_id")
            rows = list(self.sellers.values())
            if q.ids is not None:
                rows = [r for r in rows if str(r["id"]) in q.ids]
            if sid is not None:
                rows = [r for r in rows if str(r["id"]) == sid]
            if tid is not None:
                rows = [r for r in rows if str(r["telegram_id"]) == tid]
            return Result([dict(r) for r in rows])
        if q.table == "orders":
            oid = self._filter(q.filters, "id")
            sid = self._filter(q.filters, "seller_id")
            rows = list(self.orders.values())
            if oid is not None:
                rows = [r for r in rows if str(r["id"]) == oid]
            if sid is not None:
                rows = [r for r in rows if str(r["seller_id"]) == sid]
            return Result([dict(r) for r in rows])
        raise AssertionError(q.table)


def checkout_payload(**updates):
    payload = {
        "buyer_name": "Покупатель",
        "buyer_phone": "+79990000000",
        "delivery_method": "pickup",
        "payment_method": "ask_seller",
        "delivery_address": "",
        "checkout_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "items": [{"id": "p1", "qty": 1, "size": "M", "color": "Black"}],
    }
    payload.update(updates)
    return payload


def test_checkout_aggregates_duplicate_exact_skus_before_rpc():
    client = FakeClient()
    result = checkout_create_sync(
        client, "111", checkout_payload(items=[
            {"id": "p1", "qty": 1, "size": "m", "color": "black"},
            {"id": "p1", "qty": 1, "size": "M", "color": "Black"},
        ])
    )
    assert result.total == 2000
    rpc = [c for c in client.rpc_calls if c[0] == "dz_create_checkout_reservation"][0]
    assert rpc[1]["p_items"] == [{"id": "p1", "qty": 2, "size": "M", "color": "Black"}]


def test_checkout_never_trusts_client_photo_for_order_snapshot():
    client = FakeClient()
    checkout_create_sync(
        client,
        "111",
        checkout_payload(items=[{
            "id": "p1",
            "qty": 1,
            "size": "m",
            "color": "black",
            "photo": "https://attacker.invalid/fake-cover.jpg",
        }]),
    )
    rpc = [c for c in client.rpc_calls if c[0] == "dz_create_checkout_reservation"][0]
    assert rpc[1]["p_items"] == [{
        "id": "p1",
        "qty": 1,
        "size": "M",
        "color": "Black",
    }]
    assert "photo" not in rpc[1]["p_items"][0]


def test_checkout_preflight_accepts_valid_variant_price_override_without_trusting_client_price():
    client = FakeClient()
    client.variants[0]["price_override"] = 1250
    client.checkout_rpc_result["total"] = 1250
    client.checkout_rpc_result["orders"][0]["total"] = 1250
    client.checkout_rpc_result["orders"][0]["items"][0]["price"] = 1250

    result = checkout_create_sync(
        client,
        "111",
        checkout_payload(items=[{
            "id": "p1",
            "qty": 1,
            "size": "M",
            "color": "Black",
            "price": 1,
        }]),
    )

    assert result.total == 1250
    rpc = [c for c in client.rpc_calls if c[0] == "dz_create_checkout_reservation"][0]
    assert "price" not in rpc[1]["p_items"][0]


def test_checkout_fails_closed_on_invalid_server_variant_price_before_rpc():
    client = FakeClient()
    client.variants[0]["price_override"] = "invalid"

    with pytest.raises(OrderMutationError) as caught:
        checkout_create_sync(client, "111", checkout_payload())

    assert caught.value.status == 500
    assert not [c for c in client.rpc_calls if c[0] == "dz_create_checkout_reservation"]


def test_checkout_rejects_insufficient_exact_variant_stock_before_rpc():
    client = FakeClient()
    with pytest.raises(OrderMutationError) as caught:
        checkout_create_sync(client, "111", checkout_payload(items=[{"id": "p1", "qty": 5, "size": "M", "color": "Black"}]))
    assert caught.value.status == 409
    assert "осталось 4" in caught.value.message
    assert not [c for c in client.rpc_calls if c[0] == "dz_create_checkout_reservation"]


def test_checkout_maps_atomic_rpc_conflict_to_safe_error():
    client = FakeClient()
    client.checkout_error = "DZ_ERROR:INSUFFICIENT_STOCK:p1"
    with pytest.raises(OrderMutationError) as caught:
        checkout_create_sync(client, "111", checkout_payload())
    assert caught.value.status == 409
    assert "закончился" in caught.value.message or "меньше" in caught.value.message


def test_checkout_reused_result_is_preserved_for_notification_deduplication():
    client = FakeClient()
    client.checkout_rpc_result["reused"] = True
    result = checkout_create_sync(client, "111", checkout_payload())
    assert result.reused is True
    assert result.order_id == "o-new"


def test_order_status_rejects_foreign_seller_hint():
    client = FakeClient()
    client.sellers["other"] = {"id": "other", "telegram_id": "999", "shop_name": "Other", "active": True, "status": "active", "created_at": "2026-01-01T00:00:00Z"}
    with pytest.raises(OrderMutationError) as caught:
        order_status_update_sync(client, "222", "other", "o1", "📦 В сборке", "203.0.113.1")
    assert caught.value.status == 403
    assert not [c for c in client.rpc_calls if c[0] == "dz_transition_order_status"]


def test_order_status_required_audit_fails_closed_before_transition():
    client = FakeClient()
    client.fail_audit = True
    with pytest.raises(OrderMutationError) as caught:
        order_status_update_sync(client, "222", "s1", "o1", "📦 В сборке", "203.0.113.2")
    assert caught.value.status == 503
    assert caught.value.code == "AUDIT_UNAVAILABLE"
    assert not [c for c in client.rpc_calls if c[0] == "dz_transition_order_status"]


def test_order_status_uses_authoritative_transition_rpc_and_audits_success():
    client = FakeClient()
    result = order_status_update_sync(client, "222", "s1", "o1", "📦 В сборке", "203.0.113.3")
    assert result.status == "📦 В сборке"
    assert result.inventory_state == "confirmed"
    transition = [c for c in client.rpc_calls if c[0] == "dz_transition_order_status"]
    assert transition == [("dz_transition_order_status", {"p_order_id": "o1", "p_seller_id": "s1", "p_new_status": "📦 В сборке"})]
    audit_outcomes = [params["p_outcome"] for name, params in client.rpc_calls if name == "dz_append_audit_log"]
    assert audit_outcomes == ["requested", "success"]


def test_order_status_maps_state_machine_conflict_and_requests_reload():
    client = FakeClient()
    client.transition_error = "DZ_ERROR:INVALID_ORDER_STATUS_TRANSITION"
    client.orders["o1"]["status"] = "🚚 Отправлен"
    with pytest.raises(OrderMutationError) as caught:
        order_status_update_sync(client, "222", "s1", "o1", "✔️ Выполнен", "203.0.113.4")
    assert caught.value.status == 409
    assert caught.value.code == "ORDER_STATUS_CONFLICT"
    assert caught.value.reload is True
    assert caught.value.current_status == "🚚 Отправлен"
