from __future__ import annotations

import asyncio
import importlib
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT_DIR = ROOT / "bot"


@pytest.fixture(scope="module")
def payment_modules():
    """Load payment modules through their production bare-module import layout."""

    original_path = list(sys.path)
    sys.path.insert(0, str(BOT_DIR))
    try:
        stars = importlib.import_module("dz_seller_stars_checkout")
        checkout = importlib.import_module("dz_subscription_checkout")
        quotes = importlib.import_module("dz_payment_quotes")
        reconciliation = importlib.import_module("platega_reconciliation")
        provider = importlib.import_module("platega_provider")
        plans = importlib.import_module("dz_seller_plans")
        yield SimpleNamespace(
            stars=stars,
            checkout=checkout,
            quotes=quotes,
            reconciliation=reconciliation,
            provider=provider,
            plans=plans,
        )
    finally:
        sys.path[:] = original_path


def _stars_order(modules, *, order_id: str, telegram_id: str = "555000111", status: str = "pending"):
    offer = modules.plans.get_seller_plan_offer(modules.plans.PLAN_BUSINESS)
    return {
        "id": order_id,
        "seller_id": 77,
        "telegram_id": telegram_id,
        "plan": offer.internal_plan,
        "billing_period": "monthly",
        "provider": modules.stars.STARS_PROVIDER,
        "price_amount": offer.stars_price,
        "price_currency": modules.stars.STARS_CURRENCY,
        "access_days": offer.access_days,
        "terms_version": modules.plans.SELLER_SUBSCRIPTION_TERMS_VERSION,
        "status": status,
    }


def test_stars_payload_round_trip_is_uuid_bound(payment_modules):
    stars = payment_modules.stars
    order_id = "11111111-1111-4111-8111-111111111111"

    payload = stars._payload(order_id)

    assert payload == f"{stars.PAYLOAD_PREFIX}{order_id}"
    assert stars._parse_payload(payload) == order_id
    assert stars._parse_payload("legacy-stars-payload") is None
    assert stars._parse_payload(f"{stars.PAYLOAD_PREFIX}not-a-uuid") is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("telegram_id", "999000111", "another Telegram identity"),
        ("provider", "platega", "provider mismatch"),
        ("price_currency", "RUB", "currency mismatch"),
        ("price_amount", 1, "price is stale"),
        ("access_days", 31, "access period mismatch"),
    ],
)
def test_stars_open_order_revalidation_fails_closed(
    payment_modules,
    field,
    value,
    message,
):
    modules = payment_modules
    offer = modules.plans.get_seller_plan_offer(modules.plans.PLAN_BUSINESS)
    order = _stars_order(
        modules,
        order_id="11111111-1111-4111-8111-111111111111",
    )
    order[field] = value

    with pytest.raises(modules.stars.StarsCheckoutStorageError, match=message):
        modules.stars._validate_open_order(order, "555000111", offer)


@dataclass
class _Result:
    data: Any


class _RpcExecution:
    def __init__(self, data: Any):
        self._data = data

    def execute(self):
        return _Result(self._data)


class _StarsFinalizeSupabase:
    def __init__(self, result: dict[str, Any]):
        self.result = result
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def rpc(self, name: str, params: dict[str, Any]):
        self.calls.append((name, dict(params)))
        return _RpcExecution(dict(self.result))


def test_stars_finalize_uses_only_trusted_finalizer_and_charge_identity(payment_modules):
    modules = payment_modules
    order_id = "22222222-2222-4222-8222-222222222222"
    charge_id = "tg-charge-dz-001"
    supabase = _StarsFinalizeSupabase(
        {
            "ok": True,
            "payment_recorded": True,
            "provider": modules.stars.STARS_PROVIDER,
            "order_id": order_id,
            "telegram_payment_charge_id": charge_id,
            "applied": True,
            "plan": "basic",
        }
    )
    payment = SimpleNamespace(
        telegram_payment_charge_id=charge_id,
        provider_payment_charge_id="provider-charge-optional",
        total_amount=9000,
        currency="XTR",
    )

    result = modules.stars._finalize_sync(
        supabase,
        order_id=order_id,
        telegram_id="555000111",
        payment=payment,
        paid_at="2026-08-27T00:00:00+00:00",
    )

    assert result["applied"] is True
    assert supabase.calls == [
        (
            "dz_finalize_telegram_stars_payment",
            {
                "p_order_id": order_id,
                "p_telegram_id": "555000111",
                "p_telegram_payment_charge_id": charge_id,
                "p_provider_payment_charge_id": "provider-charge-optional",
                "p_amount": 9000,
                "p_currency": "XTR",
                "p_paid_at": "2026-08-27T00:00:00+00:00",
            },
        )
    ]


def test_stars_finalize_rejects_missing_charge_before_database_call(payment_modules):
    modules = payment_modules
    supabase = _StarsFinalizeSupabase({})
    payment = SimpleNamespace(
        telegram_payment_charge_id="",
        provider_payment_charge_id="",
        total_amount=9000,
        currency="XTR",
    )

    with pytest.raises(
        modules.stars.StarsCheckoutStorageError,
        match="no charge id",
    ):
        modules.stars._finalize_sync(
            supabase,
            order_id="22222222-2222-4222-8222-222222222222",
            telegram_id="555000111",
            payment=payment,
            paid_at="2026-08-27T00:00:00+00:00",
        )

    assert supabase.calls == []


def test_stars_finalize_rejects_database_identity_mismatch(payment_modules):
    modules = payment_modules
    order_id = "22222222-2222-4222-8222-222222222222"
    payment = SimpleNamespace(
        telegram_payment_charge_id="tg-charge-dz-001",
        provider_payment_charge_id="",
        total_amount=9000,
        currency="XTR",
    )
    supabase = _StarsFinalizeSupabase(
        {
            "ok": True,
            "payment_recorded": True,
            "provider": modules.stars.STARS_PROVIDER,
            "order_id": "33333333-3333-4333-8333-333333333333",
            "telegram_payment_charge_id": "tg-charge-dz-001",
            "applied": True,
        }
    )

    with pytest.raises(modules.stars.StarsCheckoutStorageError, match="order mismatch"):
        modules.stars._finalize_sync(
            supabase,
            order_id=order_id,
            telegram_id="555000111",
            payment=payment,
            paid_at="2026-08-27T00:00:00+00:00",
        )


class _PreCheckoutBot:
    def __init__(self):
        self.answers: list[dict[str, Any]] = []

    async def answer_pre_checkout_query(self, **kwargs):
        self.answers.append(dict(kwargs))


def _stars_middleware(modules, bot, seller_lookup):
    runtime = SimpleNamespace(
        bot=bot,
        supabase=object(),
        seller_for_telegram_id=seller_lookup,
    )
    return modules.stars._StarsCheckoutMiddleware(seller_runtime=runtime)


@pytest.mark.asyncio
async def test_stars_precheckout_revalidates_server_price_before_approval(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "44444444-4444-4444-8444-444444444444"
    order = _stars_order(modules, order_id=order_id)
    bot = _PreCheckoutBot()
    seller_calls: list[int] = []

    async def seller_lookup(telegram_id: int):
        seller_calls.append(telegram_id)
        return {"id": 77, "status": "active", "active": True}

    monkeypatch.setattr(modules.stars, "_load_order_sync", lambda supabase, value: dict(order))
    monkeypatch.setattr(modules.stars, "seller_free_mode_enabled_sync", lambda supabase: False)

    def forbidden_pending(*args, **kwargs):
        raise AssertionError("pending mutation must not run for stale Stars price")

    monkeypatch.setattr(modules.stars, "_ensure_pending_sync", forbidden_pending)
    middleware = _stars_middleware(modules, bot, seller_lookup)
    query = SimpleNamespace(
        invoice_payload=modules.stars._payload(order_id),
        currency="XTR",
        total_amount=1,
        from_user=SimpleNamespace(id=555000111),
        id="precheckout-stale-price",
    )

    await middleware._pre_checkout(query)

    assert seller_calls == []
    assert len(bot.answers) == 1
    assert bot.answers[0]["ok"] is False
    assert "error_message" in bot.answers[0]


@pytest.mark.asyncio
async def test_stars_precheckout_approves_only_matching_order_seller_and_amount(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "55555555-5555-4555-8555-555555555555"
    order = _stars_order(modules, order_id=order_id, status="created")
    bot = _PreCheckoutBot()
    pending_calls: list[str] = []

    async def seller_lookup(telegram_id: int):
        assert telegram_id == 555000111
        return {"id": 77, "status": "active", "active": True}

    monkeypatch.setattr(modules.stars, "_load_order_sync", lambda supabase, value: dict(order))
    monkeypatch.setattr(modules.stars, "seller_free_mode_enabled_sync", lambda supabase: False)
    monkeypatch.setattr(
        modules.stars,
        "_ensure_pending_sync",
        lambda supabase, value: pending_calls.append(value),
    )
    middleware = _stars_middleware(modules, bot, seller_lookup)
    query = SimpleNamespace(
        invoice_payload=modules.stars._payload(order_id),
        currency="XTR",
        total_amount=9000,
        from_user=SimpleNamespace(id=555000111),
        id="precheckout-valid",
    )

    await middleware._pre_checkout(query)

    assert pending_calls == [order_id]
    assert bot.answers == [
        {"pre_checkout_query_id": "precheckout-valid", "ok": True}
    ]


def test_platega_quote_catalog_is_server_owned_and_fee_consistent(payment_modules):
    modules = payment_modules
    business = modules.plans.get_seller_plan_offer(modules.plans.PLAN_BUSINESS)
    pro = modules.plans.get_seller_plan_offer(modules.plans.PLAN_PRO)

    business_sbp = modules.quotes.get_platega_payment_quote(business, "sbp")
    pro_card = modules.quotes.get_platega_payment_quote(pro, "card")
    pro_crypto = modules.quotes.get_platega_payment_quote(pro, "crypto")

    assert business_sbp.provider_method_code == 2
    assert business_sbp.provider_amount == Decimal("9124.42")
    assert business_sbp.customer_charge_amount == business.price_rub
    assert pro_card.provider_method_code == 11
    assert pro_card.customer_charge_amount == pro.price_rub
    assert pro_crypto.provider_method_code == 13
    assert pro_crypto.provider_amount == pro.price_rub
    assert pro_crypto.customer_charge_amount == Decimal("20895.00")

    with pytest.raises(ValueError, match="Unsupported Platega payment method"):
        modules.quotes.get_platega_payment_quote(business, "frontend-defined-method")


class _FakePlatega:
    def __init__(self, transaction=None, *, create_error=None):
        self.transaction = transaction
        self.create_error = create_error
        self.get_calls: list[str] = []
        self.create_calls: list[dict[str, Any]] = []

    async def get_transaction(self, transaction_id: str):
        self.get_calls.append(transaction_id)
        return self.transaction

    async def create_fixed_payment(self, **kwargs):
        self.create_calls.append(dict(kwargs))
        if self.create_error is not None:
            raise self.create_error
        raise AssertionError("unexpected provider create in this test")


def _pending_platega_rows(modules, *, order_id: str, transaction_id: str):
    offer = modules.plans.get_seller_plan_offer(modules.plans.PLAN_BUSINESS)
    quote = modules.quotes.get_platega_payment_quote(offer, "sbp")
    transaction = {
        "external_transaction_id": transaction_id,
        "status": "pending",
        "metadata": {
            "payment_url": "https://app.platega.io/pay/dz-test",
            "provider_status": "PENDING",
            "expires_in": "30m",
        },
        "amount": str(quote.provider_amount),
        "currency": offer.currency,
        "payment_method": quote.method,
        "provider_method_code": quote.provider_method_code,
        "customer_charge_amount": str(quote.customer_charge_amount),
        "provider_fee_percent": str(quote.provider_fee_percent),
    }
    return offer, quote, transaction


@pytest.mark.asyncio
async def test_platega_pending_checkout_reuse_requires_provider_ledger_match(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "66666666-6666-4666-8666-666666666666"
    transaction_id = "77777777-7777-4777-8777-777777777777"
    offer, quote, local_transaction = _pending_platega_rows(
        modules,
        order_id=order_id,
        transaction_id=transaction_id,
    )
    authoritative = modules.provider.PlategaTransaction(
        transaction_id=transaction_id,
        status="PENDING",
        amount=quote.provider_amount,
        currency=offer.currency,
        payload=order_id,
    )
    platega = _FakePlatega(authoritative)
    service = modules.checkout.SubscriptionCheckoutService(
        supabase=object(),
        platega=platega,
        return_url="https://dz.example/ok",
        failed_url="https://dz.example/fail",
    )
    monkeypatch.setattr(
        service,
        "_find_open_order_sync",
        lambda seller_id, current_offer: {"id": order_id, "status": "pending"},
    )
    monkeypatch.setattr(
        service,
        "_pending_transaction_sync",
        lambda value: dict(local_transaction),
    )

    result = await service._recover_or_reconcile_open_checkout(
        seller_id=77,
        offer=offer,
        quote=quote,
    )

    assert platega.get_calls == [transaction_id]
    assert result is not None
    assert result.reused is True
    assert result.order_id == order_id
    assert result.transaction_id == transaction_id
    assert result.amount == offer.price_rub
    assert result.customer_charge_amount == quote.customer_charge_amount


@pytest.mark.asyncio
async def test_platega_provider_amount_mismatch_fails_closed_before_reuse(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "88888888-8888-4888-8888-888888888888"
    transaction_id = "99999999-9999-4999-8999-999999999999"
    offer, quote, local_transaction = _pending_platega_rows(
        modules,
        order_id=order_id,
        transaction_id=transaction_id,
    )
    authoritative = modules.provider.PlategaTransaction(
        transaction_id=transaction_id,
        status="PENDING",
        amount=quote.provider_amount + Decimal("1.00"),
        currency=offer.currency,
        payload=order_id,
    )
    service = modules.checkout.SubscriptionCheckoutService(
        supabase=object(),
        platega=_FakePlatega(authoritative),
        return_url="https://dz.example/ok",
        failed_url="https://dz.example/fail",
    )
    monkeypatch.setattr(
        service,
        "_find_open_order_sync",
        lambda seller_id, current_offer: {"id": order_id, "status": "pending"},
    )
    monkeypatch.setattr(
        service,
        "_pending_transaction_sync",
        lambda value: dict(local_transaction),
    )

    with pytest.raises(
        modules.checkout.CheckoutReconciliationRequiredError,
        match="does not match the local ledger",
    ):
        await service._recover_or_reconcile_open_checkout(
            seller_id=77,
            offer=offer,
            quote=quote,
        )


@pytest.mark.asyncio
async def test_platega_canceled_provider_state_uses_trusted_finalizer_then_allows_new_checkout(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    transaction_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
    offer, quote, local_transaction = _pending_platega_rows(
        modules,
        order_id=order_id,
        transaction_id=transaction_id,
    )
    authoritative = modules.provider.PlategaTransaction(
        transaction_id=transaction_id,
        status="CANCELED",
        amount=quote.provider_amount,
        currency=offer.currency,
        payload=order_id,
    )
    service = modules.checkout.SubscriptionCheckoutService(
        supabase=object(),
        platega=_FakePlatega(authoritative),
        return_url="https://dz.example/ok",
        failed_url="https://dz.example/fail",
    )
    finalized: list[tuple[str, str]] = []
    monkeypatch.setattr(
        service,
        "_find_open_order_sync",
        lambda seller_id, current_offer: {"id": order_id, "status": "pending"},
    )
    monkeypatch.setattr(
        service,
        "_pending_transaction_sync",
        lambda value: dict(local_transaction),
    )
    monkeypatch.setattr(
        service,
        "_finalize_existing_sync",
        lambda *, order_id, transaction: finalized.append(
            (order_id, transaction.status)
        ) or {"ok": True, "applied": False},
    )

    result = await service._recover_or_reconcile_open_checkout(
        seller_id=77,
        offer=offer,
        quote=quote,
    )

    assert result is None
    assert finalized == [(order_id, "CANCELED")]


@pytest.mark.asyncio
async def test_platega_ambiguous_create_is_never_blindly_retried(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
    platega = _FakePlatega(
        create_error=modules.provider.PlategaError("provider timeout after POST")
    )
    service = modules.checkout.SubscriptionCheckoutService(
        supabase=object(),
        platega=platega,
        return_url="https://dz.example/ok",
        failed_url="https://dz.example/fail",
    )
    monkeypatch.setattr(
        service,
        "_resolve_active_seller_sync",
        lambda telegram_id: {"id": 77, "telegram_id": telegram_id, "active": True},
    )

    async def no_existing(**kwargs):
        return None

    monkeypatch.setattr(service, "_recover_or_reconcile_open_checkout", no_existing)
    monkeypatch.setattr(
        service,
        "_create_order_sync",
        lambda **kwargs: order_id,
    )

    with pytest.raises(
        modules.checkout.CheckoutReconciliationRequiredError,
        match="blind retry is blocked",
    ):
        await service.create_platega_checkout(
            telegram_id="555000111",
            plan_key="business",
            payment_method="sbp",
            username="dz_test",
        )

    assert len(platega.create_calls) == 1
    assert platega.create_calls[0]["payload"] == order_id
    assert platega.create_calls[0]["amount"] == Decimal("9124.42")
    assert platega.create_calls[0]["payment_method"] == 2


class _ForbiddenSupabase:
    def __getattr__(self, name: str):
        raise AssertionError(f"database access forbidden in this test: {name}")


@pytest.mark.asyncio
async def test_platega_reconciliation_missing_credentials_disables_before_database_access(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules

    def missing_config():
        raise modules.provider.PlategaConfigurationError("missing credentials")

    monkeypatch.setattr(
        modules.reconciliation.PlategaConfig,
        "from_env",
        staticmethod(missing_config),
    )

    summary = await modules.reconciliation.reconcile_pending_platega_transactions(
        _ForbiddenSupabase()
    )

    assert summary == {
        "seen": 0,
        "pending": 0,
        "finalized": 0,
        "errors": 0,
        "disabled": True,
    }


class _ReconciliationClient:
    transaction = None
    calls: list[str] = []

    def __init__(self, config):
        self.config = config

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get_transaction(self, transaction_id: str):
        type(self).calls.append(transaction_id)
        return type(self).transaction


def _reconciliation_row(*, order_id: str, transaction_id: str):
    return {
        "id": 1,
        "order_id": order_id,
        "provider": "platega",
        "external_transaction_id": transaction_id,
        "amount": "9124.42",
        "currency": "RUB",
        "status": "pending",
        "created_at": "2026-08-26T00:00:00+00:00",
        "updated_at": "2026-08-26T00:00:00+00:00",
    }


@pytest.mark.asyncio
async def test_platega_reconciliation_pending_provider_state_never_finalizes_locally(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
    transaction_id = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
    row = _reconciliation_row(order_id=order_id, transaction_id=transaction_id)
    _ReconciliationClient.calls = []
    _ReconciliationClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=transaction_id,
        status="PENDING",
        amount=Decimal("9124.42"),
        currency="RUB",
        payload=order_id,
    )
    monkeypatch.setattr(
        modules.reconciliation.PlategaConfig,
        "from_env",
        staticmethod(lambda: object()),
    )
    monkeypatch.setattr(modules.reconciliation, "PlategaClient", _ReconciliationClient)
    monkeypatch.setattr(
        modules.reconciliation,
        "_load_pending_sync",
        lambda supabase, *, cutoff, limit: [dict(row)],
    )

    def forbidden_finalize(*args, **kwargs):
        raise AssertionError("PENDING provider state must not finalize")

    monkeypatch.setattr(modules.reconciliation, "_finalize_sync", forbidden_finalize)

    summary = await modules.reconciliation.reconcile_pending_platega_transactions(object())

    assert summary["seen"] == 1
    assert summary["pending"] == 1
    assert summary["finalized"] == 0
    assert summary["errors"] == 0
    assert _ReconciliationClient.calls == [transaction_id]


@pytest.mark.asyncio
async def test_platega_reconciliation_confirmed_state_finalizes_only_after_full_match(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "ffffffff-ffff-4fff-8fff-ffffffffffff"
    transaction_id = "12121212-1212-4212-8212-121212121212"
    row = _reconciliation_row(order_id=order_id, transaction_id=transaction_id)
    _ReconciliationClient.calls = []
    _ReconciliationClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=transaction_id,
        status="CONFIRMED",
        amount=Decimal("9124.42"),
        currency="RUB",
        payload=order_id,
    )
    monkeypatch.setattr(
        modules.reconciliation.PlategaConfig,
        "from_env",
        staticmethod(lambda: object()),
    )
    monkeypatch.setattr(modules.reconciliation, "PlategaClient", _ReconciliationClient)
    monkeypatch.setattr(
        modules.reconciliation,
        "_load_pending_sync",
        lambda supabase, *, cutoff, limit: [dict(row)],
    )
    finalize_calls: list[dict[str, Any]] = []

    def finalize(supabase, **kwargs):
        finalize_calls.append(dict(kwargs))
        return {"ok": True, "applied": True, "reused": False}

    monkeypatch.setattr(modules.reconciliation, "_finalize_sync", finalize)

    summary = await modules.reconciliation.reconcile_pending_platega_transactions(object())

    assert summary["seen"] == 1
    assert summary["pending"] == 0
    assert summary["finalized"] == 1
    assert summary["errors"] == 0
    assert finalize_calls == [
        {
            "order_id": order_id,
            "external_transaction_id": transaction_id,
            "status": "CONFIRMED",
            "amount": Decimal("9124.42"),
            "currency": "RUB",
        }
    ]


@pytest.mark.asyncio
async def test_platega_reconciliation_provider_payload_mismatch_never_mutates_database(
    payment_modules,
    monkeypatch,
):
    modules = payment_modules
    order_id = "13131313-1313-4313-8313-131313131313"
    transaction_id = "14141414-1414-4414-8414-141414141414"
    row = _reconciliation_row(order_id=order_id, transaction_id=transaction_id)
    _ReconciliationClient.calls = []
    _ReconciliationClient.transaction = modules.provider.PlategaTransaction(
        transaction_id=transaction_id,
        status="CONFIRMED",
        amount=Decimal("9124.42"),
        currency="RUB",
        payload="15151515-1515-4515-8515-151515151515",
    )
    monkeypatch.setattr(
        modules.reconciliation.PlategaConfig,
        "from_env",
        staticmethod(lambda: object()),
    )
    monkeypatch.setattr(modules.reconciliation, "PlategaClient", _ReconciliationClient)
    monkeypatch.setattr(
        modules.reconciliation,
        "_load_pending_sync",
        lambda supabase, *, cutoff, limit: [dict(row)],
    )
    finalize_calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        modules.reconciliation,
        "_finalize_sync",
        lambda supabase, **kwargs: finalize_calls.append(dict(kwargs)),
    )

    summary = await modules.reconciliation.reconcile_pending_platega_transactions(object())

    assert summary["seen"] == 1
    assert summary["finalized"] == 0
    assert summary["errors"] == 1
    assert finalize_calls == []
