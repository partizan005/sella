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

for page_name, page in (
    ("privacy", privacy),
    ("terms", terms),
    ("documents", documents),
    ("support", support),
):
    require("@dz_app_bot" in page, f"{page_name} must expose the official DZ support identity")
    require("13 августа 2026" in page or page_name == "support", f"{page_name} must carry the current document date")
    require("./tariffs.html" not in page, f"{page_name} must not link a non-existent standalone tariff page")
    require("./terms.html#tariffs" in page, f"{page_name} must link the canonical tariff section")

require("id=\"tariffs\"" in terms, "user agreement must expose a stable public tariff section")
require("Business" in terms and "Pro" in terms, "public tariff section must identify both seller plans")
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
require("Business — 9 990 ₽ / 30 дней" in bot_guard, "bot must show Business price and period directly")
require("Pro — 19 990 ₽ / 30 дней" in bot_guard, "bot must show Pro price and period directly")
require("Оформить Business" in bot_guard and "dz_checkout_business" in bot_guard, "bot must expose Business checkout intent")
require("Оформить Pro" in bot_guard and "dz_checkout_pro" in bot_guard, "bot must expose Pro checkout intent")
require("Сейчас списание не выполняется" in bot_guard, "bot checkout intent must not pretend that provider charging is live")
require("subscribe_" in bot_guard and "confirm_subscribe_" in bot_guard, "bot guard must fail closed for obsolete paid offers")
require("Plaтега" in bot_guard, "bot moderation flow must expose the temporary review code word")
require("install_payment_readiness(bot_runtime)" in bot_entrypoint, "production bot entrypoint must install readiness boundary")

require("const BUILD = '16.EL.3'" in early_launch, "Mini App moderation CTA build must be current")
require("9 990 ₽" in early_launch and "19 990 ₽" in early_launch, "Mini App must show both seller prices directly")
require("Оформить ${tariff.name}" in early_launch, "Mini App must expose an explicit checkout CTA per tariff")
require("data-dz-tariff-checkout" in early_launch or "dataset.dzTariffCheckout" in early_launch, "Mini App must render an in-app checkout intent surface")
require("Сейчас списание не выполняется" in early_launch, "Mini App checkout intent must stay honest before provider launch")
require(".dz-seller-tariff-checkout-action" in tariff_css, "Mini App checkout CTA must have dedicated canonical styling")
require(".dz-seller-tariff-checkout-panel" in tariff_css, "Mini App checkout intent panel must have dedicated canonical styling")

require('"/subscription-invoice"' in api_server, "legacy invoice route must remain explicitly guarded")
require("SUBSCRIPTION_CHECKOUT_NOT_LAUNCHED" in api_server, "legacy invoice route must remain fail closed")
require("subscription-invoice" not in early_launch, "new Mini App CTA must not resurrect legacy invoices")
require("openInvoice" not in early_launch, "new Mini App CTA must not resurrect Telegram invoice UI")
require("Stars" not in early_launch and "СБП" not in early_launch and "Platega" not in early_launch, "Mini App CTA must remain provider-neutral before backend integration")

for forbidden in ("X-MerchantId", "X-Secret", "app.platega.io"):
    require(
        forbidden not in brand_runtime and forbidden not in early_launch and forbidden not in bot_guard,
        f"client/readiness layers must not embed provider integration or secrets: {forbidden}",
    )

print("PAYMENT_READINESS_REGRESSION_OK")
