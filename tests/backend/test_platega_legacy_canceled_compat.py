from __future__ import annotations

import importlib
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = ROOT / "bot"
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

ORDER_ID = "11111111-1111-4111-8111-111111111111"
TRANSACTION_ID = "22222222-2222-4222-8222-222222222222"
LOCAL_AMOUNT = Decimal("9990.00")
PROVIDER_AMOUNT = Decimal("9124.42")
CURRENCY = "RUB"


@pytest.fixture
def modules():
    return SimpleNamespace(
        cleanup=importlib.import_module("platega_legacy_canceled_cleanup"),
        provider=importlib.import_module("platega_provider"),
        pay_sync=importlib.import_module("pay_sync"),
    )


class _ProviderClient:
    transaction = None

    def __init__(self, config):
        self.config = config

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get_transaction(self, transaction_id):
        assert transaction_id == TRANSACTION_ID
        return type(self).transaction


def _legacy_row():
    return {
        "order_id": ORDER_ID,
        "external_transaction_id": TRANSACTION_ID,
        "amount": str(LOCAL_AMOUNT),
        "currency": CURRENCY,
        "payment_method": None,
        "provider_method_code": None,
        "customer_charge_amount": None,
        "provider_fee_percent": None,
    }


@pytest.mark.asyncio
async def test_legacy_provider_canceled_amount_mismatch_closes_with_local_amount(
    modules,
    monkeypatch,
):
    cleanup = modules.cleanup
    _ProviderClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=TRANSACTION_ID,
        status="CANCELED",
        amount=PROVIDER_AMOUNT,
        currency=CURRENCY,
        payload=ORDER_ID,
    )
    monkeypatch.setattr(
        cleanup.PlategaConfig,
        "from_env",
        classmethod(lambda cls: object()),
    )
    monkeypatch.setattr(cleanup, "PlategaClient", _ProviderClient)
    monkeypatch.setattr(
        cleanup,
        "_load_legacy_pending_sync",
        lambda *args, **kwargs: [_legacy_row()],
    )
    calls = []
    monkeypatch.setattr(
        cleanup,
        "_finalize_sync",
        lambda supabase, **kwargs: calls.append(dict(kwargs))
        or {"ok": True, "applied": False},
    )

    summary = await cleanup.reconcile_legacy_canceled_platega_transactions(object())

    assert summary["seen"] == 1
    assert summary["canceled"] == 1
    assert summary["finalized"] == 1
    assert summary["errors"] == 0
    assert calls == [
        {
            "order_id": ORDER_ID,
            "external_transaction_id": TRANSACTION_ID,
            "status": "CANCELED",
            "amount": LOCAL_AMOUNT,
            "currency": CURRENCY,
        }
    ]


@pytest.mark.asyncio
async def test_legacy_confirmed_never_uses_canceled_compatibility(
    modules,
    monkeypatch,
):
    cleanup = modules.cleanup
    _ProviderClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=TRANSACTION_ID,
        status="CONFIRMED",
        amount=PROVIDER_AMOUNT,
        currency=CURRENCY,
        payload=ORDER_ID,
    )
    monkeypatch.setattr(
        cleanup.PlategaConfig,
        "from_env",
        classmethod(lambda cls: object()),
    )
    monkeypatch.setattr(cleanup, "PlategaClient", _ProviderClient)
    monkeypatch.setattr(
        cleanup,
        "_load_legacy_pending_sync",
        lambda *args, **kwargs: [_legacy_row()],
    )
    calls = []
    monkeypatch.setattr(
        cleanup,
        "_finalize_sync",
        lambda *args, **kwargs: calls.append(kwargs),
    )

    summary = await cleanup.reconcile_legacy_canceled_platega_transactions(object())

    assert summary["finalized"] == 0
    assert summary["errors"] == 1
    assert calls == []


def test_current_fixed_method_row_is_not_legacy(modules):
    row = _legacy_row()
    row["payment_method"] = "sbp"
    row["provider_method_code"] = 2

    assert modules.cleanup._is_legacy_row(row) is False


@pytest.mark.asyncio
async def test_pay_sync_runs_legacy_cleanup_before_strict_reconciliation(
    modules,
    monkeypatch,
):
    pay_sync = modules.pay_sync
    calls = []

    async def legacy(_client):
        calls.append("legacy")
        return {
            "seen": 2,
            "canceled": 2,
            "finalized": 2,
            "pending": 0,
            "errors": 0,
            "disabled": False,
        }

    async def strict(_client):
        calls.append("strict")
        return {
            "seen": 0,
            "pending": 0,
            "finalized": 0,
            "errors": 0,
            "disabled": False,
        }

    monkeypatch.setattr(pay_sync, "create_server_supabase_client", lambda: object())
    monkeypatch.setattr(
        pay_sync,
        "reconcile_legacy_canceled_platega_transactions",
        legacy,
    )
    monkeypatch.setattr(pay_sync, "reconcile_pending_platega_transactions", strict)

    counts = iter([2, 0])

    async def fake_to_thread(function, *args, **kwargs):
        return next(counts)

    monkeypatch.setattr(pay_sync.asyncio, "to_thread", fake_to_thread)

    payload, code = await pay_sync.run_once()

    assert calls == ["legacy", "strict"]
    assert code == 0
    assert payload["stale_before"] == 2
    assert payload["stale_after"] == 0
    assert payload["legacy_seen"] == 2
    assert payload["legacy_canceled"] == 2
    assert payload["legacy_finalized"] == 2
    assert payload["legacy_errors"] == 0
    assert payload["seen"] == 0
    assert payload["errors"] == 0
