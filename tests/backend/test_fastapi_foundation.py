from __future__ import annotations

import hashlib
import hmac
import json
import urllib.parse
from pathlib import Path

from fastapi.testclient import TestClient

from bot.fastapi_server import (
    CANONICAL_ROUTE_TARGET,
    NATIVE_ROUTE_COUNT,
    PRODUCTION_AUTHORITY,
    create_app,
    resolve_port,
)
from bot.fastapi_runtime_config import API_VERSION
from bot.fastapi_security import parse_and_verify_init_data


def _signed_init_data(*, bot_token: str, user: dict, auth_date: int) -> str:
    fields = {
        "auth_date": str(auth_date),
        "query_id": "AAE2E-FASTAPI",
        "user": json.dumps(user, ensure_ascii=False, separators=(",", ":")),
    }
    data_check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    signature = hmac.new(secret_key, data_check.encode("utf-8"), hashlib.sha256).hexdigest()
    return urllib.parse.urlencode({**fields, "hash": signature})


def test_fastapi_canonical_liveness_and_health_contract(monkeypatch):
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_dz_test")
    client = TestClient(create_app())
    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json() == {"ok": True}
    health = client.get("/health")
    payload = health.json()
    assert health.status_code == 200
    assert payload["ok"] is True
    assert payload["service"] == "dz-api"
    assert payload["api_version"] == API_VERSION
    assert payload["inventory"]["max_variants_per_product"] == 200
    assert payload["database"]["server_key_mode"] == "secret"
    assert payload["order_reservations"]["hours"] == 24


def test_fastapi_core_http_policy_preserves_request_id_and_cors():
    client = TestClient(create_app())
    request_id = "dz-request-12345678"
    response = client.get(
        "/health/live",
        headers={"X-Request-ID": request_id, "Origin": "https://web.telegram.org"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id
    assert response.headers["Access-Control-Allow-Origin"] == "https://web.telegram.org"
    assert response.headers["Access-Control-Allow-Methods"] == "GET, POST, OPTIONS"


def test_fastapi_preflight_and_legacy_subscription_tombstone():
    client = TestClient(create_app())
    preflight = client.options(
        "/send-order",
        headers={"Origin": "https://sella-chi.vercel.app"},
    )
    assert preflight.status_code == 200
    assert preflight.headers["Access-Control-Allow-Origin"] == "https://sella-chi.vercel.app"
    tombstone = client.post("/subscription-status", json={})
    assert tombstone.status_code == 410
    payload = tombstone.json()
    assert payload["code"] == "SELLER_SUBSCRIPTION_MOVED_TO_DZ_SELLER"
    assert payload["seller_bot_url"] == "https://t.me/dz_seller_bot"
    assert payload["recurring"] is False


def test_fastapi_share_redirect_is_preserved():
    client = TestClient(create_app(), follow_redirects=False)
    response = client.get("/share/shop/test-shop")
    assert response.status_code == 302
    assert response.headers["location"] == "https://t.me/dz_app_bot?startapp=shop_test-shop"


def test_fastapi_public_routes_fail_closed_without_telegram_auth(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123456:dz-fastapi-test-token")
    client = TestClient(create_app())
    denied = client.get("/public-catalog")
    assert denied.status_code == 403
    assert denied.json()["code"] == "TELEGRAM_ONLY"
    denied_media = client.get("/public/product-media?product_id=1")
    assert denied_media.status_code == 403
    assert denied_media.json()["code"] == "TELEGRAM_ONLY"
    signed = _signed_init_data(
        bot_token="123456:dz-fastapi-test-token",
        user={"id": 900000001},
        auth_date=1_800_000_000,
    )
    telegram_id, error = parse_and_verify_init_data(
        signed,
        bot_token="123456:dz-fastapi-test-token",
        now=1_800_000_030,
    )
    assert error is None
    assert telegram_id == "900000001"


def test_browser_api_client_marks_product_media_as_telegram_only():
    source = Path("webapp/js/api-client.js").read_text(encoding="utf-8")
    marker = "const TELEGRAM_ONLY_API_PATHS = new Set("
    assert marker in source
    telegram_only_block = source.split(marker, 1)[1].split(";", 1)[0]
    assert "'/public/product-media'" in telegram_only_block
    assert "X-Telegram-Init-Data" in source


def test_fastapi_generic_body_limit_rejects_oversized_request():
    client = TestClient(create_app())
    response = client.post(
        "/send-order",
        content=b"{}",
        headers={"Content-Length": str(256 * 1024 + 1)},
    )
    assert response.status_code == 413
    assert response.json()["code"] == "REQUEST_TOO_LARGE"


def test_fastapi_release_authority_does_not_enable_lifecycle_without_profile():
    client = TestClient(create_app())
    response = client.get("/__fastapi/health/live")
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "service": "dz-api-fastapi-migration",
        "migration_phase": "canonical-parity-55-of-55",
        "production_authority": True,
        "canonical_route_target": 55,
        "native_route_count": 55,
        "runtime_lifecycle_enabled": False,
        "external_lifecycle_enabled": False,
        "foundation_version": "FAPI.6.3",
    }
    assert CANONICAL_ROUTE_TARGET == 55
    assert NATIVE_ROUTE_COUNT == 55
    assert PRODUCTION_AUTHORITY is True
    assert client.get("/send-order").status_code == 405
    assert client.post("/add-product", json={}).status_code == 403
    assert client.post("/media/delete", json={}).status_code == 403
    assert client.post("/control/home/banners/save", json={}).status_code == 403
    assert client.post("/control/categories/list", json={}).status_code == 403
    assert client.post("/control/categories/save", json={}).status_code == 403
    assert client.post("/control/media/upload", content=b"").status_code == 403
    assert client.post("/generate-description", json={}).status_code == 403
    assert client.post("/seller-action", json={}).status_code == 403
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_fastapi_foundation_port_validation(monkeypatch):
    monkeypatch.setenv("PORT", "8181")
    assert resolve_port() == 8181
    monkeypatch.setenv("PORT", "0")
    try:
        resolve_port()
    except RuntimeError as error:
        assert "out of range" in str(error)
    else:
        raise AssertionError("PORT=0 must fail closed")


class _FakeResult:
    def __init__(self, data):
        self.data = data


class _FakeReadinessQuery:
    def __init__(self, *, fail=False):
        self.fail = fail

    def select(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        if self.fail:
            raise RuntimeError("database unavailable")
        return _FakeResult([{"lease_name": "dz-api"}])


class _FakeReadinessSupabase:
    def __init__(self, *, fail=False):
        self.fail = fail

    def table(self, name):
        assert name == "dz_runtime_leases"
        return _FakeReadinessQuery(fail=self.fail)


def test_fastapi_readiness_reuses_proven_probe_when_seller_webhook_disabled(monkeypatch):
    monkeypatch.delenv("DZ_SELLER_WEBHOOK_ENABLED", raising=False)
    client = TestClient(create_app(supabase_client=_FakeReadinessSupabase()))
    response = client.get("/health/ready")
    payload = response.json()
    assert response.status_code == 200
    assert payload["ok"] is True
    assert payload["ready"] is True
    assert payload["checks"]["database"]["status"] == "ready"
    assert payload["checks"]["seller_webhook"] == {
        "ok": True,
        "status": "disabled",
        "required": False,
    }
    assert payload["checks"]["seller_payments"]["status"] == "disabled"
    assert payload["request_id"] == response.headers["X-Request-ID"]


def test_fastapi_readiness_fails_closed_while_external_lifecycle_is_gated(monkeypatch):
    monkeypatch.setenv("DZ_SELLER_WEBHOOK_ENABLED", "true")
    client = TestClient(create_app(supabase_client=_FakeReadinessSupabase()))
    response = client.get("/health/ready")
    payload = response.json()
    assert response.status_code == 503
    assert payload["ready"] is False
    assert payload["checks"]["database"]["ok"] is True
    assert payload["checks"]["seller_webhook"]["ok"] is False
    assert payload["checks"]["seller_webhook"]["status"] == "config_invalid"
    assert payload["checks"]["seller_payments"]["status"] == "migration_inactive"


def test_fastapi_readiness_reports_database_failure(monkeypatch):
    monkeypatch.delenv("DZ_SELLER_WEBHOOK_ENABLED", raising=False)
    client = TestClient(create_app(supabase_client=_FakeReadinessSupabase(fail=True)))
    response = client.get("/health/ready")
    payload = response.json()
    assert response.status_code == 503
    assert payload["ready"] is False
    assert payload["checks"]["database"]["status"] == "unavailable"
