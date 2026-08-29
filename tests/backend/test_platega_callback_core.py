from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = ROOT / "bot"
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

import platega_callback_core as callback_core


class _Config:
    merchant_id = "merchant-dz"
    secret = "secret-dz"


class _Result:
    def __init__(self, data):
        self.data = data


class _RpcCall:
    def __init__(self, owner):
        self.owner = owner

    def execute(self):
        return _Result(
            {
                "ok": True,
                "applied": True,
                "reused": False,
            }
        )


class _Supabase:
    def __init__(self):
        self.calls = []

    def rpc(self, name, params):
        self.calls.append((name, dict(params)))
        return _RpcCall(self)


class _ProviderClient:
    transaction = None
    calls = []

    def __init__(self, config):
        assert config is _Config

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get_transaction(self, transaction_id):
        type(self).calls.append(transaction_id)
        return type(self).transaction


@pytest.mark.asyncio
async def test_platega_callback_rejects_bad_secret_before_provider(
    monkeypatch,
):
    monkeypatch.setattr(
        callback_core.PlategaConfig,
        "from_env",
        classmethod(lambda cls: _Config),
    )

    class _ForbiddenProvider:
        def __init__(self, config):
            raise AssertionError("provider must not run for unauthorized callback")

    monkeypatch.setattr(callback_core, "PlategaClient", _ForbiddenProvider)

    status = await callback_core.process_platega_callback(
        headers={
            "X-MerchantId": "merchant-dz",
            "X-Secret": "wrong",
        },
        payload={},
        supabase=_Supabase(),
    )

    assert status == 401


@pytest.mark.asyncio
async def test_platega_callback_revalidates_provider_then_uses_trusted_rpc(
    monkeypatch,
):
    order_id = "11111111-1111-4111-8111-111111111111"
    transaction_id = "22222222-2222-4222-8222-222222222222"
    _ProviderClient.calls = []
    _ProviderClient.transaction = SimpleNamespace(
        transaction_id=transaction_id,
        status="CONFIRMED",
        amount=Decimal("9900.00"),
        currency="RUB",
        payload=order_id,
    )

    monkeypatch.setattr(
        callback_core.PlategaConfig,
        "from_env",
        classmethod(lambda cls: _Config),
    )
    monkeypatch.setattr(
        callback_core,
        "PlategaClient",
        _ProviderClient,
    )
    supabase = _Supabase()

    status = await callback_core.process_platega_callback(
        headers={
            "X-MerchantId": "merchant-dz",
            "X-Secret": "secret-dz",
        },
        payload={
            "id": transaction_id,
            "amount": "9900.00",
            "currency": "rub",
        },
        supabase=supabase,
    )

    assert status == 200
    assert _ProviderClient.calls == [transaction_id]
    assert supabase.calls == [
        (
            "dz_finalize_platega_transaction",
            {
                "p_order_id": order_id,
                "p_external_transaction_id": transaction_id,
                "p_status": "CONFIRMED",
                "p_amount": 9900,
                "p_currency": "RUB",
            },
        )
    ]


@pytest.mark.asyncio
async def test_platega_callback_provider_mismatch_fails_before_database(
    monkeypatch,
):
    transaction_id = "33333333-3333-4333-8333-333333333333"
    _ProviderClient.calls = []
    _ProviderClient.transaction = SimpleNamespace(
        transaction_id=transaction_id,
        status="CONFIRMED",
        amount=Decimal("9901.00"),
        currency="RUB",
        payload="44444444-4444-4444-8444-444444444444",
    )

    monkeypatch.setattr(
        callback_core.PlategaConfig,
        "from_env",
        classmethod(lambda cls: _Config),
    )
    monkeypatch.setattr(
        callback_core,
        "PlategaClient",
        _ProviderClient,
    )
    supabase = _Supabase()

    status = await callback_core.process_platega_callback(
        headers={
            "X-MerchantId": "merchant-dz",
            "X-Secret": "secret-dz",
        },
        payload={
            "id": transaction_id,
            "amount": "9900.00",
            "currency": "RUB",
        },
        supabase=supabase,
    )

    assert status == 409
    assert supabase.calls == []
