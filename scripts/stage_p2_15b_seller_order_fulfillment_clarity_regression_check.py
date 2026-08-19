from pathlib import Path
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


seller_path = "webapp/js/seller-workspace-telegram.js"
style_path = "webapp/css/seller-workspace-telegram.css"
api_path = "bot/api.py"
workflow_path = ".github/workflows/stage-p2-15b-seller-order-fulfillment-clarity.yml"
report_path = "STAGE_P2_15B_SELLER_ORDER_FULFILLMENT_CLARITY_REPORT.md"
script_path = "scripts/stage_p2_15b_seller_order_fulfillment_clarity_regression_check.py"

seller = read(seller_path)
styles = read(style_path)
api = read(api_path)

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
    expected = {seller_path, style_path, workflow_path, report_path, script_path}
    require(changed == expected, f"unexpected P2.15B scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.15B must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.15B must not change backend/bot code")
    css_changes = {path for path in changed if path.startswith("webapp/css/")}
    require(css_changes == {style_path}, f"P2.15B must keep one existing CSS owner: {sorted(css_changes)}")
    require("webapp/js/frontend-composition.js" not in changed, "P2.15B must not add or change the frontend composition owner")

# The existing trusted seller endpoint already exposes the fulfillment fields.
for marker in (
    "SELLER_ORDER_FIELDS = (",
    "buyer_name,buyer_phone,buyer_address,delivery_method,payment_method",
    "supabase.table(\"orders\")",
    ".select(SELLER_ORDER_FIELDS)",
    ".eq(\"seller_id\", seller[\"id\"])",
    "resolve_seller_for_user(telegram_id, data.get(\"seller_id\"))",
):
    require(marker in api, f"trusted seller-order invariant missing: {marker}")

# Preserve the established seller runtime compatibility build for inherited
# Stage contracts, while P2.15B owns a separate stage marker for its CSS and
# diagnostics. This avoids rewriting old composition authority for a child UI stage.
for marker in (
    "const BUILD = '16.2F.1';",
    "const P2_15B_BUILD = 'P2.15B.0';",
    "encodeURIComponent(P2_15B_BUILD)",
    "link.dataset.nevoSellerTelegramNative = P2_15B_BUILD;",
    "root.dataset.dzSellerOrderFulfillment = P2_15B_BUILD;",
    "fulfillmentBuild: P2_15B_BUILD",
):
    require(marker in seller, f"P2.15B build compatibility invariant missing: {marker}")

# Seller UI surfaces authorized fulfillment data and keeps filtering local.
for marker in (
    "const ORDER_FILTERS = Object.freeze([",
    "let activeOrderFilter = 'all';",
    "function deliveryLabel(value)",
    "function paymentLabel(value)",
    "function nextFulfillmentStep(order)",
    "function matchesOrderFilter(order, code)",
    "function orderFilters(orders, onSelect)",
    "function fulfillmentLine(iconName, value, options)",
    "order.buyer_phone",
    "order.buyer_address",
    "order.payment_method",
    "fulfillmentLine('phone', phone",
    "fulfillmentLine('pin', address",
    "`Оплата: ${paymentLabel(order.payment_method)}`",
    "const next = el('div', 'sn-next-step');",
    "pickup: 'Самовывоз'",
    "ozon: 'Ozon Доставка'",
    "online: 'Онлайн'",
    "on_delivery: 'При получении'",
    "ask_seller: 'Согласовать с покупателем'",
    "return 'Начать сборку';",
    "'Подготовить к выдаче' : 'Передать в доставку'",
    "return 'Выдать покупателю';",
    "return 'После получения — завершить';",
    "panel.replaceChildren(pageHead('Заказы', ''));",
    "orders.filter(order => matchesOrderFilter(order, activeOrderFilter))",
):
    require(marker in seller, f"seller fulfillment UI invariant missing: {marker}")

for misleading in (
    "Оплачено",
    "Оплата подтверждена",
    "Платёж подтверждён",
):
    require(misleading not in seller, f"P2.15B must not infer payment state: {misleading}")

# The existing CSS owner carries the order command-surface polish; no new layer.
require("/* P2.15B — Seller order command surface." in styles, "P2.15B seller order style section missing")
p2_styles = styles.split("/* P2.15B — Seller order command surface.", 1)[1]
for marker in (
    ".sn-order-filters",
    ".sn-order-filter.is-active",
    ".sn-order-filter-count",
    ".sn-status-badge",
    ".sn-fulfillment",
    ".sn-fulfillment-line",
    ".sn-fulfillment-value",
    ".sn-next-step",
    ".sn-order-details",
    "background: var(--sn-accent);",
    "border-top: .5px solid var(--sn-separator);",
):
    require(marker in p2_styles, f"P2.15B visual invariant missing: {marker}")
for forbidden_style in (
    "linear-gradient",
    "radial-gradient",
    "backdrop-filter",
    "-webkit-backdrop-filter",
):
    require(forbidden_style not in p2_styles, f"P2.15B order UI must stay opaque/native: {forbidden_style}")

# Next-step is explanatory only; status remains the single seller order mutation affordance.
require("const next = el('div', 'sn-next-step');" in seller, "next-step must stay non-actionable")
require("el('button', 'sn-next-step'" not in seller, "next-step must not become a mutation button")
for marker in (
    "function statusRow(order, refresh)",
    "openStatusSheet(order, refresh)",
    "function transitionOrderStatus(order, status, button, refresh)",
    "await post('/update-order-status', {",
    "order_id: String(order.id)",
):
    require(marker in seller, f"seller status authority invariant missing: {marker}")

routes = set(re.findall(r"post\('([^']+)'", seller))
allowed_routes = {
    "/seller-orders",
    "/seller-products",
    "/update-order-status",
    "/seller-analytics",
}
require(routes <= allowed_routes, f"P2.15B introduced unexpected seller route(s): {sorted(routes - allowed_routes)}")
require("/seller-orders" in routes, "seller orders read path missing")
require("/update-order-status" in routes, "existing seller status mutation path missing")

for forbidden in (
    "service_role",
    "sb_secret_",
    "createClient(",
    ".rpc(",
    "/seller-action",
    "/superadmin",
):
    require(forbidden not in seller, f"seller fulfillment UI gained forbidden authority: {forbidden}")

print("STAGE_P2_15B_SELLER_ORDER_FULFILLMENT_CLARITY_OK")
