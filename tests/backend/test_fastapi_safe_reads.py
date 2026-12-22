from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_read_service as read_service
import bot.fastapi_safe_reads as safe_reads_module
from bot.fastapi_rate_limit import RateLimitDecision
from bot.fastapi_safe_reads import register_fastapi_safe_reads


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

    def is_(self, key, value):
        if value == "null":
            self.rows = [row for row in self.rows if row.get(key) is None]
        return self

    def order(self, key, desc=False):
        self.rows.sort(key=lambda row: str(row.get(key) or ""), reverse=bool(desc))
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
                    "slug": "dz-owner",
                    "description": "public",
                    "active": True,
                    "status": "active",
                    "private_note": "must-not-leak",
                    "created_at": "2026-01-01T00:00:00+00:00",
                },
                {
                    "id": 88,
                    "telegram_id": "222",
                    "shop_name": "Hidden Shop",
                    "slug": "hidden-shop",
                    "active": False,
                    "status": "blocked",
                    "created_at": "2026-01-02T00:00:00+00:00",
                },
            ],
            "marketplace_categories": [
                {
                    "code": "clothes",
                    "title": "Одежда",
                    "product_type": "clothes",
                    "is_visible": True,
                    "archived_at": None,
                    "position": 1,
                },
            ],
            "products": [
                {
                    "id": 1,
                    "name": "Published",
                    "seller_id": 77,
                    "category": "clothes",
                    "created_at": "2026-01-03T00:00:00+00:00",
                    "colors": "Black, White",
                    "color_media": {
                        "black": [
                            " https://cdn/black.jpg ",
                            "https://cdn/black.jpg",
                        ],
                        "Ghost": ["https://cdn/ghost.jpg"],
                    },
                    "extra_fields": {"is_published": True},
                    "private_product_note": "must-not-leak",
                },
                {
                    "id": 2,
                    "name": "Draft",
                    "seller_id": 77,
                    "category": "clothes",
                    "created_at": "2026-01-04T00:00:00+00:00",
                    "colors": "Black",
                    "color_media": {"Black": ["https://cdn/draft.jpg"]},
                    "extra_fields": {"is_published": False},
                },
                {
                    "id": 3,
                    "name": "Blocked seller product",
                    "seller_id": 88,
                    "category": "clothes",
                    "created_at": "2026-01-05T00:00:00+00:00",
                    "colors": "Black",
                    "color_media": {"Black": ["https://cdn/blocked.jpg"]},
                    "extra_fields": {},
                },
                {
                    "id": 4,
                    "name": "Malformed media",
                    "seller_id": 77,
                    "category": "clothes",
                    "created_at": "2026-01-06T00:00:00+00:00",
                    "colors": "Black",
                    "color_media": ["not-an-object"],
                    "extra_fields": {"is_published": True},
                },
            ],
            "product_variant_catalog": [
                {
                    "id": 101,
                    "product_id": 1,
                    "size": "M",
                    "color": "Black",
                    "stock": 4,
                    "is_unassigned": False,
                    "stock_pool_id": None,
                }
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
                    "id": 102,
                    "product_id": 2,
                    "seller_id": 77,
                    "size": None,
                    "color": None,
                    "stock": 0,
                    "is_unassigned": True,
                    "stock_pool_id": "legacy",
                },
            ],
            "home_banners": [
                {
                    "id": index,
                    "kicker": "DZ",
                    "title": f"Hero {index}",
                    "subtitle": "",
                    "image_url": f"https://cdn/{index}.jpg",
                    "cta_label": "Смотреть",
                    "target_type": "none",
                    "target_value": None,
                    "audience": {1: "men", 2: "women", 3: "kids", 4: "all"}[index],
                    "position": index,
                    "is_active": True,
                    "starts_at": None,
                    "ends_at": None,
                    "archived_at": None,
                    "created_at": f"2026-01-0{index}T00:00:00+00:00",
                }
                for index in (1, 2, 3, 4)
            ],
        }

    def table(self, name):
        return _Query(self, name, self.tables.get(name, []))


class _AllowAll:
    async def check(self, *args, **kwargs):
        return RateLimitDecision(False, 60)


class _RecordingAllowAll:
    def __init__(self):
        self.calls = []

    async def check(self, key, **kwargs):
        self.calls.append((key, dict(kwargs)))
        return RateLimitDecision(False, 60)


def _fake_parse_and_verify_init_data(value):
    identities = {
        "valid-owner": "111",
        "valid-foreign": "222",
        "valid-admin": "8730894327",
    }
    telegram_id = identities.get(value)
    return (telegram_id, None) if telegram_id else (None, "Invalid init_data")


def _client(monkeypatch, *, rate_limiter=None):
    monkeypatch.setattr(
        safe_reads_module,
        "parse_and_verify_init_data",
        _fake_parse_and_verify_init_data,
    )
    supabase = _Supabase()
    app = FastAPI()
    register_fastapi_safe_reads(
        app,
        supabase_client=supabase,
        rate_limiter=rate_limiter or _AllowAll(),
    )
    return TestClient(app), supabase


def test_public_catalog_filters_drafts_and_private_seller_fields(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.get("/public-catalog")
    assert response.status_code == 200
    payload = response.json()
    assert [row["id"] for row in payload["products"]] == [4, 1]
    assert [row["id"] for row in payload["variants"]] == [101]
    assert payload["shop"] is None
    seller = payload["products"][0]["sellers"]
    assert seller["shop_name"] == "DZ Owner"
    assert "telegram_id" not in seller
    assert "private_note" not in seller
    assert "color_media" not in read_service.PUBLIC_PRODUCT_FIELDS


def test_public_home_returns_available_audience_slots_and_all_fallback_signal(monkeypatch):
    client, supabase = _client(monkeypatch)
    response = client.get("/public/home")
    assert response.status_code == 200
    payload = response.json()
    assert payload["complete"] is True
    assert payload["fallback_required"] is False
    assert len(payload["banners"]) == 4
    assert [row["audience"] for row in payload["banners"]] == ["men", "women", "kids", "all"]
    assert payload["promos"]["all"]["fallback"] is True

    supabase.tables["home_banners"] = supabase.tables["home_banners"][:2]
    fallback = client.get("/public/home").json()
    assert fallback["complete"] is False
    assert fallback["fallback_required"] is True
    assert [row["audience"] for row in fallback["banners"]] == ["men", "women"]


def test_session_context_is_telegram_authoritative(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post("/session-context", json={"init_data": "valid-owner"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["telegram_id"] == "111"
    assert payload["is_superadmin"] is False
    assert payload["seller"]["id"] == 77


def test_verify_seller_rejects_foreign_and_invalid_hints(monkeypatch):
    client, _ = _client(monkeypatch)
    foreign = client.post(
        "/verify-seller",
        json={"init_data": "valid-owner", "seller_id": 88},
    )
    assert foreign.status_code == 404

    invalid = client.post(
        "/verify-seller",
        json={"init_data": "valid-owner", "seller_id": 77.5},
    )
    assert invalid.status_code == 400
    assert invalid.json()["code"] == "INVALID_SELLER_ID"


def test_seller_products_returns_owned_products_and_exact_variants(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post(
        "/seller-products",
        json={"init_data": "valid-owner", "seller_id": 77},
    )
    assert response.status_code == 200
    payload = response.json()
    assert {row["id"] for row in payload["products"]} == {1, 2, 4}
    assert {row["id"] for row in payload["variants"]} == {101, 102}


def test_non_object_json_keeps_invalid_json_contract(monkeypatch):
    client, _ = _client(monkeypatch)
    response = client.post("/session-context", json=[None, None])
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_JSON"


def test_public_product_media_service_returns_only_sanitized_public_mapping():
    supabase = _Supabase()
    payload = read_service.public_product_media_sync(supabase, "1")
    assert set(payload) == {"product_id", "color_media"}
    assert str(payload["product_id"]) == "1"
    assert payload["color_media"] == {"Black": ["https://cdn/black.jpg"]}
    assert "private_product_note" not in payload


def test_public_product_media_service_hides_unpublished_and_inactive_seller_products():
    supabase = _Supabase()
    assert read_service.public_product_media_sync(supabase, "2") is None
    assert read_service.public_product_media_sync(supabase, "3") is None
    assert read_service.public_product_media_sync(supabase, "999") is None


def test_public_product_media_service_contains_malformed_stored_mapping():
    supabase = _Supabase()
    payload = read_service.public_product_media_sync(supabase, "4")
    assert payload == {"product_id": "4", "color_media": {}}


def test_public_product_media_http_validates_id_before_db_and_returns_mapping(monkeypatch):
    client, supabase = _client(monkeypatch)
    response = client.get("/public/product-media?product_id=1")
    assert response.status_code == 200
    assert response.json()["color_media"] == {"Black": ["https://cdn/black.jpg"]}

    supabase.reads.clear()
    invalid = client.get("/public/product-media?product_id=abc")
    assert invalid.status_code == 400
    assert supabase.reads == []

    oversized = client.get("/public/product-media?product_id=" + "9" * 20)
    assert oversized.status_code == 400
    assert supabase.reads == []


def test_public_product_media_http_uses_generic_404_for_hidden_and_unknown(monkeypatch):
    client, _ = _client(monkeypatch)
    hidden = client.get("/public/product-media?product_id=2")
    unknown = client.get("/public/product-media?product_id=999")
    assert hidden.status_code == 404
    assert unknown.status_code == 404
    assert hidden.json() == unknown.json()


def test_public_product_media_http_uses_ip_scoped_rate_limit_key(monkeypatch):
    limiter = _RecordingAllowAll()
    client, _ = _client(monkeypatch, rate_limiter=limiter)
    monkeypatch.setattr(safe_reads_module, "client_ip", lambda _request: "203.0.113.7")
    response = client.get("/public/product-media?product_id=1")
    assert response.status_code == 200
    assert limiter.calls[0][0] == "public-product-media:203.0.113.7"


def test_public_product_media_http_contains_internal_exception(monkeypatch):
    client, _ = _client(monkeypatch)

    def explode(*_args, **_kwargs):
        raise RuntimeError("secret database detail")

    monkeypatch.setattr(
        safe_reads_module,
        "public_product_media_sync",
        explode,
        raising=False,
    )
    response = client.get("/public/product-media?product_id=1")
    assert response.status_code == 500
    assert "secret database detail" not in response.text
    assert response.json()["ok"] is False
