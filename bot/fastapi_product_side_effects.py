"""Non-authoritative side effects for DZ FastAPI product mutations.

Product database mutations finish before these helpers run. Telegram or Storage
failures are counted/logged and never roll back an already successful product
mutation.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import quote

import httpx

from bot.fastapi_data import create_server_supabase_client
from bot.fastapi_media_policy import owned_media_url, parse_storage_public_url
from bot.fastapi_read_service import run_with_client_sync

_FRONTEND_URL = "https://sella-chi.vercel.app"


def _price_drop_recipients_sync(client, product_id: str) -> list[str]:
    favorites = (
        client.table("favorites")
        .select("telegram_id")
        .eq("product_id", product_id)
        .execute()
    )
    recipients = sorted({
        str(row.get("telegram_id") or "").strip()
        for row in (favorites.data or [])
        if str(row.get("telegram_id") or "").strip()
    })
    if not recipients:
        return []
    try:
        preferences = (
            client.table("buyer_notification_preferences")
            .select("telegram_id,order_updates_enabled")
            .in_("telegram_id", recipients)
            .execute()
        )
        disabled = {
            str(row.get("telegram_id") or "").strip()
            for row in (preferences.data or [])
            if row.get("order_updates_enabled") is False
        }
        return [recipient for recipient in recipients if recipient not in disabled]
    except Exception as error:
        print(
            "[fastapi_product_side_effects] preference lookup failed: "
            f"{type(error).__name__}",
            flush=True,
        )
        return recipients


async def send_price_drop_notifications(
    product_id: str,
    product_name: str,
    old_price,
    new_price,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
    bot_token: str | None = None,
) -> dict[str, int]:
    result = {"recipients": 0, "sent": 0, "failed": 0}
    token = str(bot_token if bot_token is not None else os.getenv("BOT_TOKEN", "")).strip()
    if not token:
        print("[fastapi_price_drop] BOT_TOKEN is missing", flush=True)
        return result
    try:
        recipients = await asyncio.to_thread(
            run_with_client_sync,
            _price_drop_recipients_sync,
            supabase_client,
            client_factory,
            str(product_id),
        )
    except Exception as error:
        print(
            f"[fastapi_price_drop] recipients failed: {type(error).__name__}",
            flush=True,
        )
        return result
    result["recipients"] = len(recipients)
    if not recipients:
        return result

    encoded_id = quote(str(product_id), safe="")
    product_url = f"{_FRONTEND_URL}?product={encoded_id}&source=price_drop#product_{encoded_id}"
    text = (
        "🔥 Цена снижена на товар из избранного!\n\n"
        f"{product_name}\n\n"
        f"Было: {int(float(old_price)):,} ₽\n"
        f"Стало: {int(float(new_price)):,} ₽\n\n"
        "Откройте карточку товара 👇"
    )
    reply_markup = {
        "inline_keyboard": [[{
            "text": "Открыть карточку",
            "style": "primary",
            "web_app": {"url": product_url},
        }]]
    }
    async with httpx.AsyncClient(timeout=12.0) as client:
        for telegram_id in recipients:
            try:
                response = await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={
                        "chat_id": telegram_id,
                        "text": text,
                        "reply_markup": reply_markup,
                    },
                )
                response.raise_for_status()
                body = response.json()
                if body.get("ok") is not True:
                    raise RuntimeError("Telegram sendMessage rejected")
                result["sent"] += 1
            except Exception as error:
                result["failed"] += 1
                print(
                    "[fastapi_price_drop] send failed "
                    f"chat={telegram_id} error_type={type(error).__name__}",
                    flush=True,
                )
    return result


def _remove_owned_storage_url_sync(client, seller_id: str, url: str) -> bool:
    if not owned_media_url(url, seller_id):
        return False
    parsed = parse_storage_public_url(url)
    if not parsed:
        return False
    bucket, object_path = parsed
    client.storage.from_(bucket).remove([object_path])
    (
        client.table("media_assets")
        .update({"deleted_at": datetime.now(timezone.utc).isoformat()})
        .eq("seller_id", str(seller_id))
        .eq("bucket", bucket)
        .eq("object_path", object_path)
        .execute()
    )
    return True


async def cleanup_deleted_product_media(
    seller_id: str,
    media_urls,
    *,
    supabase_client: Any | None = None,
    client_factory: Callable[[], Any] = create_server_supabase_client,
) -> int:
    cleanup_failed = 0
    for media_url in dict.fromkeys(str(url) for url in (media_urls or []) if str(url)):
        if not owned_media_url(media_url, seller_id):
            continue
        try:
            await asyncio.to_thread(
                run_with_client_sync,
                _remove_owned_storage_url_sync,
                supabase_client,
                client_factory,
                str(seller_id),
                media_url,
            )
        except Exception as error:
            cleanup_failed += 1
            print(
                "[fastapi_delete_product] media cleanup failed "
                f"error_type={type(error).__name__}",
                flush=True,
            )
    return cleanup_failed
