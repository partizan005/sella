from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_account_reads as account_reads_module
from bot.fastapi_account_reads import register_fastapi_account_reads
from bot.fastapi_rate_limit import RateLimitDecision


@dataclass
class _Result:
    data: object


class _Query:
    def __init__(self, owner, name, rows):
        self.owner = owner
        self.name = name
        self.rows = [dict(row) for row in rows]
        self._limit = None
        self._range = None

    def select(self, *args, **kwargs):
        return self

    def eq(self, key, value):
        self.rows = [row for row in self.rows if str(row.get(key)) == str(value)]
        return self

    def in_(self, key, values):
        values = {str(value) for value in values}
        self.rows = [row for row in self.rows if str(row.get(key)) in values]
        return self

    def order(self, key, desc=False):
        self.rows.sort(
            key=lambda row: str(row.get(key) or ""),
            reverse=bool(desc),
        )
        return self

    def limit(self, count):
        self._limit = int(count)
        return self

    def range(self, start, end):
        self._range = (int(start), int(end))
        return self

    def execute(self):
        self.owner.reads.append(self.name)
        rows = self.rows
        if self._range is not None:
            start, end = self._range
            rows = rows[start : end + 1]
        if self._limit is not None:
            rows = rows[: self._limit]
        return _Result(rows)


class _Supabase:
    def __init__(self):
        self.reads = []
        self.tables = {
            "sellers": [
                {
                    "id": 77,
                    "telegram_id": "111",
                    "shop_name": "DZ Owner",
                    "status": "active",
                    "active": True,
                    "created_at": "2026-01-01T00:00:00+00:00",
                },
                {
                    "id": 88,
                    "telegram_id": "222",
                    "shop_name": "DZ Foreign",
                    "status": "active",
                    "active": True,
                    "created_at": "2026-01-02T00:00:00+00:00",
                },
            ],
            "favorites": [
                {"telegram_id": "111", "product_id": 2},
                {"telegram_id": "111", "product_id": 1},
                {"telegram_id": "222", "product_id": 3},
            ],
            "shop_subscriptions": [
                {"id": 1, "telegram_id": "111", "seller_id": 77},
                {"id": 2, "telegram_id": "222", "seller_id": 88},
            ],
            "orders": [
                {
                    "id": "order-owner",
                    "buyer_telegram_id": "111",
                    "seller_id": 77,
                    "created_at": "2026-02-02T00:00:00+00:00",
                },
                {
                    "id": "order-foreign",
                    "buyer_telegram_id": "222",
                    "seller_id": 88,
                    "created_at": "2026-02-03T00:00:00+00:00",
                },
            ],
            "product_variants": [
                {
                    "id": 101,
                    "product_id": 1,
                    "seller_id": 77,
                    "size": "M",
                    "color": "Black",
                    "stock": 4,
                    "is_unassigned": False,
                    "stock_pool_id": None,
                },
                {
                    "id": 202,
                    "product_id": 2,
                    "seller_id": 88,
                    "size": "L",
                    "color": "White",
                    "stock": 7,
                    "is_unassigned": False,
                    "stock_pool_id": None,
                },
            ],
        }

    def table(self, name):
        return _Query(self, name, self.tables.get(name, []))


class _AllowAll:
    async def check(self, *args, **kwargs):
        return RateLimitDecision(False, 60)


def _fake_parse_and_verify_init_data(value):
    identities = {
        "valid-owner": "111",
        "valid-foreign": "222",
        "valid-admin": "8730894327",
    }
    telegram_id = identities.get(value)
    return (telegram_id, None) if telegram_id else (None, "Invalid init_data")


def _client(monkeypatch):
    monkeypatch.setattr(
        account_reads_module,
        "parse_and_verify_init_data",
        _fake_parse_and_verify_init_data,
    )
    supabase = _Supabase()
    app = FastAPI()
    register_fastapi_account_reads(
        app,
        supabase_client=supabase,
        rate_limiter=_AllowAll(),
    )
    return TestClient(app), supabase


def test_favorites_list_is_buyer_owned_and_paginated(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/favorites/list",
        json={"init_data": "valid-owner", "limit": 1, "offset": 0},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["product_ids"] == ["1"]
    assert payload["pagination"] == {"limit": 1, "offset": 0, "has_more": True}


def test_shop_subscription_status_uses_authenticated_buyer(monkeypatch):
    client, _ = _client(monkeypatch)
    own = client.post(
        "/shop-subscriptions/status",
        json={"init_data": "valid-owner", "seller_id": 77},
    )
    foreign = client.post(
        "/shop-subscriptions/status",
        json={"init_data": "valid-owner", "seller_id": 88},
    )
    assert own.status_code == 200 and own.json()["subscribed"] is True
    assert foreign.status_code == 200 and foreign.json()["subscribed"] is False


def test_my_orders_never_reads_other_buyers_and_adds_shop_name(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post("/my-orders", json={"init_data": "valid-owner"})
    assert response.status_code == 200
    rows = response.json()["orders"]
    assert [row["id"] for row in rows] == ["order-owner"]
    assert rows[0]["shop_name"] == "DZ Owner"
    assert rows[0]["seller_telegram_id"] == "111"


def test_seller_orders_rechecks_ownership(monkeypatch):
    client, _ = _client(monkeypatch)
    own = client.post(
        "/seller-orders",
        json={"init_data": "valid-owner", "seller_id": 77},
    )
    foreign = client.post(
        "/seller-orders",
        json={"init_data": "valid-owner", "seller_id": 88},
    )
    assert own.status_code == 200
    assert [row["id"] for row in own.json()["orders"]] == ["order-owner"]
    assert foreign.status_code == 403


def test_seller_variants_are_scoped_to_owned_shop(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/seller-product-variants",
        json={"init_data": "valid-owner", "seller_id": 77},
    )
    assert response.status_code == 200
    assert [row["id"] for row in response.json()["variants"]] == [101]


def test_seller_profile_owner_and_superadmin_authority(monkeypatch):
    client, _ = _client(monkeypatch)
    owner_foreign = client.post(
        "/seller-profile",
        json={"init_data": "valid-owner", "seller_id": 88},
    )
    admin_foreign = client.post(
        "/seller-profile",
        json={"init_data": "valid-admin", "seller_id": 88},
    )
    assert owner_foreign.status_code == 404
    assert admin_foreign.status_code == 200
    assert admin_foreign.json()["seller"]["id"] == 88


def test_seller_scoped_reads_reject_float_seller_id(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/seller-orders",
        json={"init_data": "valid-owner", "seller_id": 77.5},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_SELLER_ID"


def test_account_reads_keep_invalid_json_contract(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post("/favorites/list", json=[None, None])
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_JSON"
