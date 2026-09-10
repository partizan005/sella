from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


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
    def __init__(self, client, name):
        self.client = client
        self.name = name
        self.filters = []
        self.orders = []
        self.limit_count = None
        self.operation = "select"
        self.payload = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, field, value):
        self.filters.append(("eq", field, value))
        return self

    def in_(self, field, values):
        self.filters.append(("in", field, list(values)))
        return self

    def order(self, field, desc=False):
        self.orders.append((field, bool(desc)))
        return self

    def limit(self, count):
        self.limit_count = int(count)
        return self

    def insert(self, payload):
        self.operation = "insert"
        self.payload = dict(payload)
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = dict(payload)
        return self

    @staticmethod
    def _same(field, left, right):
        if field in {"id", "seller_id"}:
            return str(left) == str(right)
        return left == right

    def _matches(self, row):
        for kind, field, value in self.filters:
            if kind == "eq" and not self._same(field, row.get(field), value):
                return False
            if kind == "in" and not any(self._same(field, row.get(field), item) for item in value):
                return False
        return True

    def execute(self):
        rows = self.client.data.setdefault(self.name, [])
        if self.operation == "insert":
            if self.name == "store_merchandising" and any(
                str(row.get("seller_id")) == str(self.payload.get("seller_id")) for row in rows
            ):
                raise RuntimeError("duplicate key")
            rows.append(dict(self.payload))
            return _Result([dict(self.payload)])

        matched = [row for row in rows if self._matches(row)]
        if self.operation == "update":
            updated = []
            for row in matched:
                row.update(self.payload)
                updated.append(dict(row))
            return _Result(updated)

        result = [dict(row) for row in matched]
        for field, desc in reversed(self.orders):
            result.sort(key=lambda row: str(row.get(field) or ""), reverse=desc)
        if self.limit_count is not None:
            result = result[: self.limit_count]
        return _Result(result)


class _Client:
    def __init__(self, **tables):
        self.data = {name: [dict(row) for row in rows] for name, rows in tables.items()}
        self.table_calls = []

    def table(self, name):
        self.table_calls.append(name)
        return _Query(self, name)


def _audit_recorder(result="req-1"):
    calls = []

    def record(_client, **kwargs):
        calls.append(dict(kwargs))
        return result

    return calls, record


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
    client = _Client(store_merchandising=[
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
    assert client.table_calls == ["store_merchandising"]


def test_hidden_merchandising_is_not_product_publication_authority():
    service = _load_service()
    result = service.public_store_merchandising_map_sync(
        _Client(store_merchandising=[
            {"seller_id": 5, "is_visible": False, "is_featured": False, "position": 12}
        ]),
        [5],
    )
    assert result["5"]["visible"] is False
    assert set(result["5"]) == {"visible", "featured", "position"}


def test_control_list_keeps_active_zero_product_seller_and_counts_only_published():
    service = _load_service()
    client = _Client(
        sellers=[
            {"id": 1, "shop_name": "Альфа", "slug": "alpha", "logo": "https://x/a.png", "active": True, "status": "active"},
            {"id": 2, "shop_name": "Бета", "slug": "beta", "logo": None, "active": True, "status": "active"},
            {"id": 3, "shop_name": "Скрытый", "slug": "hidden", "logo": None, "active": False, "status": "blocked"},
        ],
        products=[
            {"seller_id": 1, "extra_fields": {}},
            {"seller_id": 1, "extra_fields": {"is_published": False}},
            {"seller_id": 3, "extra_fields": {}},
        ],
        store_merchandising=[
            {"seller_id": 1, "is_visible": True, "is_featured": True, "position": 10, "version": 4}
        ],
    )

    payload = service.list_store_controls_sync(client)

    assert [store["seller_id"] for store in payload["stores"]] == [1, 2]
    assert payload["stores"][0]["product_count"] == 1
    assert payload["stores"][0]["merchandising"] == {
        "is_visible": True,
        "is_featured": True,
        "position": 10,
        "version": 4,
    }
    assert payload["stores"][1]["product_count"] == 0
    assert payload["stores"][1]["merchandising"] == {
        "is_visible": True,
        "is_featured": False,
        "position": 1000,
        "version": 0,
    }


def test_first_non_default_save_materializes_version_one_and_is_audit_gated(monkeypatch):
    service = _load_service()
    client = _Client(
        sellers=[{"id": 2, "shop_name": "Бета", "slug": "beta", "active": True, "status": "active"}],
        store_merchandising=[],
    )
    calls, audit = _audit_recorder()
    monkeypatch.setattr(service, "append_audit_event_sync", audit)

    result = service.save_store_merchandising_sync(
        client,
        "777",
        {"seller_id": "2", "is_visible": True, "is_featured": True, "position": 5, "expected_version": 0},
        "127.0.0.1",
    )

    assert result["unchanged"] is False
    assert result["store"] == {
        "seller_id": 2,
        "is_visible": True,
        "is_featured": True,
        "position": 5,
        "version": 1,
    }
    assert client.data["store_merchandising"][0]["created_by_telegram_id"] == "777"
    assert client.data["store_merchandising"][0]["updated_by_telegram_id"] == "777"
    assert [call["outcome"] for call in calls] == ["requested", "success"]
    assert all(call["entity_type"] == "store_merchandising" for call in calls)
    assert calls[0]["required"] is True
    assert calls[0]["metadata"] == {"changed_fields": ["is_featured", "position"]}


def test_unmaterialized_default_save_is_noop_version_zero_without_audit(monkeypatch):
    service = _load_service()
    client = _Client(sellers=[{"id": 2, "active": True, "status": "active"}], store_merchandising=[])
    calls, audit = _audit_recorder()
    monkeypatch.setattr(service, "append_audit_event_sync", audit)

    result = service.save_store_merchandising_sync(
        client,
        "777",
        {"seller_id": 2, "is_visible": True, "is_featured": False, "position": 1000, "expected_version": 0},
        None,
    )

    assert result == {
        "unchanged": True,
        "store": {"seller_id": 2, "is_visible": True, "is_featured": False, "position": 1000, "version": 0},
    }
    assert client.data["store_merchandising"] == []
    assert calls == []


def test_existing_save_requires_exact_version_and_increments_once(monkeypatch):
    service = _load_service()
    client = _Client(
        sellers=[{"id": 1, "active": True, "status": "active"}],
        store_merchandising=[{
            "seller_id": 1,
            "is_visible": True,
            "is_featured": False,
            "position": 1000,
            "version": 3,
            "created_by_telegram_id": "old",
            "updated_by_telegram_id": "old",
        }],
    )
    calls, audit = _audit_recorder("req-update")
    monkeypatch.setattr(service, "append_audit_event_sync", audit)

    result = service.save_store_merchandising_sync(
        client,
        "888",
        {"seller_id": 1, "is_visible": True, "is_featured": False, "position": 7, "expected_version": 3},
        None,
    )

    assert result["store"]["version"] == 4
    assert result["store"]["position"] == 7
    assert client.data["store_merchandising"][0]["created_by_telegram_id"] == "old"
    assert client.data["store_merchandising"][0]["updated_by_telegram_id"] == "888"
    assert [call["outcome"] for call in calls] == ["requested", "success"]

    with pytest.raises(service.StoreMerchandisingError) as error:
        service.save_store_merchandising_sync(
            client,
            "888",
            {"seller_id": 1, "is_visible": True, "is_featured": False, "position": 9, "expected_version": 3},
            None,
        )
    assert error.value.status == 409
    assert error.value.code == "VERSION_CONFLICT"


def test_existing_identical_save_is_noop_without_version_bump_or_audit(monkeypatch):
    service = _load_service()
    client = _Client(
        sellers=[{"id": 1, "active": True, "status": "active"}],
        store_merchandising=[{"seller_id": 1, "is_visible": True, "is_featured": False, "position": 8, "version": 2}],
    )
    calls, audit = _audit_recorder()
    monkeypatch.setattr(service, "append_audit_event_sync", audit)

    result = service.save_store_merchandising_sync(
        client,
        "888",
        {"seller_id": 1, "is_visible": True, "is_featured": False, "position": 8, "expected_version": 2},
        None,
    )

    assert result["unchanged"] is True
    assert result["store"]["version"] == 2
    assert calls == []


@pytest.mark.parametrize(
    "patch,status",
    [
        ({"seller_id": True}, 400),
        ({"seller_id": 999}, 404),
        ({"is_visible": "true"}, 400),
        ({"is_featured": 1}, 400),
        ({"position": -1}, 400),
        ({"position": 1000001}, 400),
        ({"is_visible": False, "is_featured": True}, 400),
        ({"expected_version": -1}, 400),
    ],
)
def test_save_validates_authoritative_identity_and_mutable_fields(patch, status):
    service = _load_service()
    client = _Client(sellers=[{"id": 1, "active": True, "status": "active"}], store_merchandising=[])
    data = {"seller_id": 1, "is_visible": True, "is_featured": False, "position": 1000, "expected_version": 0}
    data.update(patch)

    with pytest.raises(service.StoreMerchandisingError) as error:
        service.save_store_merchandising_sync(client, "777", data, None)
    assert error.value.status == status


def test_required_audit_failure_prevents_mutation(monkeypatch):
    service = _load_service()
    client = _Client(
        sellers=[{"id": 1, "active": True, "status": "active"}],
        store_merchandising=[{"seller_id": 1, "is_visible": True, "is_featured": False, "position": 1000, "version": 2}],
    )
    calls, audit = _audit_recorder(None)
    monkeypatch.setattr(service, "append_audit_event_sync", audit)

    with pytest.raises(service.StoreMerchandisingError) as error:
        service.save_store_merchandising_sync(
            client,
            "777",
            {"seller_id": 1, "is_visible": True, "is_featured": True, "position": 10, "expected_version": 2},
            None,
        )

    assert error.value.status == 503
    assert error.value.code == "AUDIT_UNAVAILABLE"
    assert client.data["store_merchandising"][0]["version"] == 2
    assert [call["outcome"] for call in calls] == ["requested"]
