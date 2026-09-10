import asyncio
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

from observability import (
    capture_exception,
    flush_observability,
    init_observability,
    log_event,
    request_observability_middleware,
)


API_RELEASE = os.getenv("SENTRY_RELEASE", "").strip() or "dz-api@3C.20.8"
init_observability(
    service="dz-api",
    runtime_role="api",
    release=API_RELEASE,
)

import aiohttp
from aiohttp import web

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dz_brand import DZ_BOT_USERNAME, dz_mini_app_url
from legacy_brand_bridge import install_aiohttp_telegram_branding

# api.py sends marketplace notifications directly through Telegram Bot API.
# Install the temporary legacy outbound-brand bridge before importing it.
install_aiohttp_telegram_branding()

from api import API_VERSION, app, parse_and_verify_init_data, supabase
from aiohttp_catalog_merchandising import enrich_public_catalog_payload_sync
from control_plane import register_control_plane
from dz_seller_webhook import register_dz_seller_webhook
from platega_reconciliation import run_platega_reconciliation_loop
from platega_webhook import register_platega_webhook
from readiness import register_api_readiness
from seller_workspace import register_seller_workspace
from product_size_validation import product_size_validation_middleware


# Register optional marketplace-management routes before aiohttp freezes the
# router during AppRunner.setup(). Business logic stays isolated from api.py.
register_control_plane(app)
register_seller_workspace(app)
register_dz_seller_webhook(app)
register_platega_webhook(app, supabase=supabase)
register_api_readiness(app, supabase=supabase, api_version=API_VERSION)


TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({
    "/public-catalog",
    "/public/home",
})

# P3.6: these legacy Mini App seller-subscription endpoints are permanently
# retired. Keep HTTP tombstones for cached clients, but never let requests enter
# the old recurring/yearly engine that remains only as source-cleanup debt.
LEGACY_SUBSCRIPTION_PATHS = frozenset({
    "/subscription-invoice",
    "/subscription-status",
    "/subscription-renewal",
})
SELLER_BOT_URL = "https://t.me/dz_seller_bot"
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
    """Fail closed for protected marketplace and retired payment paths."""
    if request.method == "OPTIONS":
        return await handler(request)

    # P3.6 canonical seller checkout/status lives in @dz_seller_bot and uses
    # server-authoritative one-time Telegram Stars invoices. Cached Mini App
    # clients may still call these URLs, so return a permanent fail-closed
    # tombstone instead of executing the retired storage/RPC implementation.
    if request.path in LEGACY_SUBSCRIPTION_PATHS:
        log_event(
            "legacy_subscription_api.blocked",
            level="warning",
            component="telegram_stars",
            path=request.path,
        )
        return web.json_response(
            {
                "ok": False,
                "error": (
                    "Тарифы, оплата и статус подписки продавца перенесены "
                    "в @dz_seller_bot. Каждый период оформляется заново "
                    "через Telegram Stars."
                ),
                "code": "SELLER_SUBSCRIPTION_MOVED_TO_DZ_SELLER",
                "seller_bot_url": SELLER_BOT_URL,
                "recurring": False,
                "api_version": API_VERSION,
            },
            status=410,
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

    request["dz_telegram_id"] = str(telegram_id)
    return await handler(request)


@web.middleware
async def public_catalog_merchandising_middleware(request, handler):
    """Keep the legacy rollback catalog aligned with the FastAPI safe payload."""
    response = await handler(request)
    if request.path != "/public-catalog" or response.status != 200:
        return response
    body = getattr(response, "body", None)
    if not body:
        return response
    try:
        payload = json.loads(body.decode(response.charset or "utf-8"))
        if not isinstance(payload, dict):
            return response
        enrich_public_catalog_payload_sync(supabase, payload)
    except Exception as error:
        log_event(
            "public_catalog.merchandising_fallback",
            level="warning",
            error_type=type(error).__name__,
        )
        return response

    headers = dict(response.headers)
    headers.pop("Content-Length", None)
    headers.pop("Content-Type", None)
    return web.json_response(payload, status=response.status, headers=headers)


# Keep the existing CORS middleware outermost. Observability runs immediately
# inside it so correlated error responses still receive the established CORS
# policy. Telegram auth runs before the rollback-only merchandising adapter.
app.middlewares.insert(1, web.middleware(request_observability_middleware))
app.middlewares.append(telegram_only_public_middleware)
app.middlewares.append(public_catalog_merchandising_middleware)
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

            log_event(
                "api.self_liveness.passed",
                status=response.status,
                path="/health/live",
            )


async def run_api() -> None:
    port = resolve_port()

    log_event(
        "api.starting",
        host="0.0.0.0",
        port=port,
        build=API_VERSION,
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
    reconciliation_task = None

    try:
        await site.start()

        log_event(
            "api.http_bound",
            host="0.0.0.0",
            port=port,
            build=API_VERSION,
        )

        await verify_local_liveness(port)

        log_event("api.timeweb_ready", ready=True)

        # Callbacks are the primary Platega completion path. Reconciliation is
        # started only after the API is healthy and repairs missed callbacks by
        # asking Platega for authoritative status before touching the ledger.
        reconciliation_task = asyncio.create_task(
            run_platega_reconciliation_loop(supabase)
        )
        log_event("payments.platega.reconciliation.started")

        await asyncio.Event().wait()

    finally:
        if reconciliation_task is not None:
            reconciliation_task.cancel()
            await asyncio.gather(reconciliation_task, return_exceptions=True)
        log_event("api.stopping")
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(run_api())
    except Exception as error:
        log_event(
            "api.fatal",
            level="critical",
            error_type=type(error).__name__,
        )
        capture_exception(error, event="api.fatal")
        raise
    finally:
        flush_observability()
