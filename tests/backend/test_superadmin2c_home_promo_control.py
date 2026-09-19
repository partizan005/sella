from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_control_mutations as control_mutations
from bot.fastapi_read_service import ADMIN_CHAT_ID
from bot.home_promo_service import (
    HomePromoError,
    control_home_promo_sync,
    public_home_promo_sync,
    save_home_promo_sync,
)


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.filters = []
        self.update_payload = None

    def select(self, *args, **kwargs):
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def limit(self, *args, **kwargs):
        return self

    def update(self, payload):
        self.update_payload = dict(payload)
        return self

    def execute(self):
        if self.table_name != "home_promo_settings":
            raise AssertionError(f"unexpected table: {self.table_name}")
        row = self.client.promo_row
        for key, value in self.filters:
            if str(row.get(key)) != str(value):
                return _Result([])
        if self.update_payload is not None:
            row.update(self.update_payload)
        return _Result([dict(row)])


class _FakeClient:
    def __init__(self):
        self.promo_row = {
            "id": "discounts",
            "is_enabled": True,
            "eyebrow": "Выгодно сейчас",
            "headline_prefix": "Скидки до",
            "subtitle": "На товары со сниженной ценой",
            "cta_label": "Смотреть",
            "min_discount_percent": 1,
            "min_product_count": 2,
            "product_limit": 8,
            "starts_at": None,
            "ends_at": None,
            "version": 1,
            "created_by_telegram_id": "0",
            "updated_by_telegram_id": "0",
            "created_at": "2026-09-19T00:00:00+00:00",
            "updated_at": "2026-09-19T00:00:00+00:00",
        }
        self.audit_calls = []

    def table(self, name):
        return _Query(self, name)

    def rpc(self, name, params):
        self.audit_calls.append((name, dict(params)))
        return SimpleNamespace(execute=lambda: _Result("audit-ok"))


class _BrokenClient:
    def table(self, name):
        raise RuntimeError("database unavailable")


class _AllowLimiter:
    async def check(self, *args, **kwargs):
        return SimpleNamespace(limited=False, retry_after=60)


def _payload(**overrides):
    data = {
        "expected_version": 1,
        "is_enabled": True,
        "eyebrow": "Только сегодня",
        "headline_prefix": "Скидки до",
        "subtitle": "На товары со сниженной ценой",
        "cta_label": "Смотреть",
        "min_discount_percent": 10,
        "min_product_count": 2,
        "product_limit": 6,
        "starts_at": None,
        "ends_at": None,
        # Browser-supplied discount claims must have no authority.
        "max_discount_percent": 99,
    }
    data.update(overrides)
    return data


def test_public_home_promo_is_server_configured_and_fail_open():
    client = _FakeClient()
    promo = public_home_promo_sync(client)
    assert promo["enabled"] is True
    assert promo["headline_prefix"] == "Скидки до"
    assert promo["min_product_count"] == 2
    assert promo["fallback"] is False

    fallback = public_home_promo_sync(_BrokenClient())
    assert fallback["enabled"] is True
    assert fallback["min_discount_percent"] == 1
    assert fallback["product_limit"] == 8
    assert fallback["fallback"] is True


def test_control_home_promo_read_exposes_version_but_not_manual_discount():
    promo = control_home_promo_sync(_FakeClient())
    assert promo is not None
    assert promo["id"] == "discounts"
    assert promo["version"] == 1
    assert "max_discount_percent" not in promo


def test_save_home_promo_is_audited_versioned_and_ignores_discount_claim():
    client = _FakeClient()
    result = save_home_promo_sync(client, "8730894327", _payload(), "127.0.0.1")

    assert result["unchanged"] is False
    assert result["promo"]["version"] == 2
    assert client.promo_row["min_discount_percent"] == 10
    assert client.promo_row["product_limit"] == 6
    assert "max_discount_percent" not in client.promo_row
    assert [call[1]["p_outcome"] for call in client.audit_calls] == ["requested", "success"]
    assert all(call[1]["p_action"] == "home_promo.update" for call in client.audit_calls)


def test_save_home_promo_rejects_invalid_authority_inputs_and_version_conflict():
    client = _FakeClient()
    with pytest.raises(HomePromoError) as invalid_bool:
        save_home_promo_sync(client, "8730894327", _payload(is_enabled="true"), None)
    assert invalid_bool.value.status == 400

    with pytest.raises(HomePromoError) as invalid_window:
        save_home_promo_sync(
            client,
            "8730894327",
            _payload(
                starts_at="2026-09-20T10:00:00Z",
                ends_at="2026-09-20T09:00:00Z",
            ),
            None,
        )
    assert invalid_window.value.status == 400

    with pytest.raises(HomePromoError) as conflict:
        save_home_promo_sync(client, "8730894327", _payload(expected_version=2), None)
    assert conflict.value.status == 409
    assert conflict.value.code == "VERSION_CONFLICT"


def test_fastapi_promo_mutation_requires_verified_superadmin():
    app = FastAPI()
    fake = _FakeClient()
    control_mutations.register_fastapi_control_mutations(
        app,
        supabase_client=fake,
        rate_limiter=_AllowLimiter(),
        verify_init_data=lambda value: ("not-admin", None),
    )
    client = TestClient(app)

    forbidden = client.post(
        "/control/home/promo/save",
        json={"init_data": "signed", **_payload()},
    )
    assert forbidden.status_code == 403

    app2 = FastAPI()
    fake2 = _FakeClient()
    control_mutations.register_fastapi_control_mutations(
        app2,
        supabase_client=fake2,
        rate_limiter=_AllowLimiter(),
        verify_init_data=lambda value: (str(ADMIN_CHAT_ID), None),
    )
    allowed = TestClient(app2).post(
        "/control/home/promo/save",
        json={"init_data": "signed", **_payload()},
    )
    assert allowed.status_code == 200
    assert allowed.json()["promo"]["version"] == 2
