from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bot"


def _load_probe(monkeypatch):
    obs = ModuleType("bot.observability")
    obs.log_event = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "bot.observability", obs)

    spec = importlib.util.spec_from_file_location(
        "bot.platega_startup_probe_under_test",
        BOT / "platega_startup_probe.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_startup_probe_is_disabled_by_default(monkeypatch):
    module = _load_probe(monkeypatch)
    monkeypatch.delenv("DZ_PLATEGA_SYNC_ON_STARTUP_ONCE", raising=False)
    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", "shadow")

    assert module.startup_probe_requested() is False


def test_startup_probe_requires_shadow_profile(monkeypatch):
    module = _load_probe(monkeypatch)
    monkeypatch.setenv("DZ_PLATEGA_SYNC_ON_STARTUP_ONCE", "1")
    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", "production")

    assert module.startup_probe_requested() is False


def test_startup_probe_runs_once_and_logs_only_summary(monkeypatch):
    module = _load_probe(monkeypatch)
    monkeypatch.setenv("DZ_PLATEGA_SYNC_ON_STARTUP_ONCE", "true")
    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", "shadow")

    calls = []
    events = []

    async def fake_run_once():
        calls.append("run")
        return (
            {
                "ok": True,
                "stale_before": 2,
                "stale_after": 0,
                "seen": 2,
                "provider_pending": 0,
                "finalized": 2,
                "errors": 0,
                "provider_check_disabled": False,
            },
            0,
        )

    module.log_event = lambda event, **fields: events.append((event, dict(fields)))

    payload = asyncio.run(module.run_startup_probe(run_once=fake_run_once))

    assert calls == ["run"]
    assert payload["stale_before"] == 2
    assert payload["stale_after"] == 0
    assert events == [
        (
            "payments.platega.startup_probe.completed",
            {
                "ok": True,
                "stale_before": 2,
                "stale_after": 0,
                "seen": 2,
                "provider_pending": 0,
                "finalized": 2,
                "errors": 0,
                "provider_check_disabled": False,
            },
        )
    ]


def test_startup_probe_failure_is_reported_without_crashing_runtime(monkeypatch):
    module = _load_probe(monkeypatch)
    monkeypatch.setenv("DZ_PLATEGA_SYNC_ON_STARTUP_ONCE", "1")
    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", "shadow")

    events = []

    async def failing_run_once():
        raise RuntimeError("provider unavailable")

    module.log_event = lambda event, **fields: events.append((event, dict(fields)))

    payload = asyncio.run(module.run_startup_probe(run_once=failing_run_once))

    assert payload == {"ok": False, "status": "unexpected_error", "error_type": "RuntimeError"}
    assert events == [
        (
            "payments.platega.startup_probe.failed",
            {
                "level": "error",
                "error_type": "RuntimeError",
            },
        )
    ]


def test_startup_probe_thread_runs_once_only_when_shadow_requested(monkeypatch):
    module = _load_probe(monkeypatch)
    monkeypatch.setenv("DZ_PLATEGA_SYNC_ON_STARTUP_ONCE", "1")
    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", "shadow")

    calls = []

    async def fake_probe():
        calls.append("run")
        return {"ok": True}

    monkeypatch.setattr(module, "run_startup_probe", fake_probe)
    thread = module.start_probe_thread_if_requested()

    assert thread is not None
    thread.join(timeout=2)
    assert thread.is_alive() is False
    assert calls == ["run"]

    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", "production")
    assert module.start_probe_thread_if_requested() is None
    assert calls == ["run"]
