"""Same-process Platega checkout adapter for the DZ Seller webhook runtime.

DZ Seller already runs inside the canonical Docker DZ API process through the
Telegram webhook bridge. This module therefore integrates checkout directly
into that dispatcher and never introduces an internal HTTP hop or a second
seller runtime.
"""

from __future__ import annotations

import html
import os
from decimal import Decimal
from urllib.parse import urlsplit

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from dz_subscription_checkout import (
    CheckoutReconciliationRequiredError,
    CheckoutStorageError,
    SellerIdentityAmbiguousError,
    SellerNotEligibleError,
    SubscriptionCheckoutError,
    SubscriptionCheckoutService,
)
from observability import capture_exception, log_event
from platega_provider import (
    PlategaClient,
    PlategaConfig,
    PlategaConfigurationError,
    PlategaError,
)


DZ_PLATEGA_PAYMENTS_ENABLED_ENV = "DZ_PLATEGA_PAYMENTS_ENABLED"
DZ_PLATEGA_RETURN_URL_ENV = "DZ_PLATEGA_RETURN_URL"
DZ_PLATEGA_FAILED_URL_ENV = "DZ_PLATEGA_FAILED_URL"
_CHECKOUT_CALLBACK_PREFIX = "dzs_provider_"
_CHECKOUT_PLAN_KEYS = frozenset({"business", "pro"})
_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})


class PaymentCheckoutConfigurationError(RuntimeError):
    """Payment checkout cannot be enabled safely with the current backend env."""


def payments_enabled() -> bool:
    """Explicit release switch; disabled unless production opts in."""

    return os.getenv(DZ_PLATEGA_PAYMENTS_ENABLED_ENV, "").strip().lower() in _TRUE_VALUES


def _validated_https_url(value: str, *, env_name: str) -> str:
    candidate = str(value or "").strip()
    parsed = urlsplit(candidate)
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise PaymentCheckoutConfigurationError(
            f"{env_name} must be an absolute HTTPS URL without URL credentials"
        )
    return candidate


def _resolve_runtime_config() -> tuple[PlategaConfig, str, str]:
    try:
        config = PlategaConfig.from_env()
    except PlategaConfigurationError as error:
        raise PaymentCheckoutConfigurationError(
            "Platega backend credentials are not configured"
        ) from error

    return_url = _validated_https_url(
        os.getenv(DZ_PLATEGA_RETURN_URL_ENV, ""),
        env_name=DZ_PLATEGA_RETURN_URL_ENV,
    )
    failed_url = _validated_https_url(
        os.getenv(DZ_PLATEGA_FAILED_URL_ENV, ""),
        env_name=DZ_PLATEGA_FAILED_URL_ENV,
    )
    return config, return_url, failed_url


def _payment_url_ok(value: str) -> bool:
    try:
        _validated_https_url(value, env_name="payment_url")
        return True
    except PaymentCheckoutConfigurationError:
        return False


def _format_amount(amount: Decimal, currency: str) -> str:
    normalized_currency = str(currency or "").strip().upper()
    if normalized_currency == "RUB":
        if amount == amount.to_integral_value():
            return f"{int(amount):,}".replace(",", " ") + " ₽"
        return f"{amount:.2f} ₽"
    return f"{amount} {html.escape(normalized_currency)}"


def _ready_markup(payment_url: str, plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Перейти к оплате", url=payment_url)],
            [
                InlineKeyboardButton(
                    text="Моя подписка",
                    callback_data="dzs_subscription",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Назад к тарифу",
                    callback_data=f"dzs_plan_{plan_key}",
                )
            ],
        ]
    )


def _temporary_error_markup(plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Попробовать ещё раз",
                    callback_data=f"dzs_provider_{plan_key}",
                )
            ],
            [InlineKeyboardButton(text="Поддержка", callback_data="dzs_support")],
            [
                InlineKeyboardButton(
                    text="Назад к тарифу",
                    callback_data=f"dzs_plan_{plan_key}",
                )
            ],
        ]
    )


def _reconciliation_markup(plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Моя подписка",
                    callback_data="dzs_subscription",
                )
            ],
            [InlineKeyboardButton(text="Поддержка", callback_data="dzs_support")],
            [
                InlineKeyboardButton(
                    text="Назад к тарифу",
                    callback_data=f"dzs_plan_{plan_key}",
                )
            ],
        ]
    )


async def _edit_or_answer(
    callback: CallbackQuery,
    *,
    text: str,
    markup: InlineKeyboardMarkup,
) -> None:
    if not callback.message:
        return
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception:
        await callback.message.answer(text, reply_markup=markup)


class _PlategaCheckoutMiddleware(BaseMiddleware):
    def __init__(
        self,
        *,
        seller_runtime,
        config: PlategaConfig,
        return_url: str,
        failed_url: str,
    ) -> None:
        self._seller_runtime = seller_runtime
        self._config = config
        self._return_url = return_url
        self._failed_url = failed_url

    async def __call__(self, handler, event, data):
        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        callback_data = str(event.data or "")
        if not callback_data.startswith(_CHECKOUT_CALLBACK_PREFIX):
            return await handler(event, data)

        plan_key = callback_data.removeprefix(_CHECKOUT_CALLBACK_PREFIX)
        if plan_key not in _CHECKOUT_PLAN_KEYS:
            return await handler(event, data)

        await event.answer("Готовим защищённую оплату…")

        try:
            async with PlategaClient(self._config) as client:
                service = SubscriptionCheckoutService(
                    supabase=self._seller_runtime.supabase,
                    platega=client,
                    return_url=self._return_url,
                    failed_url=self._failed_url,
                )
                result = await service.create_platega_checkout(
                    telegram_id=event.from_user.id,
                    plan_key=plan_key,
                    username=event.from_user.username,
                )
        except SellerNotEligibleError:
            await _edit_or_answer(
                event,
                text=(
                    "<b>Оплата недоступна</b>\n\n"
                    "Для оформления тарифа нужен активный аккаунт продавца DZ."
                ),
                markup=_reconciliation_markup(plan_key),
            )
            return None
        except SellerIdentityAmbiguousError as error:
            capture_exception(error, event="dz_seller.payment.seller_identity_ambiguous")
            await _edit_or_answer(
                event,
                text=(
                    "<b>Нужна проверка аккаунта</b>\n\n"
                    "Обнаружена неоднозначность в профиле продавца. "
                    "Списание не выполнялось. Напишите в поддержку DZ."
                ),
                markup=_reconciliation_markup(plan_key),
            )
            return None
        except CheckoutReconciliationRequiredError:
            await _edit_or_answer(
                event,
                text=(
                    "<b>Платёж уже подготавливался</b>\n\n"
                    "Новая транзакция специально не создаётся, чтобы исключить "
                    "двойную оплату. Напишите в поддержку DZ для проверки."
                ),
                markup=_reconciliation_markup(plan_key),
            )
            return None
        except PlategaError as error:
            capture_exception(error, event="dz_seller.payment.provider_unexpected")
            await _edit_or_answer(
                event,
                text=(
                    "<b>Нужна проверка платежа</b>\n\n"
                    "Новая транзакция не создаётся автоматически. "
                    "Напишите в поддержку DZ, чтобы исключить двойную оплату."
                ),
                markup=_reconciliation_markup(plan_key),
            )
            return None
        except CheckoutStorageError as error:
            capture_exception(error, event="dz_seller.payment.storage_unavailable")
            await _edit_or_answer(
                event,
                text=(
                    "<b>Нужна проверка платежа</b>\n\n"
                    "Состояние оплаты не удалось подтвердить безопасно. "
                    "Повторный платёж специально не создаётся."
                ),
                markup=_reconciliation_markup(plan_key),
            )
            return None
        except SubscriptionCheckoutError:
            await _edit_or_answer(
                event,
                text=(
                    "<b>Оплата недоступна</b>\n\n"
                    "Не удалось подготовить выбранный тариф. "
                    "Списание не выполнялось."
                ),
                markup=_temporary_error_markup(plan_key),
            )
            return None
        except Exception as error:
            capture_exception(error, event="dz_seller.payment.checkout_unexpected")
            await _edit_or_answer(
                event,
                text=(
                    "<b>Оплата временно недоступна</b>\n\n"
                    "Платёж не был безопасно подготовлен. Попробуйте позже."
                ),
                markup=_temporary_error_markup(plan_key),
            )
            return None

        payment_url = str(result.payment_url or "").strip()
        if not _payment_url_ok(payment_url):
            log_event("dz_seller.payment.invalid_payment_url", level="error")
            await _edit_or_answer(
                event,
                text=(
                    "<b>Оплата временно недоступна</b>\n\n"
                    "Платёжная ссылка не прошла проверку. "
                    "Списание не выполнялось."
                ),
                markup=_temporary_error_markup(plan_key),
            )
            return None

        reused_suffix = (
            "\n\nРанее подготовленная платёжная ссылка восстановлена."
            if result.reused
            else ""
        )
        await _edit_or_answer(
            event,
            text=(
                f"<b>Оплата {html.escape(result.title)}</b>\n\n"
                f"Сумма: <b>{_format_amount(result.amount, result.currency)}</b>\n"
                f"Срок доступа: <b>{result.access_days} дней</b>\n\n"
                "Нажмите «Перейти к оплате». Доступ активируется только после "
                "подтверждения платежа сервером DZ."
                f"{reused_suffix}"
            ),
            markup=_ready_markup(payment_url, plan_key),
        )
        log_event(
            "dz_seller.payment.checkout_ready",
            provider="platega",
            reused=result.reused,
        )
        return None


def install_payment_checkout(*, seller_runtime) -> bool:
    """Install same-process checkout interception into the existing Seller dispatcher."""

    if not payments_enabled():
        log_event(
            "dz_seller.payment.checkout_disabled",
            provider="platega",
            reason="release_switch_off",
        )
        return False

    dispatcher = seller_runtime.dp
    if getattr(dispatcher, "_dz_platega_checkout_installed", False):
        return True

    config, return_url, failed_url = _resolve_runtime_config()
    dispatcher.callback_query.outer_middleware(
        _PlategaCheckoutMiddleware(
            seller_runtime=seller_runtime,
            config=config,
            return_url=return_url,
            failed_url=failed_url,
        )
    )
    dispatcher._dz_platega_checkout_installed = True
    log_event(
        "dz_seller.payment.checkout_enabled",
        provider="platega",
        topology="same_process_webhook",
    )
    return True
