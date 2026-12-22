from __future__ import annotations

from types import SimpleNamespace

import pytest

import bot.fastapi_product_mutation_service as service
import bot.fastapi_product_create_service as create_service
import bot.fastapi_product_update_service as update_service
import bot.fastapi_product_delete_service as delete_service


IMAGE_S1 = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s1/product-images/a.jpg"
IMAGE_S2 = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/s2/product-images/b.jpg"
VIDEO_S1 = "https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/product-videos/sellers/s1/product-videos/a.mp4"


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
        return self.client.execute_query(self)


class RPC:
    def __init__(self, client, name, params):
        self.client = client
        self.name = name
        self.params = params

    def execute(self):
        self.client.calls.append(("rpc", self.name, self.params, ()))
        failure = self.client.rpc_failures.get(self.name)
        if failure:
            raise RuntimeError(failure)
        return SimpleNamespace(data={"ok": True})


class FakeClient:
    def __init__(self):
        self.calls = []
        self.product_count = 0
        self.insert_error = None
        self.delete_error = None
        self.product_row = None
        self.rpc_failures = {}
        self.insert_id = "p-new"

    def table(self, name):
        return Query(self, name)

    def rpc(self, name, params):
        return RPC(self, name, params)

    def execute_query(self, query):
        if query.table == "marketplace_categories" and query.action == "select":
            rows = [{
                "code": "clothes",
                "title": "Одежда",
                "product_type": "clothes",
                "is_visible": True,
                "archived_at": None,
            }]
            return SimpleNamespace(data=rows, count=len(rows))
        if query.table == "marketplace_subcategories" and query.action == "select":
            return SimpleNamespace(data=[], count=0)
        if query.table == "products" and query.action == "select" and query.count_mode == "exact":
            return SimpleNamespace(data=[], count=self.product_count)
        if query.table == "products" and query.action == "select":
            rows = [self.product_row] if self.product_row else []
            return SimpleNamespace(data=rows, count=len(rows))
        if query.table == "products" and query.action == "insert":
            if self.insert_error:
                raise RuntimeError(self.insert_error)
            return SimpleNamespace(data=[{"id": self.insert_id}], count=1)
        if query.table == "products" and query.action == "delete":
            if self.delete_error:
                raise RuntimeError(self.delete_error)
            return SimpleNamespace(data=[], count=1)
        return SimpleNamespace(data=[], count=1)


def seller(status="active", plan="free"):
    return {
        "id": "s1",
        "telegram_id": "111",
        "username": "old",
        "status": status,
        "plan": plan,
        "plan_expires_at": None,
    }


def base_create_payload():
    return {
        "name": "Футболка",
        "price": 2000,
        "category": "clothes",
        "sizes": "M,L",
        "colors": "Black",
        "variants": [
            {"size": "M", "color": "Black", "stock": 2},
            {"size": "L", "color": "Black", "stock": 1},
        ],
        "photo": IMAGE_S1,
        "photos": [IMAGE_S1],
        "video_url": VIDEO_S1,
        "color_media": {"Black": [IMAGE_S1]},
    }


def patch_authority(monkeypatch, value):
    calls = []
    def resolve(_client, telegram_id, hint=None):
        calls.append((str(telegram_id), hint))
        return value, 1 if value else 0
    for module in (create_service, update_service, delete_service):
        monkeypatch.setattr(module, "resolve_seller_for_user_sync", resolve)
    return calls


def patch_audit(monkeypatch, return_value="audit-1"):
    calls = []
    def audit(_client, **kwargs):
        calls.append(kwargs)
        return return_value
    for module in (create_service, update_service, delete_service):
        monkeypatch.setattr(module, "append_audit_event_sync", audit)
    return calls


def test_add_product_rejects_spoofed_seller_before_any_product_write(monkeypatch):
    client = FakeClient()
    authority = patch_authority(monkeypatch, None)
    patch_audit(monkeypatch)
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "foreign-shop", base_create_payload(), "", "ip")
    assert exc.value.status == 403
    assert authority == [("111", "foreign-shop")]
    assert not any(call[0] == "products" and call[1] in {"insert", "update", "delete"} for call in client.calls)


def test_add_product_requires_active_seller_and_required_audit(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller(status="pending"))
    patch_audit(monkeypatch)
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", base_create_payload(), "", "ip")
    assert (exc.value.status, exc.value.message) == (403, "Seller not active")

    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch, return_value=None)
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", base_create_payload(), "", "ip")
    assert exc.value.code == "AUDIT_UNAVAILABLE"
    assert not any(call[0] == "products" and call[1] == "insert" for call in client.calls)


def test_add_product_rejects_foreign_media_and_enforces_plan_precheck(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["photo"] = IMAGE_S2
    payload["photos"] = [IMAGE_S2]
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", payload, "", "ip")
    assert exc.value.message == "Invalid product photo"

    client = FakeClient()
    client.product_count = 5
    patch_authority(monkeypatch, seller())
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", base_create_payload(), "", "ip")
    assert exc.value.message == "Plan limit reached: 5"


def test_add_product_preserves_db_quota_race_mapping(monkeypatch):
    client = FakeClient()
    client.insert_error = "DZ_ERROR:PRODUCT_PLAN_LIMIT:5"
    patch_authority(monkeypatch, seller())
    audits = patch_audit(monkeypatch)
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", base_create_payload(), "", "ip")
    assert exc.value.status == 403
    assert exc.value.code == "PRODUCT_PLAN_LIMIT"
    assert any(event.get("outcome") == "failure" for event in audits)


def test_add_product_passes_valid_exact_sku_price_overrides_to_rpc(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["variants"][0]["price_override"] = 2300

    service.add_product_sync(client, "111", "s1", payload, "", "ip")

    rpc = [call for call in client.calls if call[0] == "rpc" and call[1] == "dz_replace_product_variants"]
    assert rpc
    rows = rpc[-1][2]["p_variants"]
    assert rows[0]["price_override"] == 2300
    assert rows[1]["price_override"] is None


def test_add_product_rejects_invalid_exact_sku_price_before_write(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["variants"][0]["price_override"] = "2300.50"

    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", payload, "", "ip")

    assert exc.value.status == 400
    assert not any(call[0] == "products" and call[1] == "insert" for call in client.calls)


def test_add_product_calls_exact_sku_rpc_and_compensates_on_variant_failure(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    result = service.add_product_sync(client, "111", "s1", base_create_payload(), "newuser", "ip")
    assert result.product_id == "p-new"
    rpc = [call for call in client.calls if call[0] == "rpc" and call[1] == "dz_replace_product_variants"]
    assert len(rpc) == 1
    assert rpc[0][2]["p_seller_id"] == "s1"
    assert len(rpc[0][2]["p_variants"]) == 2

    client = FakeClient()
    client.rpc_failures["dz_replace_product_variants"] = "product_variants unavailable"
    patch_authority(monkeypatch, seller())
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", base_create_payload(), "", "ip")
    assert exc.value.status == 503
    assert any(call[0] == "products" and call[1] == "delete" for call in client.calls)


def test_update_metadata_only_never_replaces_inventory_but_full_edit_does(monkeypatch):
    client = FakeClient()
    client.product_row = {
        "id": "p1", "price": 2000, "previous_price": None, "price_drop_sent": False,
        "category": "clothes", "subcategory": None,
        "extra_fields": {"is_published": True}, "photo": IMAGE_S1, "photos": [IMAGE_S1],
        "video_url": None, "stock": 0, "size_stock": {"M": 2}, "sizes": "M", "colors": "Black",
        "color_media": {"Black": [IMAGE_S1]},
    }
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = {
        "id": "p1", "name": "Футболка", "price": 1900,
        "photo": IMAGE_S1, "photos": [IMAGE_S1], "extra_fields": {"is_published": True},
    }
    result = service.update_product_sync(client, "111", "s1", payload, "ip")
    assert result.price_reduced is True
    assert not any(call[0] == "rpc" and call[1] == "dz_replace_product_variants" for call in client.calls)

    client.calls.clear()
    payload.update({
        "sizes": "M", "colors": "Black",
        "variants": [{"size": "M", "color": "Black", "stock": 5}],
    })
    service.update_product_sync(client, "111", "s1", payload, "ip")
    assert any(call[0] == "rpc" and call[1] == "dz_replace_product_variants" for call in client.calls)


def test_update_maps_reserved_variant_conflict(monkeypatch):
    client = FakeClient()
    client.product_row = {
        "id": "p1", "price": 2000, "previous_price": None, "price_drop_sent": False,
        "category": "clothes", "subcategory": None,
        "extra_fields": {}, "photo": IMAGE_S1, "photos": [IMAGE_S1], "video_url": None,
        "stock": 0, "size_stock": {"M": 2}, "sizes": "M", "colors": "Black",
        "color_media": {"Black": [IMAGE_S1]},
    }
    client.rpc_failures["dz_replace_product_variants"] = "DZ_ERROR:RESERVED_VARIANT_CANNOT_BE_REMOVED"
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = {
        "id": "p1", "name": "Футболка", "price": 2000,
        "sizes": "L", "colors": "Black",
        "variants": [{"size": "L", "color": "Black", "stock": 1}],
        "photo": IMAGE_S1, "photos": [IMAGE_S1],
    }
    with pytest.raises(service.ProductMutationError) as exc:
        service.update_product_sync(client, "111", "s1", payload, "ip")
    assert exc.value.status == 409
    assert exc.value.code == "ACTIVE_VARIANT_RESERVATION"


def test_delete_maps_active_reservation_and_requires_audit(monkeypatch):
    client = FakeClient()
    client.product_row = {"id": "p1", "photo": IMAGE_S1, "photos": [IMAGE_S1], "video_url": VIDEO_S1}
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch, return_value=None)
    with pytest.raises(service.ProductMutationError) as exc:
        service.delete_product_sync(client, "111", "s1", "p1", "ip")
    assert exc.value.code == "AUDIT_UNAVAILABLE"
    assert not any(call[0] == "products" and call[1] == "delete" for call in client.calls)

    client.calls.clear()
    client.delete_error = "DZ_ERROR:PRODUCT_HAS_ACTIVE_RESERVATION"
    patch_audit(monkeypatch)
    with pytest.raises(service.ProductMutationError) as exc:
        service.delete_product_sync(client, "111", "s1", "p1", "ip")
    assert exc.value.status == 409
    assert exc.value.code == "ACTIVE_PRODUCT_RESERVATION"


def test_add_product_preserves_size_scheme_validation(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["extra_fields"] = {"size_scheme": "shoes_eu", "audience": "men"}
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", payload, "", "ip")
    assert exc.value.status == 400
    assert exc.value.code == "INVALID_SIZE_SCHEME"
    assert not any(call[0] == "products" and call[1] == "insert" for call in client.calls)


LEGACY_COLOR_IMAGE = "https://legacy.example.test/product-images/black-old.jpg"


def existing_editable_product(*, colors="Black", color_media=None):
    return {
        "id": "p1",
        "price": 2000,
        "previous_price": None,
        "price_drop_sent": False,
        "category": "clothes",
        "subcategory": None,
        "extra_fields": {"is_published": True},
        "photo": IMAGE_S1,
        "photos": [IMAGE_S1],
        "video_url": None,
        "stock": 0,
        "size_stock": {"M": 2},
        "sizes": "M",
        "colors": colors,
        "color_media": color_media or {},
    }


def base_update_payload():
    return {
        "id": "p1",
        "name": "Футболка",
        "price": 2000,
        "photo": IMAGE_S1,
        "photos": [IMAGE_S1],
        "extra_fields": {"is_published": True},
    }


def last_product_write(client, action):
    writes = [call for call in client.calls if call[0] == "products" and call[1] == action]
    assert writes, f"expected products {action} call"
    return writes[-1][2]


def test_add_product_persists_canonical_color_media_and_defaults_omission(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["color_media"] = {"black": [IMAGE_S1]}

    service.add_product_sync(client, "111", "s1", payload, "", "ip")

    assert last_product_write(client, "insert")["color_media"] == {"Black": [IMAGE_S1]}

    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    legacy_payload = base_create_payload()
    legacy_payload.pop("color_media", None)
    legacy_payload["variants"] = [
        {"size": "M", "color": "Black", "stock": 0},
        {"size": "L", "color": "Black", "stock": 0},
    ]
    service.add_product_sync(client, "111", "s1", legacy_payload, "", "ip")
    assert last_product_write(client, "insert")["color_media"] == {}


def test_add_product_rejects_foreign_and_unknown_color_media(monkeypatch):
    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["color_media"] = {"Black": [IMAGE_S2]}

    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", payload, "", "ip")
    assert exc.value.status == 400
    assert not any(call[0] == "products" and call[1] == "insert" for call in client.calls)

    client = FakeClient()
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_create_payload()
    payload["color_media"] = {"White": [IMAGE_S1]}
    with pytest.raises(service.ProductMutationError) as exc:
        service.add_product_sync(client, "111", "s1", payload, "", "ip")
    assert exc.value.status == 400


def test_update_explicit_color_media_replaces_and_empty_object_clears(monkeypatch):
    client = FakeClient()
    client.product_row = existing_editable_product(color_media={"Black": [LEGACY_COLOR_IMAGE]})
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_update_payload()
    payload["color_media"] = {"black": [IMAGE_S1]}

    service.update_product_sync(client, "111", "s1", payload, "ip")
    assert last_product_write(client, "update")["color_media"] == {"Black": [IMAGE_S1]}

    client.calls.clear()
    payload["color_media"] = {}
    service.update_product_sync(client, "111", "s1", payload, "ip")
    assert last_product_write(client, "update")["color_media"] == {}


def test_update_omitted_color_media_preserves_still_valid_mapping(monkeypatch):
    client = FakeClient()
    client.product_row = existing_editable_product(color_media={"Black": [IMAGE_S1]})
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)

    service.update_product_sync(client, "111", "s1", base_update_payload(), "ip")

    assert last_product_write(client, "update")["color_media"] == {"Black": [IMAGE_S1]}
    assert not any(call[0] == "rpc" and call[1] == "dz_replace_product_variants" for call in client.calls)


def test_old_client_inventory_edit_prunes_removed_color_mapping(monkeypatch):
    client = FakeClient()
    client.product_row = existing_editable_product(
        colors="Black,White",
        color_media={"Black": [IMAGE_S1], "White": [IMAGE_S1]},
    )
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_update_payload()
    payload.update({
        "sizes": "M",
        "colors": "Black",
        "variants": [{"size": "M", "color": "Black", "stock": 2}],
    })

    service.update_product_sync(client, "111", "s1", payload, "ip")

    assert last_product_write(client, "update")["color_media"] == {"Black": [IMAGE_S1]}


def test_update_allows_existing_legacy_color_media_url_to_survive(monkeypatch):
    client = FakeClient()
    client.product_row = existing_editable_product(color_media={"Black": [LEGACY_COLOR_IMAGE]})
    patch_authority(monkeypatch, seller())
    patch_audit(monkeypatch)
    payload = base_update_payload()
    payload["color_media"] = {"Black": [LEGACY_COLOR_IMAGE]}

    service.update_product_sync(client, "111", "s1", payload, "ip")

    assert last_product_write(client, "update")["color_media"] == {"Black": [LEGACY_COLOR_IMAGE]}
