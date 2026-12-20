"""Production Telegram Stars checkout for DZ Seller.

This is the canonical in-Telegram checkout for digital seller access. It keeps
all tariff authority on the backend, creates at most one open Stars order per
seller/plan, sends exactly one invoice for that open order, revalidates the
invoice at pre-checkout, and records Telegram payment truth before entitlement
activation. Platega remains separate for external-channel history and
reconciliation; this module never invokes it.
"""

from __future__ import annotations

import asyncio
import html
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from aiogram import BaseMiddleware
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from dz_seller_plans import (
    PLAN_BUSINESS,
    PLAN_PRO,
    SELLER_SUBSCRIPTION_TERMS_VERSION,
    SellerPlanOffer,
    get_seller_plan_offer,
)
try:
    from bot.seller_entitlement import seller_free_mode_enabled_sync
except ImportError:  # pragma: no cover - bot runtime imports modules from /app/bot
    from seller_entitlement import seller_free_mode_enabled_sync
try:
    from bot.seller_plan_capabilities import seller_effective_capability
except ImportError:  # pragma: no cover - bot runtime imports modules from /app/bot
    from seller_plan_capabilities import seller_effective_capability
from observability import capture_exception, log_event


STARS_PROVIDER = "telegram_stars"
STARS_CURRENCY = "XTR"
STARS_PAYMENT_METHOD = "stars"
PAYLOAD_PREFIX = "dzstars:v1:"
_PLAN_KEYS = frozenset({PLAN_BUSINESS, PLAN_PRO})


class StarsCheckoutError(RuntimeError):
    code = "STARS_CHECKOUT_ERROR"


class StarsCheckoutAlreadyOpen(StarsCheckoutError):
    code = "STARS_CHECKOUT_ALREADY_OPEN"


class StarsCheckoutStorageError(StarsCheckoutError):
    code = "STARS_CHECKOUT_STORAGE_ERROR"


def _button(text: str, *, callback_data: str | None = None, url: str | None = None):
    return InlineKeyboardButton(text=text, callback_data=callback_data, url=url)


def _plan_key_for_internal(plan: str) -> str:
    normalized = str(plan or "").strip().lower()
    if normalized == "basic":
        return PLAN_BUSINESS
    if normalized == "pro":
        return PLAN_PRO
    raise StarsCheckoutError("Unsupported Stars order plan")


def _payload(order_id: str) -> str:
    return f"{PAYLOAD_PREFIX}{UUID(str(order_id))}"


def _parse_payload(value: str) -> str | None:
    raw = str(value or "").strip()
    if not raw.startswith(PAYLOAD_PREFIX):
        return None
    try:
        return str(UUID(raw.removeprefix(PAYLOAD_PREFIX)))
    except (ValueError, AttributeError):
        return None


def _format_expiry(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%d.%m.%Y")
    except ValueError:
        return ""


def _features(runtime: Any, plan_key: str) -> tuple[str, ...]:
    try:
        values = runtime.PUBLIC_PLANS[plan_key]["features"]
        return tuple(str(value) for value in values)
    except Exception:
        return ()


def _free_mode_text(runtime: Any) -> str:
    return (
        "<b>DZ Seller · Бесплатный режим</b>\n\n"
        "Сейчас все основные возможности DZ доступны продавцам бесплатно:\n"
        "• товары без ограничения по лимиту тарифа;\n"
        "• управление магазином, заказами и доставкой;\n"
        "• AI-описания товаров в пределах дневного лимита.\n\n"
        f"Доступ используется в <b>@{runtime.MARKETPLACE_BOT_USERNAME}</b>."
    )


def _free_mode_keyboard(runtime: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Моя подписка", callback_data="dzs_subscription")],
        [
            _button("Документы", callback_data="dzs_documents"),
            _button("Поддержка", callback_data="dzs_support"),
        ],
        [_button("Открыть DZ Marketplace", url=runtime.MARKETPLACE_BOT_URL)],
    ])


def _main_menu(runtime: Any, free_mode: bool = False) -> InlineKeyboardMarkup:
    if free_mode:
        return _free_mode_keyboard(runtime)
    business = get_seller_plan_offer(PLAN_BUSINESS)
    pro = get_seller_plan_offer(PLAN_PRO)
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button(
            f"{business.title} · {business.access_days} дней",
            callback_data="dzs_plan_business",
        )],
        [_button(
            f"{pro.title} · {pro.access_days} дней",
            callback_data="dzs_plan_pro",
        )],
        [_button("Моя подписка", callback_data="dzs_subscription")],
        [
            _button("Документы", callback_data="dzs_documents"),
            _button("Поддержка", callback_data="dzs_support"),
        ],
        [_button("Открыть DZ Marketplace", url=runtime.MARKETPLACE_BOT_URL)],
    ])


def _home_text(runtime: Any, free_mode: bool = False) -> str:
    if free_mode:
        return _free_mode_text(runtime)
    return (
        "<b>DZ Seller</b>\n"
        "Цифровые тарифы для продавцов DZ Marketplace.\n\n"
        "<b>Free</b> — до 5 активных товаров.\n"
        "<b>Start</b> — до 30 активных товаров.\n"
        "<b>Growth</b> — без лимита товаров по тарифу + AI-описания.\n\n"
        "SKU, заказы, доставка, витрина и базовая аналитика доступны во всех тарифах.\n\n"
        "Для платных тарифов доступны разные способы оплаты. "
        f"Доступ используется в <b>@{runtime.MARKETPLACE_BOT_USERNAME}</b>.\n\n"
        "Выберите платный тариф:"
    )


def _plan_text(runtime: Any, offer: SellerPlanOffer, free_mode: bool = False) -> str:
    features = "\n".join(f"• {html.escape(item)}" for item in _features(runtime, offer.key))
    features_block = f"{features}\n\n" if features else ""
    if free_mode:
        return (
            f"<b>DZ Seller · {html.escape(offer.title)}</b>\n\n"
            f"<b>Возможности на {offer.access_days} дней</b>\n\n"
            f"{features_block}"
            "Сейчас действует бесплатный режим: все эти возможности уже доступны "
            "без оплаты. Оплата подписок временно отключена."
        )
    return (
        f"<b>DZ Seller · {html.escape(offer.title)}</b>\n\n"
        f"<b>Доступ на {offer.access_days} дней</b>\n\n"
        f"{features_block}"
        "Вы приобретаете цифровой доступ к программным функциям продавца. "
        f"Функции используются в <b>@{runtime.MARKETPLACE_BOT_USERNAME}</b>."
    )


def _plan_keyboard(offer: SellerPlanOffer, free_mode: bool = False) -> InlineKeyboardMarkup:
    if free_mode:
        return InlineKeyboardMarkup(inline_keyboard=[
            [_button("Назад", callback_data="dzs_tariffs")],
        ])
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button("Выбрать способ оплаты", callback_data=f"dzs_checkout_{offer.key}")],
        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
    ])


def _checkout_text(runtime: Any, offer: SellerPlanOffer, free_mode: bool = False) -> str:
    if free_mode:
        return (
            f"<b>DZ Seller · {html.escape(offer.title)}</b>\n\n"
            "Бесплатный режим: оплата подписок временно не требуется."
        )
    return (
        f"<b>Оформление {html.escape(offer.title)}</b>\n\n"
        f"К оплате: <b>{offer.stars_label}</b>\n"
        f"Срок доступа: <b>{offer.access_days} дней</b>\n\n"
        "Оплата проходит внутри Telegram через Telegram Stars.\n\n"
        "Вы приобретаете цифровой доступ к программным функциям тарифа "
        f"<b>{html.escape(offer.title)}</b> для продавца DZ Marketplace.\n\n"
        "Автопродление не включается: каждый период оплачивается отдельно."
    )


def _checkout_keyboard(
    runtime: Any,
    offer: SellerPlanOffer,
    seller_exists: bool,
    free_mode: bool = False,
) -> InlineKeyboardMarkup:
    if free_mode:
        return InlineKeyboardMarkup(inline_keyboard=[
            [_button("Назад", callback_data="dzs_tariffs")],
        ])
    rows: list[list[InlineKeyboardButton]] = []
    if seller_exists:
        rows.append([
            _button(
                f"Оплатить {offer.stars_label}",
                callback_data=f"dzs_stars_{offer.key}",
            )
        ])
    else:
        rows.append([_button("Открыть DZ Marketplace", url=runtime.MARKETPLACE_BOT_URL)])
    rows.append([_button("Назад", callback_data=f"dzs_plan_{offer.key}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _subscription_text(runtime: Any, seller: dict[str, Any], free_mode: bool = False) -> str:
    shop_name = html.escape(str(seller.get("shop_name") or seller.get("name") or "DZ Seller"))
    if free_mode:
        return (
            "<b>Моя подписка</b>\n\n"
            f"Продавец: <b>{shop_name}</b>\n"
            "Статус: <b>Бесплатный режим</b>\n"
            "Лимит товаров: <b>Без ограничений</b>\n"
            "AI-описания: <b>доступны</b>"
        )
    capability = seller_effective_capability(seller)
    plan_name = capability.public_name
    limit_line = (
        "Лимит товаров: <b>Без ограничений</b>"
        if capability.effective_product_limit is None
        else f"Лимит товаров: <b>до {capability.effective_product_limit}</b>"
    )
    expiry = (
        runtime._format_expiry(seller.get("plan_expires_at"))
        if capability.key != "free"
        else "Free без срока"
    )
    return (
        "<b>Моя подписка</b>\n\n"
        f"Продавец: <b>{shop_name}</b>\n"
        f"Тариф: <b>{plan_name}</b>\n"
        f"{limit_line}\n"
        f"Действует до: <b>{expiry}</b>"
    )


async def _edit_or_answer(callback: CallbackQuery, text: str, markup: InlineKeyboardMarkup) -> None:
    if not callback.message:
        return
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception:
        await callback.message.answer(text, reply_markup=markup)


def _active_seller(seller: dict[str, Any] | None) -> bool:
    return bool(
        seller
        and str(seller.get("status") or "").strip().lower() == "active"
        and seller.get("active") is True
    )


def _find_open_order_sync(supabase: Any, seller_id: int, offer: SellerPlanOffer) -> dict[str, Any] | None:
    response = (
        supabase.table("seller_subscription_orders")
        .select(
            "id,seller_id,telegram_id,plan,billing_period,provider,price_amount,"
            "price_currency,access_days,terms_version,status,created_at"
        )
        .eq("seller_id", seller_id)
        .eq("provider", STARS_PROVIDER)
        .eq("plan", offer.internal_plan)
        .in_("status", ["created", "pending"])
        .limit(2)
        .execute()
    )
    rows = [row for row in (response.data or []) if isinstance(row, dict)]
    if len(rows) > 1:
        raise StarsCheckoutStorageError("Multiple open Stars orders violate the invariant")
    return rows[0] if rows else None


def _validate_open_order(order: dict[str, Any], telegram_id: str, offer: SellerPlanOffer) -> None:
    if str(order.get("telegram_id") or "") != telegram_id:
        raise StarsCheckoutStorageError("Open Stars order belongs to another Telegram identity")
    if str(order.get("provider") or "") != STARS_PROVIDER:
        raise StarsCheckoutStorageError("Open order provider mismatch")
    if str(order.get("plan") or "") != offer.internal_plan:
        raise StarsCheckoutStorageError("Open order plan mismatch")
    if str(order.get("billing_period") or "") != "monthly":
        raise StarsCheckoutStorageError("Open Stars order billing period mismatch")
    if int(order.get("access_days") or 0) != offer.access_days:
        raise StarsCheckoutStorageError("Open Stars order access period mismatch")
    if str(order.get("price_currency") or "").upper() != STARS_CURRENCY:
        raise StarsCheckoutStorageError("Open Stars order currency mismatch")
    if int(float(order.get("price_amount") or 0)) != offer.stars_price:
        raise StarsCheckoutStorageError("Open Stars order price is stale")


def _create_order_sync(
    supabase: Any,
    *,
    seller: dict[str, Any],
    telegram_id: str,
    offer: SellerPlanOffer,
) -> dict[str, Any]:
    seller_id = int(seller["id"])
    existing = _find_open_order_sync(supabase, seller_id, offer)
    if existing:
        _validate_open_order(existing, telegram_id, offer)
        raise StarsCheckoutAlreadyOpen(str(existing.get("status") or "pending"))

    payload = {
        "seller_id": seller_id,
        "telegram_id": telegram_id,
        "plan": offer.internal_plan,
        "billing_period": "monthly",
        "provider": STARS_PROVIDER,
        "price_amount": offer.stars_price,
        "price_currency": STARS_CURRENCY,
        "access_days": offer.access_days,
        "terms_version": SELLER_SUBSCRIPTION_TERMS_VERSION,
        "status": "created",
    }
    try:
        response = supabase.table("seller_subscription_orders").insert(payload).execute()
    except Exception as error:
        concurrent = _find_open_order_sync(supabase, seller_id, offer)
        if concurrent:
            _validate_open_order(concurrent, telegram_id, offer)
            raise StarsCheckoutAlreadyOpen(str(concurrent.get("status") or "pending")) from error
        raise StarsCheckoutStorageError("Could not create Stars order") from error

    rows = [row for row in (response.data or []) if isinstance(row, dict)]
    if len(rows) != 1:
        raise StarsCheckoutStorageError("Stars order insert returned no row")
    return rows[0]


def _mark_order_pending_sync(supabase: Any, order_id: str) -> None:
    response = (
        supabase.table("seller_subscription_orders")
        .update({"status": "pending", "updated_at": datetime.now(timezone.utc).isoformat()})
        .eq("id", order_id)
        .eq("provider", STARS_PROVIDER)
        .eq("status", "created")
        .execute()
    )
    if not getattr(response, "data", None):
        current = (
            supabase.table("seller_subscription_orders")
            .select("status")
            .eq("id", order_id)
            .eq("provider", STARS_PROVIDER)
            .limit(1)
            .execute()
        )
        rows = current.data or []
        if not rows or str(rows[0].get("status") or "") != "pending":
            raise StarsCheckoutStorageError("Stars invoice was sent but order could not be marked pending")


def _load_order_sync(supabase: Any, order_id: str) -> dict[str, Any] | None:
    response = (
        supabase.table("seller_subscription_orders")
        .select(
            "id,seller_id,telegram_id,plan,billing_period,provider,price_amount,"
            "price_currency,access_days,terms_version,status,paid_at,applied_at,"
            "applied_expires_at"
        )
        .eq("id", order_id)
        .limit(1)
        .execute()
    )
    rows = [row for row in (response.data or []) if isinstance(row, dict)]
    return rows[0] if rows else None


def _ensure_pending_sync(supabase: Any, order_id: str) -> None:
    order = _load_order_sync(supabase, order_id)
    if not order:
        raise StarsCheckoutError("Stars order not found")
    status = str(order.get("status") or "")
    if status == "pending":
        return
    if status != "created":
        raise StarsCheckoutError("Stars order is no longer payable")
    _mark_order_pending_sync(supabase, order_id)


def _rpc_payload(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", response)
    if isinstance(data, list):
        data = data[0] if data else None
    if not isinstance(data, dict):
        raise StarsCheckoutStorageError("Stars finalization RPC returned invalid data")
    return data


def _finalize_sync(
    supabase: Any,
    *,
    order_id: str,
    telegram_id: str,
    payment: Any,
    paid_at: str,
) -> dict[str, Any]:
    charge_id = str(getattr(payment, "telegram_payment_charge_id", "") or "").strip()
    if not charge_id:
        raise StarsCheckoutStorageError("Telegram successful_payment has no charge id")
    provider_charge_id = str(
        getattr(payment, "provider_payment_charge_id", "") or ""
    ).strip()
    response = supabase.rpc(
        "dz_finalize_telegram_stars_payment",
        {
            "p_order_id": order_id,
            "p_telegram_id": telegram_id,
            "p_telegram_payment_charge_id": charge_id,
            "p_provider_payment_charge_id": provider_charge_id or None,
            "p_amount": int(getattr(payment, "total_amount", 0) or 0),
            "p_currency": str(getattr(payment, "currency", "") or ""),
            "p_paid_at": paid_at,
        },
    ).execute()
    result = _rpc_payload(response)
    if result.get("ok") is not True or result.get("payment_recorded") is not True:
        raise StarsCheckoutStorageError("Stars financial truth was not recorded")
    if str(result.get("provider") or "") != STARS_PROVIDER:
        raise StarsCheckoutStorageError("Stars finalization provider mismatch")
    if str(result.get("order_id") or "") != str(order_id):
        raise StarsCheckoutStorageError("Stars finalization order mismatch")
    if str(result.get("telegram_payment_charge_id") or "") != charge_id:
        raise StarsCheckoutStorageError("Stars finalization charge mismatch")
    if result.get("applied") not in {True, False}:
        raise StarsCheckoutStorageError("Stars finalization returned invalid entitlement state")
    return result


class _StarsCheckoutMiddleware(BaseMiddleware):
    def __init__(self, *, seller_runtime: Any):
        self.runtime = seller_runtime
        self.bot = seller_runtime.bot
        self.supabase = seller_runtime.supabase
        self.seller_lookup = seller_runtime.seller_for_telegram_id

    async def _seller(self, telegram_id: int) -> dict[str, Any] | None:
        try:
            return await asyncio.wait_for(self.seller_lookup(telegram_id), timeout=5.0)
        except Exception as error:
            capture_exception(error, event="stars.seller_lookup_failed")
            return None

    async def _free_mode(self) -> bool:
        try:
            return await asyncio.to_thread(seller_free_mode_enabled_sync, self.supabase)
        except Exception:
            return True

    async def _send_invoice(self, callback: CallbackQuery, offer: SellerPlanOffer) -> None:
        if await self._free_mode():
            await callback.answer("Бесплатный режим: оплата временно не требуется", show_alert=True)
            await _edit_or_answer(
                callback,
                _free_mode_text(self.runtime),
                _free_mode_keyboard(self.runtime),
            )
            return
        seller = await self._seller(callback.from_user.id)
        if not _active_seller(seller):
            await callback.answer("Активный продавец DZ не найден", show_alert=True)
            return

        telegram_id = str(callback.from_user.id)
        try:
            order = await asyncio.to_thread(
                _create_order_sync,
                self.supabase,
                seller=seller,
                telegram_id=telegram_id,
                offer=offer,
            )
        except StarsCheckoutAlreadyOpen:
            await callback.answer("Счёт по этому тарифу уже подготовлен", show_alert=True)
            await _edit_or_answer(
                callback,
                "<b>Счёт уже подготовлен</b>\n\n"
                "Чтобы исключить двойную оплату, DZ не создаёт второй счёт для "
                "того же тарифа. Используйте ранее отправленный счёт или напишите "
                "в поддержку, если его больше нет.",
                InlineKeyboardMarkup(inline_keyboard=[
                    [_button("Моя подписка", callback_data="dzs_subscription")],
                    [_button("Поддержка", callback_data="dzs_support")],
                    [_button("Назад к тарифу", callback_data=f"dzs_plan_{offer.key}")],
                ]),
            )
            return
        except Exception as error:
            capture_exception(error, event="stars.order_create_failed", plan=offer.key)
            await callback.answer("Не удалось подготовить счёт", show_alert=True)
            return

        order_id = str(order.get("id") or "")
        try:
            await self.bot.send_invoice(
                chat_id=callback.from_user.id,
                title=f"DZ Seller · {offer.title}",
                description=(
                    f"Цифровой доступ к тарифу {offer.title} на {offer.access_days} дней. "
                    "Разовая оплата без автопродления."
                ),
                payload=_payload(order_id),
                provider_token="",
                currency=STARS_CURRENCY,
                prices=[LabeledPrice(label=f"DZ {offer.title} · 30 дней", amount=offer.stars_price)],
                protect_content=True,
            )
        except Exception as error:
            # Do not retry blindly and do not mark the order failed: a network
            # exception after Telegram accepted sendInvoice is ambiguous.
            capture_exception(error, event="stars.invoice_send_ambiguous", plan=offer.key)
            await callback.answer(
                "Состояние счёта не удалось подтвердить. Повтор не создаётся автоматически.",
                show_alert=True,
            )
            return

        try:
            await asyncio.to_thread(_mark_order_pending_sync, self.supabase, order_id)
        except Exception as error:
            capture_exception(error, event="stars.invoice_pending_mark_failed", plan=offer.key)
            # The invoice is already in Telegram. Pre-checkout can still repair
            # created -> pending, so do not send a second invoice.

        await callback.answer("Счёт Telegram Stars отправлен")
        await _edit_or_answer(
            callback,
            f"<b>Счёт {html.escape(offer.title)} отправлен</b>\n\n"
            f"К оплате: <b>{offer.stars_label}</b>\n"
            f"Доступ: <b>{offer.access_days} дней</b>\n\n"
            "Откройте счёт в сообщении ниже и подтвердите оплату в Telegram. "
            "Доступ включится только после подтверждения платежа Telegram и сервером DZ.",
            InlineKeyboardMarkup(inline_keyboard=[
                [_button("Моя подписка", callback_data="dzs_subscription")],
                [_button("Поддержка", callback_data="dzs_support")],
                [_button("Назад к тарифу", callback_data=f"dzs_plan_{offer.key}")],
            ]),
        )
        log_event("stars.invoice_sent", component="telegram_stars", plan=offer.key)

    async def _pre_checkout(self, query: PreCheckoutQuery) -> None:
        if await self._free_mode():
            await self.bot.answer_pre_checkout_query(
                pre_checkout_query_id=query.id,
                ok=False,
                error_message=(
                    "Бесплатный режим DZ: оплата подписок временно отключена. "
                    "Оплата не списана."
                ),
            )
            log_event("stars.pre_checkout_blocked_free_mode", component="telegram_stars")
            return
        order_id = _parse_payload(query.invoice_payload)
        if order_id is None:
            if str(query.currency or "").upper() == STARS_CURRENCY:
                await self.bot.answer_pre_checkout_query(
                    pre_checkout_query_id=query.id,
                    ok=False,
                    error_message="Этот счёт DZ устарел. Создайте новый счёт в DZ Seller.",
                )
                return
            return

        try:
            order = await asyncio.wait_for(
                asyncio.to_thread(_load_order_sync, self.supabase, order_id),
                timeout=4.0,
            )
            if not order:
                raise StarsCheckoutError("Stars order not found")
            if str(order.get("telegram_id") or "") != str(query.from_user.id):
                raise StarsCheckoutError("Stars invoice belongs to another user")
            if str(order.get("provider") or "") != STARS_PROVIDER:
                raise StarsCheckoutError("Stars order provider mismatch")
            offer = get_seller_plan_offer(_plan_key_for_internal(order.get("plan")))
            _validate_open_order(order, str(query.from_user.id), offer)
            if str(query.currency or "").upper() != STARS_CURRENCY:
                raise StarsCheckoutError("Stars currency mismatch")
            if int(query.total_amount or 0) != offer.stars_price:
                raise StarsCheckoutError("Stars price changed")
            seller = await asyncio.wait_for(self.seller_lookup(query.from_user.id), timeout=3.0)
            if not _active_seller(seller) or int(seller.get("id") or 0) != int(order.get("seller_id") or 0):
                raise StarsCheckoutError("Active seller does not match Stars order")
            await asyncio.wait_for(
                asyncio.to_thread(_ensure_pending_sync, self.supabase, order_id),
                timeout=2.0,
            )
        except Exception as error:
            log_event(
                "stars.pre_checkout_rejected",
                level="error",
                component="telegram_stars",
                error_type=type(error).__name__,
            )
            await self.bot.answer_pre_checkout_query(
                pre_checkout_query_id=query.id,
                ok=False,
                error_message="Счёт DZ больше недействителен. Создайте новый счёт или напишите в поддержку.",
            )
            return

        await self.bot.answer_pre_checkout_query(pre_checkout_query_id=query.id, ok=True)
        log_event("stars.pre_checkout_approved", component="telegram_stars")

    async def _successful_payment(self, message: Message) -> None:
        payment = message.successful_payment
        if payment is None or message.from_user is None:
            return
        order_id = _parse_payload(payment.invoice_payload)
        if order_id is None:
            if str(payment.currency or "").upper() == STARS_CURRENCY:
                log_event(
                    "stars.legacy_successful_payment_blocked",
                    level="critical",
                    component="telegram_stars",
                )
                await message.answer(
                    "Telegram подтвердил платёж по устаревшему счёту DZ. "
                    "Автоматически применять его небезопасно — напишите в /paysupport, "
                    "операция будет проверена вручную."
                )
            return

        paid_at = (
            message.date.astimezone(timezone.utc).isoformat()
            if getattr(message, "date", None)
            else datetime.now(timezone.utc).isoformat()
        )
        try:
            result = await asyncio.to_thread(
                _finalize_sync,
                self.supabase,
                order_id=order_id,
                telegram_id=str(message.from_user.id),
                payment=payment,
                paid_at=paid_at,
            )
        except Exception as error:
            log_event(
                "stars.finalization_failed",
                level="critical",
                component="telegram_stars",
                error_type=type(error).__name__,
            )
            capture_exception(error, event="stars.finalization_failed")
            await message.answer(
                "<b>Платёж подтверждён Telegram, но доступ требует проверки.</b>\n\n"
                "Повторно ничего не оплачивайте. Напишите в /paysupport — DZ проверит "
                "уже полученный платёж."
            )
            return

        if result.get("applied") is not True:
            log_event(
                "stars.payment_recorded_entitlement_pending",
                level="error",
                component="telegram_stars",
                reason=str(result.get("reason") or "ENTITLEMENT_PENDING_REVIEW"),
                entitlement_error=str(result.get("entitlement_error") or ""),
            )
            await message.answer(
                "<b>Платёж подтверждён.</b>\n\n"
                "Повторно ничего не оплачивайте. Доступ требует проверки. "
                "Напишите в /paysupport — DZ проверит уже полученный платёж."
            )
            return

        plan_key = _plan_key_for_internal(result.get("plan"))
        offer = get_seller_plan_offer(plan_key)
        expiry = _format_expiry(result.get("applied_expires_at"))
        expiry_line = f"\nДоступ до: <b>{expiry}</b>" if expiry else ""
        if result.get("reused"):
            await message.answer(
                f"Платёж {offer.stars_label} уже учтён ✅{expiry_line}"
            )
            return

        await message.answer(
            f"<b>Оплата подтверждена ✅</b>\n\n"
            f"Тариф: <b>{html.escape(offer.title)}</b>\n"
            f"Оплачено: <b>{offer.stars_label}</b>\n"
            f"Срок: <b>{offer.access_days} дней</b>"
            f"{expiry_line}\n\n"
            "Доступ активирован автоматически."
        )
        log_event("stars.payment_applied", component="telegram_stars", plan=offer.key)

    async def __call__(self, handler, event, data):
        if isinstance(event, PreCheckoutQuery):
            await self._pre_checkout(event)
            return None

        if isinstance(event, Message):
            if event.successful_payment is not None:
                await self._successful_payment(event)
                return None
            text = str(event.text or "").strip().split(maxsplit=1)[0].lower()
            if text in {"/start", "/tariffs"}:
                free_mode = await self._free_mode()
                await event.answer(
                    _home_text(self.runtime, free_mode),
                    reply_markup=_main_menu(self.runtime, free_mode),
                )
                return None
            if text == "/subscription":
                seller = await self._seller(event.from_user.id)
                if not seller:
                    await event.answer(
                        "<b>Продавец пока не найден</b>\n\n"
                        f"Регистрация продавца выполняется в <b>@{self.runtime.MARKETPLACE_BOT_USERNAME}</b>.",
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                            [_button("Открыть DZ Marketplace", url=self.runtime.MARKETPLACE_BOT_URL)],
                        ]),
                    )
                    return None
                free_mode = await self._free_mode()
                await event.answer(
                    _subscription_text(self.runtime, seller, free_mode),
                    reply_markup=_main_menu(self.runtime, free_mode),
                )
                return None
            return await handler(event, data)

        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        callback_data = str(event.data or "")
        if callback_data == "dzs_tariffs":
            await event.answer()
            free_mode = await self._free_mode()
            await _edit_or_answer(
                event,
                _home_text(self.runtime, free_mode),
                _main_menu(self.runtime, free_mode),
            )
            return None

        if callback_data in {"dzs_plan_business", "dzs_plan_pro"}:
            await event.answer()
            offer = get_seller_plan_offer(callback_data.removeprefix("dzs_plan_"))
            free_mode = await self._free_mode()
            await _edit_or_answer(
                event,
                _plan_text(self.runtime, offer, free_mode),
                _plan_keyboard(offer, free_mode),
            )
            return None

        if callback_data in {"dzs_checkout_business", "dzs_checkout_pro"}:
            await event.answer()
            offer = get_seller_plan_offer(callback_data.removeprefix("dzs_checkout_"))
            free_mode = await self._free_mode()
            seller = await self._seller(event.from_user.id)
            await _edit_or_answer(
                event,
                _checkout_text(self.runtime, offer, free_mode),
                _checkout_keyboard(self.runtime, offer, _active_seller(seller), free_mode),
            )
            return None

        if callback_data in {"dzs_provider_business", "dzs_provider_pro"}:
            # Old Platega buttons can survive in existing Telegram messages.
            # Route them to the current official Stars checkout instead of
            # creating an external digital-goods payment inside Telegram.
            free_mode = await self._free_mode()
            if free_mode:
                await event.answer("Бесплатный режим: оплата временно не требуется")
                await _edit_or_answer(
                    event,
                    _free_mode_text(self.runtime),
                    _free_mode_keyboard(self.runtime),
                )
                return None
            await event.answer("Оплата в Telegram теперь проходит через Stars")
            offer = get_seller_plan_offer(callback_data.removeprefix("dzs_provider_"))
            seller = await self._seller(event.from_user.id)
            await _edit_or_answer(
                event,
                _checkout_text(self.runtime, offer),
                _checkout_keyboard(self.runtime, offer, _active_seller(seller)),
            )
            return None

        if callback_data in {"dzs_stars_business", "dzs_stars_pro"}:
            offer = get_seller_plan_offer(callback_data.removeprefix("dzs_stars_"))
            await self._send_invoice(event, offer)
            return None

        if callback_data == "dzs_subscription":
            await event.answer()
            seller = await self._seller(event.from_user.id)
            if not seller:
                await _edit_or_answer(
                    event,
                    "<b>Продавец пока не найден</b>\n\n"
                    f"Зарегистрируйтесь в <b>@{self.runtime.MARKETPLACE_BOT_USERNAME}</b>, затем вернитесь в DZ Seller.",
                    InlineKeyboardMarkup(inline_keyboard=[
                        [_button("Открыть DZ Marketplace", url=self.runtime.MARKETPLACE_BOT_URL)],
                        [_button("Назад к тарифам", callback_data="dzs_tariffs")],
                    ]),
                )
                return None
            free_mode = await self._free_mode()
            await _edit_or_answer(
                event,
                _subscription_text(self.runtime, seller, free_mode),
                _main_menu(self.runtime, free_mode),
            )
            return None

        return await handler(event, data)


def install_stars_checkout(*, seller_runtime: Any) -> bool:
    dispatcher = seller_runtime.dp
    if getattr(dispatcher, "_dz_stars_checkout_installed", False):
        return True

    middleware = _StarsCheckoutMiddleware(seller_runtime=seller_runtime)
    dispatcher.callback_query.outer_middleware(middleware)
    dispatcher.pre_checkout_query.outer_middleware(middleware)
    dispatcher.message.outer_middleware(middleware)
    dispatcher._dz_stars_checkout_installed = True
    log_event(
        "stars.checkout_enabled",
        component="telegram_stars",
        pricing_model="server_authoritative_one_time_30d",
    )
    return True
