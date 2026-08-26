"""DZ Seller webhook bridge for the existing API runtime.

Stage P2.3.2 keeps DZ Seller on the already-running Docker DZ API App instead
of requiring a third always-on Timeweb App. The Marketplace polling runtime
remains isolated and unchanged.

P3.6C keeps Telegram Stars as the canonical in-Telegram checkout and restores
Platega as an optional external RUB checkout on the same provider-neutral
subscription ledger. Both providers remain server-authoritative and isolated
from browser/frontend credentials.
"""

from __future__ import annotations

import asyncio
import os
import re
import urllib.parse

from aiohttp import web
from aiogram import Bot
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from dz_seller_payment_checkout import (
    PaymentCheckoutConfigurationError,
    install_payment_checkout,
)
from dz_seller_payment_selector import install_payment_selector
from dz_seller_stars_checkout import install_stars_checkout
from observability import capture_exception, log_event


WEBHOOK_PATH = "/telegram/dz-seller/webhook"
WEBHOOK_ENABLED_ENV = "DZ_SELLER_WEBHOOK_ENABLED"
WEBHOOK_BASE_URL_ENV = "DZ_SELLER_WEBHOOK_BASE_URL"
WEBHOOK_SECRET_ENV = "DZ_SELLER_WEBHOOK_SECRET"
SELLER_TOKEN_ENV = "DZ_SELLER_BOT_TOKEN"
WEBHOOK_RETRY_SECONDS = (5, 10, 30, 60, 120, 300)
_SECRET_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,256}$")


def _enabled() -> bool:
    return os.getenv(WEBHOOK_ENABLED_ENV, "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _seller_token() -> str:
    return os.getenv(SELLER_TOKEN_ENV, "").strip()


def _normalize_base_url(raw: str) -> str:
    value = str(raw or "").strip().rstrip("/")
    parsed = urllib.parse.urlparse(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("DZ Seller webhook base URL must be a clean HTTPS origin")
    normalized_path = parsed.path.rstrip("/")
    return urllib.parse.urlunparse(
        (parsed.scheme, parsed.netloc, normalized_path, "", "", "")
    )


def _resolve_webhook_config() -> tuple[str, str]:
    secret = os.getenv(WEBHOOK_SECRET_ENV, "").strip()
    if not _SECRET_PATTERN.fullmatch(secret):
        raise ValueError(
            "DZ_SELLER_WEBHOOK_SECRET must be 16-256 chars using A-Z, a-z, 0-9, _ or -"
        )

    base_url = _normalize_base_url(os.getenv(WEBHOOK_BASE_URL_ENV, ""))
    return f"{base_url}{WEBHOOK_PATH}", secret


async def _clear_disabled_webhook(app: web.Application) -> None:
    token = _seller_token()
    if not token:
        log_event("seller_webhook.disabled", webhook_enabled=False)
        return

    temporary_bot = Bot(token=token)
    try:
        await temporary_bot.delete_webhook(drop_pending_updates=False)
        app["dz_seller_webhook_status"] = "disabled"
        log_event("seller_webhook.disabled_and_cleared", webhook_enabled=False)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        log_event(
            "seller_webhook.disable_clear_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(error, event="seller_webhook.disable_clear_failed")
    finally:
        await temporary_bot.session.close()


async def _ensure_webhook(app: web.Application) -> None:
    seller_runtime = app["dz_seller_runtime"]
    bot = seller_runtime.bot
    dispatcher = seller_runtime.dp
    webhook_url = app["dz_seller_webhook_url"]
    webhook_secret = app["dz_seller_webhook_secret"]

    failure_streak = 0
    while True:
        try:
            await seller_runtime.configure_bot()
            await bot.set_webhook(
                webhook_url,
                secret_token=webhook_secret,
                allowed_updates=dispatcher.resolve_used_update_types(),
                drop_pending_updates=False,
            )
            info = await bot.get_webhook_info()
            if str(info.url or "").rstrip("/") != webhook_url.rstrip("/"):
                raise RuntimeError("Telegram webhook URL verification mismatch")

            app["dz_seller_webhook_ready"] = True
            app["dz_seller_webhook_status"] = "ready"
            log_event(
                "seller_webhook.ready",
                path=WEBHOOK_PATH,
                ready=True,
                pending_updates=int(info.pending_update_count or 0),
            )
            return
        except asyncio.CancelledError:
            raise
        except Exception as error:
            app["dz_seller_webhook_ready"] = False
            app["dz_seller_webhook_status"] = "registration_retry"
            failure_streak += 1
            delay = WEBHOOK_RETRY_SECONDS[
                min(failure_streak, len(WEBHOOK_RETRY_SECONDS)) - 1
            ]
            log_event(
                "seller_webhook.registration_retry",
                level="error",
                error_type=type(error).__name__,
                failure_streak=failure_streak,
                retry_in_seconds=delay,
            )
            if failure_streak in {1, 4, 10}:
                capture_exception(
                    error,
                    event="seller_webhook.registration_retry",
                    failure_streak=failure_streak,
                    retry_in_seconds=delay,
                )
            await asyncio.sleep(delay)


async def _start_webhook_registration(app: web.Application) -> None:
    app["dz_seller_webhook_status"] = "registering"
    app["dz_seller_webhook_task"] = asyncio.create_task(_ensure_webhook(app))


async def _stop_webhook_registration(app: web.Application) -> None:
    task = app.get("dz_seller_webhook_task")
    if task is None:
        return
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    app["dz_seller_webhook_ready"] = False
    app["dz_seller_webhook_status"] = "stopped"


def register_dz_seller_webhook(app: web.Application) -> bool:
    """Mount DZ Seller on the existing aiohttp API without starting polling."""

    enabled = _enabled()
    app["dz_seller_webhook_enabled"] = enabled
    app["dz_seller_webhook_configured"] = False
    app["dz_seller_webhook_ready"] = False
    app["dz_seller_webhook_status"] = "disabled" if not enabled else "configuring"

    # Existing readiness keys remain the canonical Stars readiness contract.
    app["dz_seller_payment_checkout_enabled"] = False
    app["dz_seller_payment_checkout_status"] = "disabled"

    # Platega is a separate optional external checkout. Its state is exposed
    # independently so a provider outage cannot silently masquerade as Stars.
    app["dz_seller_platega_checkout_enabled"] = False
    app["dz_seller_platega_checkout_status"] = "disabled"

    if not enabled:
        app.on_startup.append(_clear_disabled_webhook)
        return False

    token = _seller_token()
    if not token:
        app["dz_seller_webhook_status"] = "config_invalid"
        log_event(
            "seller_webhook.config_invalid",
            level="error",
            reason_code="missing_token",
            token_env_name=SELLER_TOKEN_ENV,
        )
        return False

    try:
        webhook_url, webhook_secret = _resolve_webhook_config()
    except ValueError as error:
        app["dz_seller_webhook_status"] = "config_invalid"
        log_event(
            "seller_webhook.config_invalid",
            level="error",
            error_type=type(error).__name__,
            reason_code="invalid_webhook_configuration",
        )
        app.on_startup.append(_clear_disabled_webhook)
        return False

    import dz_seller_bot as seller_runtime

    # Register Platega before Stars. aiogram executes outer middlewares in
    # registration order, so server-owned dzs_provider_* callbacks are consumed
    # by Platega before the Stars compatibility fallback can see them.
    platega_enabled = False
    try:
        platega_enabled = bool(
            install_payment_checkout(seller_runtime=seller_runtime)
        )
        app["dz_seller_platega_checkout_enabled"] = platega_enabled
        app["dz_seller_platega_checkout_status"] = (
            "ready" if platega_enabled else "disabled"
        )
    except PaymentCheckoutConfigurationError as error:
        app["dz_seller_platega_checkout_status"] = "config_invalid"
        log_event(
            "dz_seller.platega.checkout_config_invalid",
            level="error",
            error_type=type(error).__name__,
        )
    except Exception as error:
        app["dz_seller_platega_checkout_status"] = "error"
        log_event(
            "dz_seller.platega.checkout_install_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(
            error,
            event="dz_seller.platega.checkout_install_failed",
        )

    try:
        install_payment_selector(
            seller_runtime=seller_runtime,
            platega_enabled=platega_enabled,
        )
    except Exception as error:
        log_event(
            "dz_seller.payment.selector_install_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(
            error,
            event="dz_seller.payment.selector_install_failed",
        )
        # Fail closed: without the provider selector, do not advertise Platega.
        app["dz_seller_platega_checkout_enabled"] = False
        app["dz_seller_platega_checkout_status"] = "selector_error"
        platega_enabled = False

    try:
        stars_enabled = install_stars_checkout(seller_runtime=seller_runtime)
        app["dz_seller_payment_checkout_enabled"] = bool(stars_enabled)
        app["dz_seller_payment_checkout_status"] = (
            "ready" if stars_enabled else "disabled"
        )
    except Exception as error:
        app["dz_seller_payment_checkout_enabled"] = False
        app["dz_seller_payment_checkout_status"] = "error"
        log_event(
            "dz_seller.stars.checkout_install_failed",
            level="error",
            error_type=type(error).__name__,
        )
        capture_exception(
            error,
            event="dz_seller.stars.checkout_install_failed",
        )

    handler = SimpleRequestHandler(
        dispatcher=seller_runtime.dp,
        bot=seller_runtime.bot,
        handle_in_background=True,
        secret_token=webhook_secret,
    )
    handler.register(app, path=WEBHOOK_PATH)
    setup_application(app, seller_runtime.dp, bot=seller_runtime.bot)

    app["dz_seller_runtime"] = seller_runtime
    app["dz_seller_webhook_url"] = webhook_url
    app["dz_seller_webhook_secret"] = webhook_secret
    app["dz_seller_webhook_ready"] = False
    app["dz_seller_webhook_configured"] = True
    app["dz_seller_webhook_status"] = "configured"
    app.on_startup.append(_start_webhook_registration)
    app.on_cleanup.append(_stop_webhook_registration)

    log_event(
        "seller_webhook.enabled",
        path=WEBHOOK_PATH,
        webhook_enabled=True,
        payment_provider="telegram_stars",
        external_payment_provider="platega",
        payment_checkout_enabled=bool(
            app.get("dz_seller_payment_checkout_enabled", False)
        ),
        platega_checkout_enabled=bool(
            app.get("dz_seller_platega_checkout_enabled", False)
        ),
    )
    return True
