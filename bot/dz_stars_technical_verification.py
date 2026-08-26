"""Compatibility bootstrap for the production Telegram Stars checkout.

The old owner-only 1-XTR smoke flow is gone. DZ Seller still imports this module
for backward compatibility, so the existing install call now installs the P3.6
Stars checkout and the required /paysupport entry point. No legacy invoice or
legacy payment RPC is registered.
"""

from __future__ import annotations

import sys
from typing import Any

from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from dz_seller_stars_checkout import install_stars_checkout


async def _payment_support_entry(message: Message) -> None:
    await message.answer(
        "<b>Поддержка по оплате DZ Seller</b>\n\n"
        "Если вопрос связан с Telegram Stars, тарифом, активацией доступа или "
        "возвратом, напишите оператору DZ. Не отправляйте пароли, коды "
        "подтверждения и платёжные секреты.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Написать в поддержку", callback_data="dzs_support_write")],
            [InlineKeyboardButton(text="Моя подписка", callback_data="dzs_subscription")],
        ]),
    )


def install_technical_verification(
    *,
    dp: Any,
    bot: Any,
    supabase: Any,
    seller_lookup: Any,
) -> bool:
    """Install canonical Stars checkout through the existing bootstrap hook."""

    seller_runtime = sys.modules.get("dz_seller_bot")
    if seller_runtime is None:
        return False
    if getattr(seller_runtime, "dp", None) is not dp:
        return False
    if getattr(seller_runtime, "bot", None) is not bot:
        return False
    if getattr(seller_runtime, "supabase", None) is not supabase:
        return False
    if getattr(seller_runtime, "seller_for_telegram_id", None) is not seller_lookup:
        return False

    if not getattr(dp, "_dz_paysupport_installed", False):
        dp.message.register(_payment_support_entry, Command("paysupport"))
        dp._dz_paysupport_installed = True

    return install_stars_checkout(seller_runtime=seller_runtime)
