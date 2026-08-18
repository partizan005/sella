"""Translate opaque seller contact deep links inside the trusted DZ bot runtime."""

from __future__ import annotations

import re

from aiogram import BaseMiddleware
from aiogram.types import Message

from seller_identity import parse_bot_contact_token


_START_CONTACT_RE = re.compile(
    r"^/start(?:@[A-Za-z0-9_]+)?\s+contactv1_([A-Za-z0-9_-]{1,48})\s*$"
)


class OpaqueSellerContactMiddleware(BaseMiddleware):
    def __init__(self, runtime):
        self.runtime = runtime

    async def __call__(self, handler, event, data):
        if not isinstance(event, Message):
            return await handler(event, data)

        match = _START_CONTACT_RE.fullmatch(str(event.text or "").strip())
        if not match:
            return await handler(event, data)

        try:
            seller_id = parse_bot_contact_token(match.group(1))
        except ValueError:
            await event.answer("❌ Продавец не найден или ссылка устарела.")
            return None

        try:
            result = (
                self.runtime.supabase.table("sellers")
                .select("telegram_id,status,active")
                .eq("id", seller_id)
                .limit(1)
                .execute()
            )
            seller = result.data[0] if result.data else None
        except Exception as error:
            print(
                f"[seller_identity] bot route lookup failed: {type(error).__name__}",
                flush=True,
            )
            await event.answer("Не удалось открыть связь с продавцом. Попробуйте позже.")
            return None

        if (
            not seller
            or seller.get("active") is not True
            or str(seller.get("status") or "") != "active"
        ):
            await event.answer("❌ Продавец сейчас недоступен.")
            return None

        seller_telegram_id = str(seller.get("telegram_id") or "").strip()
        if not re.fullmatch(r"[1-9][0-9]{4,19}", seller_telegram_id):
            await event.answer("❌ Продавец сейчас недоступен.")
            return None

        # Existing contact relay logic remains canonical. The raw Telegram ID
        # exists only inside this trusted process and is never sent to browser.
        transformed = event.model_copy(
            update={"text": f"/start contact_{seller_telegram_id}"}
        )
        return await handler(transformed, data)


def install(runtime) -> None:
    if getattr(runtime.dp, "_dz_opaque_seller_contact_installed", False):
        return
    runtime.dp.message.outer_middleware(OpaqueSellerContactMiddleware(runtime))
    runtime.dp._dz_opaque_seller_contact_installed = True
