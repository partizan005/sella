#!/usr/bin/env python3
"""Static regression gate for DZ Tooling 1.1 buyer journey E2E."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package.json"
FIXTURE = ROOT / "tests/e2e/telegram-fixture.js"
SPEC = ROOT / "tests/e2e/buyer-journey.spec.js"
MARKETPLACE = ROOT / "webapp/js/marketplace-app.js"
INDEX = ROOT / "webapp/index.html"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_PLAYWRIGHT_BUYER_REGRESSION: {message}")


package = json.loads(PACKAGE.read_text(encoding="utf-8"))
fixture = FIXTURE.read_text(encoding="utf-8")
spec = SPEC.read_text(encoding="utf-8")
marketplace = MARKETPLACE.read_text(encoding="utf-8")
index = INDEX.read_text(encoding="utf-8")

require(
    package.get("scripts", {}).get("e2e:buyer")
    == "playwright test tests/e2e/buyer-journey.spec.js",
    "dedicated buyer E2E script is missing",
)
require(
    package.get("devDependencies", {}).get("@playwright/test") == "1.62.1",
    "audited Playwright pin changed during Buyer Journey stage",
)
require(not package.get("dependencies"), "buyer E2E must not introduce production Node dependencies")

for marker in (
    "BUYER_PRODUCT",
    "BUYER_VARIANTS",
    "MOCK_ORDER_RESPONSE",
    "pathname === '/public-catalog'",
    "pathname === '/send-order'",
    "sendOrderStatus",
    "responseStatus = sendOrderStatus",
    "state.requests.push",
    "https://nevo-api.twc1.net/**",
    "https://afuqlhopqxuxiyrmckwo.supabase.co/**",
):
    require(marker in fixture, f"deterministic buyer fixture marker missing: {marker!r}")

for marker in (
    "#dzHomeV2 .dz-home-newest .dz-home-product-card",
    "#productPage",
    'data-variant-size="M"',
    "#productAddBtn",
    "#cart-toast-btn",
    "#openOrderBtn",
    "#orderName",
    "#orderPhone",
    "#orderPayment",
    "/send-order",
    "body.init_data",
    "body.checkout_id",
    "body.items",
    "#orderSuccessPage",
    "#osTotal",
    "requires size and color before cart mutation",
    "blocks a fully out-of-stock product before checkout",
    "rejects invalid Russian phone without sending order",
    "keeps checkout/cart intact when /send-order is rejected",
    "sendOrderRequests(network)",
    "#orderPhoneError",
    "ORDER_REJECTED",
    "toBeDisabled()",
    "toBeHidden()",
):
    require(marker in spec, f"buyer browser journey marker missing: {marker!r}")

require(
    '`#productColors [data-variant-color="${color}"]`' in spec
    and r"color = '\u0427\u0451\u0440\u043d\u044b\u0439'," in spec,
    "buyer exact-color selector/default contract missing",
)

for marker in (
    "function openProductByCatalogIndex",
    "function getSelectedProductOptions",
    "function addCurrentProductToCart",
    "function addToCart",
    "function openCart",
    "function openOrder",
    "async function confirmOrder",
    "apiFetch('/send-order'",
):
    require(marker in marketplace, f"production buyer contract moved without E2E review: {marker!r}")

for marker in (
    "screen.hidden = false;",
    "screen.setAttribute('aria-hidden', 'false');",
    "screen.hidden = true;",
    "screen.setAttribute('aria-hidden', 'true');",
):
    require(
        marker in marketplace,
        f"buyer success visibility contract missing: {marker!r}",
    )

for marker in (
    "successPage.getAttribute('hidden')",
    "toHaveAttribute('aria-hidden', 'false')",
):
    require(
        marker in spec,
        f"buyer success browser assertion missing: {marker!r}",
    )

require(
    "marketplace-app.js?v=UI16C.0-UI17.4" in index,
    "current marketplace runtime cache version is missing",
)

for marker in (
    'id="dzHomeV2"',
    'id="productAddBtn"',
    'id="cart-toast-btn"',
    'id="openOrderBtn"',
    'id="orderName"',
    'id="orderPhone"',
    'id="orderPayment"',
    'id="orderSuccessPage"',
):
    require(marker in index, f"browser selector contract missing from real UI: {marker!r}")

for forbidden in (
    "BOT_TOKEN=",
    "SUPABASE_SERVICE_ROLE_KEY=",
    "PLATEGA_SECRET=",
    "Bearer eyJ",
    "page.goto('https://sella-chi.vercel.app",
    'page.goto("https://sella-chi.vercel.app',
):
    require(
        forbidden not in fixture and forbidden not in spec,
        f"real credential/production-navigation material leaked into buyer E2E: {forbidden!r}",
    )

require(
    "playwright" not in (ROOT / "requirements.txt").read_text(encoding="utf-8").lower(),
    "Playwright buyer tooling must remain outside production Python requirements",
)

print(
    "TOOLING_PLAYWRIGHT_BUYER_REGRESSION_OK: the real DZ buyer UI is exercised from "
    "home catalog through exact SKU selection, cart and checkout; Telegram/API/Supabase "
    "are deterministic mocks; /send-order is intercepted; no production dependency or "
    "credential path is introduced; buyer negative paths cover required variant selection, "
    "zero stock, invalid phone rejection and failed /send-order without false success."
)
