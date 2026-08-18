"""Launch the proven bot runtime with DZ external-brand middleware installed."""

from __future__ import annotations

import asyncio
import os

from observability import (
    capture_exception,
    flush_observability,
    init_observability,
    log_event,
)


init_observability(
    service="dz-marketplace-bot",
    runtime_role="telegram-polling",
    release=os.getenv("SENTRY_RELEASE", "").strip() or "dz-marketplace@stage17.8",
)

import bot as bot_runtime
from dz_brand import aiogram_brand_middleware
from dz_control_plane_integrity import install as install_control_plane_integrity
from dz_payment_readiness import install as install_payment_readiness
from seller_identity_bot_route import install as install_seller_identity_route


def install_brand_middleware() -> None:
    session = bot_runtime.bot.session
    if getattr(session, "_dz_brand_middleware_installed", False):
        return
    session.middleware(aiogram_brand_middleware)
    session._dz_brand_middleware_installed = True


if __name__ == "__main__":
    install_brand_middleware()
    install_seller_identity_route(bot_runtime)
    install_control_plane_integrity(bot_runtime)
    install_payment_readiness(bot_runtime)
    try:
        asyncio.run(bot_runtime.main())
    except Exception as error:
        log_event(
            "marketplace_bot.fatal",
            level="critical",
            error_type=type(error).__name__,
        )
        capture_exception(error, event="marketplace_bot.fatal")
        raise
    finally:
        flush_observability()
