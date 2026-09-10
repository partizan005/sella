from __future__ import annotations

from dataclasses import dataclass

import bot.fastapi_read_service as read_service


@dataclass
class _Result:
    data: object


class _Query:
    def __init__(self, client, name):
        self.client = client
        self.name = name
        self.rows = [dict(row) for row in client.tables.get(name, [])]
        self._limit = None
        self._range = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, key, value):
        self.rows = [row for row in self.rows if str(row.get(key)) == str(value)]
        return self

    def in_(self, key, values):
        expected = {str(value) for value in values}
        self.rows = [row for row in self.rows if str(row.get(key)) in expected]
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
        self.client.reads.append(self.name)
        if self.name == "store_merchandising" and self.client.fail_merchandising:
            raise RuntimeError("configuration unavailable")
        rows = self.rows
        if self._range is not None:
            start, end = self._range
            rows = rows[start : end + 1]
        if self._limit is not None:
            rows = rows[: self._limit]
        return _Result(rows)


class _Client:
    def __init__(self, *, fail_merchandising=False):
        self.fail_merchandising = fail_merchandising
        self.reads = []
        self.tables = {
            "sellers": [
                {
                    "id": 1,
                    "shop_name": "DZ Store",
                    "slug": "dz-store",
                    "description": "public",
                    "logo": "https://cdn/store.png",
                    "active": True,
                    "status": "active",
                    "rating": 4.8,
                    "rating_avg": 4.8,
                    "reviews_count": 10,
                }
            ],
            "products": [
                {"id": 11, "seller_id": 1, "name": "One", "created_at": "2026-09-10T01:00:00Z", "extra_fields": {}},
                {"id": 12, "seller_id": 1, "name": "Two", "created_at": "2026-09-10T02:00:00Z", "extra_fields": {"is_published": True}},
                {"id": 13, "seller_id": 1, "name": "Draft", "created_at": "2026-09-10T03:00:00Z", "extra_fields": {"is_published": False}},
            ],
            "product_variant_catalog": [],
            "store_merchandising": [
                {
                    "seller_id": 1,
                    "is_visible": False,
                    "is_featured": False,
                    "position": 7,
                    "version": 9,
                    "updated_by_telegram_id": "must-not-leak",
                }
            ],
        }

    def table(self, name):
        return _Query(self, name)


def test_public_catalog_attaches_only_safe_merchandising_without_filtering_products():
    client = _Client()
    payload = read_service.public_catalog_sync(client, "")

    assert [row["id"] for row in payload["products"]] == [12, 11]
    seller = payload["products"][0]["sellers"]
    assert seller["merchandising"] == {
        "visible": False,
        "featured": False,
        "position": 7,
    }
    assert set(seller["merchandising"]) == {"visible", "featured", "position"}
    assert "version" not in seller["merchandising"]
    assert "updated_by_telegram_id" not in seller["merchandising"]
    assert client.reads.count("store_merchandising") == 1


def test_selected_shop_gets_same_safe_merchandising_payload():
    payload = read_service.public_catalog_sync(_Client(), "dz-store")
    assert payload["shop"]["merchandising"] == {
        "visible": False,
        "featured": False,
        "position": 7,
    }
    assert [row["id"] for row in payload["products"]] == [12, 11]


def test_merchandising_lookup_failure_keeps_catalog_available_with_defaults():
    payload = read_service.public_catalog_sync(_Client(fail_merchandising=True), "")
    assert [row["id"] for row in payload["products"]] == [12, 11]
    assert payload["products"][0]["sellers"]["merchandising"] == {
        "visible": True,
        "featured": False,
        "position": 1000,
    }
