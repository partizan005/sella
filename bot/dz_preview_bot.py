from __future__ import annotations

from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, WebAppInfo

try:
    from .dz_preview_gate import (
        PreviewGateError,
        extract_preview_url_from_command,
        is_preview_command_authorized,
        validate_preview_share_url,
    )
except ImportError:
    from dz_preview_gate import (
        PreviewGateError,
        extract_preview_url_from_command,
        is_preview_command_authorized,
        validate_preview_share_url,
    )


_INSTALL_MARKER = "_dz_preview_gate_installed"


def _log_handler_failure(runtime, error: Exception) -> None:
    logger = getattr(runtime, "log_event", None)
    if not callable(logger):
        return
    try:
        logger(
            "dz_preview.handler_failed",
            level="warning",
            error_type=type(error).__name__,
        )
    except Exception:
        pass


def create_preview_handler(runtime):
    async def handle_preview(message):
        chat = getattr(message, "chat", None)
        actor = getattr(message, "from_user", None)
        raw_chat_type = getattr(chat, "type", "")
        chat_type = getattr(raw_chat_type, "value", raw_chat_type)
        is_forwarded = (
            getattr(message, "forward_origin", None) is not None
            or getattr(message, "forward_date", None) is not None
        )

        if not is_preview_command_authorized(
            actor_id=getattr(actor, "id", None),
            chat_id=getattr(chat, "id", None),
            chat_type=chat_type,
            is_forwarded=is_forwarded,
            admin_chat_id=runtime.ADMIN_CHAT_ID,
        ):
            await message.answer("Недоступно.")
            return

        raw_url = extract_preview_url_from_command(getattr(message, "text", "") or "")
        if not raw_url:
            await message.answer("Использование: /preview <Vercel Share URL>")
            return

        try:
            preview_url = validate_preview_share_url(raw_url)
        except PreviewGateError:
            await message.answer("Недопустимая DZ Preview ссылка.")
            return

        try:
            await message.delete()
        except Exception:
            pass

        button = runtime.nevo_button(
            text="DZ Preview",
            emoji_key="open",
            style="primary",
            web_app=WebAppInfo(url=preview_url),
        )
        await message.answer(
            "DZ Preview готов.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button]]),
        )

    async def preview_command(message):
        try:
            await handle_preview(message)
        except Exception as error:
            _log_handler_failure(runtime, error)

    preview_command.__name__ = "dz_preview_command"
    return preview_command


def install(runtime):
    dispatcher = runtime.dp
    if getattr(dispatcher, _INSTALL_MARKER, False):
        return None

    observer = dispatcher.message
    handlers = getattr(observer, "handlers", None)
    if not isinstance(handlers, list):
        raise RuntimeError("DZ Preview requires aiogram message handler ordering")

    before_count = len(handlers)
    handler = create_preview_handler(runtime)
    observer.register(handler, Command("preview"))
    if len(handlers) != before_count + 1:
        raise RuntimeError("DZ Preview handler registration contract changed")

    preview_handler = handlers.pop()
    handlers.insert(0, preview_handler)
    setattr(dispatcher, _INSTALL_MARKER, True)
    return handler
