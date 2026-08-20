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


runtime_path = "webapp/js/dz-buyer-checkout-handoff.js"
owner_css_path = "webapp/css/nevo-native-cart-checkout.css"
compat_css_path = "webapp/css/dz-buyer-checkout-handoff.css"
manifest_path = "webapp/css/dz-ui-ownership.json"
p2_16b_workflow_path = ".github/workflows/stage-p2-16b-catalog-categories-rebuild.yml"
workflow_path = ".github/workflows/stage-p2-16c-cart-checkout-refinement.yml"
report_path = "STAGE_P2_16C_CART_CHECKOUT_REFINEMENT_REPORT.md"
script_path = "scripts/stage_p2_16c_cart_checkout_refinement_regression_check.py"

base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref:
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
        p2_16b_workflow_path,
        workflow_path,
        report_path,
        script_path,
        compat_css_path,
        manifest_path,
        owner_css_path,
        runtime_path,
    }
    require(changed == expected, f"unexpected P2.16C scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.16C must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.16C must not change backend or bot")
    require("webapp/index.html" not in changed, "P2.16C must not rewrite page-source markup")
    require("webapp/js/marketplace-app.js" not in changed, "P2.16C must preserve marketplace business runtime")
    require("webapp/js/frontend-composition.js" not in changed, "P2.16C must reuse existing P2.9A composition")

runtime = read(runtime_path)
owner_css = read(owner_css_path)
compat_css = read(compat_css_path)
manifest = json.loads(read(manifest_path))
p2_16b_workflow = read(p2_16b_workflow_path)
marketplace = read("webapp/js/marketplace-app.js")
backend = read("bot/api.py")

# P2.9A remains composed and compatible while P2.16C adds presentation only.
for marker in (
    "const BUILD = 'P2.9A.1'",
    "const CART_CHECKOUT_BUILD = 'P2.16C.0'",
    "const PAYMENT_VALUE = 'ask_seller'",
    "Согласовать с продавцом",
    "Сумма заказа",
    "DZ не принимает оплату за товар",
    "preferAvailableDelivery",
    "patchCartPresentation",
    "dz-payment-static-control",
    "dz-delivery-choice",
    "Отправить заказ",
    "Товары",
    "Скидка",
    "Итого",
):
    require(marker in runtime, f"P2.16C runtime marker missing: {marker}")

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
    require(forbidden not in runtime, f"P2.16C presentation runtime gained authority/polling: {forbidden}")

# Existing checkout authority must remain server-side and price/seller authoritative.
order_items_match = re.search(
    r"const orderItems = cart\.map\(item => \(\{(.*?)\}\)\);\s*const checkoutSignature",
    marketplace,
    re.S,
)
require(order_items_match is not None, "canonical checkout item payload not found")
order_items_body = order_items_match.group(1)
for marker in ("id:", "qty:", "size:", "color:"):
    require(marker in order_items_body, f"checkout item field missing: {marker}")
for forbidden in ("price:", "seller_id:", "sellerId:"):
    require(forbidden not in order_items_body, f"browser checkout started sending trusted authority field: {forbidden}")

for marker in (
    "parse_and_verify_init_data(init_data)",
    'supabase.table("products").select(',
    '"id, name, price, seller_id, stock, size_stock, photo, sizes, colors, extra_fields"',
    'supabase.rpc(\n                "nevo_create_checkout_reservation"',
):
    require(marker in backend, f"server checkout authority marker missing: {marker}")

# Canonical visual owner consumes the P2.16A foundation and keeps commerce calm.
require("DZ P2.16C — Cart / Checkout Refinement" in owner_css, "P2.16C owner marker missing")
p2_16c_css = owner_css.split("DZ P2.16C — Cart / Checkout Refinement", 1)[1]
for marker in (
    "#cartPage.dz-cart-refined",
    "#orderPage.dz-checkout-refined",
    "--dz-touch-target",
    "height: var(--dz-touch-target)",
    "width: var(--dz-touch-target)",
    "grid-template-columns: 1fr",
    ".cart-shop-saving",
    "display: none",
    "var(--dz-shadow-card)",
    "box-shadow: none",
):
    require(marker in p2_16c_css, f"P2.16C canonical CSS marker missing: {marker}")

require("--dz-positive-soft" not in p2_16c_css, "P2.16C must not use green success fill as commerce decoration")
require("linear-gradient(" not in p2_16c_css, "P2.16C must not add promotional gradients")
require("backdrop-filter" not in p2_16c_css, "P2.16C must not add decorative glass")

# P2.9A stylesheet is a narrow cascade quarantine, not another design owner.
require("cascade quarantine" in compat_css.lower(), "checkout compatibility CSS must document cascade quarantine")
require("nevo-native-cart-checkout.css" in compat_css, "compatibility CSS must point to canonical owner")
require("dz-cart-refined" in compat_css, "compatibility CSS must be scoped to P2.16C cart state")
require("#orderPage" in compat_css, "compatibility CSS must include checkout theme quarantine")
require(not re.search(r"#[0-9a-fA-F]{3,8}\b", compat_css), "compatibility CSS must not invent hex palette values")
for forbidden_geometry in ("font-size:", "padding:", "margin:", "border-radius:", "width:", "height:", "grid-template", "display:"):
    require(forbidden_geometry not in compat_css, f"compatibility CSS gained independent geometry: {forbidden_geometry}")
for var_ref in re.findall(r"var\((--[A-Za-z0-9_-]+)", compat_css):
    require(var_ref.startswith("--dz-"), f"compatibility CSS must mirror DZ tokens only: {var_ref}")

cart_owner = manifest.get("components", {}).get("cart_checkout", {})
require(cart_owner.get("owner") == owner_css_path, "Cart/Checkout canonical owner changed")
require(cart_owner.get("runtime") == runtime_path, "Cart/Checkout runtime owner missing")
require(cart_owner.get("status") == "canonical-P2.16C", "Cart/Checkout ownership status not advanced")
require(set(cart_owner.get("guard_selectors") or []) == {
    "#cartPage.dz-cart-refined",
    "#orderPage.dz-checkout-refined",
    ".dz-cart-financial-summary",
    ".dz-delivery-choice-group",
}, "Cart/Checkout ownership guards incomplete")
require(compat_css_path in (cart_owner.get("compatibility_assets") or []), "P2.9A quarantine asset not declared")
require("compatibility/cascade-quarantine only" in "\n".join(manifest.get("rules") or []),
        "ownership contract must constrain compatibility CSS")

# P2.16B exact-scope regression remains exact on its native PR and invariant on descendants.
require('GITHUB_BASE_REF}" = "stage-p2-16a-ui-foundation-consolidation"' in p2_16b_workflow,
        "P2.16B workflow lost native-base exact guard")
require("GITHUB_BASE_REF= python scripts/stage_p2_16b_catalog_categories_rebuild_regression_check.py" in p2_16b_workflow,
        "P2.16B descendant invariant mode missing")

print("STAGE_P2_16C_CART_CHECKOUT_REFINEMENT_OK")
