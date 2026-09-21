from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


privacy = read("webapp/privacy.html")
terms = read("webapp/terms.html")
documents = read("webapp/documents.html")
support = read("webapp/support.html")
css = read("webapp/css/payment-readiness.css")
tariff_css = read("webapp/css/dz-tariff-details.css")
brand_runtime = read("webapp/js/dz-brand-runtime.js")
early_launch = read("webapp/js/dz-early-launch-tariffs.js")
bot_guard = read("bot/dz_payment_readiness.py")
bot_entrypoint = read("bot/dz_bot_entrypoint.py")
api_server = read("bot/api_server.py")
seller_bot = read("bot/dz_seller_bot.py")
stars_checkout = read("bot/dz_seller_stars_checkout.py")

for page_name, page in (
    ("privacy", privacy),
    ("terms", terms),
    ("documents", documents),
    ("support", support),
):
    require("@dz_app_bot" in page, f"{page_name} must expose the official DZ support identity")
    require("./tariffs.html" not in page, f"{page_name} must not link a non-existent standalone tariff page")
    require("./terms.html#tariffs" in page, f"{page_name} must link the canonical tariff section")

require('class="dz-legal-date"' in privacy, "privacy policy must expose its own revision marker")
require('class="dz-legal-date"' in terms, "user agreement must expose its own revision marker")
require('class="dz-legal-date"' in documents, "documents index must expose revision-status metadata")
require("\u0410\u043a\u0442\u0443\u0430\u043b\u044c\u043d\u044b\u0435 \u0440\u0435\u0434\u0430\u043a\u0446\u0438\u0438" in documents, "documents index must not claim one stale shared revision date")

require("id=\"tariffs\"" in terms, "user agreement must expose a stable public tariff section")
require("Start" in terms and "Growth" in terms, "public tariff section must identify both seller plans")
require("0%" in terms, "public seller terms must state the zero marketplace commission model")
require("DZ не принимает оплату за физические товары" in terms, "terms must preserve the product-payment boundary")
require("Plaтега" in terms and "Plaтега" in documents and "Plaтега" in support, "bank review code word must remain discoverable during moderation")
require("./privacy.html" in documents and "./terms.html" in documents, "documents index must link both required documents")

for token in ("имя получателя", "номер телефона", "адрес", "Telegram ID"):
    require(token in privacy, f"privacy policy must describe actual DZ data: {token}")

require("data-dz-payment-readiness" in css, "CSS must fail closed for obsolete seller subscription UI")
require("dataset.dzPaymentReadiness = '1'" in brand_runtime, "runtime must activate paid-launch guard styling")
require("terms.html#tariffs" in brand_runtime and "documents.html" in brand_runtime and "support.html" in brand_runtime, "Mini App must expose permanent tariff/document/support destinations")
require("new MutationObserver" not in brand_runtime and "setInterval" not in brand_runtime, "DZ brand/compliance runtime must stay observer- and recurring-loop-free")

require("TARIFFS_URL" in bot_guard and "DOCUMENTS_URL" in bot_guard and "SUPPORT_URL" in bot_guard, "bot guard must expose all moderation destinations")
require("TARIFFS_CALLBACK = \"dz_tariffs\"" in bot_guard, "bot tariff entry must stay inside Telegram instead of redirecting to legal pages")
require('"dz_checkout_business": PLAN_BUSINESS' in bot_guard, "marketplace checkout intent must resolve Start through server plan authority")
require('"dz_checkout_pro": PLAN_PRO' in bot_guard, "marketplace checkout intent must resolve Growth through server plan authority")
require("get_seller_plan_offer" in bot_guard, "marketplace readiness copy must use canonical seller plan authority")
require("dz_checkout_business" in bot_guard and "SELLER_BOT_URL" in bot_guard, "Start checkout intent must route to DZ Seller")
require("dz_checkout_pro" in bot_guard and "SELLER_BOT_URL" in bot_guard, "Growth checkout intent must route to DZ Seller")
require(
    'upper() == "XTR"' in bot_guard
    and "legacy_successful_payment_blocked" in bot_guard
    and "legacy_pre_checkout_rejected" in bot_guard
    and "LEGACY_PAYMENT_ERROR" in bot_guard,
    "marketplace bot must fail closed for legacy Stars/XTR payment updates",
)
require("subscribe_" in bot_guard and "confirm_subscribe_" in bot_guard, "bot guard must fail closed for obsolete paid offers")
require("BANK_REVIEW_CODE" in seller_bot, "DZ Seller must retain the bank-review code-word contract")
require("install_payment_readiness(bot_runtime)" in bot_entrypoint, "production bot entrypoint must install readiness boundary")

require("const BUILD = 'PILOT1.0'" in early_launch, "Mini App tariff bridge must match PILOT-1")
require("name: 'Start'" in early_launch and "name: 'Growth'" in early_launch, "Mini App must expose canonical public plan names")
require("9 000 ⭐" not in early_launch and "18 500 ⭐" not in early_launch, "Mini App must not duplicate payment prices")
require("Оформить ${tariff.name}" in early_launch, "Mini App must expose an explicit checkout CTA per tariff")
require("dataset.dzTariffCheckout = '1'" in early_launch, "Mini App must render an in-app checkout intent surface")
require("SELLER_BOT_URL = 'https://t.me/dz_seller_bot'" in early_launch and "function openSellerBot()" in early_launch, "Mini App checkout must route to canonical DZ Seller")
require("function handleInAppTariffEntry" in early_launch, "Mini App must intercept tariff navigation inside the app")
require("[data-dz-compliance-link=\"tariffs\"]" in early_launch, "buyer tariff entry must be handled in-app")
require("[data-dz-compliance-link=\"seller-tariffs\"]" in early_launch, "seller tariff entry must be handled in-app")
require("event.stopImmediatePropagation()" in early_launch, "in-app tariff entry must stop the legacy external link handler")
require("dataset.dzTariffSheet = BUILD" in early_launch, "Mini App must render a reusable tariff sheet")
require("open: openTariffSheet" in early_launch and "close: closeTariffSheet" in early_launch, "tariff sheet must expose stable open/close entry points")
require(".dz-seller-tariff-checkout-action" in tariff_css, "Mini App checkout CTA must have dedicated canonical styling")
require(".dz-seller-tariff-checkout-panel" in tariff_css, "Mini App checkout intent panel must have dedicated canonical styling")
require(".dz-tariff-sheet-backdrop" in tariff_css and ".dz-tariff-sheet {" in tariff_css, "in-app tariff sheet must have canonical overlay styles")
require(":is(#sellerWorkspacePage, .dz-tariff-sheet)" in tariff_css, "seller and sheet tariffs must share one presentation owner")

require('"/subscription-invoice"' in api_server, "legacy invoice route must remain explicitly guarded")
require("LEGACY_SUBSCRIPTION_PATHS" in api_server and "SELLER_SUBSCRIPTION_MOVED_TO_DZ_SELLER" in api_server and "status=410" in api_server, "legacy subscription HTTP paths must remain permanently tombstoned")
require("subscription-invoice" not in early_launch, "new Mini App CTA must not resurrect legacy invoices")
require("openInvoice" not in early_launch, "new Mini App CTA must not resurrect Telegram invoice UI")
require("Telegram Stars" not in early_launch and "app.platega.io" not in early_launch, "Mini App tariff bridge must delegate payment-method authority to DZ Seller")
require("new MutationObserver" not in early_launch and "setInterval(" not in early_launch, "tariff runtime must stay observer- and recurring-loop-free")

require('STARS_PROVIDER = "telegram_stars"' in stars_checkout, "Stars provider authority must remain canonical")
require('STARS_CURRENCY = "XTR"' in stars_checkout, "Stars currency must remain XTR")
require("self.bot.send_invoice(" in stars_checkout and "currency=STARS_CURRENCY" in stars_checkout, "trusted DZ Seller Stars invoice path must exist")
require('"dz_finalize_telegram_stars_payment"' in stars_checkout, "Stars checkout must use the trusted payment finalizer")

for forbidden in ("X-MerchantId", "X-Secret", "app.platega.io"):
    require(
        forbidden not in brand_runtime and forbidden not in early_launch and forbidden not in bot_guard,
        f"client/readiness layers must not embed provider integration or secrets: {forbidden}",
    )

print("PAYMENT_READINESS_REGRESSION_OK")
