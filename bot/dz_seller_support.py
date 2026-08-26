"""Native, server-authoritative support relay for DZ Seller.

The flow is intentionally independent from payment and entitlement authority.
Users open support in @dz_seller_bot, answer a ForceReply prompt, and the message
is delivered to one server-configured support operator. The operator replies to
the bot's ticket message and the bot relays the response back to the user.

No frontend-provided admin/seller authority is trusted and no database mutation
is required for the support flow.
"""

from __future__ import annotations

import html
import os
import re
import time
from collections import OrderedDict

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    ForceReply,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from observability import capture_exception, log_event


SUPPORT_CHAT_ENV = "DZ_SELLER_SUPPORT_CHAT_ID"
SUPPORT_BUILD = "P3.6B"
SUPPORT_MAX_MESSAGE_CHARS = 2000
SUPPORT_RATE_LIMIT_COUNT = 3
SUPPORT_RATE_LIMIT_WINDOW_SECONDS = 10 * 60
SUPPORT_RATE_LIMIT_MAX_BUCKETS = 5000
SUPPORT_PROMPT_MARKER = "Опишите ваш вопрос одним сообщением."
SUPPORT_TICKET_PREFIX = "DZSUPPORT"
SUPPORT_TICKET_RE = re.compile(r"\[DZSUPPORT:(\d{5,20}):(\d{1,20})\]")

_support_rate_buckets: OrderedDict[str, list[float]] = OrderedDict()


def configured_support_chat_id() -> int:
    """Return the private support operator Telegram ID, or zero when disabled."""

    raw = os.getenv(SUPPORT_CHAT_ENV, "").strip()
    if not raw.isdigit():
        return 0
    value = int(raw)
    return value if value > 0 else 0


def _support_rate_limited(user_id: int) -> bool:
    key = str(user_id)
    now = time.monotonic()
    bucket = [
        stamp
        for stamp in _support_rate_buckets.get(key, ())
        if now - stamp < SUPPORT_RATE_LIMIT_WINDOW_SECONDS
    ]
    _support_rate_buckets[key] = bucket
    _support_rate_buckets.move_to_end(key)
    while len(_support_rate_buckets) > SUPPORT_RATE_LIMIT_MAX_BUCKETS:
        _support_rate_buckets.popitem(last=False)
    if len(bucket) >= SUPPORT_RATE_LIMIT_COUNT:
        return True
    bucket.append(now)
    return False


def _is_private_user_message(message: Message) -> bool:
    user = message.from_user
    return bool(user and message.chat.id == user.id)


def _is_support_prompt_reply(message: Message) -> bool:
    if not _is_private_user_message(message):
        return False
    reply = message.reply_to_message
    if not reply or not reply.from_user or not reply.from_user.is_bot:
        return False
    return SUPPORT_PROMPT_MARKER in str(reply.text or "")


def _ticket_target_from_operator_reply(message: Message, support_chat_id: int) -> int:
    user = message.from_user
    reply = message.reply_to_message
    if (
        support_chat_id <= 0
        or user is None
        or user.id != support_chat_id
        or message.chat.id != support_chat_id
        or reply is None
        or reply.from_user is None
        or not reply.from_user.is_bot
    ):
        return 0
    source = str(reply.text or reply.caption or "")
    match = SUPPORT_TICKET_RE.search(source)
    if not match:
        return 0
    target = int(match.group(1))
    return target if target > 0 else 0


def _is_operator_ticket_reply(message: Message) -> bool:
    return _ticket_target_from_operator_reply(
        message,
        configured_support_chat_id(),
    ) > 0


def _client_label(message: Message) -> str:
    user = message.from_user
    if user is None:
        return "Пользователь Telegram"
    name = html.escape(str(user.full_name or "Пользователь Telegram")[:120], quote=True)
    username = str(user.username or "").strip()
    if username:
        return f"{name} (@{html.escape(username[:64], quote=True)})"
    return name


async def _send_support_prompt(message: Message, *, requester_id: int | None = None) -> None:
    requester_id = requester_id or (message.from_user.id if message.from_user else 0)
    if requester_id <= 0 or message.chat.id != requester_id:
        await message.answer("Поддержка DZ Seller доступна в личном чате с ботом.")
        return
    if configured_support_chat_id() <= 0:
        await message.answer(
            "Поддержка DZ Seller временно недоступна. Попробуйте немного позже."
        )
        return
    await message.answer(
        "<b>Написать в поддержку DZ Seller</b>\n\n"
        f"{SUPPORT_PROMPT_MARKER}\n"
        "Укажите, что произошло и, если вопрос связан с тарифом или оплатой, "
        "название тарифа. Не отправляйте пароли, коды подтверждения и платёжные секреты.",
        reply_markup=ForceReply(
            selective=True,
            input_field_placeholder="Опишите вопрос для поддержки DZ",
        ),
    )


async def _send_payment_support_entry(message: Message) -> None:
    await message.answer(
        "<b>Поддержка по оплате DZ Seller</b>\n\n"
        "Если Telegram уже подтвердил оплату Stars, повторно ничего не оплачивайте. "
        "По вопросам тарифа, активации доступа или возврата напишите оператору DZ.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Написать в поддержку", callback_data="dzs_support_write")],
            [InlineKeyboardButton(text="Моя подписка", callback_data="dzs_subscription")],
        ]),
    )


def install_native_support(*, dp: Dispatcher, bot: Bot) -> bool:
    """Install native general/payment support handlers on DZ Seller."""

    if getattr(dp, "_dz_native_support_installed", False):
        return True

    async def command_support(message: Message) -> None:
        await _send_support_prompt(message)

    async def command_payment_support(message: Message) -> None:
        await _send_payment_support_entry(message)

    async def callback_support_write(callback: CallbackQuery) -> None:
        await callback.answer()
        if callback.message is None:
            return
        await _send_support_prompt(
            callback.message,
            requester_id=callback.from_user.id,
        )

    async def operator_reply(message: Message) -> None:
        support_chat_id = configured_support_chat_id()
        target_user_id = _ticket_target_from_operator_reply(message, support_chat_id)
        if target_user_id <= 0:
            return
        response = str(message.text or "").strip()
        if not response:
            await message.reply("Отправьте пользователю текстовый ответ.")
            return
        if len(response) > SUPPORT_MAX_MESSAGE_CHARS:
            await message.reply(
                f"Ответ слишком длинный. Максимум {SUPPORT_MAX_MESSAGE_CHARS} символов."
            )
            return
        try:
            await bot.send_message(
                target_user_id,
                "<b>Ответ поддержки DZ Seller</b>\n\n"
                f"{html.escape(response, quote=True)}",
            )
        except Exception as error:
            log_event(
                "dz_seller.support.reply_failed",
                level="error",
                component="native_support",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="dz_seller.support.reply_failed",
                component="native_support",
            )
            await message.reply(
                "Не удалось доставить ответ пользователю. Попробуйте ещё раз позже."
            )
            return
        log_event(
            "dz_seller.support.reply_delivered",
            component="native_support",
            state="delivered",
        )
        await message.reply("Ответ отправлен ✅")

    async def user_support_message(message: Message) -> None:
        user = message.from_user
        if user is None:
            return
        support_chat_id = configured_support_chat_id()
        if support_chat_id <= 0:
            await message.answer(
                "Поддержка DZ Seller временно недоступна. Попробуйте немного позже."
            )
            return
        text = str(message.text or "").strip()
        if not text:
            await message.answer("Отправьте обращение текстовым сообщением.")
            return
        if len(text) > SUPPORT_MAX_MESSAGE_CHARS:
            await message.answer(
                f"Сообщение слишком длинное. Максимум {SUPPORT_MAX_MESSAGE_CHARS} символов."
            )
            return
        if _support_rate_limited(user.id):
            await message.answer(
                "Слишком много обращений за короткое время. Попробуйте через несколько минут."
            )
            return

        ticket_marker = f"[{SUPPORT_TICKET_PREFIX}:{user.id}:{message.message_id}]"
        operator_text = (
            "<b>Новое обращение DZ Seller</b>\n\n"
            f"Клиент: <b>{_client_label(message)}</b>\n"
            f"Тикет: <code>{html.escape(ticket_marker, quote=True)}</code>\n\n"
            f"{html.escape(text, quote=True)}\n\n"
            "Ответьте reply на это сообщение — ответ придёт пользователю в DZ Seller."
        )
        try:
            await bot.send_message(support_chat_id, operator_text)
        except Exception as error:
            log_event(
                "dz_seller.support.ticket_delivery_failed",
                level="error",
                component="native_support",
                error_type=type(error).__name__,
            )
            capture_exception(
                error,
                event="dz_seller.support.ticket_delivery_failed",
                component="native_support",
            )
            await message.answer(
                "Не удалось передать обращение оператору. Попробуйте немного позже."
            )
            return

        log_event(
            "dz_seller.support.ticket_created",
            component="native_support",
            state="queued",
        )
        await message.answer(
            "Обращение принято ✅\n\n"
            "Оператор поддержки DZ ответит вам в этом чате."
        )

    dp.message.register(command_support, Command("support"))
    dp.message.register(command_payment_support, Command("paysupport"))
    dp.callback_query.register(callback_support_write, F.data == "dzs_support_write")
    dp.message.register(operator_reply, _is_operator_ticket_reply)
    dp.message.register(user_support_message, _is_support_prompt_reply)
    dp._dz_native_support_installed = True
    return True
