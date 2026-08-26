#!/usr/bin/env python3
"""Static topology gate after P3.6 Seller payment cutover."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def py(path: str) -> str:
    text = read(path)
    ast.parse(text, filename=path)
    return text


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    seller_webhook = py("bot/dz_seller_webhook.py")
    seller_runtime = py("bot/dz_seller_bot.py")
    stars = py("bot/dz_seller_stars_checkout.py")
    api_server = py("bot/api_server.py")
    readiness = py("bot/readiness.py")
    bot_service = py("bot/bot_service.py")

    retired = (
        ROOT / "bot" / "dz_payment_api_routes.py",
        ROOT / "bot" / "dz_payment_api_entrypoint.py",
        ROOT / "bot" / "dz_seller_payment_runtime.py",
        ROOT / "bot" / "dz_seller_payment_checkout.py",
        ROOT / "bot" / "dz_subscription_checkout.py",
        ROOT / "bot" / "dz_stars_technical_verification.py",
    )
    for path in retired:
        require(not path.exists(), f"retired payment/runtime file still exists: {path.name}")

    combined = "\n".join((seller_webhook, seller_runtime, stars, api_server, readiness, bot_service))
    require("DZ_SELLER_PAYMENT_INTERNAL_TOKEN" not in combined, "internal payment HTTP token must stay retired")
    require("DZ_PAYMENT_API_BASE_URL" not in combined, "separate payment API hop must stay retired")
    require("/internal/dz-seller/payments/platega/checkout" not in combined, "retired internal Platega checkout route survived")

    require("install_stars_checkout" in seller_webhook, "Seller webhook must install canonical Stars checkout")
    require('payment_provider="telegram_stars"' in seller_webhook, "Seller webhook payment provider changed")
    require("install_payment_checkout" not in seller_webhook, "in-Telegram Platega checkout must stay retired")
    require("register_dz_seller_webhook(app)" in api_server, "Docker DZ API must own Seller webhook")
    require("register_platega_webhook(app, supabase=supabase)" in api_server, "Platega callback/reconciliation must remain mounted")

    require('runtime_role="telegram-seller-webhook"' in seller_runtime, "Seller runtime must be webhook-only")
    require("start_polling" not in seller_runtime, "Seller runtime must not start polling")
    require("SELLER_RUNTIME_LEASE" not in seller_runtime, "Seller polling lease must be retired")
    require("if __name__ == \"__main__\"" not in seller_runtime, "Seller module must not expose a third runtime entrypoint")
    require("install_native_support(dp=dp, bot=bot)" in seller_runtime, "native Seller support must stay installed")

    require('STARS_CURRENCY = "XTR"' in stars, "Stars checkout currency changed")
    require("await self.bot.send_invoice(" in stars, "Stars checkout must own Telegram invoice creation")
    require("dz_finalize_telegram_stars_payment" in stars, "Stars checkout must finalize through trusted RPC")
    require("ClientSession" not in stars, "Stars checkout must not make an internal HTTP hop")

    require('"provider": "telegram_stars"' in readiness, "readiness must expose Telegram Stars provider")
    require("PLATEGA_SECRET" not in readiness, "Seller payment readiness must not depend on Platega secret")
    require("platega" not in bot_service.lower(), "Marketplace polling service must remain outside Platega topology")

    for source in (seller_webhook, seller_runtime, stars, api_server, readiness):
        require("1cc90ead-a15b-4fbd-b18b-aacea2e03da6" not in source, "live Platega merchant id must not be committed")

    print("P3.6_RUNTIME_TOPOLOGY_REGRESSION_OK")


if __name__ == "__main__":
    main()
