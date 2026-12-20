"""Same-process Platega checkout adapter for the DZ Seller webhook runtime.

P3.5D keeps product pricing stable for the buyer while payment-provider fees
remain an internal payment-layer concern. The buyer chooses a method inside DZ
Seller before a provider transaction is created. SBP and card show the exact
public tariff price; crypto shows the provider 5% fee before redirect when the
provider final-charge limit permits that method.
"""

from __future__ import annotations

import asyncio
import html
import os
from decimal import Decimal
from urllib.parse import urlsplit

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from dz_payment_quotes import (
    METHOD_CARD,
    METHOD_CRYPTO,
    METHOD_SBP,
    list_platega_payment_quotes,
)
from dz_seller_plans import get_seller_plan_offer
from dz_subscription_checkout import (
    CheckoutAlreadyConfirmedError,
    CheckoutMethodConflictError,
    CheckoutReconciliationRequiredError,
    CheckoutStorageError,
    SellerIdentityAmbiguousError,
    SellerNotEligibleError,
    SubscriptionCheckoutError,
    SubscriptionCheckoutService,
)
try:
    from bot.seller_entitlement import seller_free_mode_enabled_sync
except ImportError:  # pragma: no cover - bot runtime imports modules from /app/bot
    from seller_entitlement import seller_free_mode_enabled_sync
from observability import capture_exception, log_event
from platega_fixed_method import FixedMethodPlategaClient
from platega_provider import (
    PlategaConfig,
    PlategaConfigurationError,
    PlategaError,
)


DZ_PLATEGA_PAYMENTS_ENABLED_ENV = "DZ_PLATEGA_PAYMENTS_ENABLED"
DZ_PLATEGA_RETURN_URL_ENV = "DZ_PLATEGA_RETURN_URL"
DZ_PLATEGA_FAILED_URL_ENV = "DZ_PLATEGA_FAILED_URL"
_METHOD_SELECT_PREFIX = "dzs_provider_"
_METHOD_PAY_PREFIX = "dzs_pay_"
_CHECKOUT_PLAN_KEYS = frozenset({"business", "pro"})
_PAYMENT_METHOD_KEYS = frozenset({METHOD_SBP, METHOD_CARD, METHOD_CRYPTO})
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
        normalized = Decimal(amount).quantize(Decimal("0.01"))
        if normalized == normalized.to_integral_value():
            return f"{int(normalized):,}".replace(",", " ") + " ₽"
        whole, fraction = f"{normalized:.2f}".split(".")
        whole = f"{int(whole):,}".replace(",", " ")
        return f"{whole},{fraction} ₽"
    return f"{amount} {html.escape(normalized_currency)}"


def _method_selection_markup(plan_key: str) -> InlineKeyboardMarkup:
    offer = get_seller_plan_offer(plan_key)
    rows: list[list[InlineKeyboardButton]] = []
    for quote in list_platega_payment_quotes(offer):
        if quote.method == METHOD_SBP:
            label = f"СБП · {_format_amount(quote.customer_charge_amount, offer.currency)} · Рекомендуем"
        elif quote.method == METHOD_CARD:
            label = f"Банковская карта · {_format_amount(quote.customer_charge_amount, offer.currency)}"
        else:
            label = f"Криптовалюта · {_format_amount(quote.customer_charge_amount, offer.currency)}"
        rows.append([
            InlineKeyboardButton(
                text=label,
                callback_data=f"{_METHOD_PAY_PREFIX}{plan_key}_{quote.method}",
            )
        ])
    rows.append([
        InlineKeyboardButton(
            text="Назад к тарифу",
            callback_data=f"dzs_plan_{plan_key}",
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _method_selection_text(plan_key: str) -> str:
    offer = get_seller_plan_offer(plan_key)
    quotes = {quote.method: quote for quote in list_platega_payment_quotes(offer)}
    lines = [
        "• СБП — рекомендуемый способ, итоговая цена не меняется.",
        "• Банковская карта — итоговая цена не меняется.",
    ]
    crypto = quotes.get(METHOD_CRYPTO)
    if crypto is not None:
        lines.append(
            f"• Криптовалюта — комиссия провайдера {crypto.provider_fee_percent}% уже "
            f"учтена: <b>{_format_amount(crypto.customer_charge_amount, offer.currency)}</b>."
        )

    return (
        f"<b>Оплата {html.escape(offer.title)}</b>\n\n"
        f"Цена тарифа: <b>{_format_amount(offer.price_rub, offer.currency)}</b>\n"
        f"Срок доступа: <b>{offer.access_days} дней</b>\n\n"
        "Выберите удобный способ оплаты.\n\n"
        + "\n".join(lines)
    )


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


def _confirmed_markup(plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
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
                    text="Выбрать способ оплаты",
                    callback_data=f"{_METHOD_SELECT_PREFIX}{plan_key}",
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


def _parse_pay_callback(value: str) -> tuple[str, str] | None:
    if not value.startswith(_METHOD_PAY_PREFIX):
        return None
    tail = value.removeprefix(_METHOD_PAY_PREFIX)
    if "_" not in tail:
        return None
    plan_key, payment_method = tail.split("_", 1)
    if plan_key not in _CHECKOUT_PLAN_KEYS or payment_method not in _PAYMENT_METHOD_KEYS:
        return None
    return plan_key, payment_method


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


def _free_mode_text() -> str:
    return (
        "<b>DZ Seller · Бесплатный режим</b>\n\n"
        "Сейчас все основные возможности DZ доступны продавцам бесплатно: "
        "товары без ограничения по лимиту тарифа, управление магазином, "
        "заказами и доставкой, AI-описания товаров в пределах дневного лимита.\n\n"
        "Оплата подписки сейчас не требуется."
    )


def _free_mode_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Моя подписка", callback_data="dzs_subscription")],
        [
            InlineKeyboardButton(text="Документы", callback_data="dzs_documents"),
            InlineKeyboardButton(text="Поддержка", callback_data="dzs_support"),
        ],
    ])


async def _free_mode_enabled(supabase) -> bool:
    try:
        return await asyncio.to_thread(seller_free_mode_enabled_sync, supabase)
    except Exception as error:  # pragma: no cover - fail closed
        capture_exception(error, event="dz_seller.payment.free_mode_check_failed")
        return True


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
        if callback_data.startswith(_METHOD_SELECT_PREFIX):
            plan_key = callback_data.removeprefix(_METHOD_SELECT_PREFIX)
            if plan_key not in _CHECKOUT_PLAN_KEYS:
                return await handler(event, data)
            if await _free_mode_enabled(self._seller_runtime.supabase):
                await event.answer("Сейчас действует бесплатный режим")
                await _edit_or_answer(
                    event,
                    text=_free_mode_text(),
                    markup=_free_mode_markup(),
                )
                log_event("dz_seller.payment.method_blocked_free_mode", plan=plan_key)
                return None
            await event.answer("Выберите способ оплаты")
            await _edit_or_answer(
                event,
                text=_method_selection_text(plan_key),
                markup=_method_selection_markup(plan_key),
            )
            return None

        parsed = _parse_pay_callback(callback_data)
        if parsed is None:
            return await handler(event, data)
        plan_key, payment_method = parsed

        if await _free_mode_enabled(self._seller_runtime.supabase):
            await event.answer("Сейчас действует бесплатный режим")
            await _edit_or_answer(
                event,
                text=_free_mode_text(),
                markup=_free_mode_markup(),
            )
            log_event("dz_seller.payment.checkout_blocked_free_mode", plan=plan_key)
            return None

        await event.answer("Готовим защищённую оплату…")

        try:
            async with FixedMethodPlategaClient(self._config) as client:
                service = SubscriptionCheckoutService(
                    supabase=self._seller_runtime.supabase,
                    platega=client,
                    return_url=self._return_url,
                    failed_url=self._failed_url,
                )
                result = await service.create_platega_checkout(
                    telegram_id=event.from_user.id,
                    plan_key=plan_key,
                    payment_method=payment_method,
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
        except CheckoutAlreadyConfirmedError:
            await _edit_or_answer(
                event,
                text=(
                    "<b>Оплата уже подтверждена</b>\n\n"
                    "DZ сверил ранее созданную транзакцию с Platega и обновил доступ. "
                    "Проверьте текущий тариф в разделе «Моя подписка»."
                ),
                markup=_confirmed_markup(plan_key),
            )
            return None
        except CheckoutMethodConflictError:
            await _edit_or_answer(
                event,
                text=(
                    "<b>Платёж уже подготовлен другим способом</b>\n\n"
                    "Чтобы исключить двойную оплату, DZ не создаёт вторую транзакцию "
                    "для этого тарифа, пока предыдущая требует проверки."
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
                    "Не удалось подготовить выбранный тариф или способ оплаты. "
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

        if result.payment_method == METHOD_CRYPTO:
            price_lines = (
                f"Цена тарифа: <b>{_format_amount(result.amount, result.currency)}</b>\n"
                f"Комиссия провайдера: <b>{result.provider_fee_percent}%</b>\n"
                f"Итого к оплате: <b>{_format_amount(result.customer_charge_amount, result.currency)}</b>\n"
            )
        else:
            price_lines = (
                f"Сумма к оплате: <b>{_format_amount(result.customer_charge_amount, result.currency)}</b>\n"
            )

        reused_suffix = (
            "\nРанее подготовленная платёжная ссылка восстановлена."
            if result.reused
            else ""
        )
        await _edit_or_answer(
            event,
            text=(
                f"<b>Оплата {html.escape(result.title)}</b>\n\n"
                f"Способ: <b>{html.escape(result.payment_method_title)}</b>\n"
                f"{price_lines}"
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
            payment_method=result.payment_method,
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
        pricing_model="fixed_customer_price",
    )
    return True
