import asyncio
import os
import re
import urllib.parse

import aiohttp
from aiohttp import web

from dz_brand import (
    DZ_BOT_USERNAME,
    dz_mini_app_url,
    install_aiohttp_telegram_branding,
)

# api.py sends some notifications and invoice requests directly through
# Telegram Bot API. Install the external-brand boundary before importing it.
install_aiohttp_telegram_branding()

from api import API_VERSION, app, parse_and_verify_init_data
from control_plane import register_control_plane
from dz_seller_webhook import register_dz_seller_webhook
from seller_workspace import register_seller_workspace
from product_size_validation import product_size_validation_middleware


# Register optional marketplace-management routes before aiohttp freezes the
# router during AppRunner.setup(). Business logic stays isolated from api.py.
register_control_plane(app)
register_seller_workspace(app)
register_dz_seller_webhook(app)


TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({
    "/public-catalog",
    "/public/home",
})
LEGACY_SUBSCRIPTION_CHECKOUT_PATHS = frozenset({
    "/subscription-invoice",
})
TELEGRAM_BOT_USERNAME = DZ_BOT_USERNAME


def _telegram_mini_app_url(start_param: str = "") -> str:
    return dz_mini_app_url(start_param)


def _share_redirect_start_param(path: str):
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
async def telegram_only_public_middleware(request, handler):
    """Fail closed for protected marketplace and pre-launch checkout paths."""
    if request.method == "OPTIONS":
        return await handler(request)

    # Stage 16 Payment Core: old XTR prices remain in legacy code only for
    # compatibility/history. Never let a client create a fresh invoice from
    # that route until server-authoritative XTR pricing is launched.
    if request.path in LEGACY_SUBSCRIPTION_CHECKOUT_PATHS:
        return web.json_response(
            {
                "ok": False,
                "error": "Оплата подписки временно недоступна. Тарифы готовятся к запуску.",
                "code": "SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED",
                "api_version": API_VERSION,
            },
            status=503,
        )

    share_start_param = _share_redirect_start_param(request.path)
    if share_start_param is not None:
        raise web.HTTPFound(location=_telegram_mini_app_url(share_start_param))

    if request.path not in TELEGRAM_ONLY_PUBLIC_PATHS:
        return await handler(request)

    init_data = request.headers.get("X-Telegram-Init-Data", "").strip()
    telegram_id, auth_error = parse_and_verify_init_data(init_data)
    if auth_error or not telegram_id:
        return web.json_response(
            {
                "ok": False,
                "error": "Open DZ inside Telegram",
                "code": "TELEGRAM_ONLY",
                "api_version": API_VERSION,
            },
            status=403,
        )

    # Internal request key is intentionally left unchanged for compatibility.
    request["nevo_telegram_id"] = str(telegram_id)
    return await handler(request)


# Keep the existing CORS middleware outermost; this inner gate executes before
# the protected handler and the CORS layer still decorates its response.
app.middlewares.append(telegram_only_public_middleware)
app.middlewares.append(product_size_validation_middleware)


def resolve_port() -> int:
    raw = os.getenv("PORT", "8080").strip()

    try:
        port = int(raw)
    except ValueError as error:
        raise RuntimeError(
            f"PORT must be an integer, got {raw!r}"
        ) from error

    if not 1 <= port <= 65535:
        raise RuntimeError(f"PORT out of range: {port}")

    return port


async def verify_local_liveness(port: int) -> None:
    url = f"http://127.0.0.1:{port}/health/live"
    timeout = aiohttp.ClientTimeout(total=5)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as response:
            body = await response.text()

            if response.status != 200:
                raise RuntimeError(
                    f"local liveness returned HTTP {response.status}: {body}"
                )

            print(
                f"[api_startup] SELF_HEALTH_OK "
                f"status={response.status} body={body}",
                flush=True,
            )


async def run_api() -> None:
    port = resolve_port()

    print(
        f"[api_startup] ROLE=api host=0.0.0.0 "
        f"port={port} build={API_VERSION}",
        flush=True,
    )

    runner = web.AppRunner(
        app,
        access_log=None,
    )

    await runner.setup()

    site = web.TCPSite(
        runner,
        host="0.0.0.0",
        port=port,
    )

    try:
        await site.start()

        print(
            f"[api_startup] HTTP_BIND_OK "
            f"0.0.0.0:{port} build={API_VERSION}",
            flush=True,
        )

        await verify_local_liveness(port)

        print(
            "[api_startup] TIMEWEB_READY",
            flush=True,
        )

        await asyncio.Event().wait()

    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(run_api())