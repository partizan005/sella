from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_product_mutations as mutations
from bot.fastapi_product_mutation_service import (
    ProductCreateResult,
    ProductDeleteResult,
    ProductUpdateResult,
)


class AllowLimiter:
    def __init__(self):
        self.calls = []

    async def check(self, key, **kwargs):
        self.calls.append((key, dict(kwargs)))
        return SimpleNamespace(limited=False, retry_after=60)


class DummyClient:
    pass


def build_client(monkeypatch, *, telegram_id="111"):
    app = FastAPI()
    limiter = AllowLimiter()
    mutations.register_fastapi_product_mutations(
        app,
        supabase_client=DummyClient(),
        rate_limiter=limiter,
    )
    monkeypatch.setattr(mutations, "parse_and_verify_init_data", lambda _value: (telegram_id, None))
    monkeypatch.setattr(
        mutations,
        "resolve_product_write_seller_sync",
        lambda _client, caller, hint=None: {"id": "s1", "telegram_id": caller, "status": "active"},
    )
    return TestClient(app), limiter


def base_payload():
    return {
        "init_data": "signed",
        "seller_id": "s1",
        "name": "Футболка",
        "price": 2000,
        "photo": "photo",
        "photos": ["photo"],
    }


def test_add_product_rate_limits_by_server_resolved_seller_and_service_rechecks(monkeypatch):
    client, limiter = build_client(monkeypatch)
    captured = []
    def add(_client, caller, seller_hint, data, username, address):
        captured.append((caller, seller_hint, data["name"], address))
        return ProductCreateResult(product_id="p1", seller_id="s1")
    monkeypatch.setattr(mutations, "add_product_sync", add)
    response = client.post("/add-product", json=base_payload())
    assert response.status_code == 200
    assert response.json() == {"ok": True, "id": "p1"}
    assert limiter.calls == [("seller-product-write:s1", {"max_calls": 30, "window": 60})]
    assert captured == [("111", "s1", "Футболка", "testclient")]


def test_spoofed_seller_hint_fails_before_rate_limit_or_mutation(monkeypatch):
    client, limiter = build_client(monkeypatch)
    monkeypatch.setattr(mutations, "resolve_product_write_seller_sync", lambda *_args: None)
    called = []
    monkeypatch.setattr(mutations, "add_product_sync", lambda *_args: called.append(True))
    payload = base_payload()
    payload["seller_id"] = "foreign"
    response = client.post("/add-product", json=payload)
    assert response.status_code == 403
    assert response.json()["error"] == "Seller not found"
    assert limiter.calls == []
    assert called == []


def test_update_price_drop_side_effect_failure_does_not_fail_database_mutation(monkeypatch):
    client, _ = build_client(monkeypatch)
    monkeypatch.setattr(
        mutations,
        "update_product_sync",
        lambda *_args: ProductUpdateResult(
            product_id="p1", seller_id="s1", product_name="Футболка",
            old_price=2000, new_price=1900, price_reduced=True,
        ),
    )
    async def fail(*_args, **_kwargs):
        raise RuntimeError("telegram provider secret")
    monkeypatch.setattr(mutations, "send_price_drop_notifications", fail)
    marked = []
    monkeypatch.setattr(mutations, "mark_price_drop_sent_sync", lambda *_args: marked.append(True))
    payload = base_payload()
    payload["id"] = "p1"
    response = client.post("/update-product", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["price_drop"] is True
    assert body["notifications"] == {"recipients": 0, "sent": 0, "failed": 0}
    assert marked == []
    assert "secret" not in str(body).lower()


def test_delete_cleanup_failure_returns_success_and_records_count(monkeypatch):
    client, _ = build_client(monkeypatch)
    monkeypatch.setattr(
        mutations,
        "delete_product_sync",
        lambda *_args: ProductDeleteResult(
            product_id="p1", seller_id="s1", media_urls=("u1", "u2"),
            audit_request_id="audit-1", actor_telegram_id="111",
        ),
    )
    async def fail(*_args, **_kwargs):
        raise RuntimeError("storage outage")
    monkeypatch.setattr(mutations, "cleanup_deleted_product_media", fail)
    finalized = []
    monkeypatch.setattr(
        mutations,
        "finalize_delete_audit_sync",
        lambda _client, result, cleanup_failed, address: finalized.append((result.product_id, cleanup_failed, address)),
    )
    response = client.post("/delete-product", json={"init_data": "signed", "seller_id": "s1", "id": "p1"})
    assert response.status_code == 200
    assert response.json() == {"ok": True, "media_cleanup_failed": 2}
    assert finalized == [("p1", 2, "testclient")]


def test_invalid_telegram_auth_fails_closed_before_seller_lookup(monkeypatch):
    app = FastAPI()
    limiter = AllowLimiter()
    mutations.register_fastapi_product_mutations(app, supabase_client=DummyClient(), rate_limiter=limiter)
    monkeypatch.setattr(mutations, "parse_and_verify_init_data", lambda _value: (None, "invalid"))
    client = TestClient(app)
    response = client.post("/add-product", json=base_payload())
    assert response.status_code == 403
    assert response.json()["error"] == "Auth required"
    assert limiter.calls == []
