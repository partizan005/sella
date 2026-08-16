"""DZ Seller webhook bridge for the existing API runtime.

Stage P2.3.2 keeps DZ Seller on the already-running Docker DZ API App instead
of requiring a third always-on Timeweb App.  The Marketplace polling runtime
remains isolated and unchanged.

Important rollout properties:
- webhook delivery is opt-in via DZ_SELLER_WEBHOOK_ENABLED;
- the Telegram token is never placed in the webhook URL;
- Telegram's X-Telegram-Bot-Api-Secret-Token is verified by aiogram;
- webhook registration retries in the background and never blocks API startup;
- disabling webhook mode clears Telegram's webhook (when the seller token is
  still configured), allowing a polling rollback without a stuck webhook.
"""

from __future__ import annotations

import asyncio
import os
import re
import urllib.parse

from aiohttp import web
from aiogram import Bot
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application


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
        print("[dz_seller_webhook] DISABLED", flush=True)
        return

    temporary_bot = Bot(token=token)
    try:
        await temporary_bot.delete_webhook(drop_pending_updates=False)
        print("[dz_seller_webhook] DISABLED webhook_cleared=true", flush=True)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(
            "[dz_seller_webhook] DISABLE_CLEAR_FAILED "
            f"type={type(error).__name__}",
            flush=True,
        )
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
            print(
                "[dz_seller_webhook] READY "
                f"path={WEBHOOK_PATH} pending_updates={int(info.pending_update_count or 0)}",
                flush=True,
            )
            return
        except asyncio.CancelledError:
            raise
        except Exception as error:
            app["dz_seller_webhook_ready"] = False
            failure_streak += 1
            delay = WEBHOOK_RETRY_SECONDS[
                min(failure_streak, len(WEBHOOK_RETRY_SECONDS)) - 1
            ]
            print(
                "[dz_seller_webhook] REGISTRATION_RETRY "
                f"type={type(error).__name__} retry_in={delay}s",
                flush=True,
            )
            await asyncio.sleep(delay)


async def _start_webhook_registration(app: web.Application) -> None:
    app["dz_seller_webhook_task"] = asyncio.create_task(_ensure_webhook(app))


async def _stop_webhook_registration(app: web.Application) -> None:
    task = app.get("dz_seller_webhook_task")
    if task is None:
        return
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


def register_dz_seller_webhook(app: web.Application) -> bool:
    """Mount DZ Seller on the existing aiohttp API without starting polling.

    Returns True only when webhook mode was successfully configured and the
    route was mounted. Configuration errors fail closed for Seller while the
    core Marketplace API remains available.
    """

    if not _enabled():
        app.on_startup.append(_clear_disabled_webhook)
        return False

    token = _seller_token()
    if not token:
        print(
            f"[dz_seller_webhook] CONFIG_INVALID missing={SELLER_TOKEN_ENV}",
            flush=True,
        )
        return False

    try:
        webhook_url, webhook_secret = _resolve_webhook_config()
    except ValueError as error:
        print(
            f"[dz_seller_webhook] CONFIG_INVALID type={type(error).__name__}",
            flush=True,
        )
        # If a previous deployment had a valid webhook, do not leave Telegram
        # posting to a route that this deployment refused to mount.
        app.on_startup.append(_clear_disabled_webhook)
        return False

    # Import lazily only when webhook mode is explicitly enabled. Importing
    # dz_seller_bot creates its Bot/Dispatcher objects, but its polling main()
    # is guarded by __name__ == '__main__' and therefore does not run here.
    import dz_seller_bot as seller_runtime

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
    app.on_startup.append(_start_webhook_registration)
    app.on_cleanup.append(_stop_webhook_registration)

    print(
        f"[dz_seller_webhook] ENABLED path={WEBHOOK_PATH}",
        flush=True,
    )
    return True
