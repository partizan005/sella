from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime_path = "webapp/js/dz-buyer-trust-decision.js"
styles_path = "webapp/css/dz-buyer-trust-decision.css"
composition_path = "webapp/js/frontend-composition.js"
p2_12c_workflow_path = ".github/workflows/stage-p2-12c-merchandising-collections.yml"
checkout_path = "webapp/js/dz-buyer-checkout-handoff.js"

runtime = read(runtime_path)
styles = read(styles_path)
composition = read(composition_path)
p2_12c_workflow = read(p2_12c_workflow_path)
checkout = read(checkout_path)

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
        ".github/workflows/stage-p2-12c-merchandising-collections.yml",
        ".github/workflows/stage-p2-12d-buyer-trust-product-decision.yml",
        "STAGE_P2_12D_BUYER_TRUST_PRODUCT_DECISION_REPORT.md",
        "scripts/stage_p2_12d_buyer_trust_product_decision_regression_check.py",
        styles_path,
        runtime_path,
        composition_path,
    }
    require(changed == expected, f"unexpected P2.12D scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.12D must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.12D must not change backend")
    require("webapp/js/marketplace-app.js" not in changed, "P2.12D must remain an isolated presentation layer")

# P2.12D consumes only the trusted public-catalog product/seller object that is
# already in the buyer runtime. It must never become another data authority.
for forbidden in (
    "createClient(",
    "window.supabase",
    "supabase.from(",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "SUPABASE_",
    "seller_id",
    "admin_id",
    "telegram_id",
    "apiFetch(",
    "apiJson(",
    "fetch(",
    "XMLHttpRequest",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in runtime, f"P2.12D browser gained forbidden authority/polling: {forbidden}")

for marker in (
    "const BUILD = 'P2.12D.0'",
    "function sellerFor(product)",
    "product && product.sellers",
    "seller.reviews_count",
    "seller.rating_avg || seller.rating",
    "Подтверждённых отзывов пока нет",
    "Главное перед оформлением заказа",
    "function deliveryDetail(seller)",
    "Детали доставки согласуются после оформления",
    "function returnDetail(seller)",
    "Условия возврата пока не указаны",
    "DZ фиксирует заказ. Оплату и детали получения вы согласуете с продавцом.",
    "function harmonizeDelivery(product)",
    "Пункт выдачи и детали доставки согласуются с продавцом после оформления заказа.",
    "Продавец пока не указал отдельные условия доставки.",
    "function harmonizeReturns(product)",
    "Продавец пока не указал условия возврата. Уточните их до оформления заказа.",
    "function patchOpenProductDetail()",
    "original.__dzP212dWrapped",
    "wrapped.__dzP212dWrapped = true",
    "window.openProductDetail = wrapped",
    "window.queueMicrotask(() => render(product))",
    "window.DZ_BUYER_TRUST_DECISION = Object.freeze",
):
    require(marker in runtime, f"P2.12D required behavior missing: {marker}")

# Trust copy must stay factual. Catalog availability means an active storefront,
# not identity/KYC verification, so the UI may not invent a verified-seller badge.
for forbidden_claim in (
    "Проверенный продавец",
    "Верифицированный продавец",
    "Продавец проверен DZ",
    "Гарантия DZ",
    "Безопасная оплата DZ",
):
    require(forbidden_claim not in runtime, f"P2.12D invented trust claim: {forbidden_claim}")

# The decision layer must preserve the existing secure seller-contact authority
# and use the existing shop/info navigation rather than creating new routes.
for marker in (
    "document.getElementById('productShopName')",
    "shopName.click()",
    "window.activateProductInfoTab",
    "openInfoTab('delivery')",
    "openInfoTab('returns')",
):
    require(marker in runtime, f"P2.12D existing navigation reuse missing: {marker}")
for forbidden in ("seller-contact/resolve", "seller_contact_token", "window.location.href = 'https://t.me"):
    require(forbidden not in runtime, f"P2.12D duplicated seller-contact authority: {forbidden}")

# Delivery wording must be consistent with the already-reviewed P2.9A checkout
# handoff: the point/details are agreed after checkout, not selected inside DZ.
require("Пункт выдачи согласуется после оформления." in checkout, "P2.9A delivery handoff authority changed")
require("Пункт выдачи и детали доставки согласуются с продавцом после оформления заказа." in runtime,
        "P2.12D product delivery copy diverges from checkout handoff")
require("DZ не принимает оплату за товар." in checkout, "P2.9A payment boundary changed")

# UI remains compact Telegram-native and works in dark/reduced-motion modes.
for marker in (
    ".dz-buyer-trust-panel",
    ".dz-trust-head",
    ".dz-trust-row",
    ".dz-trust-row-icon",
    ".dz-trust-order-note",
    ".dz-trust-policy-fallback",
    "body.theme-dark-premium .dz-buyer-trust-panel",
    '[data-nevo-theme="dark"] .dz-buyer-trust-panel',
    "@media (prefers-reduced-motion: reduce)",
):
    require(marker in styles, f"P2.12D style contract missing: {marker}")

# No ad-hoc decorative Unicode emoji: DZ custom animated assets are a separate
# controlled visual system, while this layer uses the existing Lucide language.
for raw_emoji in ("🔥", "✨", "🎁", "💸", "⚡", "💎", "📍", "✅", "🛡️"):
    require(raw_emoji not in runtime, f"P2.12D introduced raw decorative emoji: {raw_emoji}")

# Frontend composition is the single asset owner and P2.12D follows P2.12C.
for marker in (
    "const DZ_BUYER_TRUST_DECISION_BUILD = 'P2.12D.0'",
    "function loadDzBuyerTrustDecision()",
    "'./css/dz-buyer-trust-decision.css?v=' + encodeURIComponent(DZ_BUYER_TRUST_DECISION_BUILD)",
    "'./js/dz-buyer-trust-decision.js?v=' + encodeURIComponent(DZ_BUYER_TRUST_DECISION_BUILD)",
    "document.documentElement.dataset.dzBuyerTrustDecision = DZ_BUYER_TRUST_DECISION_BUILD",
):
    require(marker in composition, f"P2.12D composition marker missing: {marker}")
require(composition.count("loadDzBuyerTrustDecision();") == 1, "P2.12D loader duplicated")
require(
    composition.index("loadDzMerchandisingCollections();") < composition.index("loadDzBuyerTrustDecision();"),
    "P2.12D must compose after P2.12C",
)
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# P2.12C remains exact on its native P2.12B PR and invariant-only on descendants.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-12b-category-search-conversion" ]; then'
    in p2_12c_workflow,
    "P2.12C native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_12c_merchandising_collections_regression_check.py"
    in p2_12c_workflow,
    "P2.12C descendant invariant mode missing",
)

print("STAGE_P2_12D_BUYER_TRUST_PRODUCT_DECISION_OK")
