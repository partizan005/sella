from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from bot.fastapi_production_cutover_preflight import evaluate_production_cutover_preflight


def _set_valid_env(monkeypatch):
    values = {
        "DZ_RUNTIME_TARGET": "fastapi",
        "DZ_FASTAPI_RUNTIME_PROFILE": "production",
        "SUPABASE_SECRET_KEY": "sb_secret_test_value",
        "BOT_TOKEN": "123456:buyer_token_value",
        "DZ_SELLER_WEBHOOK_ENABLED": "true",
        "DZ_SELLER_BOT_TOKEN": "654321:seller_token_value",
        "DZ_SELLER_WEBHOOK_BASE_URL": "https://api.example.test",
        "DZ_SELLER_WEBHOOK_SECRET": "seller_webhook_secret_123",
        "DZ_PLATEGA_PAYMENTS_ENABLED": "true",
        "PLATEGA_MERCHANT_ID": "1cc90ead-a15b-4fbd-b18b-aacea2e03da6",
        "PLATEGA_SECRET": "provider-secret-value",
        "DZ_PLATEGA_RETURN_URL": "https://sella-chi.vercel.app/payment/success",
        "DZ_PLATEGA_FAILED_URL": "https://sella-chi.vercel.app/payment/failed",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return values


def test_preflight_fails_closed_when_required_cutover_inputs_are_missing(monkeypatch):
    for key in list(os.environ):
        if key.startswith("DZ_") or key.startswith("PLATEGA_") or key in {
            "SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_KEY", "BOT_TOKEN"
        }:
            monkeypatch.delenv(key, raising=False)

    result = evaluate_production_cutover_preflight(production_authority=False)

    assert result["ready"] is False
    assert result["checks"]["runtime_target"]["status"] == "invalid"
    assert result["checks"]["runtime_profile"]["status"] == "invalid"
    assert result["checks"]["production_authority"]["status"] == "disabled"
    assert result["checks"]["supabase_server_key"]["ok"] is False
    assert result["checks"]["buyer_bot_token"]["ok"] is False
    assert result["checks"]["seller_webhook"]["ok"] is False
    assert result["checks"]["platega"]["ok"] is False


def test_preflight_is_ready_only_with_full_environment_and_code_authority(monkeypatch):
    _set_valid_env(monkeypatch)

    blocked = evaluate_production_cutover_preflight(production_authority=False)
    assert blocked["ready"] is False
    assert blocked["checks"]["production_authority"]["ok"] is False

    ready = evaluate_production_cutover_preflight(production_authority=True)
    assert ready["ready"] is True
    assert all(check["ok"] for check in ready["checks"].values())


def test_preflight_rejects_invalid_webhook_and_payment_urls(monkeypatch):
    _set_valid_env(monkeypatch)
    monkeypatch.setenv("DZ_SELLER_WEBHOOK_BASE_URL", "http://api.example.test")
    monkeypatch.setenv("DZ_PLATEGA_RETURN_URL", "javascript:alert(1)")

    result = evaluate_production_cutover_preflight(production_authority=True)

    assert result["ready"] is False
    assert result["checks"]["seller_webhook"]["status"] == "config_invalid"
    assert result["checks"]["platega"]["status"] == "config_invalid"


def test_preflight_never_echoes_secret_values(monkeypatch):
    values = _set_valid_env(monkeypatch)
    result = evaluate_production_cutover_preflight(production_authority=False)
    rendered = repr(result)

    for key in (
        "SUPABASE_SECRET_KEY",
        "BOT_TOKEN",
        "DZ_SELLER_BOT_TOKEN",
        "DZ_SELLER_WEBHOOK_SECRET",
        "PLATEGA_SECRET",
    ):
        assert values[key] not in rendered


def test_preflight_financial_backlog_blocks_cutover_without_exposing_transaction_ids(monkeypatch):
    _set_valid_env(monkeypatch)
    from bot.fastapi_production_cutover_preflight import apply_platega_backlog_check

    report = evaluate_production_cutover_preflight(production_authority=True)
    result = apply_platega_backlog_check(report, stale_pending_count=2)

    assert result["ready"] is False
    assert result["checks"]["platega_backlog"] == {
        "ok": False,
        "status": "stale_pending",
        "required": True,
        "count": 2,
    }
    assert "transaction" not in repr(result).lower()
