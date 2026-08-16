"""DZ paid-launch readiness boundary for the Telegram bot.

This module does not process payments. It keeps seller tariffs directly visible
inside Telegram, exposes explicit checkout intent, and fails closed for obsolete
subscription offers until the trusted server-side provider adapter is launched.
"""

from __future__ import annotations

from aiogram import BaseMiddleware
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PreCheckoutQuery,
)


PUBLIC_BASE_URL = "https://sella-chi.vercel.app"
TARIFFS_URL = f"{PUBLIC_BASE_URL}/terms.html#tariffs"
DOCUMENTS_URL = f"{PUBLIC_BASE_URL}/documents.html"
SUPPORT_URL = f"{PUBLIC_BASE_URL}/support.html"

TARIFFS_CALLBACK = "dz_tariffs"
CHECKOUT_CALLBACKS = {
    "dz_checkout_business": ("Business", "9 990 ₽"),
    "dz_checkout_pro": ("Pro", "19 990 ₽"),
}
LEGACY_PAYMENT_ERROR = (
    "Старое оформление через Telegram Stars отключено. "
    "Откройте актуальные тарифы DZ."
)

_BLOCKED_SUBSCRIPTION_CALLBACK_PREFIXES = (
    "subscribe_",
    "confirm_subscribe_",
)
_BLOCKED_SUBSCRIPTION_CALLBACKS = {
    "subscription_terms",
}


def _has_url(markup: InlineKeyboardMarkup, url: str) -> bool:
    for row in markup.inline_keyboard:
        for button in row:
            if str(getattr(button, "url", "") or "") == url:
                return True
    return False


def _has_text(markup: InlineKeyboardMarkup, text: str) -> bool:
    target = str(text or "").strip().lower()
    for row in markup.inline_keyboard:
        for button in row:
            if str(getattr(button, "text", "") or "").strip().lower() == target:
                return True
    return False


def _has_callback(markup: InlineKeyboardMarkup, callback_data: str) -> bool:
    target = str(callback_data or "")
    for row in markup.inline_keyboard:
        for button in row:
            if str(getattr(button, "callback_data", "") or "") == target:
                return True
    return False


def _with_public_links(markup: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    rows = [list(row) for row in markup.inline_keyboard]
    if not _has_callback(markup, TARIFFS_CALLBACK) and not _has_text(markup, "Тарифы"):
        rows.append([
            InlineKeyboardButton(text="Тарифы", callback_data=TARIFFS_CALLBACK),
            InlineKeyboardButton(text="Документы", url=DOCUMENTS_URL),
        ])
    elif not _has_url(markup, DOCUMENTS_URL) and not _has_text(markup, "Документы"):
        rows.append([InlineKeyboardButton(text="Документы", url=DOCUMENTS_URL)])
    if not _has_text(markup, "Поддержка"):
        rows.append([InlineKeyboardButton(text="Поддержка", url=SUPPORT_URL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _wrap_menu_factory(runtime, name: str) -> None:
    current = getattr(runtime, name, None)
    if not callable(current) or getattr(current, "_dz_readiness_wrapped", False):
        return

    def wrapped(*args, **kwargs):
        markup = current(*args, **kwargs)
        if isinstance(markup, InlineKeyboardMarkup):
            return _with_public_links(markup)
        return markup

    wrapped._dz_readiness_wrapped = True
    setattr(runtime, name, wrapped)


def _tariff_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Оформить Business", callback_data="dz_checkout_business")],
        [InlineKeyboardButton(text="Оформить Pro", callback_data="dz_checkout_pro")],
        [InlineKeyboardButton(text="Условия тарифов", url=TARIFFS_URL)],
        [
            InlineKeyboardButton(text="Документы", url=DOCUMENTS_URL),
            InlineKeyboardButton(text="Поддержка", url=SUPPORT_URL),
        ],
    ])


async def _send_readiness_message(message: Message) -> None:
    await message.answer(
        "Тарифы продавца DZ\n\n"
        "Business — 9 990 ₽ / 30 дней\n"
        "• до 30 активных товаров\n"
        "• варианты SKU и точные остатки\n"
        "• управление заказами и статусами\n"
        "• доставка и самовывоз\n"
        "• базовая аналитика\n"
        "• 0% комиссии DZ с продаж\n\n"
        "Pro — 19 990 ₽ / 30 дней\n"
        "• всё из Business\n"
        "• без лимита товаров по тарифу\n"
        "• AI-помощник для описаний товаров\n"
        "• 0% комиссии DZ с продаж\n\n"
        "Выберите тариф для оформления.\n\n"
        "Код проверки: Plaтега",
        reply_markup=_tariff_keyboard(),
    )


async def _send_checkout_readiness(message: Message, plan: str, price: str) -> None:
    await message.answer(
        f"Оформление {plan}\n\n"
        f"Стоимость: {price}\n"
        "Период: 30 дней\n\n"
        "Платёжный модуль подключается. Сейчас списание не выполняется. "
        "После подключения провайдера эта кнопка откроет защищённую оплату.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Назад к тарифам", callback_data=TARIFFS_CALLBACK)],
            [InlineKeyboardButton(text="Условия подписки", url=TARIFFS_URL)],
        ]),
    )


async def _send_legacy_payment_received(message: Message) -> None:
    await message.answer(
        "Старый платёжный маршрут Telegram Stars отключён. "
        "Автоматическая активация по нему не выполняется.\n\n"
        "Если списание уже произошло, обратитесь в поддержку DZ — платёж будет "
        "проверен вручную.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Поддержка DZ", url=SUPPORT_URL)],
            [InlineKeyboardButton(text="Актуальные тарифы", callback_data=TARIFFS_CALLBACK)],
        ]),
    )


class _MessageReadinessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message):
            if event.successful_payment is not None:
                payment = event.successful_payment
                print(
                    "[payment_kill_switch] blocked legacy successful_payment "
                    f"user={getattr(event.from_user, 'id', None)} "
                    f"currency={getattr(payment, 'currency', None)} "
                    f"amount={getattr(payment, 'total_amount', None)}",
                    flush=True,
                )
                await _send_legacy_payment_received(event)
                return None

            text = str(event.text or "").strip()
            parts = text.split(maxsplit=1)
            command = parts[0].split("@", 1)[0].lower() if parts else ""
            start_payload = parts[1].strip().lower() if len(parts) > 1 else ""
            legacy_start = command == "/start" and (
                "subscription" in start_payload or "terms" in start_payload
            )

            if (
                command in {"/terms", "/tariffs"}
                or text == "📄 Моя подписка"
                or legacy_start
            ):
                await _send_readiness_message(event)
                return None
        return await handler(event, data)


class _CallbackReadinessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, CallbackQuery):
            callback_data = str(event.data or "")

            if callback_data == TARIFFS_CALLBACK:
                await event.answer()
                if event.message:
                    await _send_readiness_message(event.message)
                return None

            checkout = CHECKOUT_CALLBACKS.get(callback_data)
            if checkout:
                await event.answer()
                if event.message:
                    await _send_checkout_readiness(event.message, checkout[0], checkout[1])
                return None

            blocked = (
                callback_data in _BLOCKED_SUBSCRIPTION_CALLBACKS
                or callback_data.startswith(_BLOCKED_SUBSCRIPTION_CALLBACK_PREFIXES)
            )
            if blocked:
                await event.answer(
                    LEGACY_PAYMENT_ERROR,
                    show_alert=True,
                )
                if event.message:
                    await _send_readiness_message(event.message)
                return None
        return await handler(event, data)


class _PreCheckoutKillSwitchMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, PreCheckoutQuery):
            print(
                "[payment_kill_switch] rejected legacy pre_checkout "
                f"user={getattr(event.from_user, 'id', None)} "
                f"currency={getattr(event, 'currency', None)} "
                f"amount={getattr(event, 'total_amount', None)}",
                flush=True,
            )
            await event.answer(ok=False, error_message=LEGACY_PAYMENT_ERROR)
            return None
        return await handler(event, data)


def install(runtime) -> None:
    """Install once before polling starts."""
    if getattr(runtime.dp, "_dz_payment_readiness_installed", False):
        return

    for name in ("get_main_menu", "get_seller_menu", "get_owner_menu"):
        _wrap_menu_factory(runtime, name)

    runtime.dp.message.outer_middleware(_MessageReadinessMiddleware())
    runtime.dp.callback_query.outer_middleware(_CallbackReadinessMiddleware())
    runtime.dp.pre_checkout_query.outer_middleware(_PreCheckoutKillSwitchMiddleware())
    runtime.dp._dz_payment_readiness_installed = True
