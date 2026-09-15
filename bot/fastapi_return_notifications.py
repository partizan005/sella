"""Best-effort Telegram notifications for committed return mutations."""

from __future__ import annotations

from html import escape
import os
from typing import Any, Awaitable, Callable


_DZ_BOT_URL = "https://t.me/dz_app_bot"

_EVENT_TEXT = {
    "new_return_request": "↩️ Новая заявка на возврат товара.",
    "new_exchange_request": "🔄 Новая заявка на обмен товара.",
    "approved": "✅ Продавец одобрил заявку. Передайте товар продавцу.",
    "rejected": "❌ Продавец отклонил заявку. Можно написать продавцу и уточнить причину.",
    "received": "📦 Продавец отметил, что получил товар.",
    "exchange_handed_over": "🚚 Продавец передал товар для обмена.",
    "refund_marked": "💳 Продавец отметил деньги возвращёнными. Подтвердите получение в DZ.",
    "buyer_request_cancelled": "🚫 Покупатель отменил заявку на возврат или обмен.",
    "buyer_return_handed_over": "📦 Покупатель передал товар. Проверьте его и подтвердите получение в DZ.",
    "buyer_refund_problem": "⚠️ Покупатель сообщил о проблеме с возвратом денег. Свяжитесь с покупателем и проверьте статус.",
    "buyer_exchange_received": "✅ Покупатель подтвердил получение товара по обмену.",
    "buyer_refund_confirmed": "✅ Покупатель подтвердил получение возврата денег.",
}

_SELLER_FACING_EVENTS = frozenset(
    {
        "new_return_request",
        "new_exchange_request",
        "buyer_request_cancelled",
        "buyer_return_handed_over",
        "buyer_refund_problem",
        "buyer_exchange_received",
        "buyer_refund_confirmed",
    }
)

_REASON_LABELS = {
    "size": "Не подошёл размер",
    "color": "Не подошёл цвет",
    "quality": "Качество или дефект",
    "other": "Другая причина",
}


def _clean(value: Any, maximum: int) -> str:
    text = " ".join(str(value or "").replace("\x00", " ").split())
    return text[:maximum]


def _html(value: Any, maximum: int) -> str:
    return escape(_clean(value, maximum), quote=False)


def _display_order_id(value: Any) -> str:
    order_id = _clean(value, 100).lstrip("#")
    return f"#{order_id}" if order_id else ""


def _first_row(response) -> dict[str, Any] | None:
    data = getattr(response, "data", None)
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return dict(data[0])
    if isinstance(data, dict):
        return dict(data)
    return None


def enrich_new_request_notification_sync(
    client,
    notification: dict[str, Any] | None,
    request_id,
) -> dict[str, Any]:
    """Attach committed request/item facts without trusting browser presentation data.

    Enrichment is deliberately fail-open: the return mutation is already committed,
    so a read failure must not turn a successful return request into an API failure.
    """
    base = dict(notification) if isinstance(notification, dict) else {}
    event = str(base.get("event") or "").strip().lower()
    request_key = str(request_id or "").strip()
    if event not in {"new_return_request", "new_exchange_request"} or not request_key:
        return base

    try:
        request_row = _first_row(
            client.table("return_requests")
            .select("id,order_id,request_type,reason_code,reason_text")
            .eq("id", request_key)
            .limit(1)
            .execute()
        )
        item_row = _first_row(
            client.table("return_request_items")
            .select(
                "product_name,source_size,source_color,quantity,exchange_size,exchange_color"
            )
            .eq("return_request_id", request_key)
            .order("id")
            .limit(1)
            .execute()
        )
    except Exception as error:
        print(
            f"[fastapi_return_notifications] enrich error={type(error).__name__}",
            flush=True,
        )
        return base

    if not request_row or not item_row:
        return base

    enriched = dict(base)
    enriched.update(
        {
            "order_id": _clean(request_row.get("order_id"), 100),
            "request_type": _clean(request_row.get("request_type"), 20),
            "reason_code": _clean(request_row.get("reason_code"), 80),
            "reason_text": _clean(request_row.get("reason_text"), 1000),
            "product_name": _clean(item_row.get("product_name"), 160),
            "source_size": _clean(item_row.get("source_size"), 80),
            "source_color": _clean(item_row.get("source_color"), 80),
            "exchange_size": _clean(item_row.get("exchange_size"), 80),
            "exchange_color": _clean(item_row.get("exchange_color"), 80),
        }
    )
    try:
        quantity = int(item_row.get("quantity") or 1)
    except (TypeError, ValueError):
        quantity = 1
    enriched["quantity"] = max(1, min(quantity, 10_000))
    return enriched


def _variant(size: Any, color: Any) -> str:
    parts = [_html(size, 80), _html(color, 80)]
    return " · ".join(part for part in parts if part) or "Без варианта"


def _new_request_text(payload: dict[str, Any], event: str) -> str | None:
    order_id = _display_order_id(payload.get("order_id"))
    product_name = _html(payload.get("product_name"), 160)
    if not order_id or not product_name:
        return None

    is_exchange = event == "new_exchange_request"
    lines = [
        "🔄 <b>Новая заявка на обмен</b>" if is_exchange else "↩️ <b>Новая заявка на возврат</b>",
        "",
        "<b>Заказ</b>",
        f"<code>{escape(order_id, quote=False)}</code>",
        "",
        "<b>Товар</b>",
        product_name,
    ]
    source_variant = _variant(payload.get("source_size"), payload.get("source_color"))
    if is_exchange:
        lines.append(f"<b>Сейчас:</b> {source_variant}")
        lines.append(
            f"<b>На замену:</b> {_variant(payload.get('exchange_size'), payload.get('exchange_color'))}"
        )
    else:
        lines.append(f"<b>Вариант:</b> {source_variant}")
    lines.append(f"<b>Количество:</b> {max(1, int(payload.get('quantity') or 1))}")

    reason_code = _clean(payload.get("reason_code"), 80).lower()
    reason = _REASON_LABELS.get(reason_code) or _clean(payload.get("reason_code"), 80)
    if reason:
        lines.extend(["", "<b>Причина</b>", escape(reason, quote=False)])
    reason_text = _html(payload.get("reason_text"), 1000)
    if reason_text:
        lines.extend(["", "<b>Комментарий покупателя</b>", reason_text])

    lines.extend(
        [
            "",
            "✅ <b>Все данные заявки сохранены в DZ.</b>",
            "Уточняйте с покупателем только детали передачи товара.",
        ]
    )
    return "\n".join(lines)


def seller_contact_url(buyer_telegram_id: str) -> str:
    target = str(buyer_telegram_id or "").strip()
    if not target.isdigit() or target.startswith("0") or not 5 <= len(target) <= 20:
        raise ValueError("Invalid buyer Telegram ID")
    return f"{_DZ_BOT_URL}?start=seller_contact_{target}"


def resolve_seller_return_contact_sync(
    client,
    seller_lookup: Callable[..., tuple[dict[str, Any] | None, Any]],
    seller_telegram_id,
    buyer_telegram_id,
) -> tuple[dict[str, Any] | None, str | None]:
    """Reauthorize an active seller-to-buyer return relationship."""
    target = str(buyer_telegram_id or "").strip()
    if not target.isdigit() or target.startswith("0") or not 5 <= len(target) <= 20:
        return None, "invalid_buyer"
    seller, _ = seller_lookup(
        seller_telegram_id,
        fields="id,telegram_id,shop_name,status,active,created_at",
    )
    if (
        not seller
        or seller.get("active") is not True
        or str(seller.get("status") or "").strip().lower() != "active"
    ):
        return None, "seller_inactive"
    try:
        owned_request = (
            client.table("return_requests")
            .select("id")
            .eq("seller_id", seller["id"])
            .eq("buyer_telegram_id", target)
            .limit(1)
            .execute()
        )
    except Exception:
        return None, "unavailable"
    if not getattr(owned_request, "data", None):
        return None, "not_owned"
    return seller, None


async def _telegram_send(
    bot_token: str,
    chat_id: str,
    text: str,
    *,
    reply_markup: dict[str, Any] | None = None,
    parse_mode: str | None = None,
) -> None:
    import httpx

    payload: dict[str, Any] = {"chat_id": str(chat_id), "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    if parse_mode:
        payload["parse_mode"] = parse_mode
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json=payload,
        )
        response.raise_for_status()
        if response.json().get("ok") is not True:
            raise RuntimeError("Telegram sendMessage rejected")


async def dispatch_return_notification(
    notification: dict[str, Any] | None,
    *,
    bot_token: str | None = None,
    send_message: Callable[..., Awaitable[None]] | None = None,
) -> bool:
    payload = notification if isinstance(notification, dict) else {}
    event = str(payload.get("event") or "").strip().lower()
    target = str(payload.get("target_telegram_id") or "").strip()
    text = (
        _new_request_text(payload, event)
        if event in {"new_return_request", "new_exchange_request"}
        else None
    ) or _EVENT_TEXT.get(event)
    token = str(bot_token if bot_token is not None else os.getenv("BOT_TOKEN", "")).strip()
    if not target or not text or not token:
        return False
    sender = send_message or _telegram_send
    buttons = [[{"text": "Открыть DZ", "url": _DZ_BOT_URL}]]
    if event in {"new_return_request", "new_exchange_request"}:
        display_order_id = _display_order_id(payload.get("order_id"))
        if display_order_id:
            buttons.append(
                [
                    {
                        "text": "📋 Скопировать номер заказа",
                        "copy_text": {"text": display_order_id[:256]},
                    }
                ]
            )
    contact_buyer = str(payload.get("contact_buyer_telegram_id") or "").strip()
    if event in _SELLER_FACING_EVENTS and contact_buyer:
        try:
            buttons.append(
                [{"text": "Написать покупателю", "url": seller_contact_url(contact_buyer)}]
            )
        except ValueError:
            pass
    keyboard = {"inline_keyboard": buttons}
    try:
        await sender(
            token,
            target,
            text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        return True
    except Exception as error:
        print(
            f"[fastapi_return_notifications] event={event} error={type(error).__name__}",
            flush=True,
        )
        return False
