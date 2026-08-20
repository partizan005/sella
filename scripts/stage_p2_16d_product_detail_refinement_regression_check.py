from pathlib import Path
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime_path = "webapp/js/dz-buyer-trust-decision.js"
css_path = "webapp/css/dz-buyer-trust-decision.css"
manifest_path = "webapp/css/dz-ui-ownership.json"
p2_16c_workflow_path = ".github/workflows/stage-p2-16c-cart-checkout-refinement.yml"
workflow_path = ".github/workflows/stage-p2-16d-product-detail-refinement.yml"
report_path = "STAGE_P2_16D_PRODUCT_DETAIL_REFINEMENT_REPORT.md"
script_path = "scripts/stage_p2_16d_product_detail_refinement_regression_check.py"

base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref == "stage-p2-16c-cart-checkout-refinement":
    changed = {
        line.strip()
        for line in subprocess.check_output(
            ["git", "diff", "--name-only", f"origin/{base_ref}...HEAD"],
            cwd=ROOT,
            text=True,
        ).splitlines()
        if line.strip()
    }
    expected = {
        p2_16c_workflow_path,
        workflow_path,
        report_path,
        script_path,
        css_path,
        manifest_path,
        runtime_path,
    }
    require(changed == expected, f"unexpected P2.16D scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.16D must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.16D must not change backend or bot")
    require("webapp/index.html" not in changed, "P2.16D must preserve source markup and upgrade it presentation-only")
    require("webapp/js/marketplace-app.js" not in changed, "P2.16D must preserve marketplace business runtime")
    require("webapp/js/frontend-composition.js" not in changed, "P2.16D must reuse already-composed buyer trust assets")

runtime = read(runtime_path)
css = read(css_path)
manifest = json.loads(read(manifest_path))
p2_16c_workflow = read(p2_16c_workflow_path)
index = read("webapp/index.html")
marketplace = read("webapp/js/marketplace-app.js")
media_css = read("webapp/css/dz-product-media-grid-consistency.css")

# P2.12D authority and copy remain intact while P2.16D extends presentation only.
for marker in (
    "const BUILD = 'P2.12D.0'",
    "const PRODUCT_DETAIL_BUILD = 'P2.16D.0'",
    "function sellerFor(product)",
    "product && product.sellers",
    "function ensureProductDisclosure(product)",
    "function toggleProductInfoDisclosure(name, options = {})",
    "function patchInfoNavigation()",
    "function patchReviewSummaryRefresh()",
    "window.toggleProductInfoDisclosure = toggleProductInfoDisclosure",
    "Описание",
    "Характеристики",
    "Доставка",
    "Обмен и возврат",
    "Отзывы",
    "Отзывы публикуются после подтверждённой покупки.",
    "Смотреть все отзывы",
):
    require(marker in runtime, f"P2.16D runtime marker missing: {marker}")

for forbidden in (
    "apiJson(",
    "apiFetch(",
    "fetch(",
    "createClient(",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "seller_telegram_id",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in runtime, f"P2.16D presentation runtime gained authority/polling: {forbidden}")

# Existing source IDs and trusted runtime flows must remain available for the runtime upgrade.
for marker in (
    'id="productDescription"',
    'id="productDescriptionText"',
    'id="productInfoTabs"',
    'id="productInfoPanelDetails"',
    'id="productInfoPanelDelivery"',
    'id="productInfoPanelReturns"',
    'id="reviewsPage"',
):
    require(marker in index, f"existing Product Detail source contract missing: {marker}")

for marker in (
    "function getSelectedProductOptions(product)",
    "function addCurrentProductToCart(openCheckout = false)",
    "function loadProductReviews(productId)",
    "function openReviewsPage()",
    "function activateProductInfoTab(tabName)",
):
    require(marker in marketplace, f"trusted Product Detail runtime contract missing: {marker}")

# P2.15A media behavior remains untouched.
for marker in (
    "aspect-ratio: 4 / 5",
    "max-height: min(72dvh, 640px)",
    "object-fit: contain",
):
    require(marker in media_css, f"P2.15A media contract missing: {marker}")

# New disclosure component follows canonical touch/spacing and avoids decorative commerce styling.
require("DZ P2.16D — Product Detail vertical information disclosure" in css,
        "P2.16D CSS marker missing")
p2_16d_css = css.split("DZ P2.16D — Product Detail vertical information disclosure", 1)[1]
for marker in (
    ".dz-product-disclosure-list",
    ".dz-product-disclosure-trigger",
    ".dz-product-disclosure-panel",
    ".dz-product-reviews-inline",
    "min-height: var(--dz-row-height, 52px)",
    "min-height: var(--dz-touch-target, 44px)",
    "box-shadow: none",
    "var(--dz-accent",
    "var(--dz-surface",
):
    require(marker in p2_16d_css, f"P2.16D CSS contract missing: {marker}")
require("linear-gradient(" not in p2_16d_css, "P2.16D must not add promotional gradients")
require("backdrop-filter" not in p2_16d_css, "P2.16D must not add decorative glass")
require(not re.search(r"#[0-9a-fA-F]{3,8}\b", p2_16d_css), "P2.16D must consume theme tokens, not invent palette values")

# One visual owner per responsibility: product shell stays native; info disclosure is explicit.
components = manifest.get("components", {})
catalog_owner = components.get("catalog_product", {})
info_owner = components.get("product_detail_information", {})
require(catalog_owner.get("owner") == "webapp/css/nevo-native-catalog-product.css",
        "Product media/variants/action shell owner changed")
require(info_owner.get("owner") == css_path, "Product Detail information owner missing")
require(info_owner.get("runtime") == runtime_path, "Product Detail information runtime missing")
require(info_owner.get("status") == "canonical-P2.16D", "Product Detail ownership status not advanced")
require(set(info_owner.get("guard_selectors") or []) == {
    ".dz-product-disclosure-list",
    ".dz-product-disclosure-trigger",
    ".dz-product-disclosure-panel",
    ".dz-product-reviews-inline",
}, "Product Detail ownership guards incomplete")
require("activateProductInfoTab(details|delivery|returns)" in info_owner.get("compatibility_contract", ""),
        "P2.12D trust navigation compatibility contract missing")

# P2.16C exact-scope job must remain exact on its native PR and invariant on descendants.
require('GITHUB_BASE_REF}" = "stage-p2-16b-catalog-categories-rebuild"' in p2_16c_workflow,
        "P2.16C workflow lost native-base exact guard")
require("GITHUB_BASE_REF= python scripts/stage_p2_16c_cart_checkout_refinement_regression_check.py" in p2_16c_workflow,
        "P2.16C descendant invariant mode missing")

print("STAGE_P2_16D_PRODUCT_DETAIL_REFINEMENT_OK")
