"""Static regression gate for Stage P3.4R runtime topology correction."""

from __future__ import annotations

import ast
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
PAYMENT = (ROOT / "bot" / "dz_seller_payment_checkout.py").read_text(encoding="utf-8")
CHECKOUT = (ROOT / "bot" / "dz_subscription_checkout.py").read_text(encoding="utf-8")
SELLER_WEBHOOK = (ROOT / "bot" / "dz_seller_webhook.py").read_text(encoding="utf-8")
API_SERVER = (ROOT / "bot" / "api_server.py").read_text(encoding="utf-8")
READINESS = (ROOT / "bot" / "readiness.py").read_text(encoding="utf-8")
BOT_SERVICE = (ROOT / "bot" / "bot_service.py").read_text(encoding="utf-8")
SELLER_BOT = (ROOT / "bot" / "dz_seller_bot.py").read_text(encoding="utf-8")
SUCCESS_PAGE = (ROOT / "webapp" / "payment-success.html").read_text(encoding="utf-8")
FAILED_PAGE = (ROOT / "webapp" / "payment-failed.html").read_text(encoding="utf-8")

RETIRED = (
    ROOT / "bot" / "dz_payment_api_routes.py",
    ROOT / "bot" / "dz_payment_api_entrypoint.py",
    ROOT / "bot" / "dz_seller_payment_runtime.py",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


for path in RETIRED:
    require(not path.exists(), f"retired P3.4 internal-hop file still exists: {path.name}")

for source in (PAYMENT, CHECKOUT, SELLER_WEBHOOK, API_SERVER, READINESS):
    ast.parse(source)

combined_runtime = "\n".join(
    (PAYMENT, CHECKOUT, SELLER_WEBHOOK, API_SERVER, READINESS, BOT_SERVICE)
)
require(
    "DZ_SELLER_PAYMENT_INTERNAL_TOKEN" not in combined_runtime,
    "same-process topology must not require an internal payment token",
)
require(
    "DZ_PAYMENT_API_BASE_URL" not in combined_runtime,
    "same-process topology must not call a separate payment API",
)
require(
    "/internal/dz-seller/payments/platega/checkout" not in combined_runtime,
    "retired internal checkout route must not survive",
)

require(
    'DZ_PLATEGA_PAYMENTS_ENABLED_ENV = "DZ_PLATEGA_PAYMENTS_ENABLED"' in PAYMENT,
    "checkout must have an explicit production release switch",
)
require(
    "if not payments_enabled():" in PAYMENT and "release_switch_off" in PAYMENT,
    "checkout must remain fail-closed while release switch is off",
)
require(
    'PLATEGA_PAYMENTS_ENABLED_ENV = "DZ_PLATEGA_PAYMENTS_ENABLED"' in READINESS,
    "readiness must understand the payment release switch",
)
require(
    "if not _env_enabled(PLATEGA_PAYMENTS_ENABLED_ENV):" in READINESS,
    "disabled payments must not fail API readiness merely because credentials exist",
)

require(
    "seller_runtime.supabase" in PAYMENT,
    "Seller webhook checkout must use the trusted in-process backend client",
)
require(
    "SubscriptionCheckoutService" in PAYMENT and "PlategaClient" in PAYMENT,
    "Seller webhook must call the shared checkout/provider stack directly",
)
require(
    "outer_middleware" in PAYMENT,
    "bank-reviewed provider placeholder must be intercepted without destructive rewrite",
)
require(
    "ClientSession" not in PAYMENT,
    "same-process Seller checkout must not make an internal HTTP hop",
)
require(
    "PLATEGA_SECRET" not in SELLER_BOT
    and "PLATEGA_MERCHANT_ID" not in SELLER_BOT,
    "bank-reviewed Seller bot source must not embed provider credentials",
)
require(
    "callback_provider_pending" in SELLER_BOT,
    "bank-reviewed fail-closed provider placeholder must remain as rollback behavior",
)

require(
    "install_payment_checkout(seller_runtime=seller_runtime)" in SELLER_WEBHOOK,
    "existing Seller webhook runtime must install Platega checkout",
)
require(
    'app["dz_seller_payment_checkout_status"]' in SELLER_WEBHOOK,
    "Seller webhook must expose payment installation state",
)
require(
    "register_platega_webhook(app, supabase=supabase)" in API_SERVER,
    "canonical Docker DZ API must own the Platega callback",
)
require(
    "register_dz_seller_webhook(app)" in API_SERVER,
    "canonical Docker DZ API must retain the existing Seller webhook",
)

require(
    "CheckoutReconciliationRequiredError" in CHECKOUT,
    "ambiguous provider creation must have an explicit reconciliation state",
)
require(
    "reused=True" in CHECKOUT,
    "a safely attached pending checkout must be reusable",
)
require(
    '.eq("status", "pending")' in CHECKOUT
    and '"payment_url"' in CHECKOUT,
    "checkout reuse must require a pending provider transaction with stored URL",
)
require(
    "Keeping the order `created`" in CHECKOUT,
    "ambiguous create must retain the local open-order guard",
)
require(
    "Provider-create outcome is ambiguous" in CHECKOUT
    and "Provider transaction exists but local attachment needs reconciliation" in CHECKOUT,
    "provider/attach ambiguity must fail into reconciliation instead of retry",
)

require(
    'PLATEGA_MERCHANT_ENV = "PLATEGA_MERCHANT_ID"' in READINESS,
    "payment readiness must retain backend merchant configuration awareness",
)
require(
    '"seller_payments": seller_payments' in READINESS,
    "API readiness must expose Seller payment state",
)
require(
    "and seller_payments[\"ok\"]" in READINESS,
    "enabled payments must participate in API readiness",
)

require(
    "platega" not in BOT_SERVICE.lower(),
    "Marketplace polling runtime must remain outside Platega topology",
)
require(
    "сам по себе не является подтверждением оплаты" in SUCCESS_PAGE,
    "success redirect must never become payment authority",
)
require(
    "Если деньги были списаны" in FAILED_PAGE,
    "failed redirect must warn against blind duplicate payment",
)

for source in (PAYMENT, CHECKOUT, SELLER_WEBHOOK, API_SERVER, READINESS):
    require(
        "1cc90ead-a15b-4fbd-b18b-aacea2e03da6" not in source,
        "live merchant id must not be committed",
    )

print("P3.4R RUNTIME TOPOLOGY CORRECTION REGRESSION: SUCCESS")
