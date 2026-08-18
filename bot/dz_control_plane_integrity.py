"""Canonical DZ moderation authority boundary.

Legacy `/approve_<telegram_id>` and `/reject_<telegram_id>` handlers remain in
`bot.py` only as historical compatibility code. This outer middleware intercepts
those commands before the legacy handlers can mutate Supabase and directs the
platform owner to the embedded Control Plane instead.
"""

from __future__ import annotations

from aiogram import BaseMiddleware
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo


LEGACY_MODERATION_PREFIXES = ("/approve_", "/reject_")


class _LegacyModerationMiddleware(BaseMiddleware):
    def __init__(self, *, admin_chat_id: int, control_plane_url: str):
        self.admin_chat_id = int(admin_chat_id)
        self.control_plane_url = str(control_plane_url)

    async def __call__(self, handler, event, data):
        if not isinstance(event, Message):
            return await handler(event, data)

        text = str(event.text or "").strip()
        command = text.split(maxsplit=1)[0].split("@", 1)[0].lower() if text else ""
        if not command.startswith(LEGACY_MODERATION_PREFIXES):
            return await handler(event, data)

        sender_id = getattr(getattr(event, "from_user", None), "id", None)
        if sender_id != self.admin_chat_id:
            return None

        await event.answer(
            "Модерация продавцов выполняется во встроенном Центре управления DZ.\n\n"
            "Legacy-команды /approve_… и /reject_… больше не изменяют данные.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="Открыть Центр управления",
                    web_app=WebAppInfo(url=self.control_plane_url),
                )]
            ]),
        )
        return None


def install(runtime) -> None:
    """Install once before marketplace polling starts."""
    if getattr(runtime.dp, "_dz_control_plane_integrity_installed", False):
        return

    runtime.dp.message.outer_middleware(_LegacyModerationMiddleware(
        admin_chat_id=runtime.ADMIN_CHAT_ID,
        control_plane_url=runtime.SUPERADMIN_WEBAPP_URL,
    ))
    runtime.dp._dz_control_plane_integrity_installed = True
