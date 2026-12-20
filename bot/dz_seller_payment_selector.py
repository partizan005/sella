"""Provider selector for DZ Seller digital access checkout.

Telegram Stars stays the canonical in-Telegram payment rail. When the trusted
Platega checkout is enabled, the same tariff screen also offers an external RUB
checkout. Monetary authority remains on the backend for both providers.
"""

from __future__ import annotations

import asyncio
import html
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from dz_seller_plans import get_seller_plan_offer
try:
    from bot.seller_entitlement import seller_free_mode_enabled_sync
except ImportError:  # pragma: no cover - bot runtime imports modules from /app/bot
    from seller_entitlement import seller_free_mode_enabled_sync
from observability import capture_exception, log_event


_PLAN_CALLBACKS = frozenset({"dzs_checkout_business", "dzs_checkout_pro"})


def _free_mode_text(runtime: Any) -> str:
    username = str(getattr(runtime, "MARKETPLACE_BOT_USERNAME", "") or "").strip()
    lines = [
        "<b>DZ Seller · Бесплатный режим</b>",
        "",
        "Сейчас все основные возможности DZ доступны продавцам бесплатно:",
        "• товары без ограничения по лимиту тарифа;",
        "• управление магазином, заказами и доставкой;",
        "• AI-описания товаров в пределах дневного лимита.",
        "",
    ]
    if username:
        lines.append(f"Доступ используется в <b>@{html.escape(username)}</b>.")
    else:
        lines.append("Оплата подписки сейчас не требуется.")
    return "\n".join(lines)


def _free_mode_markup(runtime: Any) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [_button("Моя подписка", callback_data="dzs_subscription")],
        [
            _button("Документы", callback_data="dzs_documents"),
            _button("Поддержка", callback_data="dzs_support"),
        ],
    ]
    marketplace_url = str(getattr(runtime, "MARKETPLACE_BOT_URL", "") or "").strip()
    if marketplace_url:
        rows.append([_button("Открыть DZ Marketplace", url=marketplace_url)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _free_mode_enabled(runtime: Any) -> bool:
    try:
        return await asyncio.to_thread(
            seller_free_mode_enabled_sync,
            getattr(runtime, "supabase", None),
        )
    except Exception as error:  # pragma: no cover - fail closed
        capture_exception(error, event="seller_payment.free_mode_check_failed")
        return True


def _button(
    text: str,
    *,
    callback_data: str | None = None,
    url: str | None = None,
) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=callback_data, url=url)


def _active_seller(seller: dict[str, Any] | None) -> bool:
    return bool(
        seller
        and str(seller.get("status") or "").strip().lower() == "active"
        and seller.get("active") is True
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


class _PaymentSelectorMiddleware(BaseMiddleware):
    def __init__(self, *, seller_runtime: Any, platega_enabled: bool) -> None:
        self.runtime = seller_runtime
        self.platega_enabled = bool(platega_enabled)

    async def _seller(self, telegram_id: int) -> dict[str, Any] | None:
        try:
            return await asyncio.wait_for(
                self.runtime.seller_for_telegram_id(telegram_id),
                timeout=5.0,
            )
        except Exception as error:
            capture_exception(error, event="seller_payment.selector_lookup_failed")
            return None

    async def __call__(self, handler, event, data):
        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        callback_data = str(event.data or "")
        if callback_data not in _PLAN_CALLBACKS:
            return await handler(event, data)

        plan_key = callback_data.removeprefix("dzs_checkout_")
        offer = get_seller_plan_offer(plan_key)

        if await _free_mode_enabled(self.runtime):
            await event.answer("Сейчас действует бесплатный режим")
            await _edit_or_answer(
                event,
                text=_free_mode_text(self.runtime),
                markup=_free_mode_markup(self.runtime),
            )
            log_event(
                "seller_payment.selector_blocked_free_mode",
                plan=offer.key,
            )
            return None

        seller = await self._seller(event.from_user.id)

        if not _active_seller(seller):
            await event.answer("Активный продавец DZ не найден", show_alert=True)
            await _edit_or_answer(
                event,
                text=(
                    "<b>Продавец пока не найден</b>\n\n"
                    "Для оформления платного доступа нужен активный аккаунт продавца DZ."
                ),
                markup=InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            _button(
                                "Открыть DZ Marketplace",
                                url=self.runtime.MARKETPLACE_BOT_URL,
                            )
                        ],
                        [
                            _button(
                                "Назад к тарифу",
                                callback_data=f"dzs_plan_{offer.key}",
                            )
                        ],
                    ]
                ),
            )
            return None

        rows: list[list[InlineKeyboardButton]] = []
        platega_block = ""
        if self.platega_enabled:
            rows.append(
                [
                    _button(
                        f"Оплатить {offer.price_label}",
                        callback_data=f"dzs_provider_{offer.key}",
                    )
                ]
            )
            platega_block = (
                "<b>СБП · карта · криптовалюта</b>\n"
                f"<b>{html.escape(offer.price_label)}</b>\n"
                "Оплата на защищённой странице Platega.\n\n"
            )

        rows.append(
            [
                _button(
                    f"Оплатить {offer.stars_label}",
                    callback_data=f"dzs_stars_{offer.key}",
                )
            ]
        )
        rows.append(
            [
                _button(
                    "Назад к тарифу",
                    callback_data=f"dzs_plan_{offer.key}",
                )
            ]
        )

        await event.answer("Выберите способ оплаты")
        await _edit_or_answer(
            event,
            text=(
                f"<b>{html.escape(offer.title)} · {offer.access_days} дней</b>\n\n"
                "Выберите способ оплаты. Доступ по тарифу одинаковый в обоих вариантах.\n\n"
                f"{platega_block}"
                "<b>Telegram Stars</b>\n"
                f"<b>{html.escape(offer.stars_label)}</b>\n"
                "Оплата внутри Telegram.\n\n"
                f"<b>Доступ: {offer.access_days} дней</b>\n"
                "Без автопродления. Активируется после подтверждения оплаты."
            ),
            markup=InlineKeyboardMarkup(inline_keyboard=rows),
        )
        log_event(
            "seller_payment.selector_opened",
            plan=offer.key,
            stars_enabled=True,
            platega_enabled=self.platega_enabled,
        )
        return None


def install_payment_selector(
    *,
    seller_runtime: Any,
    platega_enabled: bool,
) -> bool:
    dispatcher = seller_runtime.dp
    if getattr(dispatcher, "_dz_payment_selector_installed", False):
        return True

    dispatcher.callback_query.outer_middleware(
        _PaymentSelectorMiddleware(
            seller_runtime=seller_runtime,
            platega_enabled=platega_enabled,
        )
    )
    dispatcher._dz_payment_selector_installed = True
    log_event(
        "seller_payment.selector_enabled",
        stars_enabled=True,
        platega_enabled=bool(platega_enabled),
    )
    return True
