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
        reconciliation=importlib.import_module("platega_reconciliation"),
        checkout=importlib.import_module("dz_subscription_checkout"),
        provider=importlib.import_module("platega_provider"),
        plans=importlib.import_module("dz_seller_plans"),
        quotes=importlib.import_module("dz_payment_quotes"),
        callback=importlib.import_module("platega_callback_core"),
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


@pytest.mark.asyncio
async def test_reconciliation_closes_provider_canceled_legacy_amount_with_local_ledger_amount(
    modules,
    monkeypatch,
):
    reconciliation = modules.reconciliation
    _ProviderClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=TRANSACTION_ID,
        status="CANCELED",
        amount=PROVIDER_AMOUNT,
        currency=CURRENCY,
        payload=ORDER_ID,
    )
    monkeypatch.setattr(
        reconciliation.PlategaConfig,
        "from_env",
        classmethod(lambda cls: object()),
    )
    monkeypatch.setattr(reconciliation, "PlategaClient", _ProviderClient)
    monkeypatch.setattr(
        reconciliation,
        "_load_pending_sync",
        lambda supabase, *, cutoff, limit: [
            {
                "order_id": ORDER_ID,
                "external_transaction_id": TRANSACTION_ID,
                "amount": str(LOCAL_AMOUNT),
                "currency": CURRENCY,
            }
        ],
    )
    calls = []

    def fake_finalize(supabase, **kwargs):
        calls.append(dict(kwargs))
        return {"ok": True, "applied": False, "reused": False}

    monkeypatch.setattr(reconciliation, "_finalize_sync", fake_finalize)

    summary = await reconciliation.reconcile_pending_platega_transactions(object())

    assert summary["seen"] == 1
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
async def test_reconciliation_keeps_confirmed_amount_mismatch_fail_closed(
    modules,
    monkeypatch,
):
    reconciliation = modules.reconciliation
    _ProviderClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=TRANSACTION_ID,
        status="CONFIRMED",
        amount=PROVIDER_AMOUNT,
        currency=CURRENCY,
        payload=ORDER_ID,
    )
    monkeypatch.setattr(
        reconciliation.PlategaConfig,
        "from_env",
        classmethod(lambda cls: object()),
    )
    monkeypatch.setattr(reconciliation, "PlategaClient", _ProviderClient)
    monkeypatch.setattr(
        reconciliation,
        "_load_pending_sync",
        lambda supabase, *, cutoff, limit: [
            {
                "order_id": ORDER_ID,
                "external_transaction_id": TRANSACTION_ID,
                "amount": str(LOCAL_AMOUNT),
                "currency": CURRENCY,
            }
        ],
    )
    calls = []
    monkeypatch.setattr(
        reconciliation,
        "_finalize_sync",
        lambda *args, **kwargs: calls.append(kwargs),
    )

    summary = await reconciliation.reconcile_pending_platega_transactions(object())

    assert summary["finalized"] == 0
    assert summary["errors"] == 1
    assert calls == []


@pytest.mark.asyncio
async def test_checkout_recovery_closes_legacy_canceled_with_local_amount_override(
    modules,
    monkeypatch,
):
    offer = modules.plans.get_seller_plan_offer(modules.plans.PLAN_BUSINESS)
    quote = modules.quotes.get_platega_payment_quote(offer, "sbp")
    authoritative = modules.provider.PlategaTransaction(
        transaction_id=TRANSACTION_ID,
        status="CANCELED",
        amount=PROVIDER_AMOUNT,
        currency=CURRENCY,
        payload=ORDER_ID,
    )

    class FakePlatega:
        async def get_transaction(self, transaction_id):
            assert transaction_id == TRANSACTION_ID
            return authoritative

    service = modules.checkout.SubscriptionCheckoutService(
        supabase=object(),
        platega=FakePlatega(),
        return_url="https://dz.example/ok",
        failed_url="https://dz.example/fail",
    )
    monkeypatch.setattr(
        service,
        "_find_open_order_sync",
        lambda seller_id, current_offer: {"id": ORDER_ID, "status": "pending"},
    )
    monkeypatch.setattr(
        service,
        "_pending_transaction_sync",
        lambda order_id: {
            "external_transaction_id": TRANSACTION_ID,
            "status": "pending",
            "metadata": {},
            "amount": str(LOCAL_AMOUNT),
            "currency": CURRENCY,
            "payment_method": None,
            "provider_method_code": None,
            "customer_charge_amount": None,
            "provider_fee_percent": None,
        },
    )
    calls = []

    def fake_finalize(*, order_id, transaction, amount_override=None):
        calls.append((order_id, transaction.status, amount_override))
        return {"ok": True, "applied": False}

    monkeypatch.setattr(service, "_finalize_existing_sync", fake_finalize)

    result = await service._recover_or_reconcile_open_checkout(
        seller_id=77,
        offer=offer,
        quote=quote,
    )

    assert result is None
    assert calls == [(ORDER_ID, "CANCELED", LOCAL_AMOUNT)]


class _Result:
    def __init__(self, data):
        self.data = data


class _RpcCall:
    def __init__(self, data):
        self.data = data

    def execute(self):
        return _Result(self.data)


class _Supabase:
    def __init__(self):
        self.calls = []

    def rpc(self, name, params):
        self.calls.append((name, dict(params)))
        return _RpcCall({"ok": True, "applied": False, "reused": False})


@pytest.mark.asyncio
async def test_callback_closes_provider_canceled_legacy_amount_using_local_ledger(
    modules,
    monkeypatch,
):
    callback = modules.callback

    class Config:
        merchant_id = "merchant-dz"
        secret = "secret-dz"

    _ProviderClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=TRANSACTION_ID,
        status="CANCELED",
        amount=PROVIDER_AMOUNT,
        currency=CURRENCY,
        payload=ORDER_ID,
    )
    monkeypatch.setattr(
        callback.PlategaConfig,
        "from_env",
        classmethod(lambda cls: Config),
    )
    monkeypatch.setattr(callback, "PlategaClient", _ProviderClient)
    monkeypatch.setattr(
        callback,
        "_load_pending_ledger_sync",
        lambda supabase, *, order_id, external_transaction_id: {
            "amount": str(LOCAL_AMOUNT),
            "currency": CURRENCY,
        },
        raising=False,
    )
    supabase = _Supabase()

    status = await callback.process_platega_callback(
        headers={"X-MerchantId": "merchant-dz", "X-Secret": "secret-dz"},
        payload={
            "id": TRANSACTION_ID,
            "amount": str(PROVIDER_AMOUNT),
            "currency": CURRENCY,
        },
        supabase=supabase,
    )

    assert status == 200
    assert supabase.calls == [
        (
            "dz_finalize_platega_transaction",
            {
                "p_order_id": ORDER_ID,
                "p_external_transaction_id": TRANSACTION_ID,
                "p_status": "CANCELED",
                "p_amount": 9990,
                "p_currency": CURRENCY,
            },
        )
    ]
