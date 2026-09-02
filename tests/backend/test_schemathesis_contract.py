from __future__ import annotations

import asyncio
import importlib
import queue
import re
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import schemathesis
from aiohttp import web
from hypothesis import HealthCheck, settings

from bot.fastapi_read_service import public_product_media_sync


ROOT = Path(__file__).resolve().parents[2]
OPENAPI_PATH = ROOT / "openapi/dz-api-safe.openapi.json"
SCHEMA = schemathesis.openapi.from_path(str(OPENAPI_PATH))


@dataclass
class _FakeResult:
    data: Any
    count: int = 0


class _ReadOnlyQuery:
    def __init__(self, owner: "ContractSupabase", name: str) -> None:
        self.owner = owner
        self.name = name

    def select(self, *args, **kwargs):
        return self

    def eq(self, *args, **kwargs):
        return self

    def in_(self, *args, **kwargs):
        return self

    def is_(self, *args, **kwargs):
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def range(self, *args, **kwargs):
        return self

    def execute(self):
        self.owner.reads.append(self.name)
        if self.name in {
            "products",
            "sellers",
            "home_banners",
            "nevo_runtime_leases",
            "product_variant_catalog",
        }:
            return _FakeResult([])
        raise AssertionError(f"unexpected table access in Schemathesis contract harness: {self.name}")


class ContractSupabase:
    """Read-only fake used by the local contract server."""

    def __init__(self) -> None:
        self.reads: list[str] = []

    def table(self, name: str):
        return _ReadOnlyQuery(self, name)

    def rpc(self, name: str, params: dict[str, Any] | None = None):
        raise AssertionError(f"RPC access is forbidden in Schemathesis safe contract tests: {name}")

    def __getattr__(self, name: str):
        raise AssertionError(f"unexpected Supabase capability in contract harness: {name}")


class _LocalAiohttpServer:
    def __init__(self, app: web.Application) -> None:
        self.app = app
        self.loop: asyncio.AbstractEventLoop | None = None
        self.runner: web.AppRunner | None = None
        self.thread: threading.Thread | None = None
        self.base_url = ""
        self._ready: queue.Queue[BaseException | None] = queue.Queue(maxsize=1)

    def start(self) -> str:
        def run() -> None:
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self.loop = loop
                self.runner = web.AppRunner(self.app, access_log=None)
                loop.run_until_complete(self.runner.setup())
                site = web.TCPSite(self.runner, host="127.0.0.1", port=0)
                loop.run_until_complete(site.start())
                sockets = list(getattr(site, "_server").sockets or [])
                if len(sockets) != 1:
                    raise RuntimeError("local aiohttp contract server did not expose exactly one socket")
                port = int(sockets[0].getsockname()[1])
                self.base_url = f"http://127.0.0.1:{port}"
                self._ready.put(None)
                loop.run_forever()
            except BaseException as error:
                try:
                    self._ready.put_nowait(error)
                except queue.Full:
                    pass
            finally:
                if self.loop is not None and self.runner is not None:
                    self.loop.run_until_complete(self.runner.cleanup())
                if self.loop is not None:
                    self.loop.close()

        self.thread = threading.Thread(target=run, name="dz-schemathesis-local", daemon=True)
        self.thread.start()
        result = self._ready.get(timeout=15)
        if result is not None:
            raise result
        if not self.base_url.startswith("http://127.0.0.1:"):
            raise RuntimeError("contract server escaped loopback")
        return self.base_url

    def stop(self) -> None:
        if self.loop is not None:
            self.loop.call_soon_threadsafe(self.loop.stop)
        if self.thread is not None:
            self.thread.join(timeout=15)
            if self.thread.is_alive():
                raise RuntimeError("local aiohttp contract server did not stop")


def _import_runtime_helpers(api_module):
    previous_api = sys.modules.get("api")
    previous_observability = sys.modules.get("observability")
    sys.modules["api"] = api_module
    sys.modules["observability"] = importlib.import_module("bot.observability")
    try:
        control_plane = importlib.import_module("bot.control_plane")
        readiness = importlib.import_module("bot.readiness")
    finally:
        if previous_api is None:
            sys.modules.pop("api", None)
        else:
            sys.modules["api"] = previous_api
        if previous_observability is None:
            sys.modules.pop("observability", None)
        else:
            sys.modules["observability"] = previous_observability
    control_plane.api = api_module
    return control_plane, readiness


def _fake_parse_and_verify_init_data(value):
    if isinstance(value, str) and value:
        return "555000111", None
    if value in (None, ""):
        return None, "Missing init_data"
    return None, "Invalid init_data"


@pytest.fixture
def contract_server(api_module, monkeypatch):
    fake_supabase = ContractSupabase()
    seller = {
        "id": 77,
        "telegram_id": "555000111",
        "shop_name": "DZ Contract Shop",
        "status": "active",
        "active": True,
    }

    monkeypatch.setattr(api_module, "supabase", fake_supabase)
    monkeypatch.setattr(api_module, "check_rate_limit", lambda *args, **kwargs: False)
    monkeypatch.setattr(api_module, "_local_check_rate_limit", lambda *args, **kwargs: False)
    monkeypatch.setattr(api_module, "parse_and_verify_init_data", _fake_parse_and_verify_init_data)
    monkeypatch.setattr(
        api_module,
        "resolve_seller_for_user",
        lambda telegram_id, requested_seller_id=None: (dict(seller), 1),
    )
    monkeypatch.setattr(api_module, "_fetch_product_variant_rows", lambda **kwargs: [])

    control_plane, readiness = _import_runtime_helpers(api_module)

    async def public_product_media_contract(request):
        if not str(request.headers.get("X-Telegram-Init-Data") or "").strip():
            return web.json_response(
                {"ok": False, "error": "Open DZ inside Telegram"},
                status=403,
            )
        product_id = str(request.query.get("product_id") or "").strip()
        if not re.fullmatch(r"[1-9][0-9]{0,18}", product_id):
            return web.json_response(
                {"ok": False, "error": "Invalid product_id"},
                status=400,
            )
        payload = public_product_media_sync(fake_supabase, product_id)
        if payload is None:
            return web.json_response(
                {"ok": False, "error": "Product not found"},
                status=404,
            )
        return web.json_response({"ok": True, **payload})

    app = web.Application(
        middlewares=[
            api_module.cors_middleware,
            api_module.bounded_request_body_middleware,
        ]
    )
    app.router.add_get("/health/live", api_module.health_live)
    app.router.add_get("/health", api_module.health)
    app.router.add_get("/public-catalog", api_module.public_catalog)
    app.router.add_get("/public/home", control_plane.public_home)
    app.router.add_get("/public/product-media", public_product_media_contract)
    app.router.add_post("/session-context", api_module.session_context)
    app.router.add_post("/verify-seller", api_module.verify_seller)
    app.router.add_post("/seller-products", api_module.seller_products)
    readiness.register_api_readiness(app, supabase=fake_supabase, api_version=api_module.API_VERSION)

    server = _LocalAiohttpServer(app)
    base_url = server.start()
    try:
        yield base_url
    finally:
        server.stop()


@SCHEMA.parametrize()
@settings(
    max_examples=20,
    deadline=None,
    # The local server is deliberately shared across generated examples for one
    # operation. Mutable throttling is disabled above, and the Supabase fake is
    # read-only, so reusing this function-scoped fixture is deterministic.
    suppress_health_check=[
        HealthCheck.too_slow,
        HealthCheck.function_scoped_fixture,
    ],
)
def test_safe_openapi_contract(case, contract_server):
    response = case.call_and_validate(base_url=contract_server)
    assert response.request.url.startswith(contract_server)
