"""DZ external-brand boundary.

The project still has proven internal NEVO_* compatibility contracts.  This
module deliberately changes only user-facing strings and Telegram deep links at
outbound boundaries, so the brand can become DZ without renaming database RPCs,
environment variables, audit markers, or browser runtime identifiers.
"""

from __future__ import annotations

import re
from typing import Any


DZ_BOT_USERNAME = "dz_app_bot"
DZ_MINI_APP_BASE_URL = f"https://t.me/{DZ_BOT_USERNAME}"

_OLD_MINI_APP_PREFIXES = (
    "https://t.me/nevo_app_bot/nevo",
    "https://t.me/nevo_app_bot",
)
_BRAND_WORD_RE = re.compile(r"(?<![\w])NEVO(?![\w])", re.IGNORECASE)
_NEVŌ_WORD_RE = re.compile(r"(?<![\w])NEVŌ(?![\w])", re.IGNORECASE)


def dz_mini_app_url(start_param: str = "") -> str:
    """Build a Main Mini App link for the new DZ bot."""
    from urllib.parse import quote

    value = str(start_param or "").strip()
    if not value:
        return DZ_MINI_APP_BASE_URL
    return f"{DZ_MINI_APP_BASE_URL}?startapp={quote(value, safe='')}"


def brand_text(value: str) -> str:
    """Translate legacy external branding while preserving NEVO_* identifiers."""
    text = str(value)
    for legacy in _OLD_MINI_APP_PREFIXES:
        text = text.replace(legacy, DZ_MINI_APP_BASE_URL)
    text = _NEVŌ_WORD_RE.sub("DZ", text)
    text = _BRAND_WORD_RE.sub("DZ", text)
    return text


def brand_value(value: Any, *, _depth: int = 0) -> Any:
    """Recursively brand an outbound Telegram payload/model without mutating it."""
    if _depth > 10 or value is None:
        return value
    if isinstance(value, str):
        return brand_text(value)
    if isinstance(value, list):
        return [brand_value(item, _depth=_depth + 1) for item in value]
    if isinstance(value, tuple):
        return tuple(brand_value(item, _depth=_depth + 1) for item in value)
    if isinstance(value, dict):
        return {
            key: brand_value(item, _depth=_depth + 1)
            for key, item in value.items()
        }

    model_copy = getattr(value, "model_copy", None)
    model_fields = getattr(type(value), "model_fields", None)
    if callable(model_copy) and model_fields:
        updates = {}
        for field_name in model_fields:
            try:
                current = getattr(value, field_name)
            except Exception:
                continue
            branded = brand_value(current, _depth=_depth + 1)
            if branded != current:
                updates[field_name] = branded
        return model_copy(update=updates) if updates else value

    return value


async def aiogram_brand_middleware(make_request, bot, method):
    """Aiogram client-session middleware for every outgoing Bot API method."""
    return await make_request(bot, brand_value(method))


def install_aiohttp_telegram_branding() -> None:
    """Brand direct aiohttp calls made by api.py to Telegram Bot API only."""
    import aiohttp

    session_cls = aiohttp.ClientSession
    if getattr(session_cls, "_dz_brand_post_installed", False):
        return

    original_post = session_cls.post

    def branded_post(self, url, *args, **kwargs):
        raw_url = str(url or "")
        if raw_url.startswith("https://api.telegram.org/bot"):
            if "json" in kwargs:
                kwargs["json"] = brand_value(kwargs["json"])
            data = kwargs.get("data")
            if isinstance(data, dict):
                kwargs["data"] = brand_value(data)
        return original_post(self, url, *args, **kwargs)

    session_cls.post = branded_post
    session_cls._dz_brand_post_installed = True
