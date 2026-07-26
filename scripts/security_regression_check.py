#!/usr/bin/env python3
"""Regression guard for NEVO browser and checkout trust boundaries.

Run before deployment:
    python scripts/security_regression_check.py

This does not replace a full audit. It protects the architectural guarantees
introduced in Stages 1-4.1: private data and media stay behind the backend,
checkout stock changes happen only through atomic PostgreSQL RPC functions,
and declared product variants never fall back to unrelated stock.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
WEBAPP = ROOT / "webapp"
API_PATH = ROOT / "bot" / "api.py"
BOT_PATH = ROOT / "bot" / "bot.py"
STAGE4_SQL = ROOT / "sql" / "20260726_stage4_atomic_reservations.sql"
STAGE4_1_SQL = ROOT / "sql" / "20260726_stage4_1_strict_variants.sql"

FORBIDDEN = {
    "direct browser access to orders": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]orders['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to favorites": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]favorites['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to shop subscriptions": re.compile(
        r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]shop_subscriptions['\"]\s*\)",
        re.IGNORECASE,
    ),
    "direct browser access to Supabase Storage": re.compile(
        r"\b(?:db|supabase)\s*\.\s*storage\b|\.storage\s*\.\s*from\s*\(",
        re.IGNORECASE,
    ),
}

violations: list[str] = []

# Deployment must never reach Timeweb with a Python syntax/indentation error.
for python_path in (API_PATH, BOT_PATH):
    try:
        source = python_path.read_text(encoding="utf-8")
        compile(source, str(python_path), "exec")
    except Exception as error:
        violations.append(
            f"{python_path.relative_to(ROOT)}: Python compile failed: {error}"
        )

for path in WEBAPP.rglob("*"):
    if path.suffix.lower() not in {".html", ".js"} or not path.is_file():
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    for label, pattern in FORBIDDEN.items():
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append(f"{path.relative_to(ROOT)}:{line}: {label}")

index_text = (WEBAPP / "index.html").read_text(encoding="utf-8", errors="replace")
if "checkout_id:" not in index_text or "getStableCheckoutId" not in index_text:
    violations.append("webapp/index.html: checkout retry idempotency is missing")

api_text = API_PATH.read_text(encoding="utf-8", errors="replace")
try:
    send_order_body = api_text.split("async def send_order(request):", 1)[1].split(
        "async def verify_seller", 1
    )[0]
except IndexError:
    send_order_body = ""
    violations.append("bot/api.py: send_order function boundary not found")

if "nevo_create_checkout_reservation" not in send_order_body:
    violations.append("bot/api.py: send_order does not use atomic checkout RPC")
if 'table("orders").insert' in send_order_body or "table('orders').insert" in send_order_body:
    violations.append("bot/api.py: send_order inserts orders outside PostgreSQL transaction")
if "stock decrement" in send_order_body.lower():
    violations.append("bot/api.py: legacy non-atomic stock decrement returned")
if "if allowed_sizes:" not in send_order_body or "if size not in size_stock_map:" not in send_order_body:
    violations.append("bot/api.py: declared sizes can fall back to general stock")
if "canonical_color" not in send_order_body:
    violations.append("bot/api.py: selected color is not canonicalized and checked")

try:
    status_body = api_text.split("async def update_order_status(request):", 1)[1].split(
        "async def add_product", 1
    )[0]
except IndexError:
    status_body = ""
    violations.append("bot/api.py: update_order_status function boundary not found")

if "nevo_transition_order_status" not in status_body:
    violations.append("bot/api.py: order status does not use atomic inventory transition RPC")

if not STAGE4_SQL.exists():
    violations.append("sql/20260726_stage4_atomic_reservations.sql: migration missing")
else:
    sql_text = STAGE4_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "nevo_create_checkout_reservation",
        "nevo_transition_order_status",
        "nevo_release_expired_reservations",
        "inventory_movements",
        "orders_checkout_seller_unique_idx",
    ):
        if required not in sql_text:
            violations.append(f"Stage 4 SQL: required object missing: {required}")

if not STAGE4_1_SQL.exists():
    violations.append("sql/20260726_stage4_1_strict_variants.sql: migration missing")
else:
    strict_sql = STAGE4_1_SQL.read_text(encoding="utf-8", errors="replace")
    for required in (
        "nevo_csv_canonical",
        "A declared size never falls back",
        "jsonb_typeof(size_stock_value) <> 'object'",
    ):
        if required not in strict_sql:
            violations.append(f"Stage 4.1 SQL: required strict-variant rule missing: {required}")

if "validateCartAvailability" not in index_text or "checkout-summary-card" not in index_text:
    violations.append("webapp/index.html: checkout variant validation/summary is missing")

if violations:
    print("SECURITY REGRESSION DETECTED", file=sys.stderr)
    for item in violations:
        print(f"- {item}", file=sys.stderr)
    raise SystemExit(1)

print(
    "Security regression check passed: backend-only data/media, atomic checkout, "
    "strict variants, and Python deployment compile are all enforced."
)
