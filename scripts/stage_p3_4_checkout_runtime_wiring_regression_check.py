"""Static regression gate for Stage P3.4 checkout/runtime wiring."""

from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
API_ROUTES = (ROOT / "bot" / "dz_payment_api_routes.py").read_text(encoding="utf-8")
API_ENTRY = (ROOT / "bot" / "dz_payment_api_entrypoint.py").read_text(encoding="utf-8")
SELLER_ENTRY = (ROOT / "bot" / "dz_seller_payment_runtime.py").read_text(encoding="utf-8")
CANONICAL_API = (ROOT / "bot" / "api_server.py").read_text(encoding="utf-8")
CANONICAL_BOT_SERVICE = (ROOT / "bot" / "bot_service.py").read_text(encoding="utf-8")
SUCCESS_PAGE = (ROOT / "webapp" / "payment-success.html").read_text(encoding="utf-8")
FAILED_PAGE = (ROOT / "webapp" / "payment-failed.html").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)

for source in (API_ROUTES, API_ENTRY, SELLER_ENTRY):
    ast.parse(source)
require('DZ_PAYMENT_INTERNAL_PATH = "/internal/dz-seller/payments/platega/checkout"' in API_ROUTES, "internal checkout path changed")
require('DZ_INTERNAL_TOKEN_HEADER = "X-DZ-Internal-Token"' in API_ROUTES, "server-to-server auth header missing")
require("hmac.compare_digest" in API_ROUTES, "internal token comparison must be constant-time")
require("PlategaConfig.from_env()" in API_ROUTES, "Platega credentials must be API-side")
require("SubscriptionCheckoutService" in API_ROUTES, "shared checkout authority missing")
require("CheckoutAlreadyPendingError" in API_ROUTES, "duplicate checkout guard missing")
require("CHECKOUT_RECONCILIATION_REQUIRED" in API_ROUTES, "ambiguous checkout must fail closed")
require("PLATEGA_SECRET" not in SELLER_ENTRY, "seller runtime must not know Platega secret")
require("PLATEGA_MERCHANT" not in SELLER_ENTRY, "seller runtime must not know merchant id")
require("X-DZ-Internal-Token" in SELLER_ENTRY, "seller runtime internal auth missing")
require("outer_middleware" in SELLER_ENTRY, "legacy provider handler must be intercepted")
require("ClientSession" in SELLER_ENTRY, "seller runtime must call canonical API")
require("register_platega_webhook" in API_ENTRY, "callback wiring missing")
require("register_dz_payment_api" in API_ENTRY, "internal checkout API wiring missing")
require("dz_payment_api_entrypoint.py" not in CANONICAL_API, "canonical API unexpectedly switched")
require("dz_seller_payment_runtime.py" not in CANONICAL_BOT_SERVICE, "canonical seller runtime unexpectedly switched")
require("сам по себе не является подтверждением оплаты" in SUCCESS_PAGE, "success redirect must not be payment authority")
require("Если деньги были списаны" in FAILED_PAGE, "failed redirect must warn against blind duplicate payment")
print("P3.4 checkout/runtime wiring regression: OK")
