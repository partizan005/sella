from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


@dataclass
class _Result:
    data: object


class _Query:
    def __init__(self, rows, *, fail=False):
        self.rows = list(rows)
        self.fail = fail
        self.ids = None

    def select(self, *_args, **_kwargs):
        return self

    def in_(self, field, values):
        assert field == "seller_id"
        self.ids = {str(value) for value in values}
        return self

    def execute(self):
        if self.fail:
            raise RuntimeError("configuration unavailable")
        rows = self.rows
        if self.ids is not None:
            rows = [row for row in rows if str(row.get("seller_id")) in self.ids]
        return _Result(rows)


class _Client:
    def __init__(self, rows, *, fail=False):
        self.rows = rows
        self.fail = fail

    def table(self, name):
        assert name == "store_merchandising"
        return _Query(self.rows, fail=self.fail)


def _payload():
    seller = {"id": 7, "shop_name": "DZ", "slug": "dz"}
    return {
        "ok": True,
        "products": [
            {"id": 1, "seller_id": 7, "sellers": dict(seller)},
            {"id": 2, "seller_id": 7, "sellers": dict(seller)},
        ],
        "variants": [],
        "shop": dict(seller),
    }


def test_legacy_adapter_enriches_existing_safe_sellers_without_filtering_products():
    from bot.aiohttp_catalog_merchandising import enrich_public_catalog_payload_sync

    payload = _payload()
    result = enrich_public_catalog_payload_sync(
        _Client([{"seller_id": 7, "is_visible": False, "is_featured": False, "position": 9, "version": 5}]),
        payload,
    )

    assert [row["id"] for row in result["products"]] == [1, 2]
    assert result["products"][0]["sellers"]["merchandising"] == {
        "visible": False,
        "featured": False,
        "position": 9,
    }
    assert result["shop"]["merchandising"] == {
        "visible": False,
        "featured": False,
        "position": 9,
    }
    assert "version" not in result["shop"]["merchandising"]


def test_legacy_adapter_uses_defaults_when_merchandising_lookup_fails():
    from bot.aiohttp_catalog_merchandising import enrich_public_catalog_payload_sync

    result = enrich_public_catalog_payload_sync(_Client([], fail=True), _payload())
    assert len(result["products"]) == 2
    assert result["shop"]["merchandising"] == {
        "visible": True,
        "featured": False,
        "position": 1000,
    }


def test_legacy_adapter_rejects_non_dict_payloads():
    from bot.aiohttp_catalog_merchandising import enrich_public_catalog_payload_sync

    with pytest.raises(TypeError):
        enrich_public_catalog_payload_sync(_Client([]), [])


def test_legacy_api_server_wires_public_catalog_merchandising_after_auth():
    source = (ROOT / "bot" / "api_server.py").read_text(encoding="utf-8")
    assert "enrich_public_catalog_payload_sync" in source
    assert "public_catalog_merchandising_middleware" in source
    assert "app.middlewares.append(public_catalog_merchandising_middleware)" in source


def test_legacy_api_server_makes_root_package_importable_before_control_plane():
    source = (ROOT / "bot" / "api_server.py").read_text(encoding="utf-8")
    root_marker = "ROOT_DIR = Path(__file__).resolve().parent.parent"
    path_marker = "sys.path.insert(0, str(ROOT_DIR))"
    control_marker = "from control_plane import register_control_plane"
    assert root_marker in source
    assert path_marker in source
    assert source.index(root_marker) < source.index(control_marker)
    assert source.index(path_marker) < source.index(control_marker)
