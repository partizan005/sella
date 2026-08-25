"""Candidate DZ Seller runtime that intercepts ruble checkout callbacks.

The runtime knows only the DZ internal payment API token. Platega merchant
credentials stay inside the canonical API service.
"""

from __future__ import annotations

import asyncio
import html
import os
from urllib.parse import urlsplit

import aiohttp
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

import dz_seller_bot as seller_runtime
from observability import capture_exception, log_event

DZ_PAYMENT_API_BASE_URL_ENV = "DZ_PAYMENT_API_BASE_URL"
DZ_PAYMENT_INTERNAL_TOKEN_ENV = "DZ_SELLER_PAYMENT_INTERNAL_TOKEN"
DZ_PAYMENT_INTERNAL_PATH = "/internal/dz-seller/payments/platega/checkout"
DZ_INTERNAL_TOKEN_HEADER = "X-DZ-Internal-Token"
_CHECKOUT_CALLBACK_PREFIX = "dzs_provider_"
_CHECKOUT_PLAN_KEYS = frozenset({"business", "pro"})
_TIMEOUT = aiohttp.ClientTimeout(total=25, connect=8, sock_read=20)


def _https_base_url() -> str:
    value = os.getenv(DZ_PAYMENT_API_BASE_URL_ENV, "").strip().rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError(f"{DZ_PAYMENT_API_BASE_URL_ENV} must be an HTTPS base URL")
    return value


def _internal_token() -> str:
    token = os.getenv(DZ_PAYMENT_INTERNAL_TOKEN_ENV, "").strip()
    if len(token) < 32:
        raise RuntimeError(f"{DZ_PAYMENT_INTERNAL_TOKEN_ENV} must contain at least 32 characters")
    return token


def validate_seller_payment_runtime_config() -> None:
    _https_base_url()
    _internal_token()


def _is_https_payment_url(value: str) -> bool:
    parsed = urlsplit(str(value or "").strip())
    return parsed.scheme.lower() == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password


async def _request_checkout(*, telegram_id: int, plan_key: str, username: str | None):
    url = f"{_https_base_url()}{DZ_PAYMENT_INTERNAL_PATH}"
    headers = {DZ_INTERNAL_TOKEN_HEADER: _internal_token()}
    body = {"telegram_id": str(telegram_id), "plan_key": plan_key, "username": username or ""}
    try:
        async with aiohttp.ClientSession(timeout=_TIMEOUT) as session:
            async with session.post(url, headers=headers, json=body) as response:
                try:
                    payload = await response.json()
                except Exception:
                    payload = {}
                return response.status, payload if isinstance(payload, dict) else {}
    except (aiohttp.ClientError, asyncio.TimeoutError) as error:
        raise RuntimeError("DZ payment API is temporarily unavailable") from error


async def _edit_checkout_message(callback: CallbackQuery, *, text: str, markup: InlineKeyboardMarkup) -> None:
    if not callback.message:
        return
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception:
        await callback.message.answer(text, reply_markup=markup)


def _checkout_ready_markup(payment_url: str, plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Перейти к оплате", url=payment_url)],
        [InlineKeyboardButton(text="Моя подписка", callback_data="dzs_subscription")],
        [InlineKeyboardButton(text="Назад к тарифу", callback_data=f"dzs_plan_{plan_key}")],
    ])


def _checkout_error_markup(plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Попробовать ещё раз", callback_data=f"dzs_provider_{plan_key}")],
        [InlineKeyboardButton(text="Назад к тарифу", callback_data=f"dzs_plan_{plan_key}")],
    ])


class _PlategaCheckoutMiddleware(BaseMiddleware):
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
            status, payload = await _request_checkout(
                telegram_id=event.from_user.id,
                plan_key=plan_key,
                username=event.from_user.username,
            )
        except Exception as error:
            capture_exception(error, event="dz_seller.payment_api.request")
            await _edit_checkout_message(
                event,
                text=("<b>Оплата временно недоступна</b>\n\nНе удалось безопасно подготовить платёж. Списание не выполнялось. Попробуйте немного позже."),
                markup=_checkout_error_markup(plan_key),
            )
            return None

        if status == 200 and payload.get("ok") is True:
            payment_url = str(payload.get("payment_url") or "").strip()
            if not _is_https_payment_url(payment_url):
                log_event("dz_seller.payment.invalid_url", level="error")
                await _edit_checkout_message(
                    event,
                    text="<b>Оплата временно недоступна</b>\n\nПлатёжная ссылка не прошла проверку. Списание не выполнялось.",
                    markup=_checkout_error_markup(plan_key),
                )
                return None

            title = html.escape(str(payload.get("title") or plan_key.title()))
            amount = payload.get("amount")
            currency = html.escape(str(payload.get("currency") or "RUB"))
            reused = payload.get("reused") is True
            suffix = "\n\nРанее подготовленная платёжная ссылка восстановлена." if reused else ""
            await _edit_checkout_message(
                event,
                text=(
                    f"<b>Оплата {title}</b>\n\n"
                    f"Сумма: <b>{amount} {currency}</b>\n"
                    "Срок доступа: <b>30 дней</b>\n\n"
                    "Нажмите «Перейти к оплате». Доступ активируется только после подтверждения платежа сервером DZ."
                    f"{suffix}"
                ),
                markup=_checkout_ready_markup(payment_url, plan_key),
            )
            return None

        code = str(payload.get("code") or "")
        if code == "SELLER_NOT_ELIGIBLE":
            message = "<b>Оплата недоступна</b>\n\nДля оформления тарифа нужен активный аккаунт продавца DZ."
        elif code == "SELLER_IDENTITY_AMBIGUOUS":
            message = "<b>Нужна проверка аккаунта</b>\n\nМы обнаружили неоднозначность в профиле продавца. Списание не выполнялось. Обратитесь в поддержку DZ."
        elif code == "CHECKOUT_RECONCILIATION_REQUIRED":
            message = "<b>Платёж уже подготавливался</b>\n\nНовая транзакция специально не создаётся, чтобы исключить двойную оплату. Обратитесь в поддержку DZ для проверки."
        else:
            message = "<b>Оплата временно недоступна</b>\n\nПлатёж не был создан. Попробуйте немного позже."

        await _edit_checkout_message(event, text=message, markup=_checkout_error_markup(plan_key))
        return None


def install_payment_checkout() -> None:
    if getattr(seller_runtime.dp, "_dz_platega_checkout_installed", False):
        return
    validate_seller_payment_runtime_config()
    seller_runtime.dp.callback_query.outer_middleware(_PlategaCheckoutMiddleware())
    seller_runtime.dp._dz_platega_checkout_installed = True


if __name__ == "__main__":
    install_payment_checkout()
    asyncio.run(seller_runtime.main())
