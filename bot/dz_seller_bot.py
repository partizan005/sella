"""DZ Seller — isolated Telegram bot for seller software subscriptions.

This bot intentionally contains no physical-product catalog, cart, delivery or
buyer checkout. It presents seller software plans and prepares the trusted
server-side subscription flow. Platega checkout is intercepted by the canonical
same-process API runtime when the payment release switch is enabled.
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import os
import random
import time
import uuid
from datetime import datetime, timezone

from observability import (
    capture_exception,
    flush_observability,
    init_observability,
    log_event,
)


init_observability(
    service="dz-seller-bot",
    runtime_role="telegram-seller",
    release=os.getenv("SENTRY_RELEASE", "").strip() or "dz-seller@P3.5D",
)

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramConflictError, TelegramNetworkError
from aiogram.filters import Command
from aiogram.types import BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from dz_seller_plans import PLAN_BUSINESS, PLAN_PRO, get_seller_plan_offer
from dz_seller_support import install_native_support
from dz_stars_technical_verification import install_technical_verification
from supabase import create_client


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
SELLER_BOT_BUILD = "P3.5D"
SELLER_RUNTIME_BUILD = "P2.3"

BOT_SHORT_DESCRIPTION = "Подписки Business и Pro для продавцов DZ Marketplace."
BOT_DESCRIPTION = (
    "DZ Seller — отдельный сервис оформления доступа к программным функциям "
    "продавца DZ Marketplace. Business и Pro на 30 дней. Доступ используется "
    f"в @{MARKETPLACE_BOT_USERNAME}. Физические товары здесь не продаются."
)

_BUSINESS_OFFER = get_seller_plan_offer(PLAN_BUSINESS)
_PRO_OFFER = get_seller_plan_offer(PLAN_PRO)
PUBLIC_PLANS = {
    PLAN_BUSINESS: {
        "title": _BUSINESS_OFFER.title,
        "price_rub": int(_BUSINESS_OFFER.price_rub),
        "price_label": _BUSINESS_OFFER.price_label,
        "days": _BUSINESS_OFFER.access_days,
        "internal_plan": _BUSINESS_OFFER.internal_plan,
        "features": (
            "управление до 30 активными карточками товаров",
            "варианты SKU и точный учёт остатков",
            "инструменты обработки заказов и статусов",
            "настройка способов получения заказов",
            "базовая аналитика магазина",
            "публичная витрина и ссылка на магазин",
            "0% комиссии DZ с продаж",
        ),
    },
    PLAN_PRO: {
        "title": _PRO_OFFER.title,
        "price_rub": int(_PRO_OFFER.price_rub),
        "price_label": _PRO_OFFER.price_label,
        "days": _PRO_OFFER.access_days,
        "internal_plan": _PRO_OFFER.internal_plan,
        "features": (
            "всё из Business",
            "без лимита активных товаров по тарифу",
            "AI-помощник для подготовки описаний товаров",
            "0% комиссии DZ с продаж",
        ),
    },
}

SELLER_RUNTIME_LEASE_NAME = "telegram-polling-dz-seller"
SELLER_RUNTIME_LEASE_TTL_SECONDS = 60
SELLER_RUNTIME_LEASE_HEARTBEAT_SECONDS = 10
SELLER_RUNTIME_LEASE_SAFE_WINDOW_SECONDS = 45
SELLER_RUNTIME_LEASE_RETRY_SECONDS = 5
SELLER_RUNTIME_OWNER_ID = str(uuid.uuid4())


class SellerRuntimeLeaseLost(RuntimeError):
    """Polling must stop because seller singleton ownership is no longer safe."""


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
lease_supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


def _button(text: str, *, callback_data: str | None = None, url: str | None = None):
    return InlineKeyboardButton(text=text, callback_data=callback_data, url=url)


def main_menu() -> InlineKeyboardMarkup:
    business = PUBLIC_PLANS[PLAN_BUSINESS]
    pro = PUBLIC_PLANS[PLAN_PRO]
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button(
            f"Business · {business['price_label']} · 30 дней",
            callback_data="dzs_plan_business",
        )],
        [_button(
            f"Pro · {pro['price_label']} · 30 дней",
            callback_data="dzs_plan_pro",
        )],
        [_button("Моя подписка", callback_data="dzs_subscription")],
        [
            _button("Документы", callback_data="dzs_documents"),
            _button("Поддержка", callback_data="dzs_support"),
        ],
        [_button("Открыть DZ Marketplace", url=MARKETPLACE_BOT_URL)],
    ])


def plan_keyboard(plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Оформить доступ", callback_data=f"dzs_checkout_{plan_key}")],
        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
    ])


def checkout_keyboard(plan_key: str, seller_exists: bool) -> InlineKeyboardMarkup:
    rows = []
    if seller_exists:
        rows.append([
            _button("Продолжить к оплате", callback_data=f"dzs_provider_{plan_key}")
        ])
    else:
        rows.append([_button("Открыть DZ Marketplace", url=MARKETPLACE_BOT_URL)])
    rows.append([_button("Назад", callback_data=f"dzs_plan_{plan_key}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
    ])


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


def _format_plan(plan_key: str) -> str:
    plan = PUBLIC_PLANS[plan_key]
    features = "\n".join(f"• {item}" for item in plan["features"])
    return (
        f"<b>DZ Seller · {plan['title']}</b>\n\n"
        f"<b>{plan['price_label']} · доступ на {plan['days']} дней</b>\n\n"
        f"{features}\n\n"
        "Вы приобретаете цифровой доступ к программным функциям продавца. "
        f"Функции используются в <b>@{MARKETPLACE_BOT_USERNAME}</b>."
    )


def _checkout_disclosure(plan_key: str) -> str:
    plan = PUBLIC_PLANS[plan_key]
    return (
        f"<b>Оформление {plan['title']}</b>\n\n"
        f"Стоимость: <b>{plan['price_label']}</b>\n"
        f"Срок доступа: <b>{plan['days']} дней</b>\n\n"
        "Вы приобретаете <b>доступ к программным функциям тарифа "
        f"{plan['title']} для продавца DZ Marketplace</b>.\n\n"
        f"Доступ предоставляется и используется в Telegram-боте "
        f"<b>@{MARKETPLACE_BOT_USERNAME}</b>.\n\n"
        "<b>Физические товары этой оплатой не приобретаются.</b> "
        "DZ Seller используется только для оформления цифрового доступа продавца."
    )


def _documents_text() -> str:
    return (
        "<b>Документы DZ Seller</b>\n\n"
        "Документы и условия цифрового доступа доступны постоянно по кнопкам ниже.\n\n"
        "• Пользовательское соглашение\n"
        "• Политика конфиденциальности\n"
        "• Условия доступа Business / Pro\n"
        "• Поддержка\n\n"
        f"Код проверки банка: <code>{BANK_REVIEW_CODE}</code>"
    )


def _access_terms_text() -> str:
    return (
        "<b>Условия доступа DZ Seller</b>\n\n"
        "1. Business и Pro — цифровые тарифы доступа к программным функциям "
        f"продавца DZ Marketplace в <b>@{MARKETPLACE_BOT_USERNAME}</b>.\n\n"
        "2. Каждый оформленный период предоставляет доступ на 30 дней.\n\n"
        "3. DZ Seller не продаёт физические товары и не принимает оплату "
        "за товары покупателей.\n\n"
        "4. Тариф и стоимость определяются сервером DZ. Доступ активируется "
        "только после подтверждения успешной оплаты платёжным провайдером.\n\n"
        "5. Вопросы по доступу, оплате и возвратам рассматривает поддержка DZ."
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
    status_rank = {
        "active": 4,
        "pending": 3,
        "rejected": 1,
        "blocked": 0,
    }.get(status, 2 if active else 1)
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


install_technical_verification(
    dp=dp,
    bot=bot,
    supabase=supabase,
    seller_lookup=seller_for_telegram_id,
)
install_native_support(dp=dp, bot=bot)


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


def _public_plan_name(value: str) -> str:
    plan = str(value or "free").strip().lower()
    if plan == "basic":
        return "Business"
    if plan == "pro":
        return "Pro"
    if plan == "vip":
        return "VIP"
    return "Без активного тарифа"


def _safe_text(value, fallback: str = "DZ Seller") -> str:
    raw = str(value or "").strip() or fallback
    return html.escape(raw, quote=True)


def _home_text() -> str:
    return (
        "<b>DZ Seller</b>\n"
        "Цифровые тарифы для продавцов DZ Marketplace.\n\n"
        "Здесь оформляется только доступ к программным функциям Business и Pro. "
        f"Сам доступ используется в <b>@{MARKETPLACE_BOT_USERNAME}</b>.\n\n"
        "Выберите тариф:"
    )


def _subscription_text(seller) -> str:
    shop_name = _safe_text(seller.get("shop_name") or seller.get("name"))
    return (
        "<b>Моя подписка</b>\n\n"
        f"Продавец: <b>{shop_name}</b>\n"
        f"Тариф: <b>{_public_plan_name(seller.get('plan'))}</b>\n"
        f"Действует до: <b>{_format_expiry(seller.get('plan_expires_at'))}</b>"
    )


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


async def send_home(message: Message) -> None:
    await message.answer(_home_text(), reply_markup=main_menu())


@dp.message(Command("start"))
async def command_start(message: Message):
    await send_home(message)


@dp.message(Command("tariffs"))
async def command_tariffs(message: Message):
    await send_home(message)


@dp.message(Command("subscription"))
async def command_subscription(message: Message):
    seller = await seller_for_telegram_id(message.from_user.id)
    if not seller:
        await message.answer(
            "<b>Продавец пока не найден</b>\n\n"
            f"Регистрация продавца выполняется в <b>@{MARKETPLACE_BOT_USERNAME}</b>. "
            "После регистрации вернитесь сюда — аккаунт определяется по вашему Telegram ID.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [_button("Открыть DZ Marketplace", url=MARKETPLACE_BOT_URL)],
            ]),
        )
        return
    await message.answer(_subscription_text(seller), reply_markup=main_menu())


@dp.message(Command("documents"))
async def command_documents(message: Message):
    await message.answer(_documents_text(), reply_markup=documents_keyboard())


@dp.callback_query(F.data == "dzs_tariffs")
async def callback_tariffs(callback: CallbackQuery):
    await callback.answer()
    await _edit_or_answer(callback, _home_text(), main_menu())


@dp.callback_query(F.data.in_({"dzs_plan_business", "dzs_plan_pro"}))
async def callback_plan(callback: CallbackQuery):
    await callback.answer()
    plan_key = str(callback.data).removeprefix("dzs_plan_")
    if plan_key in PUBLIC_PLANS:
        await _edit_or_answer(callback, _format_plan(plan_key), plan_keyboard(plan_key))


@dp.callback_query(F.data.in_({"dzs_checkout_business", "dzs_checkout_pro"}))
async def callback_checkout(callback: CallbackQuery):
    await callback.answer()
    plan_key = str(callback.data).removeprefix("dzs_checkout_")
    if plan_key not in PUBLIC_PLANS:
        return
    seller = await seller_for_telegram_id(callback.from_user.id)
    await _edit_or_answer(
        callback,
        _checkout_disclosure(plan_key),
        checkout_keyboard(plan_key, seller_exists=bool(seller)),
    )


@dp.callback_query(F.data.in_({"dzs_provider_business", "dzs_provider_pro"}))
async def callback_provider_pending(callback: CallbackQuery):
    await callback.answer()
    plan_key = str(callback.data).removeprefix("dzs_provider_")
    if plan_key not in PUBLIC_PLANS:
        return
    seller = await seller_for_telegram_id(callback.from_user.id)
    if not seller:
        await _edit_or_answer(
            callback,
            "<b>Продавец пока не найден</b>\n\n"
            f"Сначала зарегистрируйтесь как продавец в <b>@{MARKETPLACE_BOT_USERNAME}</b>.",
            InlineKeyboardMarkup(inline_keyboard=[
                [_button("Открыть DZ Marketplace", url=MARKETPLACE_BOT_URL)],
                [_button("Назад", callback_data=f"dzs_plan_{plan_key}")],
            ]),
        )
        return
    await _edit_or_answer(
        callback,
        "<b>Оплата временно недоступна</b>\n\n"
        "Платёжный модуль сейчас выключен на стороне DZ. Списание не выполняется. "
        "Попробуйте позже или напишите в поддержку.",
        InlineKeyboardMarkup(inline_keyboard=[
            [_button("Поддержка", callback_data="dzs_support")],
            [_button("Назад к тарифу", callback_data=f"dzs_plan_{plan_key}")],
        ]),
    )


@dp.callback_query(F.data == "dzs_subscription")
async def callback_subscription(callback: CallbackQuery):
    await callback.answer()
    seller = await seller_for_telegram_id(callback.from_user.id)
    if not seller:
        await _edit_or_answer(
            callback,
            "<b>Продавец пока не найден</b>\n\n"
            f"Зарегистрируйтесь в <b>@{MARKETPLACE_BOT_USERNAME}</b>, затем вернитесь в DZ Seller.",
            InlineKeyboardMarkup(inline_keyboard=[
                [_button("Открыть DZ Marketplace", url=MARKETPLACE_BOT_URL)],
                [_button("Назад к тарифам", callback_data="dzs_tariffs")],
            ]),
        )
        return
    await _edit_or_answer(callback, _subscription_text(seller), main_menu())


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


def _lease_payload(response):
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else {}
    return data if isinstance(data, dict) else {}


def _claim_lease_sync():
    response = lease_supabase.rpc(
        "nevo_claim_runtime_lease",
        {
            "p_lease_name": SELLER_RUNTIME_LEASE_NAME,
            "p_owner_id": SELLER_RUNTIME_OWNER_ID,
            "p_ttl_seconds": SELLER_RUNTIME_LEASE_TTL_SECONDS,
        },
    ).execute()
    return _lease_payload(response)


def _renew_lease_sync():
    response = lease_supabase.rpc(
        "nevo_renew_runtime_lease",
        {
            "p_lease_name": SELLER_RUNTIME_LEASE_NAME,
            "p_owner_id": SELLER_RUNTIME_OWNER_ID,
            "p_ttl_seconds": SELLER_RUNTIME_LEASE_TTL_SECONDS,
        },
    ).execute()
    return _lease_payload(response)


def _release_lease_sync():
    response = lease_supabase.rpc(
        "nevo_release_runtime_lease",
        {
            "p_lease_name": SELLER_RUNTIME_LEASE_NAME,
            "p_owner_id": SELLER_RUNTIME_OWNER_ID,
        },
    ).execute()
    return _lease_payload(response)


async def acquire_lease():
    while True:
        try:
            result = await asyncio.to_thread(_claim_lease_sync)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            print(
                "[dz_seller_lease] claim network/database error "
                f"type={type(error).__name__}: {error}",
                flush=True,
            )
            await asyncio.sleep(SELLER_RUNTIME_LEASE_RETRY_SECONDS)
            continue
        if result.get("acquired") is True:
            print(
                f"[dz_seller_lease] ACQUIRED name={SELLER_RUNTIME_LEASE_NAME} "
                f"owner={SELLER_RUNTIME_OWNER_ID}",
                flush=True,
            )
            return
        await asyncio.sleep(SELLER_RUNTIME_LEASE_RETRY_SECONDS)


async def renew_lease(lease_lost: asyncio.Event):
    safe_deadline = time.monotonic() + SELLER_RUNTIME_LEASE_SAFE_WINDOW_SECONDS
    had_error = False

    while not lease_lost.is_set():
        await asyncio.sleep(SELLER_RUNTIME_LEASE_HEARTBEAT_SECONDS)
        try:
            result = await asyncio.to_thread(_renew_lease_sync)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            had_error = True
            seconds_left = max(0.0, safe_deadline - time.monotonic())
            print(
                "[dz_seller_lease] heartbeat network/database error "
                f"safe_seconds_left={seconds_left:.1f} "
                f"type={type(error).__name__}: {error}",
                flush=True,
            )
            if seconds_left <= 0:
                print(
                    "[dz_seller_lease] SAFE_WINDOW_EXPIRED; polling must stop",
                    flush=True,
                )
                lease_lost.set()
                return
            continue

        if result.get("renewed") is not True:
            print(
                "[dz_seller_lease] LOST; database owner changed or lease expired",
                flush=True,
            )
            lease_lost.set()
            return

        safe_deadline = time.monotonic() + SELLER_RUNTIME_LEASE_SAFE_WINDOW_SECONDS
        if had_error:
            print("[dz_seller_lease] HEARTBEAT_RECOVERED", flush=True)
            had_error = False


async def release_lease():
    try:
        result = await asyncio.to_thread(_release_lease_sync)
        if result.get("released") is True:
            print("[dz_seller_lease] RELEASED", flush=True)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(
            "[dz_seller_lease] release network/database error "
            f"type={type(error).__name__}: {error}",
            flush=True,
        )


async def configure_bot():
    await bot.set_my_commands([
        BotCommand(command="start", description="Открыть DZ Seller"),
        BotCommand(command="tariffs", description="Тарифы Business / Pro"),
        BotCommand(command="subscription", description="Моя подписка"),
        BotCommand(command="documents", description="Документы и код проверки"),
        BotCommand(command="support", description="Написать в поддержку DZ"),
    ])
    await bot.set_my_short_description(short_description=BOT_SHORT_DESCRIPTION)
    await bot.set_my_description(description=BOT_DESCRIPTION)


async def run_lease_owned_seller():
    lease_lost = asyncio.Event()
    renew_task = asyncio.create_task(renew_lease(lease_lost))
    polling_task = None
    lease_watch_task = None

    try:
        await configure_bot()
        if lease_lost.is_set():
            raise SellerRuntimeLeaseLost(
                "DZ Seller lease safety window expired before polling"
            )

        print(
            f"[dz_seller] START build={SELLER_BOT_BUILD} "
            f"runtime={SELLER_RUNTIME_BUILD} username=@dz_seller_bot",
            flush=True,
        )
        polling_task = asyncio.create_task(
            dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        )
        lease_watch_task = asyncio.create_task(lease_lost.wait())
        done, _pending = await asyncio.wait(
            {polling_task, lease_watch_task},
            return_when=asyncio.FIRST_COMPLETED,
        )

        if lease_watch_task in done and lease_lost.is_set():
            print(
                "[dz_seller_lease] STOPPING_POLLING_BEFORE_LEASE_EXPIRY",
                flush=True,
            )
            polling_task.cancel()
            await asyncio.gather(polling_task, return_exceptions=True)
            raise SellerRuntimeLeaseLost("DZ Seller polling lease is no longer safe")

        lease_watch_task.cancel()
        await asyncio.gather(lease_watch_task, return_exceptions=True)
        return await polling_task
    finally:
        if lease_watch_task is not None:
            lease_watch_task.cancel()
        renew_task.cancel()
        cleanup_tasks = [renew_task]
        if lease_watch_task is not None:
            cleanup_tasks.append(lease_watch_task)
        await asyncio.gather(*cleanup_tasks, return_exceptions=True)


async def main():
    try:
        while True:
            await acquire_lease()
            retry_delay = 1.0

            try:
                await run_lease_owned_seller()
                return
            except asyncio.CancelledError:
                raise
            except SellerRuntimeLeaseLost as error:
                print(
                    f"[dz_seller_lease] runtime lease lost: {error}; returning to standby",
                    flush=True,
                )
            except TelegramConflictError as error:
                retry_delay = 10.0 + random.uniform(0.0, 2.0)
                print(
                    "[dz_seller] TelegramConflictError; releasing lease and backing off "
                    f"for {retry_delay:.1f}s: {error}",
                    flush=True,
                )
            except TelegramNetworkError as error:
                retry_delay = 5.0 + random.uniform(0.0, 2.0)
                print(
                    "[dz_seller] Telegram network error; releasing lease and backing off "
                    f"for {retry_delay:.1f}s: {error}",
                    flush=True,
                )
            finally:
                await release_lease()

            await asyncio.sleep(retry_delay)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        log_event(
            "dz_seller.fatal",
            level="critical",
            error_type=type(error).__name__,
        )
        capture_exception(error, event="dz_seller.fatal")
        raise
    finally:
        flush_observability()
