from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import bot.fastapi_admin_reads as admin_reads
import bot.fastapi_control_mutations as control_mutations
from bot.fastapi_read_service import ADMIN_CHAT_ID, CONTROL_PLANE_VERSION
from bot.fastapi_runtime_config import API_VERSION
from bot.store_merchandising_service import StoreMerchandisingError


ROOT = Path(__file__).resolve().parents[2]


class _Limiter:
    def __init__(self):
        self.calls = []

    async def check(self, key, **kwargs):
        self.calls.append((key, dict(kwargs)))
        return SimpleNamespace(limited=False, retry_after=60)


class _Client:
    pass


def _admin_app(monkeypatch, *, identity=None, list_payload=None):
    limiter = _Limiter()
    identity = str(ADMIN_CHAT_ID) if identity is None else identity
    monkeypatch.setattr(
        admin_reads,
        "parse_and_verify_init_data",
        lambda _value: (identity, None) if identity else (None, "invalid"),
    )
    monkeypatch.setattr(
        admin_reads,
        "list_store_controls_sync",
        lambda _client: list_payload or {
            "stores": [
                {
                    "seller_id": 7,
                    "shop_name": "DZ Store",
                    "slug": "dz-store",
                    "logo": None,
                    "product_count": 3,
                    "merchandising": {
                        "is_visible": True,
                        "is_featured": False,
                        "position": 1000,
                        "version": 0,
                    },
                }
            ]
        },
        raising=False,
    )
    app = FastAPI()
    admin_reads.register_fastapi_admin_reads(
        app,
        supabase_client=_Client(),
        rate_limiter=limiter,
    )
    return TestClient(app), limiter


def test_control_store_list_rejects_invalid_json_and_non_superadmin(monkeypatch):
    client, _ = _admin_app(monkeypatch, identity="999")
    invalid = client.post(
        "/control/stores/list",
        content=b"[]",
        headers={"content-type": "application/json"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["code"] == "INVALID_JSON"

    forbidden = client.post("/control/stores/list", json={"init_data": "signed"})
    assert forbidden.status_code == 403
    assert forbidden.json()["error"] == "Forbidden"


def test_control_store_list_uses_superadmin_rate_scope_and_shared_service(monkeypatch):
    client, limiter = _admin_app(monkeypatch)
    response = client.post("/control/stores/list", json={"init_data": "signed"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["stores"][0]["seller_id"] == 7
    assert payload["stores"][0]["product_count"] == 3
    assert payload["telegram_id"] == str(ADMIN_CHAT_ID)
    assert payload["control_plane_version"] == CONTROL_PLANE_VERSION
    assert payload["api_version"] == API_VERSION
    assert limiter.calls[0][0] == f"control-stores-read:{ADMIN_CHAT_ID}"


def _mutation_app(*, identity=None, save=None):
    limiter = _Limiter()
    identity = str(ADMIN_CHAT_ID) if identity is None else identity
    app = FastAPI()
    control_mutations.register_fastapi_control_mutations(
        app,
        supabase_client=_Client(),
        rate_limiter=limiter,
        verify_init_data=lambda _value: ((identity, None) if identity else (None, "invalid")),
    )
    if save is not None:
        control_mutations.save_store_merchandising_sync = save
    return TestClient(app), limiter


def test_control_store_save_rejects_invalid_json_and_non_superadmin():
    client, _ = _mutation_app(identity="999")
    invalid = client.post(
        "/control/stores/save",
        content=b"[]",
        headers={"content-type": "application/json"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["code"] == "INVALID_JSON"

    forbidden = client.post("/control/stores/save", json={"init_data": "signed"})
    assert forbidden.status_code == 403
    assert forbidden.json()["error"] == "Forbidden"


def test_control_store_save_delegates_authority_and_preserves_service_errors(monkeypatch):
    captured = {}

    def save(_client, actor, data, address):
        captured.update(actor=actor, data=dict(data), address=address)
        return {
            "unchanged": False,
            "store": {
                "seller_id": 7,
                "is_visible": True,
                "is_featured": True,
                "position": 2,
                "version": 1,
            },
        }

    monkeypatch.setattr(control_mutations, "save_store_merchandising_sync", save, raising=False)
    client, limiter = _mutation_app()
    response = client.post(
        "/control/stores/save",
        json={
            "init_data": "signed",
            "seller_id": 7,
            "is_visible": True,
            "is_featured": True,
            "position": 2,
            "expected_version": 0,
        },
    )
    assert response.status_code == 200
    assert response.json()["store"]["version"] == 1
    assert captured["actor"] == str(ADMIN_CHAT_ID)
    assert captured["data"]["seller_id"] == 7
    assert limiter.calls[0][0] == f"control-stores-write:{ADMIN_CHAT_ID}"

    def conflict(*_args, **_kwargs):
        raise StoreMerchandisingError(409, "changed", code="VERSION_CONFLICT")

    monkeypatch.setattr(control_mutations, "save_store_merchandising_sync", conflict, raising=False)
    conflict_client, _ = _mutation_app()
    conflict_response = conflict_client.post(
        "/control/stores/save",
        json={"init_data": "signed"},
    )
    assert conflict_response.status_code == 409
    assert conflict_response.json()["code"] == "VERSION_CONFLICT"


def test_aiohttp_store_control_routes_are_thin_shared_service_adapters():
    source = (ROOT / "bot" / "control_plane.py").read_text(encoding="utf-8")
    assert "from store_merchandising_service import" in source
    assert "list_store_controls_sync" in source
    assert "save_store_merchandising_sync" in source
    assert 'rate_scope="control-stores-read"' in source
    assert 'rate_scope="control-stores-write"' in source
    assert 'app.router.add_post("/control/stores/list", control_stores_list)' in source
    assert 'app.router.add_post("/control/stores/save", control_stores_save)' in source


def test_ui18c_routes_do_not_rewrite_historical_fapi_46_cutover_contract():
    source = (ROOT / "bot" / "fastapi_server.py").read_text(encoding="utf-8")
    assert "CANONICAL_ROUTE_TARGET = 46" in source
    assert "NATIVE_ROUTE_COUNT = 46" in source
    assert 'MIGRATION_PHASE = "canonical-parity-46-of-46"' in source
