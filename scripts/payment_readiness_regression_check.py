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
brand_runtime = read("webapp/js/dz-brand-runtime.js")
bot_guard = read("bot/dz_payment_readiness.py")
bot_entrypoint = read("bot/dz_bot_entrypoint.py")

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
require("MutationObserver" not in brand_runtime and "setInterval" not in brand_runtime, "DZ brand/compliance runtime must stay observer- and recurring-loop-free")

require("TARIFFS_URL" in bot_guard and "DOCUMENTS_URL" in bot_guard and "SUPPORT_URL" in bot_guard, "bot guard must expose all moderation destinations")
require("subscribe_" in bot_guard and "confirm_subscribe_" in bot_guard, "bot guard must fail closed for obsolete paid offers")
require("Plaтега" in bot_guard, "bot moderation flow must expose the temporary review code word")
require("install_payment_readiness(bot_runtime)" in bot_entrypoint, "production bot entrypoint must install readiness boundary")

for forbidden in ("X-MerchantId", "X-Secret", "app.platega.io"):
    require(forbidden not in brand_runtime and forbidden not in bot_guard, f"readiness layer must not embed provider integration: {forbidden}")

print("PAYMENT_READINESS_REGRESSION_OK")
