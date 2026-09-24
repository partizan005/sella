from __future__ import annotations

from datetime import datetime, timezone

import pytest

from bot.fastapi_admin_mutation_service import (
    AdminMutationError,
    PILOT10_MAX_SELLERS,
    _validate_pilot10_reservation_sync,
)
from bot.seller_plan_capabilities import (
    decorate_seller_entitlement,
    get_seller_plan_capability,
    public_seller_plan_catalog,
    seller_ai_enabled,
    seller_effective_plan,
    seller_product_limit,
)


def test_capability_matrix_matches_pilot2_contract():
    free = get_seller_plan_capability("free")
    start = get_seller_plan_capability("basic")
    growth = get_seller_plan_capability("pro")

    assert free.public_name == "Free"
    assert free.product_limit == 5
    assert free.ai_description is False

    assert start.public_name == "Start"
    assert start.product_limit == 30
    assert start.ai_description is False

    assert growth.public_name == "Growth"
    assert growth.product_limit is None
    assert growth.ai_description is True

    assert [row["name"] for row in public_seller_plan_catalog()] == [
        "Free",
        "Start",
        "Growth",
    ]


def test_expired_growth_becomes_free_everywhere():
    seller = {
        "plan": "pro",
        "plan_expires_at": "2026-09-20T00:00:00+00:00",
    }
    now = datetime(2026, 9, 21, tzinfo=timezone.utc)

    assert seller_effective_plan(seller, now=now) == "free"
    assert seller_product_limit({
        **seller,
        "plan_expires_at": "2020-01-01T00:00:00+00:00",
    }) == 5
    assert seller_ai_enabled(seller, now=now) is False

    decorated = decorate_seller_entitlement(seller, now=now)
    assert decorated["effective_plan"] == "free"
    assert decorated["effective_plan_name"] == "Free"
    assert decorated["effective_plan_expired"] is True
    assert decorated["effective_product_limit"] == 5
    assert decorated["effective_ai_enabled"] is False


class _Response:
    def __init__(self, data):
        self.data = data


class _AuditQuery:
    def __init__(self, rows):
        self.rows = rows

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, key, value):
        self.rows = [row for row in self.rows if row.get(key) == value]
        return self

    def order(self, key):
        self.rows = sorted(self.rows, key=lambda row: row.get(key) or 0)
        return self

    def execute(self):
        return _Response(list(self.rows))


class _SellerIdQuery:
    def __init__(self, seller_ids):
        self.rows = [{"id": seller_id} for seller_id in seller_ids]

    def select(self, *_args, **_kwargs):
        return self

    def execute(self):
        return _Response(list(self.rows))


class _AuditClient:
    def __init__(self, rows, seller_ids=None):
        self.rows = rows
        self.seller_ids = (
            list(seller_ids)
            if seller_ids is not None
            else sorted({str(row.get("seller_id")) for row in rows if row.get("seller_id")})
        )

    def table(self, name):
        if name == "audit_logs":
            return _AuditQuery(list(self.rows))
        if name == "sellers":
            return _SellerIdQuery(self.seller_ids)
        raise AssertionError(name)


def _pilot_row(row_id, seller_id, request_id, outcome="requested"):
    return {
        "id": row_id,
        "seller_id": seller_id,
        "request_id": request_id,
        "action": "seller.change_plan",
        "outcome": outcome,
        "metadata": {"grant_reason": "pilot10"},
    }


def test_pilot10_allows_first_ten_unique_reservations():
    rows = [
        _pilot_row(index, f"seller-{index}", f"request-{index:02d}")
        for index in range(1, PILOT10_MAX_SELLERS + 1)
    ]
    _validate_pilot10_reservation_sync(
        _AuditClient(rows),
        seller_id=f"seller-{PILOT10_MAX_SELLERS}",
        request_id=f"request-{PILOT10_MAX_SELLERS:02d}",
    )


def test_pilot10_rejects_eleventh_unique_reservation():
    rows = [
        _pilot_row(index, f"seller-{index}", f"request-{index:02d}")
        for index in range(1, PILOT10_MAX_SELLERS + 2)
    ]
    with pytest.raises(AdminMutationError) as exc_info:
        _validate_pilot10_reservation_sync(
            _AuditClient(rows),
            seller_id=f"seller-{PILOT10_MAX_SELLERS + 1}",
            request_id=f"request-{PILOT10_MAX_SELLERS + 1:02d}",
        )
    assert exc_info.value.code == "PILOT10_FULL"


def test_pilot10_rejects_repeat_grant_for_same_seller():
    rows = [
        _pilot_row(1, "seller-1", "request-old"),
        _pilot_row(2, "seller-1", "request-new"),
    ]
    with pytest.raises(AdminMutationError) as exc_info:
        _validate_pilot10_reservation_sync(
            _AuditClient(rows),
            seller_id="seller-1",
            request_id="request-new",
        )
    assert exc_info.value.code == "PILOT10_ALREADY_GRANTED"


def test_failed_pilot10_request_releases_reservation():
    rows = [
        _pilot_row(1, "seller-1", "request-old", "requested"),
        _pilot_row(2, "seller-1", "request-old", "failure"),
        _pilot_row(3, "seller-1", "request-new", "requested"),
    ]
    _validate_pilot10_reservation_sync(
        _AuditClient(rows),
        seller_id="seller-1",
        request_id="request-new",
    )

class _WorkerResponse:
    def __init__(self, data):
        self.data = data


class _WorkerSellerQuery:
    def __init__(self, client):
        self.client = client
        self.rows = [dict(row) for row in client.sellers]
        self.update_data = None
        self.target_id = None

    def select(self, *_args, **_kwargs):
        return self

    def in_(self, key, values):
        allowed = set(values)
        self.rows = [row for row in self.rows if row.get(key) in allowed]
        return self

    def lte(self, key, value):
        self.rows = [
            row for row in self.rows
            if row.get(key) is not None and str(row.get(key)) <= str(value)
        ]
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, value):
        self.rows = self.rows[: int(value)]
        return self

    def update(self, data):
        self.update_data = dict(data)
        return self

    def eq(self, key, value):
        if self.update_data is not None and key == "id":
            self.target_id = str(value)
        else:
            self.rows = [row for row in self.rows if str(row.get(key)) == str(value)]
        return self

    def execute(self):
        if self.update_data is not None:
            for row in self.client.sellers:
                if str(row.get("id")) == self.target_id:
                    row.update(self.update_data)
            return _WorkerResponse([])
        return _WorkerResponse(list(self.rows))


class _WorkerClient:
    def __init__(self, sellers):
        self.sellers = sellers

    def table(self, name):
        assert name == "sellers"
        return _WorkerSellerQuery(self)


def test_expiry_worker_reconciles_paid_plan_to_free(monkeypatch):
    from bot import fastapi_workers

    sellers = [{
        "id": "seller-expired",
        "plan": "pro",
        "plan_expires_at": "2026-09-20T00:00:00+00:00",
    }]
    client = _WorkerClient(sellers)
    audit = []
    hide_calls = []

    def fake_audit(_client, **kwargs):
        audit.append(kwargs)
        return kwargs.get("request_id") or "expiry-request-0001"

    def fake_hide(_client, seller_id, limit, *, raise_on_error=False):
        hide_calls.append((seller_id, limit, raise_on_error))
        return 2

    monkeypatch.setattr(fastapi_workers, "append_audit_event_sync", fake_audit)
    monkeypatch.setattr(fastapi_workers, "hide_products_over_limit_sync", fake_hide)

    worker = fastapi_workers.FastAPIBackgroundWorkers(
        client_factory=lambda: client,
        config={},
    )
    reconciled, hidden = worker._reconcile_expired_seller_entitlements_sync()

    assert (reconciled, hidden) == (1, 2)
    assert sellers[0]["plan"] == "free"
    assert sellers[0]["plan_expires_at"] is None
    assert hide_calls == [("seller-expired", 5, True)]
    assert [entry["outcome"] for entry in audit] == ["requested", "success"]
    assert audit[-1]["metadata"]["previous_plan"] == "pro"
    assert audit[-1]["metadata"]["target_plan"] == "free"


def test_expiry_worker_does_not_touch_legacy_paid_plan_without_expiry(monkeypatch):
    from bot import fastapi_workers

    sellers = [{
        "id": "seller-legacy",
        "plan": "basic",
        "plan_expires_at": None,
    }]
    client = _WorkerClient(sellers)
    audit = []

    monkeypatch.setattr(
        fastapi_workers,
        "append_audit_event_sync",
        lambda _client, **kwargs: audit.append(kwargs) or "unexpected",
    )
    monkeypatch.setattr(
        fastapi_workers,
        "hide_products_over_limit_sync",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("must not hide")),
    )

    worker = fastapi_workers.FastAPIBackgroundWorkers(
        client_factory=lambda: client,
        config={},
    )
    reconciled, hidden = worker._reconcile_expired_seller_entitlements_sync()

    assert (reconciled, hidden) == (0, 0)
    assert sellers[0]["plan"] == "basic"
    assert sellers[0]["plan_expires_at"] is None
    assert audit == []




def test_deleted_test_seller_does_not_consume_pilot10_slot():
    rows = [_pilot_row(1, "seller-deleted", "request-deleted", "success")]
    rows.extend(
        _pilot_row(index + 1, f"seller-{index}", f"request-{index:02d}")
        for index in range(1, PILOT10_MAX_SELLERS + 1)
    )
    live_sellers = [f"seller-{index}" for index in range(1, PILOT10_MAX_SELLERS + 1)]

    _validate_pilot10_reservation_sync(
        _AuditClient(rows, seller_ids=live_sellers),
        seller_id=f"seller-{PILOT10_MAX_SELLERS}",
        request_id=f"request-{PILOT10_MAX_SELLERS:02d}",
    )
