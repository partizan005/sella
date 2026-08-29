from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from types import ModuleType, SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bot"


def _load_readiness(monkeypatch):
    readiness = ModuleType("readiness")
    readiness.ApiReadinessProbe = object
    monkeypatch.setitem(sys.modules, "readiness", readiness)

    contract = ModuleType("bot.dz_db_contract")
    contract.SERVICE_NAME = "dz-api"
    monkeypatch.setitem(sys.modules, "bot.dz_db_contract", contract)

    data = ModuleType("bot.fastapi_data")
    data.create_server_supabase_client = lambda: None
    monkeypatch.setitem(sys.modules, "bot.fastapi_data", data)

    runtime = ModuleType("bot.fastapi_runtime_config")
    runtime.API_VERSION = "test"
    monkeypatch.setitem(sys.modules, "bot.fastapi_runtime_config", runtime)

    reconciliation = ModuleType("bot.platega_reconciliation")
    reconciliation.platega_reconciliation_readiness = lambda *, required: {
        "ok": True,
        "status": "ready",
        "required": bool(required),
    }
    monkeypatch.setitem(sys.modules, "bot.platega_reconciliation", reconciliation)

    spec = importlib.util.spec_from_file_location(
        "bot.fastapi_readiness_under_test",
        BOT / "fastapi_readiness.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class _Probe:
    async def snapshot(self):
        return {
            "ok": True,
            "ready": True,
            "service": "dz-api",
            "api_version": "test",
            "checks": {"database": {"ok": True}},
        }


class _Manager:
    def __init__(self, running):
        self.running = running


def _app(*, required, running=None):
    state = SimpleNamespace(
        dz_readiness_state={},
        dz_runtime_lifecycle_enabled=required,
        dz_readiness_probe=_Probe(),
        dz_readiness_supabase_override=None,
        dz_background_workers=(None if running is None else _Manager(running)),
    )
    return SimpleNamespace(state=state)


def test_background_worker_readiness_is_not_required_for_shadow(monkeypatch):
    module = _load_readiness(monkeypatch)
    check = module.background_workers_readiness(_app(required=False))
    assert check == {"ok": True, "status": "disabled", "required": False}


def test_background_worker_readiness_fails_closed_when_required_but_not_running(monkeypatch):
    module = _load_readiness(monkeypatch)
    check = module.background_workers_readiness(_app(required=True, running=False))
    assert check == {"ok": False, "status": "not_running", "required": True}


def test_health_ready_requires_workers_when_runtime_lifecycle_is_required(monkeypatch):
    module = _load_readiness(monkeypatch)
    app = _app(required=True, running=False)
    request = SimpleNamespace(app=app, state=SimpleNamespace(request_id="req-1"))
    response = asyncio.run(module.health_ready(request))
    payload = json.loads(response.body)
    assert response.status_code == 503
    assert payload["ready"] is False
    assert payload["ok"] is False
    assert payload["checks"]["background_workers"]["status"] == "not_running"


def test_health_ready_accepts_running_workers_when_runtime_lifecycle_is_required(monkeypatch):
    module = _load_readiness(monkeypatch)
    app = _app(required=True, running=True)
    request = SimpleNamespace(app=app, state=SimpleNamespace(request_id="req-2"))
    response = asyncio.run(module.health_ready(request))
    payload = json.loads(response.body)
    assert response.status_code == 200
    assert payload["ready"] is True
    assert payload["ok"] is True
    assert payload["checks"]["background_workers"] == {
        "ok": True,
        "status": "ready",
        "required": True,
    }


class _Task:
    def __init__(self, done):
        self._done = done

    def done(self):
        return self._done


def _external_app(*, required, task_done=None, has_supabase=True):
    app = _app(required=False)
    app.state.dz_external_lifecycle_enabled = required
    app.state.dz_external_supabase = object() if has_supabase else None
    app.state.dz_platega_reconciliation_task = (
        None if task_done is None else _Task(task_done)
    )
    return app


def test_external_lifecycle_readiness_fails_closed_when_reconciliation_is_not_running(monkeypatch):
    module = _load_readiness(monkeypatch)
    check = module.external_lifecycle_readiness(
        _external_app(required=True, task_done=True)
    )
    assert check == {"ok": False, "status": "not_running", "required": True}


def test_external_lifecycle_readiness_fails_when_payment_sync_configuration_is_invalid(monkeypatch):
    module = _load_readiness(monkeypatch)
    module.platega_reconciliation_readiness = lambda *, required: {
        "ok": False,
        "status": "config_invalid",
        "required": bool(required),
    }

    check = module.external_lifecycle_readiness(
        _external_app(required=True, task_done=False, has_supabase=True)
    )

    assert check == {"ok": False, "status": "config_invalid", "required": True}


def test_health_ready_requires_live_external_lifecycle_when_enabled(monkeypatch):
    module = _load_readiness(monkeypatch)
    app = _external_app(required=True, task_done=False, has_supabase=True)
    request = SimpleNamespace(app=app, state=SimpleNamespace(request_id="req-3"))
    response = asyncio.run(module.health_ready(request))
    payload = json.loads(response.body)
    assert response.status_code == 200
    assert payload["checks"]["external_lifecycle"] == {
        "ok": True,
        "status": "ready",
        "required": True,
    }
