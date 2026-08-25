"""Static regression gate for Stage P3.3 Platega callback authority."""

from __future__ import annotations

import ast
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
WEBHOOK = (ROOT / "bot" / "platega_webhook.py").read_text(encoding="utf-8")
MIGRATION = (ROOT / "sql" / "20260825_stage_p3_3_platega_callback_entitlement.sql").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


compile(WEBHOOK, "bot/platega_webhook.py", "exec")
ast.parse(WEBHOOK)

require('PLATEGA_CALLBACK_PATH = "/payments/platega/callback"' in WEBHOOK, "Canonical callback path changed")
require('hmac.compare_digest' in WEBHOOK, "Callback credentials require constant-time comparison")
require('"X-MerchantId"' in WEBHOOK and '"X-Secret"' in WEBHOOK, "Both Platega callback headers are required")
require('await client.get_transaction(transaction_id)' in WEBHOOK, "Callback must independently verify provider status server-to-server")
require('authoritative.amount != callback_amount' in WEBHOOK and 'authoritative.currency != callback_currency' in WEBHOOK, "Callback/provider amount and currency mismatch must fail closed")
require('provider_status == "PENDING"' in WEBHOOK and 'status=503' in WEBHOOK, "Provider lag must request callback retry")
require('_TERMINAL_STATUSES = frozenset({"CONFIRMED", "CANCELED", "CHARGEBACKED"})' in WEBHOOK, "Terminal provider status set changed")
require('provider_order_id = str(UUID(str(authoritative.payload or "").strip()))' in WEBHOOK, "Provider payload must carry local order UUID")
require('"p_order_id": order_id' in WEBHOOK, "Finalization must bind provider transaction to local order")
require('"dz_finalize_platega_transaction"' in WEBHOOK, "Webhook must finalize through atomic backend RPC")
require('return web.Response(status=200)' in WEBHOOK, "Successful callback acknowledgement must be HTTP 200")
require('request.app["dz_platega_supabase"]' in WEBHOOK, "Webhook must use trusted server Supabase client")

lower_sql = MIGRATION.lower()
require("create or replace function public.dz_apply_subscription_order" in lower_sql, "Entitlement RPC hardening is required")
require("seller_snapshot.status" in MIGRATION and "seller_snapshot.active is not true" in MIGRATION, "Apply-time seller eligibility guard is required")
require("DZ_ERROR:SELLER_NOT_ELIGIBLE" in MIGRATION, "Blocked/rejected seller must fail entitlement application")
require("create or replace function public.dz_finalize_platega_transaction" in lower_sql, "Atomic Platega finalization RPC is required")
require("payment_snapshot.order_id <> p_order_id" in MIGRATION, "Provider transaction must match provider payload order UUID")
require("PAYMENT_AMOUNT_MISMATCH" in MIGRATION and "PAYMENT_CURRENCY_MISMATCH" in MIGRATION, "Finalization must re-check money authority")
require("normalized_status not in ('CONFIRMED', 'CANCELED', 'CHARGEBACKED')" in MIGRATION, "Only documented terminal statuses may finalize")
require("payment_snapshot.status not in ('pending', 'confirmed')" in MIGRATION, "Confirmed transition must reject illegal source states")
require("order_snapshot.status not in ('pending', 'paid', 'applied')" in MIGRATION, "Confirmed order transition must reject illegal source states")
require("'reason', 'SELLER_NOT_ELIGIBLE'" in MIGRATION, "Confirmed money must remain recorded when seller cannot be activated")
require("payment_snapshot.status <> 'pending'" in MIGRATION and "order_snapshot.status not in ('created', 'pending')" in MIGRATION, "Canceled must never regress a confirmed/applied payment")
require("set status = 'chargeback'" in lower_sql, "Chargeback must be recorded in both ledgers")
require("security invoker" in lower_sql, "Payment RPCs must remain SECURITY INVOKER")
require("from anon" in lower_sql and "from authenticated" in lower_sql and "to service_role" in lower_sql, "Payment RPC execution must be backend-only")

for source in (WEBHOOK, MIGRATION):
    require("1cc90ead-a15b-4fbd-b18b-aacea2e03da6" not in source, "Live merchant id must never be committed")

print("P3.3 PLATEGA CALLBACK ENTITLEMENT REGRESSION: SUCCESS")
