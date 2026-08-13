"""Launch the proven bot runtime with DZ external-brand middleware installed."""

from __future__ import annotations

import asyncio
import traceback

import bot as bot_runtime
from dz_brand import aiogram_brand_middleware
from dz_payment_readiness import install as install_payment_readiness


def install_brand_middleware() -> None:
    session = bot_runtime.bot.session
    if getattr(session, "_dz_brand_middleware_installed", False):
        return
    session.middleware(aiogram_brand_middleware)
    session._dz_brand_middleware_installed = True


if __name__ == "__main__":
    install_brand_middleware()
    install_payment_readiness(bot_runtime)
    try:
        asyncio.run(bot_runtime.main())
    except Exception as error:
        print(f"FATAL ERROR: {error}", flush=True)
        traceback.print_exc()
        raise
