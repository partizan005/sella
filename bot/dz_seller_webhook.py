"""DZ Seller webhook bridge for the existing aiohttp API runtime.

During the FastAPI migration this module remains the production transport. The
framework-neutral webhook configuration and seller payment middleware wiring
live in ``dz_seller_webhook_core.py`` so aiohttp and FastAPI cannot drift on
payment-provider installation order or readiness semantics.
"""

from __future__ import annotations

import asyncio

from aiohttp import web
from aiogram import Bot
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from dz_seller_webhook_core import (
    SELLER_TOKEN_ENV,
    WEBHOOK_PATH,
    WEBHOOK_RETRY_SECONDS,
    install_seller_runtime,
    normalize_base_url,
    resolve_webhook_config,
    seller_token,
    webhook_enabled,
)
from observability import capture_exception, log_event


# Keep legacy helper names stable while moving their authority to the shared core.
_enabled = webhook_enabled
_seller_token = seller_token
_normalize_base_url = normalize_base_url
_resolve_webhook_config = resolve_webhook_config


async def _clear_disabled_webhook(app: web.Application) -> None:
    token = seller_token()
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

    enabled = webhook_enabled()
    app["dz_seller_webhook_enabled"] = enabled
    app["dz_seller_webhook_configured"] = False
    app["dz_seller_webhook_ready"] = False
    app["dz_seller_webhook_status"] = "disabled" if not enabled else "configuring"

    app["dz_seller_payment_checkout_enabled"] = False
    app["dz_seller_payment_checkout_status"] = "disabled"
    app["dz_seller_platega_checkout_enabled"] = False
    app["dz_seller_platega_checkout_status"] = "disabled"

    if not enabled:
        app.on_startup.append(_clear_disabled_webhook)
        return False

    token = seller_token()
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
        webhook_url, webhook_secret = resolve_webhook_config()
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

    bundle = install_seller_runtime()
    seller_runtime = bundle.seller_runtime

    app["dz_seller_platega_checkout_enabled"] = bundle.platega_enabled
    app["dz_seller_platega_checkout_status"] = bundle.platega_status
    app["dz_seller_payment_checkout_enabled"] = bundle.stars_enabled
    app["dz_seller_payment_checkout_status"] = bundle.stars_status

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
