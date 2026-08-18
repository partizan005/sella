"""Fail-closed Telegram Stars technical verification for DZ Seller.

This module is deliberately separate from the public Business/Pro checkout.
It registers one hidden, owner-only 1-XTR smoke flow only when both dedicated
environment variables are configured.  The test records the official Telegram
payment atomically through the already-deployed test-safe RPC and never changes
the seller tariff or its expiry.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery

from observability import capture_exception, log_event


SMOKE_COMMAND = "stars_test"
SMOKE_CURRENCY = "XTR"
SMOKE_AMOUNT = 1
SMOKE_PLAN = "basic"
SMOKE_BILLING_PERIOD = "monthly"
SMOKE_TERMS_VERSION = "2026-08-18-p2.4-smoke"
SMOKE_START_PARAMETER = "dzs-stars-p24-smoke"
SMOKE_ENABLED_ENV = "DZ_SELLER_STARS_SMOKE_ENABLED"
SMOKE_OWNER_ENV = "DZ_SELLER_STARS_SMOKE_OWNER_ID"

SellerLookup = Callable[[int | str], Awaitable[dict[str, Any] | None]]


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def configured_owner_id() -> int:
    raw = os.getenv(SMOKE_OWNER_ENV, "").strip()
    if not raw.isdigit():
        return 0
    owner_id = int(raw)
    return owner_id if owner_id > 0 else 0


def smoke_enabled() -> bool:
    return _env_flag(SMOKE_ENABLED_ENV) and configured_owner_id() > 0


def expected_payload(owner_id: int) -> str:
    return f"sub_{SMOKE_PLAN}_{SMOKE_BILLING_PERIOD}_{owner_id}_test1"


def is_expected_payload(payload: str, owner_id: int) -> bool:
    return str(payload or "") == expected_payload(owner_id)


def _rpc_json_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", response)
    if isinstance(data, list):
        return data[0] if data and isinstance(data[0], dict) else {}
    return data if isinstance(data, dict) else {}


def _apply_test_payment(
    supabase: Any,
    *,
    seller_id: int | str,
    telegram_id: int,
    payment: Any,
) -> dict[str, Any]:
    charge_id = str(getattr(payment, "telegram_payment_charge_id", "") or "").strip()
    if not charge_id:
        raise RuntimeError("Telegram successful payment has no charge identifier")

    provider_charge_id = str(
        getattr(payment, "provider_payment_charge_id", "") or ""
    ).strip()
    paid_at = datetime.now(timezone.utc).isoformat()
    response = supabase.rpc(
        "nevo_apply_subscription_payment",
        {
            "p_payment_key": f"{charge_id}:p2.4-smoke",
            "p_seller_id": seller_id,
            "p_telegram_id": str(telegram_id),
            "p_plan": SMOKE_PLAN,
            "p_billing_period": SMOKE_BILLING_PERIOD,
            "p_stars": SMOKE_AMOUNT,
            "p_currency": SMOKE_CURRENCY,
            "p_invoice_payload": str(getattr(payment, "invoice_payload", "") or ""),
            "p_terms_version": SMOKE_TERMS_VERSION,
            "p_telegram_payment_charge_id": charge_id,
            "p_provider_payment_charge_id": provider_charge_id or None,
            "p_is_recurring": False,
            "p_is_first_recurring": False,
            "p_subscription_expiration_date": None,
            "p_paid_at": paid_at,
            "p_is_test": True,
        },
    ).execute()
    result = _rpc_json_payload(response)
    if not result.get("ok") or result.get("test_mode") is not True:
        raise RuntimeError("Atomic Stars smoke RPC returned no test success marker")
    return result


def install_technical_verification(
    *,
    dp: Dispatcher,
    bot: Bot,
    supabase: Any,
    seller_lookup: SellerLookup,
) -> bool:
    """Register the hidden smoke handlers only under an explicit dual gate."""

    if not smoke_enabled():
        return False

    owner_id = configured_owner_id()
    payload = expected_payload(owner_id)
    log_event(
        "stars.technical_verification.enabled",
        component="telegram_stars",
        state="owner_only",
    )

    async def command_smoke(message: Message) -> None:
        user = message.from_user
        if user is None or user.id != owner_id:
            await message.answer("Команда недоступна.")
            return
        if message.chat.id != owner_id:
            await message.answer("Откройте личный чат с DZ Seller для проверки.")
            return

        seller = await seller_lookup(user.id)
        if not seller or seller.get("active") is not True:
            await message.answer(
                "Тест не запущен: активная учётная запись продавца не найдена."
            )
            return

        try:
            await bot.send_invoice(
                chat_id=owner_id,
                title="DZ Stars · техническая проверка",
                description=(
                    "Проверка официального Telegram Stars API. "
                    "Тариф и срок доступа не изменятся."
                ),
                payload=payload,
                provider_token="",
                currency=SMOKE_CURRENCY,
                prices=[LabeledPrice(label="Проверка DZ", amount=SMOKE_AMOUNT)],
                start_parameter=SMOKE_START_PARAMETER,
                protect_content=True,
            )
            log_event(
                "stars.technical_verification.invoice_created",
                component="telegram_stars",
                state="awaiting_payment",
            )
        except Exception as error:
            log_event(
                "stars.technical_verification.invoice_failed",
                level="error",
                component="telegram_stars",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="stars.technical_verification.invoice_failed",
                component="telegram_stars",
            )
            await message.answer("Telegram не создал тестовый счёт. Попробуйте позже.")

    async def pre_checkout(query: PreCheckoutQuery) -> None:
        valid_identity = query.from_user.id == owner_id
        valid_invoice = (
            is_expected_payload(query.invoice_payload, owner_id)
            and query.currency == SMOKE_CURRENCY
            and query.total_amount == SMOKE_AMOUNT
        )
        if not valid_identity or not valid_invoice:
            await bot.answer_pre_checkout_query(
                pre_checkout_query_id=query.id,
                ok=False,
                error_message="Тестовый счёт DZ недействителен.",
            )
            return

        try:
            seller = await asyncio.wait_for(seller_lookup(owner_id), timeout=4.0)
        except Exception as error:
            seller = None
            log_event(
                "stars.technical_verification.pre_checkout_failed",
                level="error",
                component="telegram_stars",
                error_type=type(error).__name__,
            )

        if not seller or seller.get("active") is not True:
            await bot.answer_pre_checkout_query(
                pre_checkout_query_id=query.id,
                ok=False,
                error_message="Активный продавец DZ не найден.",
            )
            return

        await bot.answer_pre_checkout_query(
            pre_checkout_query_id=query.id,
            ok=True,
        )

    async def successful_payment(message: Message) -> None:
        user = message.from_user
        payment = message.successful_payment
        if user is None or payment is None:
            return
        if user.id != owner_id or not is_expected_payload(
            payment.invoice_payload, owner_id
        ):
            return
        if payment.currency != SMOKE_CURRENCY or payment.total_amount != SMOKE_AMOUNT:
            log_event(
                "stars.technical_verification.amount_rejected",
                level="error",
                component="telegram_stars",
                reason_code="amount_or_currency_mismatch",
            )
            await message.answer(
                "Telegram подтвердил неожиданный тестовый платёж. "
                "Данные не применены; обратитесь в поддержку DZ."
            )
            return

        seller = await seller_lookup(user.id)
        if not seller or seller.get("active") is not True:
            await message.answer(
                "Платёж подтверждён Telegram, но активный продавец не найден. "
                "Обратитесь в поддержку DZ."
            )
            return

        try:
            result = await asyncio.to_thread(
                _apply_test_payment,
                supabase,
                seller_id=seller["id"],
                telegram_id=user.id,
                payment=payment,
            )
        except Exception as error:
            log_event(
                "stars.technical_verification.persistence_failed",
                level="error",
                component="telegram_stars",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="stars.technical_verification.persistence_failed",
                component="telegram_stars",
            )
            await message.answer(
                "Telegram подтвердил платёж, но тестовая запись не завершена. "
                "Поддержка DZ проверит операцию без изменения тарифа."
            )
            return

        if result.get("reused"):
            return
        log_event(
            "stars.technical_verification.completed",
            component="telegram_stars",
            state="verified",
        )
        await message.answer(
            "Техническая проверка Stars завершена ✅\n\n"
            "• Telegram подтвердил оплату 1 ⭐\n"
            "• платёж записан атомарно\n"
            "• текущий тариф и срок доступа не изменены"
        )

    dp.message.register(command_smoke, Command(SMOKE_COMMAND))
    dp.pre_checkout_query.register(pre_checkout)
    dp.message.register(successful_payment, F.successful_payment)
    return True
