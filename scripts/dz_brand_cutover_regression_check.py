from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "bot"
WEBAPP = ROOT / "webapp"
sys.path.insert(0, str(BOT))

from dz_brand import DZ_BOT_USERNAME, dz_mini_app_url  # noqa: E402
from dz_rebrand_runtime_regression import main as rebrand_runtime_main  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"DZ_BRAND_REGRESSION: {message}")


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> None:
    rebrand_runtime_main()

    require(DZ_BOT_USERNAME == "dz_app_bot", "Main Mini App bot username drifted")
    require(dz_mini_app_url() == "https://t.me/dz_app_bot", "Main Mini App base must use @dz_app_bot")
    require(
        dz_mini_app_url("shop_demo") == "https://t.me/dz_app_bot?startapp=shop_demo",
        "shop deep link must use Main Mini App startapp format",
    )

    api_server = text(BOT / "api_server.py")
    require('service="dz-api"' in api_server, "API service identity must be DZ")
    require('TELEGRAM_BOT_USERNAME = DZ_BOT_USERNAME' in api_server, "API redirect must use DZ bot")
    require('"error": "Open DZ inside Telegram"' in api_server, "Telegram-only error must expose DZ")
    require('request["dz_telegram_id"]' in api_server, "request identity key must be canonical DZ")
    require(
        "from legacy_brand_bridge import install_aiohttp_telegram_branding" in api_server,
        "temporary outbound translation must stay isolated from dz_brand",
    )
    require(
        "LEGACY_SUBSCRIPTION_PATHS" in api_server
        and "SELLER_SUBSCRIPTION_MOVED_TO_DZ_SELLER" in api_server
        and "status=410" in api_server
        and 'SELLER_BOT_URL = "https://t.me/dz_seller_bot"' in api_server,
        "retired seller-subscription API paths must stay tombstoned",
    )

    bot_service = text(BOT / "bot_service.py")
    require('BOT_TARGET_ENV = "DZ_BOT_TARGET"' in bot_service, "bot supervisor environment contract must be DZ")
    require(
        '"marketplace": BASE_DIR / "dz_bot_entrypoint.py"' in bot_service,
        "bot supervisor must launch DZ marketplace entrypoint",
    )

    bot_entrypoint = text(BOT / "dz_bot_entrypoint.py")
    require(
        "from legacy_brand_bridge import aiogram_brand_middleware" in bot_entrypoint,
        "legacy polling translation bridge must stay explicit until bot cutover",
    )
    require("session.middleware(aiogram_brand_middleware)" in bot_entrypoint, "polling outbound branding middleware must stay installed")

    index = text(WEBAPP / "index.html")
    require("<title>DZ</title>" in index, "buyer document title must be DZ")
    require('aria-label="DZ загружается"' in index, "buyer splash aria label must be DZ")
    require('<div class="buyer-wordmark">DZ</div>' in index, "buyer header wordmark must be DZ")
    require("Каталог DZ" in index, "buyer catalog must name DZ")
    require("https://t.me/dz_app_bot" in index, "buyer support links must target @dz_app_bot")

    admin_source = text(WEBAPP / "admin.html")
    require("<title>DZ Admin</title>" in admin_source, "seller admin title must be DZ")
    require(
        "Тарифы и оплата в DZ Seller" in admin_source
        and "@dz_seller_bot" in admin_source
        and "backend DZ Seller" in admin_source,
        "seller payment disclosure must name DZ Seller",
    )
    require(
        "Telegram Stars прямо внутри" not in admin_source,
        "seller payment disclosure must not claim in-app Telegram Stars checkout",
    )
    require(
        "Цена и доступные способы оплаты всегда определяются доверенным backend DZ Seller."
        in admin_source,
        "seller payment disclosure must defer price and payment methods to DZ Seller backend",
    )

    superadmin_source = text(WEBAPP / "superadmin.html")
    require("<title>DZ — Центр управления</title>" in superadmin_source, "Control Plane title must be DZ")
    require('<div class="superadmin-header-logo">DZ</div>' in superadmin_source, "Control Plane wordmark must be DZ")

    marketplace = text(WEBAPP / "js" / "marketplace-app.js")
    require("магазин на DZ" in marketplace, "shop share copy must be DZ")
    require("Включить уведомления DZ" in marketplace, "buyer notification copy must be DZ")
    require("Закрыть DZ" in marketplace, "action-menu copy must be DZ")

    api_client = text(WEBAPP / "js" / "api-client.js")
    require("Открываем DZ в Telegram" in api_client, "Telegram gate heading must expose DZ")
    require("Откройте DZ из бота Telegram." in api_client, "Telegram blocked state must expose DZ")

    seller_runtime = text(WEBAPP / "js" / "seller-workspace-runtime.js")
    require("Откройте DZ через Telegram, чтобы управлять магазином" in seller_runtime, "seller session fallback must expose DZ")
    require("Каталог уже внутри DZ" in seller_runtime, "seller catalog fallback must expose DZ")

    seller_telegram = text(WEBAPP / "js" / "seller-workspace-telegram.js")
    require("const base = 'https://t.me/dz_app_bot';" in seller_telegram, "seller native share must use DZ Main Mini App base")
    require("Магазин DZ" in seller_telegram, "seller native share title must expose DZ")

    seller_navigation = text(WEBAPP / "js" / "seller-navigation-stability.js")
    require("const BOT_USERNAME = 'dz_app_bot';" in seller_navigation, "seller navigation must use DZ bot username")
    require("Магазин DZ" in seller_navigation, "seller navigation share title must expose DZ")

    plan_capabilities = text(BOT / "seller_plan_capabilities.py")
    require(
        "def public_seller_plan_catalog()" in plan_capabilities
        and 'result["plan_catalog"] = public_seller_plan_catalog()' in plan_capabilities,
        "backend must expose public seller plan catalog on seller entitlement",
    )

    read_service = text(BOT / "fastapi_read_service.py")
    require(
        "return decorate_seller_entitlement(seller), duplicate_count" in read_service,
        "verify-seller response must include backend plan catalog",
    )

    profile_loader = text(WEBAPP / "js" / "seller-workspace-profile.js")
    require(
        "window.DZ_SELLER_PLAN_CATALOG = seller.plan_catalog" in profile_loader
        and "dz:seller-plan-catalog" in profile_loader,
        "seller workspace must publish backend plan catalog to tariffs",
    )

    early_launch = text(WEBAPP / "js" / "dz-early-launch-tariffs.js")
    require(
        "function serverTariffs()" in early_launch
        and "Array.isArray(window.DZ_SELLER_PLAN_CATALOG)" in early_launch,
        "seller tariff UI must load tariffs from backend plan catalog",
    )
    require(
        "price: ''" in early_launch
        and "price: '9 000" not in early_launch
        and "price: '18 500" not in early_launch,
        "seller tariff UI must not hardcode prices; prices are owned by DZ Seller backend",
    )
    require(
        "SELLER_BOT_URL = 'https://t.me/dz_seller_bot'" in early_launch
        and "Telegram Stars" not in early_launch,
        "seller tariff UI must route to DZ Seller bot without legacy Stars checkout copy",
    )
    require("0% комиссии DZ с продаж" in early_launch, "zero marketplace commission must stay explicit")
    require("Enterprise" not in early_launch, "Enterprise must remain hidden during early launch")

    print("DZ_BRAND_REGRESSION_OK canonical_dz_surface=true backend_catalog_wired=true")


if __name__ == "__main__":
    main()
