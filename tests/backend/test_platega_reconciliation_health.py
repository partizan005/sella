from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = ROOT / "bot"


@pytest.fixture(scope="module")
def modules():
    original_path = list(sys.path)
    sys.path.insert(0, str(BOT_DIR))
    try:
        reconciliation = importlib.import_module("platega_reconciliation")
        pay_sync = importlib.import_module("pay_sync")
        yield SimpleNamespace(
            reconciliation=reconciliation,
            pay_sync=pay_sync,
        )
    finally:
        sys.path[:] = original_path


def test_reconciliation_health_starts_not_ready(modules):
    reconciliation = modules.reconciliation
    reconciliation.reset_reconciliation_status()

    assert reconciliation.platega_reconciliation_readiness(required=True) == {
        "ok": False,
        "status": "starting",
        "required": True,
    }


def test_reconciliation_health_exposes_missing_provider_configuration(modules):
    reconciliation = modules.reconciliation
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


def test_reconciliation_health_exposes_runtime_errors(modules):
    reconciliation = modules.reconciliation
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


def test_reconciliation_health_is_ready_after_successful_batch(modules):
    reconciliation = modules.reconciliation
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


def test_reconciliation_health_is_optional_when_external_lifecycle_is_off(modules):
    reconciliation = modules.reconciliation
    reconciliation.reset_reconciliation_status()

    assert reconciliation.platega_reconciliation_readiness(required=False) == {
        "ok": True,
        "status": "disabled",
        "required": False,
    }


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        ({"disabled": True, "errors": 0}, 2),
        ({"disabled": False, "errors": 1}, 1),
        ({"disabled": False, "errors": 0}, 0),
    ],
)
def test_pay_sync_exit_code_is_fail_closed(modules, summary, expected):
    assert modules.pay_sync.exit_code_for_summary(summary) == expected
