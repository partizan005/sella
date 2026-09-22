from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_seller_profile_mutations as profile_mutations
from bot.fastapi_data import SUPABASE_URL
from bot.fastapi_media_policy import owned_media_url, parse_storage_public_url
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_seller_profile_mutation_service import (
    SellerProfileMutationError,
    slugify_shop_name,
    update_logo_sync,
    update_shop_sync,
)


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

    def update(self, payload):
        self.action = "update"
        self.payload = dict(payload)
        return self

    def eq(self, key, value):
        self.filters.append((key, str(value)))
        return self

    def limit(self, *args, **kwargs):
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
        self.params = dict(params)

    def execute(self):
        self.client.rpc_calls.append((self.name, dict(self.params)))
        if self.name != "nevo_append_audit_log":
            raise AssertionError(f"unexpected rpc: {self.name}")
        if self.client.fail_audit:
            raise RuntimeError("audit unavailable")
        return _Result(len(self.client.rpc_calls))


class _FakeClient:
    def __init__(self):
        self.sellers = {
            "seller-1": {
                "id": "seller-1",
                "telegram_id": "111",
                "shop_name": "Old Shop",
                "slug": "old-shop",
                "description": None,
                "instagram": None,
                "phone": None,
                "delivery_info": None,
                "return_policy": None,
                "pickup_city": None,
                "pickup_address": None,
                "logo": None,
                "status": "active",
                "active": True,
                "created_at": "2026-01-01T00:00:00Z",
            },
            "seller-other": {
                "id": "seller-other",
                "telegram_id": "999",
                "shop_name": "Other",
                "slug": "other",
                "status": "active",
                "active": True,
                "created_at": "2026-01-01T00:00:00Z",
            },
        }
        self.rpc_calls = []
        self.update_calls = []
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
        assert table_name == "sellers"
        seller_id = self._filter(filters, "id")
        telegram_id = self._filter(filters, "telegram_id")

        if action == "select":
            if seller_id is not None:
                row = self.sellers.get(seller_id)
                return [dict(row)] if row else []
            if telegram_id is not None:
                return [
                    dict(row)
                    for row in self.sellers.values()
                    if str(row.get("telegram_id")) == telegram_id
                ]
            raise AssertionError(f"unexpected seller select: {filters}")

        if action == "update":
            if not seller_id or seller_id not in self.sellers:
                return []
            self.update_calls.append((seller_id, dict(payload)))
            self.sellers[seller_id].update(payload)
            return [dict(self.sellers[seller_id])]

        raise AssertionError(f"unexpected action: {action}")


class _AllowLimiter:
    def __init__(self):
        self.keys = []

    async def check(self, key, **kwargs):
        self.keys.append((key, dict(kwargs)))
        return SimpleNamespace(limited=False, retry_after=60)


def _logo_url(seller_id="seller-1"):
    return (
        f"{SUPABASE_URL}/storage/v1/object/public/products/"
        f"sellers/{seller_id}/shop-logos/logo.png"
    )


def test_media_policy_requires_exact_owned_supabase_storage_shape():
    valid = _logo_url()
    assert parse_storage_public_url(valid) == (
        "products",
        "sellers/seller-1/shop-logos/logo.png",
    )
    assert owned_media_url(valid, "seller-1", "shop_logo") is True
    assert owned_media_url(valid, "seller-other", "shop_logo") is False
    assert owned_media_url(valid.replace("shop-logos", "product-images"), "seller-1", "shop_logo") is False
    assert owned_media_url(valid + "?download=1", "seller-1", "shop_logo") is False
    assert owned_media_url(valid.replace("logo.png", "../logo.png"), "seller-1", "shop_logo") is False
    assert owned_media_url("https://example.test/logo.png", "seller-1", "shop_logo") is False


def test_update_shop_service_preserves_slug_persistence_and_required_audit():
    client = _FakeClient()
    assert slugify_shop_name("Мой Магазин DZ") == "moy-magazin-dz"

    saved_slug, saved = update_shop_sync(
        client,
        "111",
        "seller-1",
        {
            "shop_name": "Мой Магазин DZ",
            "description": "Описание",
            "instagram": "@dz",
            "phone": "8 (999) 123-45-67",
            "delivery_info": "Доставка",
            "return_policy": "Возврат",
            "pickup_city": "Каспийск",
            "pickup_address": "ул. Пример, 1",
        },
        "203.0.113.20",
    )

    assert saved_slug == "moy-magazin-dz"
    assert saved["shop_name"] == "Мой Магазин DZ"
    assert saved["phone"] == "+79991234567"
    assert saved["pickup_city"] == "Каспийск"
    assert client.update_calls[0][1]["slug"] == "moy-magazin-dz"
    assert [call[1]["p_outcome"] for call in client.rpc_calls] == ["requested", "success"]
    assert client.rpc_calls[0][1]["p_action"] == "shop.profile_update"
    assert client.rpc_calls[0][1]["p_ip_hash"]
    assert client.rpc_calls[0][1]["p_ip_hash"] != "203.0.113.20"

    blocked = _FakeClient()
    blocked.fail_audit = True
    try:
        update_shop_sync(
            blocked,
            "111",
            "seller-1",
            {"shop_name": "No write"},
            "203.0.113.21",
        )
    except SellerProfileMutationError as error:
        assert error.status == 503
        assert error.code == "AUDIT_UNAVAILABLE"
    else:
        raise AssertionError("required audit failure must fail closed")
    assert blocked.update_calls == []


def test_update_shop_rejects_invalid_seller_phone_before_audit_or_write():
    client = _FakeClient()
    try:
        update_shop_sync(
            client,
            "111",
            "seller-1",
            {
                "shop_name": "Pilot Shop",
                "phone": "+7 495 123-45-67",
            },
            "203.0.113.24",
        )
    except SellerProfileMutationError as error:
        assert error.status == 400
        assert error.message == "Invalid phone"
    else:
        raise AssertionError("invalid seller phone must fail closed")
    assert client.rpc_calls == []
    assert client.update_calls == []


def test_update_logo_service_accepts_only_owned_logo_and_confirms_persistence():
    client = _FakeClient()
    saved = update_logo_sync(
        client,
        "111",
        "seller-1",
        _logo_url(),
        "203.0.113.22",
    )
    assert saved["logo"] == _logo_url()
    assert client.update_calls == [("seller-1", {"logo": _logo_url()})]
    assert [call[1]["p_outcome"] for call in client.rpc_calls] == ["requested", "success"]

    rejected = _FakeClient()
    try:
        update_logo_sync(
            rejected,
            "111",
            "seller-1",
            _logo_url("seller-other"),
            "203.0.113.23",
        )
    except SellerProfileMutationError as error:
        assert error.status == 400
        assert error.message == "Invalid logo url"
    else:
        raise AssertionError("foreign logo path must be rejected")
    assert rejected.update_calls == []
    assert rejected.rpc_calls == []


def test_profile_http_rejects_foreign_seller_hint_before_write(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    limiter = _AllowLimiter()
    profile_mutations.register_fastapi_seller_profile_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=limiter,
    )
    client = TestClient(app)
    monkeypatch.setattr(
        profile_mutations,
        "parse_and_verify_init_data",
        lambda value: ("111", None),
    )

    response = client.post(
        "/update-shop",
        json={
            "init_data": "signed",
            "seller_id": "seller-other",
            "shop_name": "Attack",
        },
    )
    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": "Seller not found"}
    assert fake_client.update_calls == []
    assert limiter.keys == []


def test_profile_http_uses_seller_scoped_rate_limit_and_returns_saved_payload(monkeypatch):
    app = FastAPI()
    fake_client = _FakeClient()
    limiter = _AllowLimiter()
    profile_mutations.register_fastapi_seller_profile_mutations(
        app,
        supabase_client=fake_client,
        rate_limiter=limiter,
    )
    client = TestClient(app)
    monkeypatch.setattr(
        profile_mutations,
        "parse_and_verify_init_data",
        lambda value: ("111", None),
    )

    response = client.post(
        "/update-logo",
        json={
            "init_data": "signed",
            "seller_id": "seller-1",
            "logo": _logo_url(),
        },
    )
    payload = response.json()
    assert response.status_code == 200
    assert payload["ok"] is True
    assert payload["seller"]["logo"] == _logo_url()
    assert payload["api_version"] == API_VERSION
    assert limiter.keys == [
        ("seller-profile-write:seller-1", {"max_calls": 20, "window": 60})
    ]
