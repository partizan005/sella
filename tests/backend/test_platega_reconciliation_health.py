from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = ROOT / "bot"


@pytest.fixture(scope="module")
def reconciliation():
    original_path = list(sys.path)
    sys.path.insert(0, str(BOT_DIR))
    try:
        yield importlib.import_module("platega_reconciliation")
    finally:
        sys.path[:] = original_path


def test_reconciliation_health_starts_not_ready(reconciliation):
    reconciliation.reset_reconciliation_status()

    assert reconciliation.platega_reconciliation_readiness(required=True) == {
        "ok": False,
        "status": "starting",
        "required": True,
    }


def test_reconciliation_health_exposes_missing_provider_configuration(reconciliation):
    reconciliation.reset_reconciliation_status()
    reconciliation.record_reconciliation_summary(
        {
            "seen": 0,
            "pending": 0,
            "finalized": 0,
            "errors": 0,
            "disabled": True,
        }
    )

    assert reconciliation.platega_reconciliation_readiness(required=True) == {
        "ok": False,
        "status": "config_invalid",
        "required": True,
    }


def test_reconciliation_health_exposes_runtime_errors(reconciliation):
    reconciliation.reset_reconciliation_status()
    reconciliation.record_reconciliation_summary(
        {
            "seen": 2,
            "pending": 0,
            "finalized": 0,
            "errors": 1,
            "disabled": False,
        }
    )

    assert reconciliation.platega_reconciliation_readiness(required=True) == {
        "ok": False,
        "status": "error",
        "required": True,
    }


def test_reconciliation_health_is_ready_after_successful_batch(reconciliation):
    reconciliation.reset_reconciliation_status()
    reconciliation.record_reconciliation_summary(
        {
            "seen": 2,
            "pending": 0,
            "finalized": 2,
            "errors": 0,
            "disabled": False,
        }
    )

    assert reconciliation.platega_reconciliation_readiness(required=True) == {
        "ok": True,
        "status": "ready",
        "required": True,
    }


def test_reconciliation_health_is_optional_when_external_lifecycle_is_off(reconciliation):
    reconciliation.reset_reconciliation_status()

    assert reconciliation.platega_reconciliation_readiness(required=False) == {
        "ok": True,
        "status": "disabled",
        "required": False,
    }
