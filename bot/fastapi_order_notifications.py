"""Telegram side effects for FastAPI order mutations.

Database mutations complete before these helpers run. Delivery failures are logged
and never re-run the authoritative checkout/status transition.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Callable

import httpx

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_order_mutation_service import CheckoutResult, OrderTransitionResult
from bot.fastapi_read_service import ADMIN_CHAT_ID, run_with_client_sync

_FRONTEND_URL = "https://sella-chi.vercel.app"
_DZ_BOT_URL = "https://t.me/dz_app_bot"


def _button(text: str, *, web_app_url: str | None = None, url: str | None = None, callback_data: str | None = None, style: str | None = None):
    button: dict[str, Any] = {"text": text}
    if web_app_url:
        button["web_app"] = {"url": web_app_url}
    elif url:
        button["url"] = url
    elif callback_data:
        button["callback_data"] = callback_data
    if style:
        button["style"] = style
    return button


def seller_notification_text_sync(client, target_telegram_id: str, notify_type: str) -> str:
    target = str(target_telegram_id or "").strip()
    kind = str(notify_type or "").strip().lower()
    if not target:
        raise ValueError("Missing telegram_id")
    if kind == "rejected":
        return "❌ К сожалению, ваша заявка отклонена.\nСвяжитесь с поддержкой для уточнения причин."
    if kind != "approved":
        raise ValueError("Unknown type")
    result = (
        client.table("sellers")
        .select("slug,shop_name")
        .eq("telegram_id", target)
        .limit(1)
        .execute()
    )
    seller = result.data[0] if result.data else None
    slug = str((seller or {}).get("slug") or "").strip().lower()
    shop_url = f"{_DZ_BOT_URL}?startapp=shop_{slug}" if slug else _DZ_BOT_URL
    return (
        "🎉 Ваш магазин одобрен!\n\n"
        "Теперь вы можете добавлять товары через DZ.\n\n"
        f"🔗 Ссылка на ваш магазин:\n{shop_url}\n\n"
        "Поделитесь этой ссылкой с покупателями!\n"
        "Нажмите /start чтобы начать."
    )


def buyer_notifications_enabled_sync(client, telegram_id: str) -> bool:
    target = str(telegram_id or "").strip()
    if not target:
        return False
    try:
        response = (
            client.table("buyer_notification_preferences")
            .select("order_updates_enabled")
            .eq("telegram_id", target)
            .limit(1)
            .execute()
        )
        if not response.data:
            return True
        return response.data[0].get("order_updates_enabled") is not False
    except Exception as error:
        print(f"[fastapi_order_notifications] preference lookup failed: {type(error).__name__}", flush=True)
        return True


async def _send_message(bot_token: str, chat_id: str, text: str, *, reply_markup: dict[str, Any] | None = None) -> None:
    token = str(bot_token or "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN missing")
    payload: dict[str, Any] = {"chat_id": str(chat_id), "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json=payload,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("ok") is not True:
            raise RuntimeError("Telegram sendMessage rejected")


def _pickup_line(city: str, address: str, *, prefix: str) -> str:
    address = str(address or "").strip()
    city = str(city or "").strip()
    if not address:
        return ""
    value = f"{city}, {address}" if city else address
    return f"{prefix} {value}\n"


async def send_seller_admin_notification(
    target_telegram_id: str,
    notify_type: str,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    bot_token: str | None = None,
) -> None:
    text = await asyncio.to_thread(
        run_with_client_sync,
        seller_notification_text_sync,
        supabase_client,
        client_factory,
        str(target_telegram_id),
        str(notify_type),
    )
    await _send_message(bot_token or os.getenv("BOT_TOKEN", ""), str(target_telegram_id), text)


async def dispatch_checkout_notifications(
    result: CheckoutResult,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    bot_token: str | None = None,
    admin_chat_id: str = ADMIN_CHAT_ID,
) -> None:
    token = bot_token or os.getenv("BOT_TOKEN", "")
    if not token:
        print("[fastapi_send_order] BOT_TOKEN missing; notifications skipped", flush=True)
        return

    delivery_labels = {"pickup": "🏪 Самовывоз", "ozon": "📦 Доставка Озон", "cdek": "📦 Доставка СДЭК (легаси)"}
    payment_labels = {"online": "💳 Оплата онлайн", "on_delivery": "💵 Оплата при получении", "ask_seller": "❓ Оплата — уточнить у продавца"}
    seller_ids = {str(order.telegram_id or "") for order in result.orders if order.telegram_id}
    skip_admin_summary = len(seller_ids) == 1 and next(iter(seller_ids)) == str(admin_chat_id)

    if not skip_admin_summary:
        blocks = []
        for order in result.orders:
            lines = "\n".join(
                f"  • {item.get('name') or 'Товар'}"
                + (f" [{item.get('size')}]" if item.get("size") else "")
                + (f" [{item.get('color')}]" if item.get("color") else "")
                + f" × {int(item.get('qty') or 0)} — {int(item.get('price') or 0) * int(item.get('qty') or 0):,} ₽"
                for item in order.items
            )
            pickup = _pickup_line(order.pickup_city, order.pickup_address, prefix="📍 Забрать:") if result.delivery_method == "pickup" else ""
            blocks.append(f"🏪 {order.shop_name} (#{order.order_id}) — {order.total:,} ₽\n{pickup}{lines}")
        admin_text = (
            "Новый заказ DZ\n\n"
            f"👤 {result.buyer_name}\n"
            f"📞 {result.buyer_phone}\n"
            f"{delivery_labels.get(result.delivery_method, '—')}\n"
            f"{payment_labels.get(result.payment_method, '—')}\n\n"
            + "\n\n".join(blocks)
            + f"\n\n💰 Итого: {result.total:,} ₽"
        )
        try:
            await _send_message(token, str(admin_chat_id), admin_text)
        except Exception as error:
            print(f"[fastapi_send_order] admin notify failed: {type(error).__name__}", flush=True)

    for order in result.orders:
        if not order.telegram_id:
            continue
        lines = "\n\n".join(
            f"📦 {item.get('name') or 'Товар'}"
            + (f"\n   Размер: {item.get('size')}" if item.get("size") else "")
            + (f" · Цвет: {item.get('color')}" if item.get("color") else "")
            + f"\n   × {int(item.get('qty') or 0)} шт — {int(item.get('price') or 0) * int(item.get('qty') or 0):,} ₽"
            for item in order.items
        )
        pickup = _pickup_line(order.pickup_city, order.pickup_address, prefix="📍 Самовывоз:") if result.delivery_method == "pickup" else ""
        seller_text = (
            "Новый заказ\n\n"
            f"🆔 #{order.order_id[-7:]}\n\n"
            f"👤 {result.buyer_name}\n"
            f"📞 {result.buyer_phone}\n"
            f"{delivery_labels.get(result.delivery_method, '—')}\n"
            f"{payment_labels.get(result.payment_method, '—')}\n"
            f"{pickup}\n{lines}\n\n"
            f"💵 К получению: {order.total:,} ₽\n\n"
            f"⏳ Подтвердите заказ в течение {result.reservation_hours} часов"
        )
        keyboard = {"inline_keyboard": [
            [_button("В сборку", callback_data=f"order_status_{order.order_id}_assembly", style="primary")],
            [_button("Открыть заказы", web_app_url=f"{_FRONTEND_URL}/admin.html?seller_id={order.seller_id}&tab=orders")],
        ]}
        try:
            await _send_message(token, order.telegram_id, seller_text, reply_markup=keyboard)
        except Exception as error:
            print(f"[fastapi_send_order] seller notify failed: {type(error).__name__}", flush=True)

    try:
        enabled = await asyncio.to_thread(
            run_with_client_sync,
            buyer_notifications_enabled_sync,
            supabase_client,
            client_factory,
            result.buyer_telegram_id,
        )
    except Exception:
        enabled = True
    if not enabled:
        return
    if len(result.orders) == 1:
        order = result.orders[0]
        pickup = _pickup_line(order.pickup_city, order.pickup_address, prefix="📍 Забрать:") if result.delivery_method == "pickup" else ""
        buyer_text = (
            "Заказ оформлен\n\n"
            f"{order.shop_name}\n"
            f"Номер заказа: #{order.order_id[-7:]}\n\n"
            f"{pickup}К оплате: {order.total:,} ₽\n\n"
            f"Товар зарезервирован на {result.reservation_hours} часа.\n"
            "Статус заказа — в разделе «Мои заказы»."
        )
        buttons = [[_button("Мои покупки", web_app_url=f"{_FRONTEND_URL}?page=orders", style="primary")]]
        if order.telegram_id:
            buttons.append([_button("Написать продавцу", url=f"{_DZ_BOT_URL}?start=contact_{order.telegram_id}")])
    else:
        buyer_text = (
            "Заказ оформлен\n\n"
            f"Магазинов: {len(result.orders)}\n"
            f"К оплате: {result.total:,} ₽\n\n"
            f"Товары зарезервированы на {result.reservation_hours} часа.\n"
            "Статус заказа — в разделе «Мои заказы»."
        )
        buttons = [[_button("Мои покупки", web_app_url=f"{_FRONTEND_URL}?page=orders", style="primary")]]
    try:
        await _send_message(token, result.buyer_telegram_id, buyer_text, reply_markup={"inline_keyboard": buttons})
    except Exception as error:
        print(f"[fastapi_send_order] buyer notify failed: {type(error).__name__}", flush=True)


async def dispatch_order_status_notification(
    result: OrderTransitionResult,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    bot_token: str | None = None,
) -> None:
    if not result.buyer_telegram_id or result.status in {"pending", "📦 В сборке"}:
        return
    try:
        enabled = await asyncio.to_thread(
            run_with_client_sync,
            buyer_notifications_enabled_sync,
            supabase_client,
            client_factory,
            result.buyer_telegram_id,
        )
    except Exception:
        enabled = True
    if not enabled:
        return
    short = result.order_id[-7:]
    if result.status == "🏪 Готов к выдаче":
        text = f"🏪 Заказ готов к выдаче\n\n{result.seller_shop_name}\nЗаказ #{short}\n\n📍 {result.buyer_address or 'Адрес уточните у продавца'}"
    elif result.status == "🚚 Отправлен":
        text = f"🚚 Заказ отправлен\n\n{result.seller_shop_name}\nЗаказ #{short}\n\nПункт или город получения: {result.buyer_address or 'уточняется'}"
    elif result.status == "✔️ Выполнен":
        text = f"✔️ Заказ выполнен\n\n{result.seller_shop_name}\nЗаказ #{short}\n\nСпасибо, что выбрали DZ!"
    elif result.status == "❌ Отменён":
        text = f"❌ Заказ отменён\n\n{result.seller_shop_name}\nЗаказ #{short}\n\nСвяжитесь с продавцом, чтобы уточнить причину."
    else:
        text = f"🛍 Заказ #{short}\n\nСтатус: {result.status}"
    try:
        await _send_message(
            bot_token or os.getenv("BOT_TOKEN", ""),
            result.buyer_telegram_id,
            text,
            reply_markup={"inline_keyboard": [[_button("Мои покупки", web_app_url=f"{_FRONTEND_URL}?page=orders", style="primary")]]},
        )
    except Exception as error:
        print(f"[fastapi_order_status] buyer notify failed: {type(error).__name__}", flush=True)
