"""Executable contract test for the owner-only Telegram Stars smoke flow.

The production adapter is loaded with small in-memory stand-ins so CI can test
its behaviour without contacting Telegram or Supabase and without real secrets.
"""

from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
ADAPTER_PATH = ROOT / "bot/dz_stars_technical_verification.py"
OWNER_ID = 731_002_004


class FakeLabeledPrice:
    def __init__(self, *, label: str, amount: int):
        self.label = label
        self.amount = amount


class FakeFilter:
    successful_payment = object()


class HandlerRegistry:
    def __init__(self):
        self.handlers = []

    def register(self, handler, *filters):
        self.handlers.append((handler, filters))


class FakeDispatcher:
    def __init__(self):
        self.message = HandlerRegistry()
        self.pre_checkout_query = HandlerRegistry()


class FakeBot:
    def __init__(self):
        self.invoices = []
        self.pre_checkout_answers = []

    async def send_invoice(self, **kwargs):
        self.invoices.append(kwargs)

    async def answer_pre_checkout_query(self, **kwargs):
        self.pre_checkout_answers.append(kwargs)


class FakeMessage:
    def __init__(self, *, user_id: int, payment=None, chat_id: int | None = None):
        self.from_user = SimpleNamespace(id=user_id)
        self.chat = SimpleNamespace(id=user_id if chat_id is None else chat_id)
        self.successful_payment = payment
        self.answers = []

    async def answer(self, text: str, **kwargs):
        self.answers.append((text, kwargs))


class FakePreCheckout:
    def __init__(
        self,
        *,
        user_id: int,
        payload: str,
        currency: str = "XTR",
        total_amount: int = 1,
    ):
        self.id = f"pre-{user_id}"
        self.from_user = SimpleNamespace(id=user_id)
        self.invoice_payload = payload
        self.currency = currency
        self.total_amount = total_amount


class FakeRpcResponse:
    def __init__(self, payload):
        self.data = payload


class FakeRpcCall:
    def __init__(self, client):
        self.client = client

    def execute(self):
        return FakeRpcResponse(dict(self.client.result))


class FakeSupabase:
    def __init__(self):
        self.calls = []
        self.result = {"ok": True, "test_mode": True, "reused": False}

    def rpc(self, name, arguments):
        self.calls.append((name, dict(arguments)))
        return FakeRpcCall(self)


def install_import_stubs():
    aiogram = ModuleType("aiogram")
    aiogram.Bot = object
    aiogram.Dispatcher = object
    aiogram.F = FakeFilter()

    filters = ModuleType("aiogram.filters")
    filters.Command = lambda command: ("command", command)

    types = ModuleType("aiogram.types")
    types.LabeledPrice = FakeLabeledPrice
    types.Message = object
    types.PreCheckoutQuery = object

    observability = ModuleType("observability")
    observability.capture_exception = lambda *args, **kwargs: None
    observability.log_event = lambda *args, **kwargs: None

    sys.modules["aiogram"] = aiogram
    sys.modules["aiogram.filters"] = filters
    sys.modules["aiogram.types"] = types
    sys.modules["observability"] = observability


def load_adapter():
    install_import_stubs()
    spec = importlib.util.spec_from_file_location("p2_4_adapter_runtime", ADAPTER_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load technical verification adapter")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assert_disabled_by_default(adapter):
    os.environ.pop(adapter.SMOKE_ENABLED_ENV, None)
    os.environ.pop(adapter.SMOKE_OWNER_ENV, None)
    dispatcher = FakeDispatcher()
    installed = adapter.install_technical_verification(
        dp=dispatcher,
        bot=FakeBot(),
        supabase=FakeSupabase(),
        seller_lookup=lambda _user_id: None,
    )
    assert installed is False
    assert dispatcher.message.handlers == []
    assert dispatcher.pre_checkout_query.handlers == []

    os.environ[adapter.SMOKE_ENABLED_ENV] = "true"
    os.environ[adapter.SMOKE_OWNER_ENV] = "invalid"
    assert adapter.smoke_enabled() is False


async def exercise_enabled_flow(adapter):
    os.environ[adapter.SMOKE_ENABLED_ENV] = "true"
    os.environ[adapter.SMOKE_OWNER_ENV] = str(OWNER_ID)
    dispatcher = FakeDispatcher()
    bot = FakeBot()
    database = FakeSupabase()
    lookup_ids = []

    async def seller_lookup(user_id):
        lookup_ids.append(user_id)
        return {
            "id": 8421,
            "active": True,
        }

    installed = adapter.install_technical_verification(
        dp=dispatcher,
        bot=bot,
        supabase=database,
        seller_lookup=seller_lookup,
    )
    assert installed is True
    assert len(dispatcher.message.handlers) == 2
    assert len(dispatcher.pre_checkout_query.handlers) == 1

    command_handler = dispatcher.message.handlers[0][0]
    successful_handler = dispatcher.message.handlers[1][0]
    pre_checkout_handler = dispatcher.pre_checkout_query.handlers[0][0]
    payload = adapter.expected_payload(OWNER_ID)

    outsider = FakeMessage(user_id=OWNER_ID + 1)
    await command_handler(outsider)
    assert not bot.invoices
    assert outsider.answers and "недоступна" in outsider.answers[0][0]

    group_message = FakeMessage(user_id=OWNER_ID, chat_id=-100_731_002_004)
    await command_handler(group_message)
    assert not bot.invoices
    assert group_message.answers and "личный чат" in group_message.answers[0][0]

    owner = FakeMessage(user_id=OWNER_ID)
    await command_handler(owner)
    assert len(bot.invoices) == 1
    invoice = bot.invoices[0]
    assert invoice["chat_id"] == OWNER_ID
    assert invoice["payload"] == payload
    assert invoice["provider_token"] == ""
    assert invoice["currency"] == "XTR"
    assert invoice["protect_content"] is True
    assert len(invoice["prices"]) == 1
    assert invoice["prices"][0].amount == 1

    bad_pre_checkout = FakePreCheckout(
        user_id=OWNER_ID,
        payload=payload,
        total_amount=2,
    )
    await pre_checkout_handler(bad_pre_checkout)
    assert bot.pre_checkout_answers[-1]["ok"] is False

    valid_pre_checkout = FakePreCheckout(user_id=OWNER_ID, payload=payload)
    await pre_checkout_handler(valid_pre_checkout)
    assert bot.pre_checkout_answers[-1]["ok"] is True

    invalid_payment = SimpleNamespace(
        invoice_payload=payload,
        currency="XTR",
        total_amount=2,
        telegram_payment_charge_id="charge-wrong-amount",
        provider_payment_charge_id="",
    )
    invalid_message = FakeMessage(user_id=OWNER_ID, payment=invalid_payment)
    await successful_handler(invalid_message)
    assert database.calls == []
    assert invalid_message.answers and "неожиданный" in invalid_message.answers[0][0]

    payment = SimpleNamespace(
        invoice_payload=payload,
        currency="XTR",
        total_amount=1,
        telegram_payment_charge_id="charge-runtime-contract",
        provider_payment_charge_id="",
        model_extra={},
    )
    success_message = FakeMessage(user_id=OWNER_ID, payment=payment)
    await successful_handler(success_message)
    assert len(database.calls) == 1
    rpc_name, arguments = database.calls[0]
    assert rpc_name == "nevo_apply_subscription_payment"
    assert arguments["p_payment_key"] == "charge-runtime-contract:p2.4-smoke"
    assert arguments["p_seller_id"] == 8421
    assert arguments["p_telegram_id"] == str(OWNER_ID)
    assert arguments["p_stars"] == 1
    assert arguments["p_currency"] == "XTR"
    assert arguments["p_invoice_payload"] == payload
    assert arguments["p_is_recurring"] is False
    assert arguments["p_subscription_expiration_date"] is None
    assert arguments["p_is_test"] is True
    assert success_message.answers and "проверка Stars завершена" in success_message.answers[0][0]
    assert lookup_ids == [OWNER_ID, OWNER_ID, OWNER_ID]

    database.result["reused"] = True
    duplicate_message = FakeMessage(user_id=OWNER_ID, payment=payment)
    await successful_handler(duplicate_message)
    assert len(database.calls) == 2
    assert duplicate_message.answers == []


def main():
    adapter = load_adapter()
    try:
        assert_disabled_by_default(adapter)
        asyncio.run(exercise_enabled_flow(adapter))
    finally:
        os.environ.pop(adapter.SMOKE_ENABLED_ENV, None)
        os.environ.pop(adapter.SMOKE_OWNER_ENV, None)

    print(
        "STAGE_P2_4_STARS_RUNTIME_OK: dual-gate defaults, owner isolation, "
        "one-XTR invoice validation, pre-checkout rejection, atomic test RPC "
        "arguments and duplicate handling execute without network access."
    )


if __name__ == "__main__":
    main()
