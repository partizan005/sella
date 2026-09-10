from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "bot" / "store_merchandising_service.py"


def _load_service():
    assert SERVICE.exists(), "UI18C store merchandising service is missing"
    spec = importlib.util.spec_from_file_location("ui18c_store_merchandising_service", SERVICE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, rows):
        self.rows = list(rows)
        self.ids = None

    def select(self, *_args, **_kwargs):
        return self

    def in_(self, field, values):
        assert field == "seller_id"
        self.ids = {str(value) for value in values}
        return self

    def execute(self):
        rows = self.rows
        if self.ids is not None:
            rows = [row for row in rows if str(row.get("seller_id")) in self.ids]
        return _Result(rows)


class _Client:
    def __init__(self, rows):
        self.rows = rows
        self.tables = []

    def table(self, name):
        self.tables.append(name)
        assert name == "store_merchandising"
        return _Query(self.rows)


def test_public_default_has_no_internal_version():
    service = _load_service()
    assert service.DEFAULT_STORE_MERCHANDISING == {
        "visible": True,
        "featured": False,
        "position": 1000,
    }
    assert "version" not in service.DEFAULT_STORE_MERCHANDISING


def test_batch_lookup_fills_missing_sellers_and_exposes_only_safe_fields():
    service = _load_service()
    client = _Client([
        {
            "seller_id": 1,
            "is_visible": False,
            "is_featured": False,
            "position": 4,
            "version": 7,
            "updated_by_telegram_id": "secret-admin",
        },
        {
            "seller_id": 3,
            "is_visible": True,
            "is_featured": True,
            "position": 1,
            "version": 2,
        },
        {"seller_id": "bad", "is_visible": True, "is_featured": True, "position": 1},
    ])

    result = service.public_store_merchandising_map_sync(client, [1, 2, 3])

    assert result == {
        "1": {"visible": False, "featured": False, "position": 4},
        "2": {"visible": True, "featured": False, "position": 1000},
        "3": {"visible": True, "featured": True, "position": 1},
    }
    assert client.tables == ["store_merchandising"]


def test_hidden_merchandising_is_not_product_publication_authority():
    service = _load_service()
    result = service.public_store_merchandising_map_sync(
        _Client([{"seller_id": 5, "is_visible": False, "is_featured": False, "position": 12}]),
        [5],
    )
    assert result["5"]["visible"] is False
    assert set(result["5"]) == {"visible", "featured", "position"}
