from __future__ import annotations

from types import SimpleNamespace

import pytest

import bot.fastapi_product_create_service as create_service
from bot.fastapi_product_mutation_common import ProductMutationError


GENERAL_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/general.jpg"
COLOR_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/black.jpg"
OTHER_OWNED_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/orphan.jpg"


class Query:
    def __init__(self, client, table):
        self.client = client
        self.table = table
        self.action = "select"
        self.payload = None
        self.filters = []
        self.count_mode = None

    def select(self, *_args, **kwargs):
        self.action = "select"
        self.count_mode = kwargs.get("count")
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def insert(self, payload):
        self.action = "insert"
        self.payload = payload
        return self

    def delete(self):
        self.action = "delete"
        return self

    def execute(self):
        self.client.calls.append((self.table, self.action, self.payload, tuple(self.filters)))
        if self.table == "products" and self.action == "select" and self.count_mode == "exact":
            return SimpleNamespace(data=[], count=0)
        if self.table == "products" and self.action == "insert":
            self.client.insert_payload = self.payload
            return SimpleNamespace(data=[{"id": "p-new"}], count=1)
        return SimpleNamespace(data=[], count=1)


class RPC:
    def __init__(self, client, name, params):
        self.client = client
        self.name = name
        self.params = params

    def execute(self):
        self.client.calls.append(("rpc", self.name, self.params, ()))
        return SimpleNamespace(data={"ok": True})


class FakeClient:
    def __init__(self):
        self.calls = []
        self.insert_payload = None

    def table(self, name):
        return Query(self, name)

    def rpc(self, name, params):
        return RPC(self, name, params)


def seller():
    return {
        "id": "s1",
        "telegram_id": "111",
        "username": "seller",
        "status": "active",
        "plan": "free",
        "plan_expires_at": None,
    }


def patch_authority(monkeypatch):
    monkeypatch.setattr(
        create_service,
        "resolve_seller_for_user_sync",
        lambda _client, _telegram_id, _hint=None: (seller(), 1),
    )
    monkeypatch.setattr(
        create_service,
        "append_audit_event_sync",
        lambda *_args, **_kwargs: "audit-1",
    )


def payload(*, stock=2):
    return {
        "name": "Футболка",
        "price": 2000,
        "category": "clothes",
        "sizes": "M",
        "colors": "Black",
        "variants": [{"size": "M", "color": "Black", "stock": stock}],
        "photo": GENERAL_IMAGE,
        "photos": [GENERAL_IMAGE],
        "color_media": {"Black": [COLOR_IMAGE]},
    }


def test_create_allows_color_cover_with_empty_general_gallery(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    data = payload()
    data["photo"] = COLOR_IMAGE
    data["photos"] = []

    create_service.add_product_sync(client, "111", "s1", data, "", "ip")

    assert client.insert_payload["photo"] == COLOR_IMAGE
    assert client.insert_payload["photos"] == []
    assert client.insert_payload["color_media"] == {"Black": [COLOR_IMAGE]}


def test_create_rejects_cover_that_is_owned_but_not_retained_by_product(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    data = payload()
    data["photo"] = OTHER_OWNED_IMAGE

    with pytest.raises(ProductMutationError) as exc:
        create_service.add_product_sync(client, "111", "s1", data, "", "ip")

    assert exc.value.status == 400
    assert exc.value.code == "INVALID_PRODUCT_COVER"
    assert client.insert_payload is None


def test_create_requires_dedicated_media_for_new_positive_stock_color(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    data = payload()
    data["color_media"] = {}

    with pytest.raises(ProductMutationError) as exc:
        create_service.add_product_sync(client, "111", "s1", data, "", "ip")

    assert exc.value.status == 400
    assert exc.value.code == "COLOR_MEDIA_REQUIRED"
    assert "Black" in exc.value.message
    assert client.insert_payload is None


def test_create_allows_zero_stock_color_without_dedicated_media(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    data = payload(stock=0)
    data["color_media"] = {}

    create_service.add_product_sync(client, "111", "s1", data, "", "ip")

    assert client.insert_payload["photo"] == GENERAL_IMAGE
    assert client.insert_payload["photos"] == [GENERAL_IMAGE]
    assert client.insert_payload["color_media"] == {}


def test_create_rejects_product_with_no_retained_image(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    data = payload(stock=0)
    data["photo"] = None
    data["photos"] = []
    data["color_media"] = {}

    with pytest.raises(ProductMutationError) as exc:
        create_service.add_product_sync(client, "111", "s1", data, "", "ip")

    assert exc.value.status == 400
    assert exc.value.code == "PRODUCT_COVER_REQUIRED"
    assert client.insert_payload is None
