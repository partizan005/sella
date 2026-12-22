from __future__ import annotations

import asyncio
import time
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from bot import fastapi_dz_seller_webhook as seller_adapter
from bot import fastapi_server
from bot.platega_reconciliation import record_reconciliation_summary


SECRET = "dz_fastapi_webhook_secret_123"


class _FakeDispatcher:
    def __init__(self):
        self.workflow_data = {}
        self.started = 0
        self.stopped = 0
        self.updates = []

    async def emit_startup(self, **kwargs):
        self.started += 1
        assert kwargs["dispatcher"] is self
        assert kwargs["bot"] is not None

    async def emit_shutdown(self, **kwargs):
        self.stopped += 1

    def resolve_used_update_types(self):
        return ["message", "callback_query"]

    async def feed_raw_update(self, *, bot, update):
        self.updates.append(dict(update))
        return None

    async def silent_call_request(self, *, bot, result):
        raise AssertionError("unexpected TelegramMethod response in test")


class _FakeSession:
    def __init__(self):
        self.closed = 0

    async def close(self):
        self.closed += 1


class _FakeBot:
    def __init__(self):
        self.session = _FakeSession()
        self.webhook_url = ""
        self.set_calls = 0

    async def set_webhook(self, url, **kwargs):
        self.webhook_url = url
        self.set_calls += 1
        assert kwargs["secret_token"] == SECRET
        assert kwargs["drop_pending_updates"] is False

    async def get_webhook_info(self):
        return SimpleNamespace(
            url=self.webhook_url,
            pending_update_count=0,
        )


class _FakeSellerRuntime:
    def __init__(self):
        self.bot = _FakeBot()
        self.dp = _FakeDispatcher()
        self.configure_calls = 0

    async def configure_bot(self):
        self.configure_calls += 1


class _FakeReadinessResult:
    data = [{"lease_name": "dz-api"}]


class _FakeReadinessQuery:
    def select(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        return _FakeReadinessResult()


class _FakeSupabase:
    def table(self, name):
        assert name == "dz_runtime_leases"
        return _FakeReadinessQuery()


async def _idle_reconciliation(_supabase):
    record_reconciliation_summary({"seen": 0, "pending": 0, "finalized": 0, "errors": 0})
    await asyncio.Event().wait()


def test_shadow_fastapi_webhooks_are_mounted_but_side_effects_fail_closed(
    monkeypatch,
):
    monkeypatch.setenv("DZ_SELLER_WEBHOOK_ENABLED", "true")

    def forbidden_install(**kwargs):
        raise AssertionError("shadow FastAPI must not load seller runtime")

    async def forbidden_reconciliation(_supabase):
        raise AssertionError("shadow FastAPI must not start reconciliation")

    monkeypatch.setattr(
        seller_adapter,
        "install_seller_runtime",
        forbidden_install,
    )
    monkeypatch.setattr(
        fastapi_server,
        "run_platega_reconciliation_loop",
        forbidden_reconciliation,
    )

    with TestClient(
        fastapi_server.create_app(
            supabase_client=_FakeSupabase(),
            external_lifecycle_enabled=False,
            initialize_observability=False,
        )
    ) as client:
        seller = client.post(
            "/telegram/dz-seller/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
        )
        platega = client.post(
            "/payments/platega/callback",
            json={"id": "ignored"},
        )
        diagnostic = client.get("/__fastapi/health/live").json()

    assert seller.status_code == 503
    assert seller.json()["code"] == "FASTAPI_EXTERNAL_LIFECYCLE_INACTIVE"
    assert platega.status_code == 503
    assert diagnostic["external_lifecycle_enabled"] is False
    assert diagnostic["native_route_count"] == 55


def test_fastapi_seller_webhook_secret_background_dispatch_and_lifecycle(
    monkeypatch,
):
    monkeypatch.setenv("DZ_SELLER_WEBHOOK_ENABLED", "true")
    monkeypatch.setenv("DZ_SELLER_BOT_TOKEN", "123456:fake-dz-seller-token")
    monkeypatch.setenv(
        "DZ_SELLER_WEBHOOK_BASE_URL",
        "https://api.example.test",
    )
    monkeypatch.setenv("DZ_SELLER_WEBHOOK_SECRET", SECRET)

    runtime = _FakeSellerRuntime()
    bundle = SimpleNamespace(
        seller_runtime=runtime,
        stars_enabled=True,
        stars_status="ready",
        platega_enabled=True,
        platega_status="ready",
    )

    monkeypatch.setattr(
        seller_adapter,
        "install_seller_runtime",
        lambda **kwargs: bundle,
    )
    monkeypatch.setattr(
        fastapi_server,
        "run_platega_reconciliation_loop",
        _idle_reconciliation,
    )

    with TestClient(
        fastapi_server.create_app(
            supabase_client=_FakeSupabase(),
            external_lifecycle_enabled=True,
            initialize_observability=False,
        )
    ) as client:
        invalid = client.post(
            "/telegram/dz-seller/webhook",
            json={"update_id": 10},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
        )
        assert invalid.status_code == 401

        accepted = client.post(
            "/telegram/dz-seller/webhook",
            json={"update_id": 11},
            headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
        )
        assert accepted.status_code == 200
        assert accepted.json() == {}

        for _ in range(50):
            if runtime.dp.updates:
                break
            time.sleep(0.01)

        ready = client.get("/health/ready")
        assert ready.status_code == 200
        ready_payload = ready.json()
        assert ready_payload["checks"]["seller_webhook"]["status"] == "ready"
        assert ready_payload["checks"]["seller_payments"]["status"] == "ready"
        assert ready_payload["checks"]["external_lifecycle"]["status"] == "ready"

    assert runtime.dp.started == 1
    assert runtime.dp.stopped == 1
    assert runtime.dp.updates == [{"update_id": 11}]
    assert runtime.bot.set_calls >= 1
    assert runtime.bot.session.closed == 1
