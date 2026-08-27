from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_review_read_service as review_service_module
import bot.fastapi_review_reads as review_reads_module
from bot.fastapi_rate_limit import RateLimitDecision
from bot.fastapi_review_reads import register_fastapi_review_reads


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
                    "active": True,
                    "status": "active",
                    "rating_avg": 4.8,
                    "reviews_count": 3,
                },
                {
                    "id": 88,
                    "telegram_id": "222",
                    "shop_name": "Other Shop",
                    "active": True,
                    "status": "active",
                    "rating_avg": 4.0,
                    "reviews_count": 1,
                },
            ],
            "products": [
                {
                    "id": "p1",
                    "name": "Coat",
                    "seller_id": 77,
                    "rating_avg": 5,
                    "reviews_count": 1,
                    "extra_fields": {"is_published": True},
                    "sellers": {"active": True, "status": "active"},
                },
                {
                    "id": "p2",
                    "name": "Draft",
                    "seller_id": 77,
                    "rating_avg": 5,
                    "reviews_count": 1,
                    "extra_fields": {"is_published": False},
                    "sellers": {"active": True, "status": "active"},
                },
            ],
            "orders": [
                {
                    "id": "o1",
                    "seller_id": 77,
                    "buyer_telegram_id": "500",
                    "status": "✔️ Выполнен",
                    "created_at": "2026-08-03T00:00:00+00:00",
                    "total": 1200,
                    "items": [{"id": "p1", "name": "Coat", "qty": 2}],
                },
                {
                    "id": "o2",
                    "seller_id": 77,
                    "buyer_telegram_id": "500",
                    "status": "❌ Отменён",
                    "created_at": "2026-08-02T00:00:00+00:00",
                    "total": 900,
                    "items": [{"id": "p1", "qty": 1}],
                },
            ],
            "reviews": [
                {
                    "id": "r1",
                    "source_order_id": "o1",
                    "product_id": "p1",
                    "buyer_telegram_id": "500",
                    "verified_purchase": True,
                    "is_visible": True,
                    "stars": 5,
                    "comment": "Great",
                    "author_name": "Buyer",
                    "created_at": "2026-08-04T00:00:00+00:00",
                    "updated_at": None,
                },
                {
                    "id": "r2",
                    "source_order_id": "o1",
                    "product_id": "p1",
                    "buyer_telegram_id": "600",
                    "verified_purchase": True,
                    "is_visible": True,
                    "stars": 1,
                    "comment": "Other buyer",
                    "author_name": "Other",
                    "created_at": "2026-08-05T00:00:00+00:00",
                    "updated_at": None,
                },
            ],
            "product_events": [
                {"product_id": "p1", "event_type": "view"},
                {"product_id": "p1", "event_type": "view"},
                {"product_id": "p1", "event_type": "cart"},
            ],
            "favorites": [
                {"telegram_id": "701", "product_id": "p1"},
                {"telegram_id": "702", "product_id": "p1"},
            ],
        }

    def table(self, name):
        return _Query(self, name, self.tables.get(name, []))


class _AllowAll:
    async def check(self, *args, **kwargs):
        return RateLimitDecision(False, 60)


def _fake_parse_and_verify_init_data(value):
    identities = {
        "buyer": "500",
        "owner": "111",
        "foreign": "222",
    }
    telegram_id = identities.get(value)
    return (telegram_id, None) if telegram_id else (None, "Invalid init_data")


def _fake_resolve_seller(client, telegram_id, requested_seller_id=None):
    rows = [
        row
        for row in client.tables.get("sellers", [])
        if str(row.get("telegram_id")) == str(telegram_id)
    ]
    if requested_seller_id not in (None, ""):
        rows = [
            row
            for row in rows
            if str(row.get("id")) == str(requested_seller_id)
        ]
    return (dict(rows[0]), len(rows)) if rows else (None, 0)


def _client(monkeypatch):
    monkeypatch.setattr(
        review_reads_module,
        "parse_and_verify_init_data",
        _fake_parse_and_verify_init_data,
    )
    monkeypatch.setattr(
        review_reads_module,
        "resolve_seller_for_user_sync",
        _fake_resolve_seller,
    )
    monkeypatch.setattr(
        review_service_module,
        "resolve_seller_for_user_sync",
        _fake_resolve_seller,
    )
    supabase = _Supabase()
    app = FastAPI()
    register_fastapi_review_reads(
        app,
        supabase_client=supabase,
        rate_limiter=_AllowAll(),
    )
    return TestClient(app), supabase


def test_reviews_check_is_exact_and_buyer_owned(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/reviews/check",
        json={
            "init_data": "buyer",
            "items": [{"order_id": "o1", "product_id": "p1"}],
        },
    )
    assert response.status_code == 200
    reviews = response.json()["reviews"]
    assert len(reviews) == 1
    assert reviews[0]["review_id"] == "r1"


def test_review_eligibility_uses_completed_exact_purchase(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/reviews/eligibility",
        json={"init_data": "buyer", "product_id": "p1"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["eligible"] is True
    assert payload["already_reviewed"] is True
    assert payload["review"]["review_id"] == "r1"


def test_public_reviews_filter_drafts_and_never_expose_buyer_id(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/reviews/public",
        json={"product_ids": ["p1", "p2"], "include_reviews": True},
    )
    assert response.status_code == 200
    payload = response.json()
    assert set(payload["summaries"]) == {"p1"}
    assert payload["summaries"]["p1"]["distribution"] == {
        "1": 1,
        "2": 0,
        "3": 0,
        "4": 0,
        "5": 1,
    }
    assert len(payload["reviews"]) == 2
    assert all("buyer_telegram_id" not in row for row in payload["reviews"])


def test_seller_analytics_rechecks_ownership_and_excludes_cancelled_revenue(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/seller-analytics",
        json={"init_data": "owner", "seller_id": 77},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"] == {
        "orders": 2,
        "active_orders": 1,
        "revenue": 1200,
        "views": 2,
        "favorites": 2,
        "carts": 1,
    }
    assert payload["product_stats"]["p1"]["units"] == 2
    assert payload["product_stats"]["p1"]["order"] == 1

    foreign = client.post(
        "/seller-analytics",
        json={"init_data": "owner", "seller_id": 88},
    )
    assert foreign.status_code == 404


def test_review_reads_keep_strict_json_and_seller_id_guards(monkeypatch):
    client, _ = _client(monkeypatch)
    invalid_json = client.post("/reviews/check", json=[None, None])
    assert invalid_json.status_code == 400
    assert invalid_json.json()["code"] == "INVALID_JSON"

    invalid_seller = client.post(
        "/seller-analytics",
        json={"init_data": "owner", "seller_id": 77.5},
    )
    assert invalid_seller.status_code == 400
    assert invalid_seller.json()["code"] == "INVALID_SELLER_ID"
