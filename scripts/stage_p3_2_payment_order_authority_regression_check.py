"""Static regression gate for Stage P3.2 Payment Order Authority."""

from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLANS = (ROOT / "bot" / "dz_seller_plans.py").read_text(encoding="utf-8")
CHECKOUT = (ROOT / "bot" / "dz_subscription_checkout.py").read_text(encoding="utf-8")
MIGRATION = (ROOT / "sql" / "20260825_stage_p3_2_payment_order_authority.sql").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)

compile(PLANS, "bot/dz_seller_plans.py", "exec")
compile(CHECKOUT, "bot/dz_subscription_checkout.py", "exec")
ast.parse(PLANS)
checkout_tree = ast.parse(CHECKOUT)

require('title="Start"' in PLANS and 'price_rub=Decimal("9900.00")' in PLANS, "Start price authority changed")
require('title="Growth"' in PLANS and 'price_rub=Decimal("19900.00")' in PLANS, "Growth price authority changed")
require('internal_plan="basic"' in PLANS and 'internal_plan="pro"' in PLANS, "Internal plan mapping changed")
require(PLANS.count("access_days=30") == 2, "Both paid plans must remain 30-day access")
require('currency: str = "RUB"' in PLANS, "Platega seller pricing must remain RUB")

create_method = next(node for node in ast.walk(checkout_tree) if isinstance(node, ast.AsyncFunctionDef) and node.name == "create_platega_checkout")
args = [arg.arg for arg in create_method.args.kwonlyargs]
require("seller_id" not in args, "Caller must never supply seller_id authority")
require("amount" not in args and "currency" not in args and "access_days" not in args, "Caller must never supply price/currency/duration authority")
require(args == ["telegram_id", "plan_key", "payment_method", "username"], "Checkout public input contract drifted")
require('.eq("telegram_id", telegram_id)' in CHECKOUT, "Seller must be resolved by server-side Telegram identity")
require('.eq("status", "active")' in CHECKOUT and '.eq("active", True)' in CHECKOUT, "Only active sellers may create checkout")
require('provider": "platega"' in CHECKOUT, "Local order provider must be Platega")
require('status": "created"' in CHECKOUT, "Local order must exist before provider call")
require('payload=order_id' in CHECKOUT, "Provider payload must bind transaction to local order id")
require('user_id=normalized_telegram_id' in CHECKOUT, "Provider antifraud identity must come from verified Telegram identity")
require('"dz_attach_platega_transaction"' in CHECKOUT, "Provider transaction must attach through atomic backend RPC")
require('"status": "failed"' not in CHECKOUT, "Ambiguous provider/attach failures must not unlock blind checkout retries")
require("Keeping the order `created`" in CHECKOUT, "Ambiguous-create reconciliation invariant missing")
require("on delete restrict" in MIGRATION.lower(), "Financial foreign keys must not cascade-delete")
require(MIGRATION.lower().count("on delete restrict") >= 2, "Both financial foreign keys require RESTRICT")
require("revoke delete, truncate" in MIGRATION.lower(), "service_role destructive ledger privileges must be revoked")
require("seller_subscription_orders_platega_open_uidx" in MIGRATION, "Concurrent open Platega checkout uniqueness is required")
require("status in ('created', 'pending')" in MIGRATION, "Open-checkout index must cover created and pending")
require("security invoker" in MIGRATION.lower(), "Attach RPC must remain SECURITY INVOKER")
require("order_snapshot.provider <> 'platega'" in MIGRATION, "Attach RPC must hard-bind Platega provider")
require("order_snapshot.status <> 'created'" in MIGRATION, "Attach RPC must only transition created orders")
require("PAYMENT_AMOUNT_MISMATCH" in MIGRATION and "PAYMENT_CURRENCY_MISMATCH" in MIGRATION, "Attach RPC must compare amount and currency")
require("'pending'" in MIGRATION, "Attached transactions must enter pending state")
require("to service_role" in MIGRATION.lower(), "Attach RPC execute must be backend-only")
for source in (PLANS, CHECKOUT, MIGRATION):
    require("1cc90ead-a15b-4fbd-b18b-aacea2e03da6" not in source, "Live merchant id must never be committed")
print("P3.2 PAYMENT ORDER AUTHORITY REGRESSION: SUCCESS")
