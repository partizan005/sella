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
    require(
        '"marketplace": BASE_DIR / "dz_bot_entrypoint.py"' in bot_service,
        "bot supervisor must launch DZ marketplace entrypoint",
    )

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
    require("const BUILD = '16.EL.4'" in early_launch, "tariff build must include the in-app moderation entry")
    require("9 990 ₽" in early_launch, "Business public early-launch price must remain visible")
    require("19 990 ₽" in early_launch, "Pro public early-launch price must remain visible")
    require("Оплата подключается" not in early_launch, "obsolete passive payment status must stay removed")
    require("Платёжный модуль подключается" in early_launch, "seller UI must explain checkout readiness")
    require("Оформить ${tariff.name}" in early_launch, "each seller tariff must expose an explicit checkout CTA")
    require("dataset.dzTariffCheckout = '1'" in early_launch, "checkout intent must render inside the Mini App")
    require("Сейчас списание не выполняется" in early_launch, "checkout intent must not imply live charging before provider launch")
    require("function handleInAppTariffEntry" in early_launch, "tariff navigation inside the Mini App must have a dedicated owner")
    require("[data-dz-compliance-link=\"tariffs\"]" in early_launch, "buyer profile tariff entry must open the in-app tariff surface")
    require("[data-dz-compliance-link=\"seller-tariffs\"]" in early_launch, "seller tariff entry must open the in-app tariff surface")
    require("event.stopImmediatePropagation()" in early_launch, "in-app tariff entry must supersede the old external-page handler")
    require("dataset.dzTariffSheet = BUILD" in early_launch, "tariff sheet must be rendered directly inside the Mini App")
    require("open: openTariffSheet" in early_launch and "close: closeTariffSheet" in early_launch, "tariff sheet must expose stable entry points")
    require("До 30 активных товаров" in early_launch, "Business product limit detail must stay visible")
    require("варианты SKU и точные остатки" in early_launch, "Business SKU inventory detail must stay visible")
    require("Управление заказами и статусами" in early_launch, "Business order workflow detail must stay visible")
    require("Доставка и самовывоз" in early_launch, "Business fulfillment detail must stay visible")
    require("Базовая аналитика магазина" in early_launch, "Business analytics detail must stay visible")
    require("Публичная витрина и ссылка на магазин" in early_launch, "Business storefront detail must stay visible")
    require("Без лимита товаров по тарифу" in early_launch, "Pro product limit wording must stay clear")
    require("Дополнительно в ${selected.name}" in early_launch, "Pro extra capability hierarchy must remain")
    require("AI-помощник для подготовки описаний товаров" in early_launch, "Pro AI detail must stay visible")
    require("0% комиссии DZ с продаж" in early_launch, "zero marketplace commission wording must stay explicit")
    require("Каталог без лимита по тарифу" not in early_launch, "obsolete Pro catalog wording must stay removed")
    require("с суммы заказов" not in early_launch, "obsolete commission wording must stay removed")
    require("head.appendChild(node('span', '', selected.price))" not in early_launch, "expanded card must not repeat the price")
    require("hint.hidden = Boolean(selected)" in early_launch, "instruction hint must hide while a tariff is expanded")
    require("dz-tariff-details.css" in early_launch, "tariff detail stylesheet must be loaded")
    require("subscription-invoice" not in early_launch, "early-launch tariff surface must not create invoices")
    require("openInvoice" not in early_launch, "early-launch tariff surface must not open payment UI")
    require("Stars" not in early_launch and "СБП" not in early_launch and "Platega" not in early_launch, "payment methods must stay hidden before launch")
    require("Enterprise" not in early_launch, "Enterprise must remain hidden during early launch")
    require("приоритетная поддержка" not in early_launch.lower(), "unbuilt priority support must not be advertised")
    require("массов" not in early_launch.lower(), "unbuilt bulk tooling must not be advertised")
    require("new MutationObserver" not in early_launch, "early-launch tariff surface must not add an observer")
    require("setInterval(" not in early_launch, "early-launch tariff surface must not add a recurring timer")

    tariff_css = text(WEBAPP / "css" / "dz-tariff-details.css")
    require(".dz-seller-tariff-details" in tariff_css, "expanded tariff details must have canonical styles")
    require(".dz-seller-tariff-features" in tariff_css, "tariff feature list styles must exist")
    require(".dz-seller-tariff-details-subhead" in tariff_css, "Pro additional-capabilities heading must be styled")
    require(".dz-seller-tariff-hint[hidden]" in tariff_css, "expanded-state hint hiding must be enforced")
    require("button.dz-seller-tariff-checkout-action" in tariff_css, "checkout CTA must override the broad readiness button rule")
    require(".dz-seller-tariff-checkout-panel" in tariff_css, "checkout intent panel must have canonical styles")
    require(".dz-tariff-sheet-backdrop" in tariff_css and ".dz-tariff-sheet {" in tariff_css, "in-app tariff sheet must have dedicated styles")
    require(":is(#sellerWorkspacePage, .dz-tariff-sheet)" in tariff_css, "seller workspace and tariff sheet must share one tariff presentation system")

    print("DZ_BRAND_CUTOVER_REGRESSION_OK")


if __name__ == "__main__":
    main()
