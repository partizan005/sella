from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_return_mutations as mutation_routes
import bot.fastapi_return_reads as read_routes
from bot.fastapi_server import (
    CANONICAL_ROUTE_TARGET,
    MIGRATION_PHASE,
    NATIVE_ROUTE_COUNT,
    create_app,
)


class _AllowAll:
    async def check(self, *args, **kwargs):
        return SimpleNamespace(limited=False, retry_after=60)


def _auth(value):
    identities = {"buyer": "500", "seller": "111"}
    telegram_id = identities.get(value)
    return (telegram_id, None) if telegram_id else (None, "invalid")


def _app(monkeypatch):
    app = FastAPI()
    client = object()
    monkeypatch.setattr(read_routes, "parse_and_verify_init_data", _auth)
    monkeypatch.setattr(mutation_routes, "parse_and_verify_init_data", _auth)
    read_routes.register_fastapi_return_reads(
        app, supabase_client=client, rate_limiter=_AllowAll()
    )
    mutation_routes.register_fastapi_return_mutations(
        app, supabase_client=client, rate_limiter=_AllowAll()
    )
    return app, TestClient(app)


def test_buyer_routes_ignore_frontend_buyer_and_seller_authority(monkeypatch):
    calls = []
    monkeypatch.setattr(
        read_routes,
        "buyer_returns_list_sync",
        lambda client, buyer, limit, offset: calls.append((buyer, limit, offset)) or [],
    )
    monkeypatch.setattr(
        mutation_routes,
        "create_return_request_sync",
        lambda client, **kwargs: calls.append(dict(kwargs)) or {
            "ok": True,
            "created": True,
            "request_id": "22222222-2222-4222-8222-222222222222",
        },
    )
    app, client = _app(monkeypatch)

    listed = client.post(
        "/returns/list",
        json={"init_data": "buyer", "buyer_telegram_id": "attacker", "seller_id": "88"},
    )
    created = client.post(
        "/returns/create",
        json={
            "init_data": "buyer",
            "buyer_telegram_id": "attacker",
            "seller_id": "88",
            "product_id": "forged",
            "unit_price": 1,
            "order_id": "order-1",
            "item_index": 0,
            "quantity": 1,
            "request_type": "return",
            "reason_code": "other",
            "idempotency_key": "11111111-1111-4111-8111-111111111111",
        },
    )

    assert listed.status_code == 200
    assert calls[0][0] == "500"
    assert created.status_code == 200
    create_call = calls[1]
    assert create_call["buyer_telegram_id"] == "500"
    assert "seller_id" not in create_call
    assert "product_id" not in create_call
    assert "unit_price" not in create_call


def test_seller_routes_re_resolve_ownership_and_reject_foreign_hint(monkeypatch):
    calls = []

    def resolve(client, telegram_id, requested_seller_id=None):
        if telegram_id == "111" and str(requested_seller_id or "") in {"", "77"}:
            return {
                "id": 77,
                "telegram_id": "111",
                "status": "active",
                "active": True,
            }, 1
        return None, 0

    monkeypatch.setattr(read_routes, "resolve_seller_for_user_sync", resolve)
    monkeypatch.setattr(mutation_routes, "resolve_seller_for_user_sync", resolve)
    monkeypatch.setattr(
        read_routes,
        "seller_returns_list_sync",
        lambda client, seller_id, limit, offset: calls.append((seller_id, limit, offset)) or [],
    )
    monkeypatch.setattr(
        mutation_routes,
        "seller_return_action_sync",
        lambda client, *args: calls.append(args) or {"ok": True, "status": "approved"},
    )
    app, client = _app(monkeypatch)

    foreign_list = client.post(
        "/seller-returns/list", json={"init_data": "seller", "seller_id": 88}
    )
    foreign_action = client.post(
        "/seller-returns/action",
        json={
            "init_data": "seller",
            "seller_id": 88,
            "return_request_id": "22222222-2222-4222-8222-222222222222",
            "action": "approve",
        },
    )
    owned = client.post(
        "/seller-returns/list", json={"init_data": "seller", "seller_id": 77}
    )
    owned_action = client.post(
        "/seller-returns/action",
        json={
            "init_data": "seller",
            "seller_id": 77,
            "return_request_id": "22222222-2222-4222-8222-222222222222",
            "action": "approve",
        },
    )

    assert foreign_list.status_code == 404
    assert foreign_action.status_code == 404
    assert owned.status_code == 200
    assert owned_action.status_code == 200
    assert calls == [
        ("77", 50, 0),
        (
            "77",
            "111",
            "22222222-2222-4222-8222-222222222222",
            "approve",
            None,
            None,
        ),
    ]


@pytest.mark.parametrize(
    ("status", "active"),
    [
        ("blocked", True),
        ("rejected", True),
        ("pending", True),
        ("active", False),
    ],
)
def test_seller_routes_deny_non_active_normal_return_authority(
    monkeypatch,
    status,
    active,
):
    calls = []

    def resolve(client, telegram_id, requested_seller_id=None):
        assert telegram_id == "111"
        assert str(requested_seller_id) == "77"
        return {
            "id": 77,
            "telegram_id": "111",
            "status": status,
            "active": active,
        }, 1

    monkeypatch.setattr(read_routes, "resolve_seller_for_user_sync", resolve)
    monkeypatch.setattr(mutation_routes, "resolve_seller_for_user_sync", resolve)
    monkeypatch.setattr(
        read_routes,
        "seller_returns_list_sync",
        lambda *args: calls.append(("list", args)) or [],
    )
    monkeypatch.setattr(
        mutation_routes,
        "seller_return_action_sync",
        lambda *args: calls.append(("action", args)) or {"ok": True},
    )
    app, client = _app(monkeypatch)

    listed = client.post(
        "/seller-returns/list",
        json={"init_data": "seller", "seller_id": 77},
    )
    acted = client.post(
        "/seller-returns/action",
        json={
            "init_data": "seller",
            "seller_id": 77,
            "return_request_id": "22222222-2222-4222-8222-222222222222",
            "action": "approve",
        },
    )

    assert listed.status_code == 403
    assert listed.json()["code"] == "SELLER_RETURN_ACCESS_DENIED"
    assert acted.status_code == 403
    assert acted.json()["code"] == "SELLER_RETURN_ACCESS_DENIED"
    assert calls == []


def test_arbitrary_status_actions_fail_before_database_call(monkeypatch):
    app, client = _app(monkeypatch)
    buyer = client.post(
        "/returns/action",
        json={
            "init_data": "buyer",
            "return_request_id": "22222222-2222-4222-8222-222222222222",
            "action": "completed",
        },
    )
    assert buyer.status_code == 400
    assert buyer.json()["code"] == "INVALID_RETURN_ACTION"


def test_successful_mutation_schedules_notification_once_after_result(monkeypatch):
    mutations = []
    scheduled = []

    def create(client, **kwargs):
        mutations.append(kwargs)
        return {
            "ok": True,
            "request_id": "22222222-2222-4222-8222-222222222222",
            "notification": {
                "event": "new_return_request",
                "target_telegram_id": "111",
            },
        }

    def capture(app, coroutine):
        scheduled.append(coroutine)
        coroutine.close()

    monkeypatch.setattr(mutation_routes, "create_return_request_sync", create)
    monkeypatch.setattr(mutation_routes, "_spawn_background", capture)
    app, client = _app(monkeypatch)
    response = client.post(
        "/returns/create",
        json={
            "init_data": "buyer",
            "order_id": "order-1",
            "item_index": 0,
            "quantity": 1,
            "request_type": "return",
            "reason_code": "other",
            "idempotency_key": "11111111-1111-4111-8111-111111111111",
        },
    )
    assert response.status_code == 200
    assert len(mutations) == 1
    assert len(scheduled) == 1


def test_canonical_runtime_registers_exact_launch2_route_delta():
    app = create_app(initialize_observability=False)
    operations = {
        f"{method} {route.path}"
        for route in app.routes
        if not route.path.startswith("/__fastapi/")
        for method in (route.methods or set())
    }
    assert {
        "POST /returns/list",
        "POST /returns/create",
        "POST /returns/action",
        "POST /seller-returns/list",
        "POST /seller-returns/action",
    }.issubset(operations)
    assert len(operations) == 51
    assert CANONICAL_ROUTE_TARGET == NATIVE_ROUTE_COUNT == 51
    assert MIGRATION_PHASE == "canonical-parity-51-of-51"
