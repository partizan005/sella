"""Best-effort Telegram notifications for committed return mutations."""

from __future__ import annotations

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
    "buyer_refund_confirmed": "✅ Покупатель подтвердил получение возврата денег.",
}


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
) -> None:
    import httpx

    payload: dict[str, Any] = {"chat_id": str(chat_id), "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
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
    text = _EVENT_TEXT.get(event)
    token = str(bot_token if bot_token is not None else os.getenv("BOT_TOKEN", "")).strip()
    if not target or not text or not token:
        return False
    sender = send_message or _telegram_send
    buttons = [[{"text": "Открыть DZ", "url": _DZ_BOT_URL}]]
    contact_buyer = str(payload.get("contact_buyer_telegram_id") or "").strip()
    if event in {"new_return_request", "new_exchange_request"} and contact_buyer:
        try:
            buttons.append(
                [{"text": "Написать покупателю", "url": seller_contact_url(contact_buyer)}]
            )
        except ValueError:
            pass
    keyboard = {"inline_keyboard": buttons}
    try:
        await sender(token, target, text, reply_markup=keyboard)
        return True
    except Exception as error:
        print(
            f"[fastapi_return_notifications] event={event} error={type(error).__name__}",
            flush=True,
        )
        return False
