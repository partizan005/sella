"""DZ paid-launch readiness boundary for the Telegram bot.

This module does not process payments. It makes the permanent public tariff and
legal pages discoverable from the bot and fails closed for obsolete subscription
offers until the final XTR amounts are approved.
"""

from __future__ import annotations

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message


PUBLIC_BASE_URL = "https://sella-chi.vercel.app"
TARIFFS_URL = f"{PUBLIC_BASE_URL}/terms.html#tariffs"
DOCUMENTS_URL = f"{PUBLIC_BASE_URL}/documents.html"
SUPPORT_URL = f"{PUBLIC_BASE_URL}/support.html"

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


def _with_public_links(markup: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    rows = [list(row) for row in markup.inline_keyboard]
    if not _has_url(markup, TARIFFS_URL):
        rows.append([
            InlineKeyboardButton(text="Тарифы", url=TARIFFS_URL),
            InlineKeyboardButton(text="Документы", url=DOCUMENTS_URL),
        ])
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


async def _send_readiness_message(message: Message) -> None:
    await message.answer(
        "Тарифы и документы DZ доступны постоянно по кнопкам ниже.\n\n"
        "Платный запуск готовится: старые тестовые предложения подписки отключены, "
        "чтобы нельзя было случайно оформить их по устаревшим условиям.\n\n"
        "Код проверки: Plaтега",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Тарифы", url=TARIFFS_URL)],
            [InlineKeyboardButton(text="Документы", url=DOCUMENTS_URL)],
            [InlineKeyboardButton(text="Поддержка", url=SUPPORT_URL)],
        ]),
    )


class _MessageReadinessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message):
            text = str(event.text or "").strip()
            command = text.split(maxsplit=1)[0].split("@", 1)[0].lower()
            if command == "/terms" or text == "📄 Моя подписка":
                await _send_readiness_message(event)
                return None
        return await handler(event, data)


class _CallbackReadinessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, CallbackQuery):
            callback_data = str(event.data or "")
            blocked = (
                callback_data in _BLOCKED_SUBSCRIPTION_CALLBACKS
                or callback_data.startswith(_BLOCKED_SUBSCRIPTION_CALLBACK_PREFIXES)
            )
            if blocked:
                await event.answer(
                    "Платный запуск готовится. Актуальные тарифы открываются из меню DZ.",
                    show_alert=True,
                )
                if event.message:
                    await _send_readiness_message(event.message)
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
    runtime.dp._dz_payment_readiness_installed = True
