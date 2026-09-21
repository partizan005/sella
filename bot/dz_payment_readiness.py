"""Fail-closed retirement boundary for legacy Stars checkout in @dz_app_bot.

P3.6 makes @dz_seller_bot the only in-Telegram payment surface for seller
software access. The marketplace bot may still receive callbacks from old
messages or pre-checkout updates from invoice links created by the retired
implementation, so this middleware blocks those paths before the legacy
handlers in bot.py can mutate subscription state.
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

from dz_seller_plans import (
    PLAN_BUSINESS,
    PLAN_PRO,
    get_seller_plan_offer,
)
from observability import log_event


PUBLIC_BASE_URL = "https://sella-chi.vercel.app"
SELLER_BOT_URL = "https://t.me/dz_seller_bot"
TARIFFS_URL = f"{PUBLIC_BASE_URL}/terms.html#tariffs"
DOCUMENTS_URL = f"{PUBLIC_BASE_URL}/documents.html"
SUPPORT_URL = f"{PUBLIC_BASE_URL}/support.html"

TARIFFS_CALLBACK = "dz_tariffs"
CHECKOUT_CALLBACKS = {
    "dz_checkout_business": PLAN_BUSINESS,
    "dz_checkout_pro": PLAN_PRO,
}
LEGACY_PAYMENT_ERROR = (
    "Этот счёт DZ устарел. Оформите подписку заново в @dz_seller_bot."
)

_BLOCKED_SUBSCRIPTION_CALLBACK_PREFIXES = (
    "subscribe_",
    "confirm_subscribe_",
    "ym_",
    "sbp_paid_",
)
_BLOCKED_SUBSCRIPTION_CALLBACKS = {
    "subscription_terms",
    "subscribe_sbp",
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


def _disable_legacy_storage_runtime(runtime) -> None:
    """Remove live dependencies on the retired subscription storage/RPC.

    bot.py still contains historical handler bodies until the final source
    deletion commit. Outer middleware makes those handlers unreachable, while
    these replacements ensure background workers cannot query the table that
    P3.6B removes from Supabase. This is defense in depth, not a checkout path.
    """

    def storage_not_ready(*_args, **_kwargs):
        return False

    def no_recurring_subscription(*_args, **_kwargs):
        return None

    def recurring_disabled(*_args, **_kwargs):
        return False

    async def invoice_retired(*_args, **_kwargs):
        raise RuntimeError("DZ_ERROR:LEGACY_STARS_CHECKOUT_RETIRED")

    replacements = {
        "subscription_table_ready": storage_not_ready,
        "get_active_recurring_subscription": no_recurring_subscription,
        "recurring_is_enabled": recurring_disabled,
        "create_recurring_invoice_link": invoice_retired,
    }
    for name, replacement in replacements.items():
        if hasattr(runtime, name):
            setattr(runtime, name, replacement)

    log_event(
        "marketplace_stars.legacy_runtime_storage_disabled",
        component="telegram_stars",
        replacements=sorted(replacements),
    )


def _tariff_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть DZ Seller", url=SELLER_BOT_URL)],
        [InlineKeyboardButton(text="Условия тарифов", url=TARIFFS_URL)],
        [
            InlineKeyboardButton(text="Документы", url=DOCUMENTS_URL),
            InlineKeyboardButton(text="Поддержка", url=SUPPORT_URL),
        ],
    ])


def _seller_redirect_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть DZ Seller", url=SELLER_BOT_URL)],
        [InlineKeyboardButton(text="Условия подписки", url=TARIFFS_URL)],
    ])


async def _send_tariffs(message: Message) -> None:
    start = get_seller_plan_offer(PLAN_BUSINESS)
    growth = get_seller_plan_offer(PLAN_PRO)
    await message.answer(
        "Тарифы продавца DZ\n\n"
        f"{start.title} — {start.access_days} дней\n"
        "• до 30 активных товаров\n"
        "• варианты SKU и точные остатки\n"
        "• управление заказами и статусами\n"
        "• доставка и самовывоз\n"
        "• базовая аналитика\n"
        "• 0% комиссии DZ с продаж на текущих тарифах\n\n"
        f"{growth.title} — {growth.access_days} дней\n"
        f"• всё из {start.title}\n"
        "• без лимита товаров по тарифу\n"
        "• AI-помощник для описаний товаров\n"
        "• 0% комиссии DZ с продаж на текущих тарифах\n\n"
        "Актуальная стоимость и доступные способы оплаты показываются "
        "в @dz_seller_bot. Каждый период оплачивается отдельно, без "
        "автопродления.",
        reply_markup=_tariff_keyboard(),
    )


async def _send_subscription_redirect(message: Message) -> None:
    await message.answer(
        "Подписка продавца теперь оформляется и проверяется в @dz_seller_bot.\n\n"
        "Там доступны актуальные тарифы Start и Growth, способы оплаты "
        "и раздел «Моя подписка».",
        reply_markup=_seller_redirect_keyboard(),
    )


async def _send_checkout_redirect(message: Message, plan_key: str) -> None:
    offer = get_seller_plan_offer(plan_key)
    await message.answer(
        f"Оформление {offer.title}\n\n"
        f"Период: {offer.access_days} дней\n\n"
        "Актуальная стоимость и доступные способы оплаты показываются только "
        "в @dz_seller_bot перед оформлением. Старые счета @dz_app_bot больше "
        "не используются.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"Открыть {offer.title} в DZ Seller", url=SELLER_BOT_URL)],
            [InlineKeyboardButton(text="Назад к тарифам", callback_data=TARIFFS_CALLBACK)],
            [InlineKeyboardButton(text="Условия подписки", url=TARIFFS_URL)],
        ]),
    )


async def _send_legacy_payment_received(message: Message) -> None:
    await message.answer(
        "Telegram сообщил об оплате по старому счёту @dz_app_bot. "
        "Автоматическая активация по этому маршруту заблокирована.\n\n"
        "Не оплачивайте подписку повторно. Откройте @dz_seller_bot и напишите "
        "/paysupport — платёж нужно проверить вручную по идентификатору Telegram.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Открыть DZ Seller", url=SELLER_BOT_URL)],
            [InlineKeyboardButton(text="Поддержка DZ", url=SUPPORT_URL)],
        ]),
    )


class _MessageReadinessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message):
            if event.successful_payment is not None:
                payment = event.successful_payment
                if str(getattr(payment, "currency", "") or "").upper() == "XTR":
                    log_event(
                        "marketplace_stars.legacy_successful_payment_blocked",
                        level="critical",
                        component="telegram_stars",
                        amount=int(getattr(payment, "total_amount", 0) or 0),
                    )
                    await _send_legacy_payment_received(event)
                    return None

            text = str(event.text or "").strip()
            parts = text.split(maxsplit=1)
            command = parts[0].split("@", 1)[0].lower() if parts else ""
            start_payload = parts[1].strip().lower() if len(parts) > 1 else ""
            legacy_subscription_start = command == "/start" and "subscription" in start_payload
            legacy_terms_start = command == "/start" and "terms" in start_payload

            if command == "/tariffs":
                await _send_tariffs(event)
                return None
            if command == "/subscription" or text == "📄 Моя подписка" or legacy_subscription_start:
                await _send_subscription_redirect(event)
                return None
            if command == "/terms" or legacy_terms_start:
                await event.answer(
                    "Актуальные условия подписки DZ доступны по кнопке ниже.",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(text="Открыть условия", url=TARIFFS_URL)],
                        [InlineKeyboardButton(text="Открыть DZ Seller", url=SELLER_BOT_URL)],
                    ]),
                )
                return None
        return await handler(event, data)


class _CallbackReadinessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, CallbackQuery):
            callback_data = str(event.data or "")

            if callback_data == TARIFFS_CALLBACK:
                await event.answer()
                if event.message:
                    await _send_tariffs(event.message)
                return None

            checkout = CHECKOUT_CALLBACKS.get(callback_data)
            if checkout:
                await event.answer("Оплата перенесена в DZ Seller")
                if event.message:
                    await _send_checkout_redirect(event.message, checkout)
                return None

            blocked = (
                callback_data in _BLOCKED_SUBSCRIPTION_CALLBACKS
                or callback_data.startswith(_BLOCKED_SUBSCRIPTION_CALLBACK_PREFIXES)
            )
            if blocked:
                log_event(
                    "marketplace_stars.legacy_callback_blocked",
                    component="telegram_stars",
                    callback_family=callback_data.split("_", 1)[0][:32],
                )
                await event.answer(LEGACY_PAYMENT_ERROR, show_alert=True)
                if event.message:
                    await _send_tariffs(event.message)
                return None
        return await handler(event, data)


class _PreCheckoutKillSwitchMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, PreCheckoutQuery):
            if str(getattr(event, "currency", "") or "").upper() == "XTR":
                log_event(
                    "marketplace_stars.legacy_pre_checkout_rejected",
                    level="warning",
                    component="telegram_stars",
                    amount=int(getattr(event, "total_amount", 0) or 0),
                )
                await event.answer(ok=False, error_message=LEGACY_PAYMENT_ERROR)
                return None
        return await handler(event, data)


def install(runtime) -> None:
    """Install once before marketplace polling starts."""
    if getattr(runtime.dp, "_dz_payment_readiness_installed", False):
        return

    for name in ("get_main_menu", "get_seller_menu", "get_owner_menu"):
        _wrap_menu_factory(runtime, name)

    _disable_legacy_storage_runtime(runtime)
    runtime.dp.message.outer_middleware(_MessageReadinessMiddleware())
    runtime.dp.callback_query.outer_middleware(_CallbackReadinessMiddleware())
    runtime.dp.pre_checkout_query.outer_middleware(_PreCheckoutKillSwitchMiddleware())
    runtime.dp._dz_payment_readiness_installed = True
