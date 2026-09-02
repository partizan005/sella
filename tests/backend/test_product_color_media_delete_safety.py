from __future__ import annotations

from types import SimpleNamespace

import pytest

import bot.fastapi_media_service as media_service
import bot.fastapi_product_delete_service as delete_service


GENERAL_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/general.jpg"
COLOR_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/black.jpg"
VIDEO = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/product-videos/sellers/s1/product-videos/demo.mp4"


class Query:
    def __init__(self, client, table):
        self.client = client
        self.table = table
        self.action = "select"
        self.filters = []

    def select(self, *_args, **_kwargs):
        self.action = "select"
        return self

    def delete(self):
        self.action = "delete"
        return self

    def eq(self, key, value):
        self.filters.append((key, str(value)))
        return self

    def limit(self, _value):
        return self

    def execute(self):
        self.client.calls.append((self.table, self.action, tuple(self.filters)))
        rows = [dict(row) for row in self.client.rows.get(self.table, [])]
        for key, value in self.filters:
            rows = [row for row in rows if str(row.get(key)) == value]
        if self.action == "select":
            return SimpleNamespace(data=rows)
        if self.action == "delete":
            return SimpleNamespace(data=[])
        raise AssertionError(self.action)


class Client:
    def __init__(self, *, sellers=None, products=None):
        self.rows = {
            "sellers": list(sellers or []),
            "products": list(products or []),
        }
        self.calls = []

    def table(self, name):
        return Query(self, name)


def test_media_reference_scan_detects_url_used_only_by_color_media():
    client = Client(
        sellers=[{"id": "s1", "logo": None}],
        products=[{
            "id": "p1",
            "seller_id": "s1",
            "photo": GENERAL_IMAGE,
            "photos": [GENERAL_IMAGE],
            "video_url": None,
            "color_media": {"Black": [COLOR_IMAGE]},
        }],
    )

    assert media_service._media_url_is_referenced_sync(client, "s1", COLOR_IMAGE) is True


def test_media_reference_scan_ignores_malformed_nested_non_gallery_data():
    client = Client(
        sellers=[{"id": "s1", "logo": None}],
        products=[{
            "id": "p1",
            "seller_id": "s1",
            "photo": GENERAL_IMAGE,
            "photos": [],
            "video_url": None,
            "color_media": {"Broken": {"nested": COLOR_IMAGE}},
        }],
    )

    assert media_service._media_url_is_referenced_sync(client, "s1", COLOR_IMAGE) is False


def test_product_delete_collects_color_only_media_and_deduplicates(monkeypatch):
    client = Client(
        products=[{
            "id": "p1",
            "seller_id": "s1",
            "photo": GENERAL_IMAGE,
            "photos": [GENERAL_IMAGE],
            "video_url": VIDEO,
            "color_media": {
                "Black": [COLOR_IMAGE, GENERAL_IMAGE],
                "White": [COLOR_IMAGE],
            },
        }],
    )
    monkeypatch.setattr(
        delete_service,
        "resolve_seller_for_user_sync",
        lambda _client, _telegram_id, _requested: ({"id": "s1"}, 1),
    )
    monkeypatch.setattr(
        delete_service,
        "append_audit_event_sync",
        lambda _client, **_kwargs: "audit-1",
    )

    result = delete_service.delete_product_sync(
        client,
        "42",
        "s1",
        "p1",
        "1.2.3.4",
    )

    assert result.media_urls == (GENERAL_IMAGE, COLOR_IMAGE, VIDEO)
    assert len(result.media_urls) == len(set(result.media_urls))
