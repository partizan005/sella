"""Telegram-only boundary for NEVO buyer surfaces.

Stage 16.2F keeps the Vercel document public only as a bootstrap shell. Buyer
marketplace data is returned by the trusted backend only when Telegram initData
has a valid bot signature. Legacy public share URLs redirect into the Telegram
Mini App and no longer serialize product/shop data to a normal browser.
"""

from __future__ import annotations

import re
import urllib.parse

from aiohttp import web

import api


TELEGRAM_ONLY_VERSION = "16.2F.0"
BOT_USERNAME = "nevo_app_bot"
MINI_APP_SHORT_NAME = "nevo"
TELEGRAM_ONLY_DATA_PATHS = frozenset({"/public-catalog", "/public/home"})


def _telegram_launch_url(start_param: str = "") -> str:
    base = f"https://t.me/{BOT_USERNAME}/{MINI_APP_SHORT_NAME}"
    value = str(start_param or "").strip()
    if not value:
        return base
    return f"{base}?startapp={urllib.parse.quote(value, safe='')}"


def _redirect_start_param(path: str) -> str | None:
    raw = str(path or "")
    product_prefix = "/share/product/"
    shop_prefix = "/share/shop/"

    if raw.startswith(product_prefix):
        value = urllib.parse.unquote(raw[len(product_prefix):]).strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{1,120}", value):
            return f"product_{value}"
        return ""

    if raw.startswith(shop_prefix):
        value = urllib.parse.unquote(raw[len(shop_prefix):]).strip().lower()
        if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", value):
            return f"shop_{value}"
        return ""

    return None


@web.middleware
async def telegram_only_middleware(request: web.Request, handler):
    # CORS preflight contains no Telegram session by design.
    if request.method == "OPTIONS":
        return await handler(request)

    start_param = _redirect_start_param(request.path)
    if start_param is not None:
        raise web.HTTPFound(location=_telegram_launch_url(start_param))

    if request.path in TELEGRAM_ONLY_DATA_PATHS:
        init_data = request.headers.get("X-Telegram-Init-Data", "")
        telegram_id, auth_error = api.parse_and_verify_init_data(init_data)
        if auth_error:
            return web.json_response(
                {
                    "ok": False,
                    "error": "Open NEVO in Telegram",
                    "code": "TELEGRAM_SESSION_REQUIRED",
                    "api_version": api.API_VERSION,
                    "telegram_only_version": TELEGRAM_ONLY_VERSION,
                },
                status=403,
            )
        request["verified_telegram_id"] = str(telegram_id)

    return await handler(request)


def register_telegram_only(app: web.Application) -> None:
    """Install the Telegram-only boundary before AppRunner freezes the app."""
    if telegram_only_middleware not in app.middlewares:
        app.middlewares.append(telegram_only_middleware)
