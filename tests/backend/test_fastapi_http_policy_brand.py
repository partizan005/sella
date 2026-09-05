from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from bot import fastapi_http_policy as policy


def test_telegram_only_public_route_exposes_only_canonical_dz_subject(monkeypatch):
    monkeypatch.setattr(
        policy,
        "parse_and_verify_init_data",
        lambda value: ("900000001", None),
    )

    app = FastAPI()
    app.add_middleware(policy.DZFastAPIHTTPPolicyMiddleware)

    @app.get("/public-catalog")
    async def public_catalog(request: Request):
        return {
            "telegram_id": getattr(request.state, "dz_telegram_id", None),
            "legacy_state_present": hasattr(request.state, "nevo_telegram_id"),
        }

    client = TestClient(app)
    response = client.get(
        "/public-catalog",
        headers={"X-Telegram-Init-Data": "signed-test-payload"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "telegram_id": "900000001",
        "legacy_state_present": False,
    }
