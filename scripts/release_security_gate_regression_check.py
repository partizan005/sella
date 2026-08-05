#!/usr/bin/env python3
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BOT = (ROOT / "bot" / "bot.py").read_text(encoding="utf-8")
API = (ROOT / "bot" / "api.py").read_text(encoding="utf-8")
APP = (ROOT / "webapp" / "js" / "marketplace-app.js").read_text(encoding="utf-8")
STORAGE = (ROOT / "webapp" / "js" / "storage-migrations.js").read_text(encoding="utf-8")
SQL = (ROOT / "sql" / "20260805_stage13_12_release_security_gate.sql").read_text(encoding="utf-8")
INDEX = (ROOT / "webapp" / "index.html").read_text(encoding="utf-8")

failures = []
def require(source, token, message):
    if token not in source:
        failures.append(message)
def forbid(source, token, message):
    if token in source:
        failures.append(message)

require(INDEX, 'data-build="3C.34.0-release-security-gate"', 'release build marker missing')
require(BOT, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot runtime version missing')
require(API, 'API_VERSION = "3C.20.0"', 'API version missing')

require(BOT, '"nevo_transition_order_status"', 'bot does not use atomic order transition RPC')
forbid(BOT, 'def _bot_restore_order_stock(', 'manual stock restoration remains in bot')
forbid(BOT, 'supabase.table("orders").update({"status": status_text})', 'bot still updates order status directly')
require(BOT, '"nevo_apply_subscription_payment"', 'bot does not use atomic subscription RPC')

payment_start = BOT.find('@dp.message(F.successful_payment)')
payment_end = BOT.find('@dp.message(Command("app"))', payment_start)
payment_body = BOT[payment_start:payment_end]
for token in [
    'supabase.table("subscription_payments").insert',
    'supabase.table("subscription_payments").update',
    'supabase.table("sellers").update',
]:
    forbid(payment_body, token, f'non-atomic payment write remains: {token}')

for token in [
    'create or replace function public.nevo_apply_subscription_payment(',
    'security definer',
    'from public.sellers',
    'for update;',
    'on conflict (payment_key) do nothing',
    "payment_snapshot.status = 'applied'",
    'update public.subscription_payments',
    'update public.sellers',
    'revoke all on function public.nevo_apply_subscription_payment(',
    'to service_role;',
]:
    require(SQL.lower(), token.lower(), f'atomic subscription SQL missing: {token}')

require(STORAGE, 'const STORAGE_SCHEMA_VERSION = 3;', 'storage schema v3 missing')
require(STORAGE, 'function sanitizeOrderHistoryForStorage(value)', 'order-history sanitizer missing')
require(STORAGE, 'signatureHash', 'pending checkout hash schema missing')
forbid(STORAGE, 'signature: String(value.signature)', 'raw checkout signature remains in migration schema')
require(APP, 'async function hashCheckoutSignature(signature)', 'checkout signature hashing missing')
require(APP, 'const checkoutId = await getStableCheckoutId(checkoutSignature);', 'checkout does not await hashed id')
require(APP, 'sanitizeOrderHistoryForStorage(orderHistory)', 'runtime order-history persistence is not sanitized')
forbid(APP, 'signature,\n            createdAt', 'raw checkout signature is still persisted')

require(API, 'raise RuntimeError("BOT_TOKEN environment variable is required")', 'API does not fail closed without BOT_TOKEN')
require(API, 'return None, "Invalid init_data"', 'initData parser may expose internal exception text')
forbid(API, '{"ok": False, "error": str(e)}', 'raw exception still returned to clients')

if failures:
    print('Stage 13.12 release security gate: FAILED')
    for failure in failures:
        print(f'- {failure}')
    raise SystemExit(1)
print('Stage 13.12 release security gate: PASSED')
