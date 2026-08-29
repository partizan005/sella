from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bot"


def _load_runtime_entrypoint(monkeypatch):
    monkeypatch.setattr(os, "execv", lambda *args, **kwargs: None)
    monkeypatch.setitem(__import__("sys").modules, "observability", type("Obs", (), {"log_event": staticmethod(lambda *a, **k: None)})())
    spec = importlib.util.spec_from_file_location("runtime_entrypoint_under_test", BOT / "runtime_entrypoint.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_runtime_selector_defaults_to_legacy_api_and_exposes_fastapi_target(monkeypatch):
    monkeypatch.delenv("DZ_RUNTIME_TARGET", raising=False)
    module = _load_runtime_entrypoint(monkeypatch)
    target = module.resolve_runtime_target()
    assert target.name == "api_server.py"
    assert module.TARGETS["fastapi"].name == "fastapi_runtime_entrypoint.py"


def test_runtime_selector_canonical_env_wins_and_invalid_target_fails_closed(monkeypatch):
    monkeypatch.setenv("DZ_RUNTIME_TARGET", "fastapi")
    module = _load_runtime_entrypoint(monkeypatch)
    assert module.resolve_runtime_target().name == "fastapi_runtime_entrypoint.py"
    monkeypatch.setenv("DZ_RUNTIME_TARGET", "unknown")
    with pytest.raises(RuntimeError, match="DZ_RUNTIME_TARGET"):
        module.resolve_runtime_target()


def test_fastapi_profiles_are_separate_and_production_is_code_gated(monkeypatch):
    from bot.fastapi_runtime_policy import resolve_fastapi_runtime_profile

    shadow = resolve_fastapi_runtime_profile("shadow", production_authority=False)
    assert (shadow.runtime_lifecycle_enabled, shadow.external_lifecycle_enabled) == (False, False)

    workers = resolve_fastapi_runtime_profile("workers", production_authority=False)
    assert (workers.runtime_lifecycle_enabled, workers.external_lifecycle_enabled) == (True, False)

    with pytest.raises(RuntimeError, match="production authority"):
        resolve_fastapi_runtime_profile("production", production_authority=False)

    production = resolve_fastapi_runtime_profile("production", production_authority=True)
    assert (production.runtime_lifecycle_enabled, production.external_lifecycle_enabled) == (True, True)


def test_fastapi_profile_defaults_to_shadow_and_invalid_value_fails_closed(monkeypatch):
    from bot.fastapi_runtime_policy import resolve_fastapi_runtime_profile

    monkeypatch.delenv("DZ_FASTAPI_RUNTIME_PROFILE", raising=False)
    assert resolve_fastapi_runtime_profile(production_authority=False).name == "shadow"
    with pytest.raises(RuntimeError, match="DZ_FASTAPI_RUNTIME_PROFILE"):
        resolve_fastapi_runtime_profile("invalid", production_authority=False)


def test_fastapi_runtime_bootstrap_imports_real_bot_package_from_bot_workdir():
    probe = (
        "import runpy, sys; "
        f"sys.path[0] = {str(BOT)!r}; "
        "runpy.run_path('fastapi_runtime_entrypoint.py', "
        "run_name='fastapi_runtime_import_probe')"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=BOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def _load_fastapi_runtime_entrypoint(monkeypatch, *, profile: str, authority: bool):
    import sys
    from types import ModuleType

    monkeypatch.setenv("DZ_FASTAPI_RUNTIME_PROFILE", profile)
    calls = []

    server = ModuleType("bot.fastapi_server")
    server.PRODUCTION_AUTHORITY = authority
    server.create_app = lambda **kwargs: calls.append(kwargs) or {"app": kwargs}
    server.resolve_port = lambda: 8080
    monkeypatch.setitem(sys.modules, "bot.fastapi_server", server)

    obs = ModuleType("bot.observability")
    obs.log_event = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "bot.observability", obs)

    spec = importlib.util.spec_from_file_location(
        "fastapi_runtime_entrypoint_under_test",
        BOT / "fastapi_runtime_entrypoint.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module, calls


def test_fastapi_runtime_bootstrap_maps_workers_profile_without_external_authority(monkeypatch):
    module, calls = _load_fastapi_runtime_entrypoint(
        monkeypatch,
        profile="workers",
        authority=False,
    )
    app, profile = module.build_runtime_app()
    assert profile.name == "workers"
    assert app["app"]["runtime_lifecycle_enabled"] is True
    assert app["app"]["external_lifecycle_enabled"] is False


def test_fastapi_runtime_bootstrap_refuses_production_while_code_authority_is_false(monkeypatch):
    module, calls = _load_fastapi_runtime_entrypoint(
        monkeypatch,
        profile="production",
        authority=False,
    )
    with pytest.raises(RuntimeError, match="production authority"):
        module.build_runtime_app()
    assert calls == []
