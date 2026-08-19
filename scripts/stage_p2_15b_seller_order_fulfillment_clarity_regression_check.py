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
api_path = "bot/api.py"
workflow_path = ".github/workflows/stage-p2-15b-seller-order-fulfillment-clarity.yml"
report_path = "STAGE_P2_15B_SELLER_ORDER_FULFILLMENT_CLARITY_REPORT.md"
script_path = "scripts/stage_p2_15b_seller_order_fulfillment_clarity_regression_check.py"

seller = read(seller_path)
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
    expected = {seller_path, workflow_path, report_path, script_path}
    require(changed == expected, f"unexpected P2.15B scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.15B must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.15B must not change backend/bot code")
    require(not any(path.startswith("webapp/css/") for path in changed), "P2.15B must not add a CSS override layer")
    require("webapp/js/frontend-composition.js" not in changed, "P2.15B must not add a new frontend loader")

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

# Seller UI must surface the already-authorized data without inventing payment state.
for marker in (
    "function deliveryLabel(value)",
    "function paymentLabel(value)",
    "function nextFulfillmentStep(order)",
    "order.buyer_phone",
    "order.buyer_address",
    "order.payment_method",
    "detailRow('Телефон', phone)",
    "detailRow('Получение', deliveryLabel(order.delivery_method))",
    "detailRow('Адрес / пункт', address)",
    "detailRow('Способ оплаты', paymentLabel(order.payment_method))",
    "detailRow('Дальше', nextStep)",
    "pickup: 'Самовывоз'",
    "ozon: 'Ozon Доставка'",
    "online: 'Онлайн'",
    "on_delivery: 'При получении'",
    "ask_seller: 'Согласовать с покупателем'",
    "return 'Начать сборку';",
    "'Подготовить к выдаче' : 'Передать в доставку'",
    "return 'Выдать покупателю';",
    "return 'После получения — завершить';",
    "Контакт, получение и следующий шаг по каждому заказу.",
):
    require(marker in seller, f"seller fulfillment UI invariant missing: {marker}")

for misleading in (
    "Оплачено",
    "Оплата подтверждена",
    "Платёж подтверждён",
):
    require(misleading not in seller, f"P2.15B must not infer payment state: {misleading}")

# Status remains the single existing seller order mutation authority.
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
