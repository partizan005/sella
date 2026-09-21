"""DZ Seller webhook runtime.

This module intentionally defines only the trusted same-process Telegram runtime
used by ``dz_seller_webhook.py``. It does not start polling and it does not own a
payment engine. Telegram Stars checkout is installed by the webhook bridge; the
Marketplace polling runtime remains separate.
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import os
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from supabase import create_client

from dz_seller_plans import PLAN_BUSINESS, PLAN_PRO, get_seller_plan_offer
from dz_seller_support import install_native_support
from observability import init_observability


init_observability(
    service="dz-seller-bot",
    runtime_role="telegram-seller-webhook",
    release=os.getenv("SENTRY_RELEASE", "").strip() or "dz-seller@P3.7",
)

TOKEN = os.getenv("DZ_SELLER_BOT_TOKEN", "").strip()
if not TOKEN:
    raise RuntimeError("DZ_SELLER_BOT_TOKEN environment variable is required")

SUPABASE_URL = "https://afuqlhopqxuxiyrmckwo.supabase.co"
MARKETPLACE_BOT_USERNAME = "dz_app_bot"
MARKETPLACE_BOT_URL = f"https://t.me/{MARKETPLACE_BOT_USERNAME}?start=dz_seller"
PUBLIC_BASE_URL = "https://sella-chi.vercel.app"
TERMS_URL = f"{PUBLIC_BASE_URL}/terms.html"
PRIVACY_URL = f"{PUBLIC_BASE_URL}/privacy.html"
SUPPORT_URL = f"{PUBLIC_BASE_URL}/support.html"
BANK_REVIEW_CODE = "Plaтега"
SELLER_BOT_BUILD = "P3.7"

BOT_SHORT_DESCRIPTION = "Start и Growth для продавцов DZ Marketplace."
BOT_DESCRIPTION = (
    "DZ Seller — сервис оформления цифрового доступа к программным функциям "
    "продавца DZ Marketplace. Start и Growth предоставляются на 30 дней. "
    f"Доступ используется в @{MARKETPLACE_BOT_USERNAME}."
)

_BUSINESS_OFFER = get_seller_plan_offer(PLAN_BUSINESS)
_PRO_OFFER = get_seller_plan_offer(PLAN_PRO)
PUBLIC_PLANS = {
    PLAN_BUSINESS: {
        "title": _BUSINESS_OFFER.title,
        "days": _BUSINESS_OFFER.access_days,
        "internal_plan": _BUSINESS_OFFER.internal_plan,
        "features": (
            "управление до 30 активными карточками товаров",
            "варианты SKU и точный учёт остатков",
            "инструменты обработки заказов и статусов",
            "настройка способов получения заказов",
            "базовая аналитика магазина",
            "публичная витрина и ссылка на магазин",
            "0% комиссии DZ с продаж на текущих тарифах",
        ),
    },
    PLAN_PRO: {
        "title": _PRO_OFFER.title,
        "days": _PRO_OFFER.access_days,
        "internal_plan": _PRO_OFFER.internal_plan,
        "features": (
            "всё из Start",
            "без лимита активных товаров по тарифу",
            "AI-помощник для подготовки описаний товаров",
            "0% комиссии DZ с продаж на текущих тарифах",
        ),
    },
}


def _decode_supabase_jwt_role(value: str) -> str:
    try:
        parts = str(value or "").split(".")
        if len(parts) != 3:
            return ""
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
        data = json.loads(decoded.decode("utf-8"))
        return str(data.get("role") or "").strip().lower()
    except Exception:
        return ""


def _resolve_supabase_server_key() -> str:
    for key in (
        os.getenv("SUPABASE_SECRET_KEY", "").strip(),
        os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
        os.getenv("SUPABASE_KEY", "").strip(),
    ):
        if not key:
            continue
        if key.startswith("sb_secret_"):
            return key
        if _decode_supabase_jwt_role(key) == "service_role":
            return key
        raise RuntimeError(
            "DZ Seller backend requires SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY"
        )
    raise RuntimeError(
        "DZ Seller backend requires SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY"
    )


SUPABASE_KEY = _resolve_supabase_server_key()
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


def _button(text: str, *, callback_data: str | None = None, url: str | None = None):
    return InlineKeyboardButton(text=text, callback_data=callback_data, url=url)


def documents_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Пользовательское соглашение", url=TERMS_URL)],
        [_button("Политика конфиденциальности", url=PRIVACY_URL)],
        [_button("Условия доступа", callback_data="dzs_access_terms")],
        [_button("Поддержка", callback_data="dzs_support")],
        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
    ])


def access_terms_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Назад к документам", callback_data="dzs_documents")],
        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
    ])


def support_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Написать в поддержку", callback_data="dzs_support_write")],
        [_button("Информация о поддержке", url=SUPPORT_URL)],
        [_button("Документы", callback_data="dzs_documents")],
        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
    ])


def _documents_text() -> str:
    return (
        "<b>Документы DZ Seller</b>\n\n"
        "Документы и условия цифрового доступа доступны постоянно по кнопкам ниже.\n\n"
        "• Пользовательское соглашение\n"
        "• Политика конфиденциальности\n"
        "• Условия доступа Start / Growth\n"
        "• Поддержка\n\n"
        f"Код проверки банка: <code>{BANK_REVIEW_CODE}</code>"
    )


def _access_terms_text() -> str:
    return (
        "<b>Условия доступа DZ Seller</b>\n\n"
        "1. Start и Growth — цифровые тарифы доступа к программным функциям "
        f"продавца DZ Marketplace в <b>@{MARKETPLACE_BOT_USERNAME}</b>.\n\n"
        "2. Каждый оплаченный период предоставляет доступ на 30 дней.\n\n"
        "3. Внутри Telegram доступна оплата через Telegram Stars.\n\n"
        "4. Если включён внешний рублёвый канал, DZ Seller может предложить СБП, карту или криптовалюту через Platega.\n\n"
        "5. Оплата разовая. Автопродление не включается.\n\n"
        "6. Тариф и стоимость определяются сервером DZ.\n\n"
        "7. Вопросы по доступу, оплате и возвратам рассматривает поддержка DZ."
    )


def _support_text() -> str:
    return (
        "<b>Поддержка DZ Seller</b>\n\n"
        "По вопросам тарифа, доступа, оплаты или возврата напишите поддержке DZ "
        "прямо в этом боте. Оператор ответит вам здесь же.\n\n"
        "Не отправляйте пароли, коды подтверждения и платёжные секреты.\n\n"
        f"Код проверки банка: <code>{BANK_REVIEW_CODE}</code>"
    )


def _seller_priority(seller: dict):
    status = str(seller.get("status") or "").strip().lower()
    active = seller.get("active") is True
    status_rank = {"active": 4, "pending": 3, "rejected": 1, "blocked": 0}.get(
        status, 2 if active else 1
    )
    completeness = sum(
        1
        for key in ("shop_name", "slug", "phone", "description")
        if str(seller.get(key) or "").strip()
    )
    return (
        status_rank,
        1 if active else 0,
        completeness,
        str(seller.get("created_at") or ""),
        str(seller.get("id") or ""),
    )


def _pick_canonical_seller(rows):
    rows = [row for row in (rows or []) if isinstance(row, dict)]
    return max(rows, key=_seller_priority) if rows else None


def _seller_for_telegram_id(telegram_id: int | str):
    response = (
        supabase.table("sellers")
        .select(
            "id,telegram_id,name,shop_name,slug,phone,description,status,"
            "plan,plan_expires_at,active,created_at"
        )
        .eq("telegram_id", str(telegram_id))
        .execute()
    )
    return _pick_canonical_seller(response.data or [])


async def seller_for_telegram_id(telegram_id: int | str):
    try:
        return await asyncio.to_thread(_seller_for_telegram_id, telegram_id)
    except Exception as error:
        print(f"[dz_seller] seller lookup failed: {type(error).__name__}", flush=True)
        return None


def _format_expiry(value) -> str:
    raw = str(value or "").strip()
    if not raw:
        return "не указано"
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%d.%m.%Y")
    except ValueError:
        return "не указано"


async def _edit_or_answer(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup,
) -> None:
    if not callback.message:
        return
    try:
        await callback.message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as error:
        if "message is not modified" in str(error).lower():
            return
        await callback.message.answer(text, reply_markup=reply_markup)


@dp.message(Command("documents"))
async def command_documents(message: Message):
    await message.answer(_documents_text(), reply_markup=documents_keyboard())


@dp.callback_query(F.data == "dzs_documents")
async def callback_documents(callback: CallbackQuery):
    await callback.answer()
    await _edit_or_answer(callback, _documents_text(), documents_keyboard())


@dp.callback_query(F.data == "dzs_access_terms")
async def callback_access_terms(callback: CallbackQuery):
    await callback.answer()
    await _edit_or_answer(callback, _access_terms_text(), access_terms_keyboard())


@dp.callback_query(F.data == "dzs_support")
async def callback_support(callback: CallbackQuery):
    await callback.answer()
    await _edit_or_answer(callback, _support_text(), support_keyboard())


install_native_support(dp=dp, bot=bot)


async def configure_bot() -> None:
    await bot.set_my_commands([
        BotCommand(command="start", description="Открыть DZ Seller"),
        BotCommand(command="tariffs", description="Тарифы Start / Growth"),
        BotCommand(command="subscription", description="Моя подписка"),
        BotCommand(command="documents", description="Документы"),
        BotCommand(command="support", description="Написать в поддержку DZ"),
        BotCommand(command="paysupport", description="Поддержка по оплате"),
    ])
    await bot.set_my_short_description(short_description=BOT_SHORT_DESCRIPTION)
    await bot.set_my_description(description=BOT_DESCRIPTION)
