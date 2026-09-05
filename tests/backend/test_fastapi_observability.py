from __future__ import annotations

import contextvars

import sentry_sdk

from bot import observability as core
from bot import fastapi_observability as adapter
from bot.fastapi_runtime_config import API_VERSION


def _reset_observability_state():
    adapter._FASTAPI_CONFIGURED = False
    core._STATE.update({
        "initialized": False,
        "service": "sella",
        "runtime_role": "unknown",
        "release": "unknown",
        "environment": "production",
        "sentry_enabled": False,
    })
    core._REQUEST_ID = contextvars.ContextVar("dz_request_id", default="")


def test_fastapi_observability_without_dsn_is_fail_open(monkeypatch):
    _reset_observability_state()
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.delenv("SENTRY_RELEASE", raising=False)

    assert adapter.init_fastapi_observability(install_redaction=False) is False
    assert core._STATE["initialized"] is True
    assert core._STATE["service"] == "dz-api"
    assert core._STATE["runtime_role"] == "api"
    assert core._STATE["release"] == f"dz-api@{API_VERSION}"
    assert core._STATE["sentry_enabled"] is False


def test_fastapi_observability_uses_starlette_fastapi_privacy_config(monkeypatch):
    _reset_observability_state()
    monkeypatch.setenv("SENTRY_DSN", "https://public@example.invalid/1")
    monkeypatch.setenv("SENTRY_TRACES_SAMPLE_RATE", "0.07")

    captured = {}

    def fake_init(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(sentry_sdk, "init", fake_init)
    monkeypatch.setattr(sentry_sdk, "set_tag", lambda *args, **kwargs: None)

    assert adapter.init_fastapi_observability(install_redaction=False) is True

    integration_names = {type(item).__name__ for item in captured["integrations"]}
    assert integration_names == {
        "StarletteIntegration",
        "FastApiIntegration",
        "AsyncioIntegration",
    }
    assert captured["send_default_pii"] is False
    assert captured["max_request_body_size"] == "never"
    assert captured["max_breadcrumbs"] == 0
    assert captured["include_local_variables"] is False
    assert captured["include_source_context"] is False
    assert captured["auto_enabling_integrations"] is False
    assert captured["traces_sample_rate"] == 0.07
    assert captured["before_send"] is core._before_send
    assert captured["before_send_transaction"] is core._before_send_transaction


def test_fastapi_observability_preserves_explicit_release_override(monkeypatch):
    _reset_observability_state()
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.setenv("SENTRY_RELEASE", "git-sha-test-release")

    assert adapter.init_fastapi_observability(install_redaction=False) is False
    assert core._STATE["service"] == "dz-api"
    assert core._STATE["release"] == "git-sha-test-release"


def test_fastapi_request_context_is_bound_and_reset(monkeypatch):
    _reset_observability_state()
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    adapter.init_fastapi_observability(install_redaction=False)

    assert core._REQUEST_ID.get() == ""
    token = adapter.bind_request_context("dz-request-12345678")
    assert core._REQUEST_ID.get() == "dz-request-12345678"
    adapter.reset_request_context(token)
    assert core._REQUEST_ID.get() == ""
