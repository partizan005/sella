from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_buyer_mutations as buyer_mutations
from bot.audit_log_service import sanitize_audit_metadata
from bot.fastapi_buyer_mutation_service import (
    MutationServiceError,
    favorite_set_sync,
    notification_preferences_get_sync,
    notification_preferences_set_sync,
    shop_subscription_set_sync,
    track_product_event_sync,
)
from bot.fastapi_runtime_config import API_VERSION


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.filters = []
        self.action = "select"
        self.payload = None

    def select(self, *args, **kwargs):
        self.action = "select"
        return self

    def eq(self, key, value):
        self.filters.append((key, str(value)))
        return self

    def limit(self, *args, **kwargs):
        return self

    def insert(self, payload):
        self.action = "insert"
        self.payload = dict(payload)
        return self

    def delete(self):
        self.action = "delete"
        return self

    def upsert(self, payload, **kwargs):
        self.action = "upsert"
        self.payload = dict(payload)
        return self

    def execute(self):
        return _Result(
            self.client.resolve(
                self.table_name,
                self.action,
                self.filters,
                self.payload,
            )
        )


class _RPC:
    def __init__(self, client, name, params):
        self.client = client
        self.name = name
        self.params = params

    def execute(self):
        self.client.rpc_calls.append((self.name, dict(self.params)))
        if self.name == "nevo_append_audit_log" and self.client.fail_audit:
            raise RuntimeError("audit unavailable")
        if self.name == "nevo_append_audit_log":
            return _Result("audit-1")
        if self.name == "nevo_touch_online_user":
            return _Result({"ok": True})
        raise AssertionError(f"unexpected rpc: {self.name}")


class _FakeClient:
    def __init__(self):
        self.products = {
            "p1": {"id": "p1", "extra_fields": {}},
            "draft": {"id": "draft", "extra_fields": {"is_published": False}},
        }
        self.sellers = {
            "seller-active": {"id": "seller-active", "status": "active", "active": True},
            "seller-blocked": {"id": "seller-blocked", "status": "blocked", "active": False},
        }
        self.favorites = set()
        self.shop_subscriptions = set()
        self.preferences = {}
        self.events = []
        self.rpc_calls = []
        self.fail_audit = False

    def table(self, name):
        return _Query(self, name)

    def rpc(self, name, params):
        return _RPC(self, name, params)

    @staticmethod
    def _filter(filters, key):
        for filter_key, value in filters:
            if filter_key == key:
                return value
        return None

    def resolve(self, table_name, action, filters, payload):
        if table_name == "products":
            product_id = self._filter(filters, "id")
            product = self.products.get(product_id)
            return [dict(product)] if product else []

        if table_name == "sellers":
            seller_id = self._filter(filters, "id")
            seller = self.sellers.get(seller_id)
            return [dict(seller)] if seller else []

        if table_name == "favorites":
            relation = (
                self._filter(filters, "telegram_id"),
                self._filter(filters, "product_id"),
            )
            if action == "select":
                return [{"id": "favorite-1"}] if relation in self.favorites else []
            if action == "insert":
                relation = (str(payload["telegram_id"]), str(payload["product_id"]))
                self.favorites.add(relation)
                return [dict(payload)]
            if action == "delete":
                self.favorites.discard(relation)
                return []

        if table_name == "shop_subscriptions":
            relation = (
                self._filter(filters, "telegram_id"),
                self._filter(filters, "seller_id"),
            )
            if action == "select":
                return [{"id": "subscription-1"}] if relation in self.shop_subscriptions else []
            if action == "insert":
                relation = (str(payload["telegram_id"]), str(payload["seller_id"]))
                self.shop_subscriptions.add(relation)
                return [dict(payload)]
            if action == "delete":
                self.shop_subscriptions.discard(relation)
                return []

        if table_name == "buyer_notification_preferences":
            telegram_id = self._filter(filters, "telegram_id")
            if action == "select":
                row = self.preferences.get(telegram_id)
                return [dict(row)] if row else []
            if action == "upsert":
                self.preferences[str(payload["telegram_id"])] = dict(payload)
                return [dict(payload)]

        if table_name == "product_events" and action == "insert":
            self.events.append(dict(payload))
            return [dict(payload)]

        raise AssertionError(
            f"unexpected table operation: {table_name} {action} {filters}"
        )


class _SequenceLimiter:
    def __init__(self, limited_sequence):
        self._limited = list(limited_sequence)
        self.keys = []

    async def check(self, key, **kwargs):
        self.keys.append((key, dict(kwargs)))
        limited = self._limited.pop(0) if self._limited else False
        return SimpleNamespace(limited=limited, retry_after=kwargs.get("window", 60))


def test_buyer_mutation_services_preserve_identity_and_availability_guards():
    client = _FakeClient()

    assert favorite_set_sync(client, "verified-user", "p1", True) is True
    assert ("verified-user", "p1") in client.favorites
    assert favorite_set_sync(client, "verified-user", "p1", False) is False
    assert ("verified-user", "p1") not in client.favorites

    with pytest.raises(MutationServiceError) as draft_error:
        favorite_set_sync(client, "verified-user", "draft", True)
    assert draft_error.value.status == 409
    assert draft_error.value.message == "Product unavailable"

    assert (
        shop_subscription_set_sync(
            client, "verified-user", "seller-active", True
        )
        is True
    )
    assert ("verified-user", "seller-active") in client.shop_subscriptions

    with pytest.raises(MutationServiceError) as blocked_error:
        shop_subscription_set_sync(
            client, "verified-user", "seller-blocked", True
        )
    assert blocked_error.value.status == 409
    assert blocked_error.value.message == "Seller unavailable"

    track_product_event_sync(client, "verified-user", "p1", "view")
    assert client.events == [
        {
            "product_id": "p1",
            "event_type": "view",
            "telegram_id": "verified-user",
        }
    ]


def test_notification_preferences_default_audit_privacy_and_non_required_failure():
    client = _FakeClient()

    default = notification_preferences_get_sync(client, "verified-user")
    assert default == {
        "order_updates_enabled": True,
        "updated_at": None,
    }

    assert (
        notification_preferences_set_sync(
            client,
            "verified-user",
            False,
            "203.0.113.10",
        )
        is False
    )
    assert client.preferences["verified-user"]["order_updates_enabled"] is False
    audit_name, audit_payload = client.rpc_calls[-1]
    assert audit_name == "nevo_append_audit_log"
    assert audit_payload["p_actor_telegram_id"] == "verified-user"
    assert audit_payload["p_action"] == "buyer.notifications.update"
    assert audit_payload["p_ip_hash"]
    assert audit_payload["p_ip_hash"] != "203.0.113.10"
    assert audit_payload["p_metadata"] == {"order_updates_enabled": False}

    sanitized = sanitize_audit_metadata(
        {
            "safe": "kept",
            "phone": "+79990000000",
            "init_data": "secret",
            "nested": {"payment_id": "private", "count": 2},
        }
    )
    assert sanitized == {"safe": "kept", "nested": {"count": 2}}

    client.fail_audit = True
    assert (
        notification_preferences_set_sync(
            client,
            "verified-user",
            True,
            "203.0.113.11",
        )
        is True
    )
    assert client.preferences["verified-user"]["order_updates_enabled"] is True


def test_favorite_http_uses_verified_telegram_identity(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    buyer_mutations.register_fastapi_buyer_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=_SequenceLimiter([False]),
    )
    client = TestClient(app)
    monkeypatch.setattr(
        buyer_mutations,
        "parse_and_verify_init_data",
        lambda value: ("verified-user", None),
    )

    response = client.post(
        "/favorites/set",
        json={
            "init_data": "signed",
            "telegram_id": "attacker-controlled",
            "product_id": "p1",
            "is_favorite": True,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "product_id": "p1",
        "is_favorite": True,
        "api_version": API_VERSION,
    }
    assert ("verified-user", "p1") in fake_client.favorites
    assert ("attacker-controlled", "p1") not in fake_client.favorites


def test_heartbeat_rate_limit_is_success_without_presence_write(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    buyer_mutations.register_fastapi_buyer_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=_SequenceLimiter([True]),
    )
    client = TestClient(app)
    monkeypatch.setattr(
        buyer_mutations,
        "parse_and_verify_init_data",
        lambda value: ("verified-user", None),
    )

    response = client.post("/heartbeat", json={"init_data": "signed"})

    assert response.status_code == 200
    assert response.json() == {"ok": True, "api_version": API_VERSION}
    assert not any(name == "nevo_touch_online_user" for name, _ in fake_client.rpc_calls)


def test_track_event_second_limit_preserves_dedup_contract_without_db_write(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    limiter = _SequenceLimiter([False, True])
    buyer_mutations.register_fastapi_buyer_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=limiter,
    )
    client = TestClient(app)
    monkeypatch.setattr(
        buyer_mutations,
        "parse_and_verify_init_data",
        lambda value: ("verified-user", None),
    )

    response = client.post(
        "/track-event",
        json={
            "init_data": "signed",
            "event_type": "view",
            "product_id": "p1",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True, "deduplicated": True}
    assert fake_client.events == []
    assert limiter.keys[0][0] == "event-user:verified-user"
    assert limiter.keys[1][0] == "event:verified-user:p1:view"
