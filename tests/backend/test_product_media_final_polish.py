from __future__ import annotations

from types import SimpleNamespace

import pytest

import bot.fastapi_product_create_service as create_service
import bot.fastapi_product_update_service as update_service
from bot.fastapi_product_mutation_common import ProductMutationError


GENERAL_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/general.jpg"
COLOR_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/black.jpg"
WHITE_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/white.jpg"
BROWN_IMAGE = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/brown.jpg"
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

    def is_(self, key, value):
        self.filters.append((key, value))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args):
        return self

    def insert(self, payload):
        self.action = "insert"
        self.payload = payload
        return self

    def update(self, payload):
        self.action = "update"
        self.payload = payload
        return self

    def delete(self):
        self.action = "delete"
        return self

    def execute(self):
        self.client.calls.append((self.table, self.action, self.payload, tuple(self.filters)))
        if self.table == "marketplace_categories" and self.action == "select":
            rows = [{
                "code": "clothes",
                "title": "Одежда",
                "product_type": "clothes",
                "is_visible": True,
                "archived_at": None,
            }]
            return SimpleNamespace(data=rows, count=len(rows))
        if self.table == "marketplace_subcategories" and self.action == "select":
            return SimpleNamespace(data=[], count=0)
        if self.table == "products" and self.action == "select" and self.count_mode == "exact":
            return SimpleNamespace(data=[], count=0)
        if self.table == "products" and self.action == "select":
            rows = [self.client.product_row] if self.client.product_row else []
            return SimpleNamespace(data=rows, count=len(rows))
        if self.table == "product_variants" and self.action == "select":
            return SimpleNamespace(data=list(self.client.previous_variants), count=len(self.client.previous_variants))
        if self.table == "products" and self.action == "insert":
            self.client.insert_payload = self.payload
            return SimpleNamespace(data=[{"id": "p-new"}], count=1)
        if self.table == "products" and self.action == "update":
            self.client.update_payload = self.payload
            return SimpleNamespace(data=[], count=1)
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
        self.update_payload = None
        self.product_row = None
        self.previous_variants = []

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
    for module in (create_service, update_service):
        monkeypatch.setattr(
            module,
            "resolve_seller_for_user_sync",
            lambda _client, _telegram_id, _hint=None: (seller(), 1),
        )
        monkeypatch.setattr(
            module,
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


def existing_product(*, colors="Black", color_media=None):
    return {
        "id": "p1",
        "price": 2000,
        "category": "clothes",
        "subcategory": None,
        "previous_price": None,
        "price_drop_sent": False,
        "extra_fields": {"is_published": True},
        "photo": GENERAL_IMAGE,
        "photos": [GENERAL_IMAGE],
        "video_url": None,
        "color_media": color_media or {},
        "stock": 0,
        "size_stock": {"M": 2},
        "sizes": "M",
        "colors": colors,
    }


def update_payload(*, colors="Black", variants=None, color_media_marker=False):
    data = {
        "id": "p1",
        "name": "Футболка",
        "price": 2000,
        "category": "clothes",
        "photo": GENERAL_IMAGE,
        "photos": [GENERAL_IMAGE],
        "extra_fields": {"is_published": True},
    }
    if variants is not None:
        data["sizes"] = "M"
        data["colors"] = colors
        data["variants"] = variants
    if color_media_marker is not False:
        data["color_media"] = color_media_marker
    return data


def product_variant_reads(client):
    return [call for call in client.calls if call[0] == "product_variants" and call[1] == "select"]


def product_writes(client):
    return [call for call in client.calls if call[0] == "products" and call[1] == "update"]


def variant_rpcs(client):
    return [call for call in client.calls if call[0] == "rpc" and call[1] == "dz_replace_product_variants"]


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


def test_update_metadata_only_does_not_read_variants_or_force_legacy_color_media(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    client.product_row = existing_product(color_media={})
    client.previous_variants = [{"product_id": "p1", "seller_id": "s1", "color": "Black", "stock": 2}]

    update_service.update_product_sync(client, "111", "s1", update_payload(), "ip")

    assert not product_variant_reads(client)
    assert product_writes(client)


def test_update_inventory_reads_authoritative_previous_variants_and_grandfathers_active_color(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    client.product_row = existing_product(color_media={})
    client.previous_variants = [{"product_id": "p1", "seller_id": "s1", "color": "black", "stock": 2}]
    data = update_payload(
        colors="Black",
        variants=[{"size": "M", "color": "BLACK", "stock": 4}],
    )

    update_service.update_product_sync(client, "111", "s1", data, "ip")

    assert product_variant_reads(client), "inventory replacement must server-read previous product_variants"
    assert variant_rpcs(client)
    assert product_writes(client)


def test_update_requires_media_when_existing_color_transitions_zero_to_positive(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    client.product_row = existing_product(colors="Black,White", color_media={})
    client.previous_variants = [
        {"product_id": "p1", "seller_id": "s1", "color": "Black", "stock": 2},
        {"product_id": "p1", "seller_id": "s1", "color": "White", "stock": 0},
    ]
    data = update_payload(
        colors="Black,White",
        variants=[
            {"size": "M", "color": "Black", "stock": 2},
            {"size": "M", "color": "White", "stock": 1},
        ],
    )

    with pytest.raises(ProductMutationError) as exc:
        update_service.update_product_sync(client, "111", "s1", data, "ip")

    assert exc.value.code == "COLOR_MEDIA_REQUIRED"
    assert "White" in exc.value.message
    assert product_variant_reads(client)
    assert not variant_rpcs(client)
    assert not product_writes(client)


def test_update_requires_media_for_new_positive_stock_color(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    client.product_row = existing_product(colors="Black", color_media={})
    client.previous_variants = [{"product_id": "p1", "seller_id": "s1", "color": "Black", "stock": 2}]
    data = update_payload(
        colors="Black,Brown",
        variants=[
            {"size": "M", "color": "Black", "stock": 2},
            {"size": "M", "color": "Brown", "stock": 1},
        ],
    )

    with pytest.raises(ProductMutationError) as exc:
        update_service.update_product_sync(client, "111", "s1", data, "ip")

    assert exc.value.code == "COLOR_MEDIA_REQUIRED"
    assert "Brown" in exc.value.message
    assert not variant_rpcs(client)
    assert not product_writes(client)


def test_update_accepts_newly_sellable_color_once_dedicated_media_is_present(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    client.product_row = existing_product(colors="Black,White", color_media={})
    client.previous_variants = [
        {"product_id": "p1", "seller_id": "s1", "color": "Black", "stock": 2},
        {"product_id": "p1", "seller_id": "s1", "color": "White", "stock": 0},
    ]
    data = update_payload(
        colors="Black,White",
        variants=[
            {"size": "M", "color": "Black", "stock": 2},
            {"size": "M", "color": "White", "stock": 1},
        ],
        color_media_marker={"White": [WHITE_IMAGE]},
    )

    update_service.update_product_sync(client, "111", "s1", data, "ip")

    assert variant_rpcs(client)
    assert client.update_payload["color_media"] == {"White": [WHITE_IMAGE]}


def test_update_ignores_spoofed_previous_variants_from_frontend(monkeypatch):
    patch_authority(monkeypatch)
    client = FakeClient()
    client.product_row = existing_product(colors="Black,White", color_media={})
    client.previous_variants = [
        {"product_id": "p1", "seller_id": "s1", "color": "Black", "stock": 2},
        {"product_id": "p1", "seller_id": "s1", "color": "White", "stock": 0},
    ]
    data = update_payload(
        colors="Black,White",
        variants=[
            {"size": "M", "color": "Black", "stock": 2},
            {"size": "M", "color": "White", "stock": 3},
        ],
    )
    data["previous_variants"] = [
        {"size": "M", "color": "White", "stock": 99},
    ]

    with pytest.raises(ProductMutationError) as exc:
        update_service.update_product_sync(client, "111", "s1", data, "ip")

    assert exc.value.code == "COLOR_MEDIA_REQUIRED"
    assert product_variant_reads(client)
    assert not variant_rpcs(client)
    assert not product_writes(client)
