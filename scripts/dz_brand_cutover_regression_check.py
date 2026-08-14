from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "bot"
WEBAPP = ROOT / "webapp"
sys.path.insert(0, str(BOT))

from dz_brand import brand_text, dz_mini_app_url  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"DZ_BRAND_REGRESSION: {message}")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> None:
    require(brand_text("NEVO") == "DZ", "standalone NEVO must externalize as DZ")
    require(brand_text("Nevo marketplace") == "DZ marketplace", "mixed-case brand must externalize")
    require(brand_text("NEVŌ") == "DZ", "legacy splash wordmark must externalize")
    require(
        brand_text("NEVO_ERROR:PRODUCT_HAS_ACTIVE_RESERVATION")
        == "NEVO_ERROR:PRODUCT_HAS_ACTIVE_RESERVATION",
        "technical NEVO_ERROR contract must stay unchanged",
    )
    require(
        dz_mini_app_url() == "https://t.me/dz_app_bot",
        "Main Mini App base must use @dz_app_bot without a legacy short name",
    )
    require(
        dz_mini_app_url("shop_demo")
        == "https://t.me/dz_app_bot?startapp=shop_demo",
        "shop deep link must use Main Mini App startapp format",
    )
    require(
        brand_text("https://t.me/nevo_app_bot/nevo?startapp=shop_demo")
        == "https://t.me/dz_app_bot?startapp=shop_demo",
        "legacy Telegram deep links must normalize to DZ",
    )

    api_server = text(BOT / "api_server.py")
    require('TELEGRAM_BOT_USERNAME = DZ_BOT_USERNAME' in api_server, "API redirect must use DZ bot")
    require("TELEGRAM_MINI_APP_SHORT_NAME" not in api_server, "legacy Mini App short name must be removed")
    require('"error": "Open DZ inside Telegram"' in api_server, "Telegram-only error must expose DZ")
    require('request["nevo_telegram_id"]' in api_server, "internal request compatibility key must remain")
    require("install_aiohttp_telegram_branding()" in api_server, "direct Bot API calls must cross DZ boundary")
    require('"/subscription-invoice"' in api_server, "legacy subscription invoice route must be guarded")
    require("SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED" in api_server, "legacy XTR checkout must fail closed before repricing")

    bot_service = text(BOT / "bot_service.py")
    require('BOT_PATH = BASE_DIR / "dz_bot_entrypoint.py"' in bot_service, "bot supervisor must launch DZ entrypoint")

    bot_entrypoint = text(BOT / "dz_bot_entrypoint.py")
    require("session.middleware(aiogram_brand_middleware)" in bot_entrypoint, "aiogram outbound middleware must be installed")

    runtime = text(WEBAPP / "js" / "runtime-stability.js")
    require("dz-brand-runtime.js" in runtime, "shared runtime must load DZ compatibility runtime")
    require("dz-early-launch-tariffs.js" in runtime, "shared runtime must load early-launch tariff surface")
    require("window.NEVO_RUNTIME = Object.freeze" in runtime, "proven internal runtime contract must remain")
    require("DZ загружается" in runtime and "<strong>DZ</strong>" in runtime, "runtime splash must expose DZ")

    dz_runtime = text(WEBAPP / "js" / "dz-brand-runtime.js")
    require("const BOT_USERNAME = 'dz_app_bot'" in dz_runtime, "frontend bot username must be DZ")
    require("new MutationObserver" not in dz_runtime, "brand runtime must not create a MutationObserver")
    require("setInterval(" not in dz_runtime, "brand runtime must not add a recurring interval")
    require("mainMiniAppUrl(`shop_${value}`)" in dz_runtime, "copied shop links must use DZ Main Mini App")

    early_launch = text(WEBAPP / "js" / "dz-early-launch-tariffs.js")
    require("9 990 ₽" in early_launch, "Business public early-launch price must remain visible")
    require("19 990 ₽" in early_launch, "Pro public early-launch price must remain visible")
    require("Оплата подключается" in early_launch, "seller UI must explain checkout readiness")
    require("subscription-invoice" not in early_launch, "early-launch tariff surface must not create invoices")
    require("openInvoice" not in early_launch, "early-launch tariff surface must not open payment UI")
    require("Stars" not in early_launch and "СБП" not in early_launch and "Platega" not in early_launch, "payment methods must stay hidden before launch")
    require("new MutationObserver" not in early_launch, "early-launch tariff surface must not add an observer")
    require("setInterval(" not in early_launch, "early-launch tariff surface must not add a recurring timer")

    print("DZ_BRAND_CUTOVER_REGRESSION_OK")


if __name__ == "__main__":
    main()
