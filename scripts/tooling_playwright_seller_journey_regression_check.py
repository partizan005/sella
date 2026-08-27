#!/usr/bin/env python3
"""Static regression gate for DZ Tooling 1.2 seller journey E2E."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package.json"
FIXTURE = ROOT / "tests/e2e/seller-fixture.js"
SPEC = ROOT / "tests/e2e/seller-journey.spec.js"
SELLER_PRODUCTS = ROOT / "webapp/js/seller-workspace-products.js"
SELLER_RUNTIME = ROOT / "webapp/js/seller-workspace-runtime.js"
SELLER_TELEGRAM = ROOT / "webapp/js/seller-workspace-telegram.js"
SELLER_TELEGRAM_CSS = ROOT / "webapp/css/seller-workspace-telegram.css"
SELLER_SIZE_FIT = ROOT / "webapp/js/stage16-5-seller-size-fit.js"
INDEX = ROOT / "webapp/index.html"
REQUIREMENTS = ROOT / "requirements.txt"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"TOOLING_PLAYWRIGHT_SELLER_REGRESSION: {message}")


package = json.loads(PACKAGE.read_text(encoding="utf-8"))
fixture = FIXTURE.read_text(encoding="utf-8")
spec = SPEC.read_text(encoding="utf-8")
products = SELLER_PRODUCTS.read_text(encoding="utf-8")
runtime = SELLER_RUNTIME.read_text(encoding="utf-8")
telegram = SELLER_TELEGRAM.read_text(encoding="utf-8")
telegram_css = SELLER_TELEGRAM_CSS.read_text(encoding="utf-8")
size_fit = SELLER_SIZE_FIT.read_text(encoding="utf-8")
index = INDEX.read_text(encoding="utf-8")
requirements = REQUIREMENTS.read_text(encoding="utf-8").lower()

require(
    package.get("scripts", {}).get("e2e:seller")
    == "playwright test tests/e2e/seller-journey.spec.js",
    "dedicated seller E2E script is missing",
)
require(
    package.get("devDependencies", {}).get("@playwright/test") == "1.62.1",
    "audited Playwright pin changed during Seller Journey stage",
)
require(not package.get("dependencies"), "seller E2E must not introduce production Node dependencies")

for marker in (
    "SELLER_PROFILE",
    "SELLER_PRODUCT",
    "SELLER_VARIANTS",
    "pathname === '/verify-seller'",
    "pathname === '/seller-products'",
    "pathname === '/seller-product-variants'",
    "pathname === '/update-product'",
    "normalizedVariants(",
    "state.requests.push",
    "installTelegramMock",
    "https://nevo-api.twc1.net/**",
    "https://afuqlhopqxuxiyrmckwo.supabase.co/**",
):
    require(marker in fixture, f"deterministic seller fixture marker missing: {marker!r}")

for marker in (
    "#profileSellerEntry",
    "#sellerWorkspacePage",
    ".sn-settings-row",
    "hasText: 'Товары'",
    "data-swp-products-list",
    ".swp-product-open",
    ".swp-editor-overlay",
    "data-dz-size-fit-editor",
    'data-size=\"M\"',
    'data-color=\"Чёрный\"',
    "Увеличить остаток",
    "/update-product",
    "body.init_data",
    "body.seller_id",
    "body.variants",
    "Остаток 7",
):
    require(marker in spec, f"seller browser journey marker missing: {marker!r}")

for marker in (
    "async function fetchAllProducts()",
    "post('/seller-products'",
    "post('/seller-product-variants'",
    "function productStockTotal(product)",
    "function renderVariants(forceCanonical)",
    "const plus = node('button', 'swe-stock-step', '+')",
    "const endpoint = editorState.product ? '/update-product' : '/add-product';",
    "await post(endpoint, payload, 30000);",
    "await refresh();",
):
    require(marker in products, f"canonical seller product contract moved without E2E review: {marker!r}")

for marker in (
    "init_data: session",
    "seller_id: sellerId() || null",
    "window.NEVO_SELLER_WORKSPACE",
    "window.openSellerWorkspace",
):
    require(marker in runtime, f"seller workspace runtime contract missing: {marker!r}")

for marker in (
    "settingsRow({ title: 'Товары'",
    "onClick: () => openView('products')",
    "if (target === 'products')",
    "window.NEVO_SELLER_PRODUCTS.open",
    "window.NEVO_SELLER_TELEGRAM = Object.freeze",
):
    require(marker in telegram, f"Telegram-native seller navigation contract missing: {marker!r}")

require(
    "#sellerWorkspacePage .seller-workspace-dock" in telegram_css
    and "display: none !important;" in telegram_css,
    "legacy seller chip dock must remain hidden under Telegram-native navigation",
)
require(
    'data-seller-workspace-tab=\"products\"' not in spec,
    "seller E2E must not navigate through the intentionally hidden legacy chip dock",
)

for marker in (
    "PRODUCT_PATHS = new Set(['/add-product', '/update-product'])",
    "document.addEventListener('nevo:seller-product-editor-open'",
    "mergeSizeFit(options || {})",
    "window.apiJson.__dzStage16_5SellerWrapped = true",
):
    require(marker in size_fit, f"composed Stage16.5 seller contract missing: {marker!r}")

for marker in (
    'id=\"profileSellerEntry\"',
    'id=\"sellerWorkspacePage\"',
    'id=\"profileSellerBlock\"',
):
    require(marker in index, f"seller browser selector contract missing from real UI: {marker!r}")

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
        f"real credential/production-navigation material leaked into seller E2E: {forbidden!r}",
    )

require("playwright" not in requirements, "Playwright seller tooling must remain outside production Python requirements")
require("createClient(" not in products, "seller products runtime must not create a browser Supabase client")
require("supabase.from(" not in products.lower(), "seller products runtime must not write directly to Supabase")

print(
    "TOOLING_PLAYWRIGHT_SELLER_REGRESSION_OK: the real DZ seller UI is exercised from "
    "backend-verified profile entry through canonical Telegram-native Products navigation, "
    "Seller Workspace products, exact SKU stock edit, trusted /update-product mutation and "
    "refreshed inventory; Telegram/API/Supabase are deterministic mocks and no production "
    "dependency or credential path is introduced."
)
