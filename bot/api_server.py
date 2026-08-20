import asyncio
import os
import re
import urllib.parse

from observability import (
    capture_exception,
    flush_observability,
    init_observability,
    log_event,
    request_observability_middleware,
)


API_RELEASE = os.getenv("SENTRY_RELEASE", "").strip() or "nevo-api@3C.20.8"
init_observability(
    service="nevo-api",
    runtime_role="api",
    release=API_RELEASE,
)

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

import api as api_runtime
from api import (
    ADMIN_CHAT_ID,
    API_VERSION,
    app,
    audit_unavailable_response,
    check_rate_limit,
    parse_and_verify_init_data,
    rate_limit_response,
    supabase,
)
from audit_integrity import install as install_audit_integrity
from buyer_merchandising import (
    build_share_event_compatibility_middleware,
    register_buyer_merchandising,
)
from category_taxonomy import register_category_taxonomy
from control_plane import register_control_plane
from dz_seller_webhook import register_dz_seller_webhook
from merchandising_collections import register_merchandising_collections
from readiness import register_api_readiness
from seller_approval_handoff import install as install_seller_approval_handoff
from seller_entitlement_origin import register_seller_entitlement_origin
from seller_identity_integrity import register_seller_identity_integrity
from seller_trial_lifecycle import register_seller_trial_lifecycle
from seller_workspace import register_seller_workspace
from product_size_validation import product_size_validation_middleware


# Install request-scoped audit tracking before routes receive live requests.
# This wraps api.record_audit_event in-place, so legacy functions defined in
# api.py and newer modules both use the same terminal-outcome boundary.
install_audit_integrity(app, api_module=api_runtime)

# P2.8B replaces only the zero-product `approved` notification presentation.
# The existing /seller-action mutation remains the sole moderation authority.
install_seller_approval_handoff(
    app,
    api_module=api_runtime,
    supabase=supabase,
    parse_and_verify_init_data=parse_and_verify_init_data,
    admin_chat_id=ADMIN_CHAT_ID,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
)

# Register optional marketplace-management routes before aiohttp freezes the
# router during AppRunner.setup(). Business logic stays isolated from api.py.
register_control_plane(app)
register_seller_trial_lifecycle(app)
register_seller_entitlement_origin(
    app,
    supabase=supabase,
    parse_and_verify_init_data=parse_and_verify_init_data,
    admin_chat_id=ADMIN_CHAT_ID,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
    api_version=API_VERSION,
)
register_buyer_merchandising(
    app,
    supabase=supabase,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
    api_version=API_VERSION,
)
register_merchandising_collections(
    app,
    supabase=supabase,
    parse_and_verify_init_data=parse_and_verify_init_data,
    admin_chat_id=ADMIN_CHAT_ID,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
    record_audit_event=api_runtime.record_audit_event,
    audit_unavailable_response=audit_unavailable_response,
    api_version=API_VERSION,
)
register_category_taxonomy(
    app,
    api_module=api_runtime,
    supabase=supabase,
    parse_and_verify_init_data=parse_and_verify_init_data,
    admin_chat_id=ADMIN_CHAT_ID,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
    record_audit_event=api_runtime.record_audit_event,
    audit_unavailable_response=audit_unavailable_response,
    api_version=API_VERSION,
)
register_seller_workspace(app)
register_dz_seller_webhook(app)
register_seller_identity_integrity(
    app,
    supabase=supabase,
    parse_and_verify_init_data=parse_and_verify_init_data,
    admin_chat_id=ADMIN_CHAT_ID,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
    record_audit_event=api_runtime.record_audit_event,
    audit_unavailable_response=audit_unavailable_response,
    api_version=API_VERSION,
)
register_api_readiness(app, supabase=supabase, api_version=API_VERSION)


TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({
    "/public-catalog",
    "/public/home",
    "/public/merchandising",
    "/public/collections",
    "/public/categories",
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


# Keep the existing CORS middleware outermost. Observability runs immediately
# inside it so correlated error responses still receive the established CORS
# policy, while auth and validation remain inner fail-closed gates.
app.middlewares.insert(1, web.middleware(request_observability_middleware))
app.middlewares.append(telegram_only_public_middleware)
app.middlewares.append(build_share_event_compatibility_middleware(
    supabase=supabase,
    parse_and_verify_init_data=parse_and_verify_init_data,
    check_rate_limit=check_rate_limit,
    rate_limit_response=rate_limit_response,
    api_version=API_VERSION,
))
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

        await asyncio.Event().wait()

    finally:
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
