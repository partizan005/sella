#!/usr/bin/env python3
"""Permanent CI security gate for the current DZ production architecture.

This intentionally protects security invariants rather than historical build
markers. Stage-specific behavioral regressions stay in their own tests.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBAPP = ROOT / "webapp"
API_PATH = ROOT / "bot" / "api.py"
API_SERVER_PATH = ROOT / "bot" / "api_server.py"
BOT_PATH = ROOT / "bot" / "bot.py"
SELLER_BOT_PATH = ROOT / "bot" / "dz_seller_bot.py"
STARS_CHECKOUT_PATH = ROOT / "bot" / "dz_seller_stars_checkout.py"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "dz-regression.yml"

failures: list[str] = []


def need(value: bool, message: str) -> None:
    if not value:
        failures.append(message)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def async_function_source(source: str, name: str) -> str:
    tree = ast.parse(source)
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name
    ]
    if len(matches) != 1:
        failures.append(f"bot/api.py: expected exactly one async {name}() handler")
        return ""
    return ast.get_source_segment(source, matches[0]) or ""


api = read(API_PATH)
api_server = read(API_SERVER_PATH)
bot = read(BOT_PATH)
seller_bot = read(SELLER_BOT_PATH)
stars_checkout = read(STARS_CHECKOUT_PATH)
workflow = read(WORKFLOW_PATH)

# ---------------------------------------------------------------------------
# 1. Browser boundary: no privileged credentials and no direct privileged DB.
# ---------------------------------------------------------------------------
browser_files = [
    path
    for path in WEBAPP.rglob("*")
    if path.is_file() and path.suffix.lower() in {".html", ".js"}
]

secret_tokens = (
    "SUPABASE_SECRET_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
    "DZ_SELLER_BOT_TOKEN",
    "GEMINI_API_KEY",
    "ADMIN_SECRET",
    "RATE_LIMIT_HASH_SECRET",
    "sb_secret_",
)

privileged_table_pattern = re.compile(
    r"\b(?:db|supabase)\s*\.\s*from\s*\(\s*['\"]"
    r"(?:orders|favorites|shop_subscriptions|reviews|audit_logs|product_variants|sellers|products)"
    r"['\"]\s*\)",
    re.IGNORECASE,
)
storage_pattern = re.compile(
    r"\b(?:db|supabase)\s*\.\s*storage\b|\.storage\s*\.\s*from\s*\(",
    re.IGNORECASE,
)

for path in browser_files:
    text = read(path)
    rel = path.relative_to(ROOT)
    for token in secret_tokens:
        if token in text:
            failures.append(f"{rel}: privileged server credential reference leaked to browser: {token}")
    if privileged_table_pattern.search(text):
        failures.append(f"{rel}: direct privileged Supabase table access returned")
    if storage_pattern.search(text):
        failures.append(f"{rel}: direct browser Supabase Storage access returned")

for page_name in ("index.html", "admin.html", "superadmin.html"):
    page = read(WEBAPP / page_name)
    need("@supabase/supabase-js" not in page, f"webapp/{page_name}: browser Supabase SDK returned")
    need("window.supabase" not in page, f"webapp/{page_name}: browser Supabase client returned")
    need("createClient(" not in page, f"webapp/{page_name}: direct Supabase client creation returned")

config = read(WEBAPP / "js" / "config.js")
need("sb_publishable_" in config, "webapp/js/config.js: publishable browser key missing")
need("sb_secret_" not in config, "webapp/js/config.js: Supabase secret key leaked")
need("service_role" not in config.lower(), "webapp/js/config.js: service-role material leaked")

# ---------------------------------------------------------------------------
# 2. Backend credentials fail closed to secret/service-role keys only.
# ---------------------------------------------------------------------------
for label, source in (
    ("bot/api.py", api),
    ("bot/bot.py", bot),
    ("bot/dz_seller_bot.py", seller_bot),
):
    for token in ("SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY", "sb_secret_", "service_role"):
        need(token in source, f"{label}: backend Supabase key guard missing {token}")
    need("_resolve_supabase_server_key" in source, f"{label}: server key resolver missing")

need("publishable-invalid" in api, "bot/api.py: publishable Supabase key is not explicitly rejected")
need("anon-invalid" in api, "bot/api.py: anon Supabase key is not explicitly rejected")
need("Publishable/anon keys are forbidden" in api, "bot/api.py: API does not fail closed on browser keys")
need("publishable/anon" in bot, "bot/bot.py: marketplace bot does not reject browser keys")
need(
    "DZ Seller backend requires SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY" in seller_bot,
    "bot/dz_seller_bot.py: seller bot does not fail closed on invalid backend keys",
)

# ---------------------------------------------------------------------------
# 3. Server-side authority for seller and superadmin sensitive operations.
# ---------------------------------------------------------------------------
for handler in (
    "seller_products",
    "seller_product_variants",
    "seller_analytics",
    "seller_orders",
    "add_product",
    "update_product",
    "delete_product",
    "update_shop",
    "update_logo",
    "update_order_status",
):
    body = async_function_source(api, handler)
    if not body:
        continue
    need(
        "parse_and_verify_init_data" in body,
        f"bot/api.py:{handler}: Telegram initData verification missing",
    )
    need(
        "resolve_seller_for_user" in body,
        f"bot/api.py:{handler}: seller ownership is not resolved server-side",
    )

for handler in ("superadmin_data", "seller_action"):
    body = async_function_source(api, handler)
    if not body:
        continue
    need(
        "parse_and_verify_init_data" in body,
        f"bot/api.py:{handler}: Telegram initData verification missing",
    )
    need(
        "ADMIN_CHAT_ID" in body,
        f"bot/api.py:{handler}: superadmin identity is not enforced server-side",
    )

# Stage 17.2 must remain one trusted seller product snapshot.
seller_products_body = async_function_source(api, "seller_products")
if seller_products_body:
    need('supabase.table("products")' in seller_products_body, "seller_products: trusted backend product query missing")
    need('.eq("seller_id", seller_id)' in seller_products_body, "seller_products: resolved seller scope missing")
    need("_fetch_product_variant_rows" in seller_products_body, "seller_products: exact SKU snapshot missing")
    need("include_unassigned=True" in seller_products_body, "seller_products: legacy unassigned SKU compatibility missing")

admin = read(WEBAPP / "admin.html")
need("apiFetch('/seller-products'" in admin, "webapp/admin.html: trusted seller product endpoint missing")
need("/seller-product-variants" not in admin, "webapp/admin.html: split browser SKU read returned")

# ---------------------------------------------------------------------------
# 4. Critical mutation architecture remains atomic/server-authoritative.
# ---------------------------------------------------------------------------
send_order_body = async_function_source(api, "send_order")
if send_order_body:
    need("nevo_create_checkout_reservation" in send_order_body, "send_order: atomic checkout RPC missing")
    need('table("orders").insert' not in send_order_body, "send_order: direct non-atomic order insert returned")

order_status_body = async_function_source(api, "update_order_status")
if order_status_body:
    need("nevo_transition_order_status" in order_status_body, "update_order_status: atomic transition RPC missing")

# P3.6: legacy seller-subscription HTTP handlers are physically retired.
# Cached clients are handled only by permanent 410 tombstones in api_server.py.
# The replacement checkout is server-authoritative Telegram Stars in DZ Seller.
for legacy_path in (
    "/subscription-invoice",
    "/subscription-status",
    "/subscription-renewal",
):
    need(
        legacy_path not in api,
        f"bot/api.py: retired seller subscription route returned: {legacy_path}",
    )
    need(
        f'"{legacy_path}"' in api_server,
        f"bot/api_server.py: permanent tombstone missing: {legacy_path}",
    )

need(
    "LEGACY_SUBSCRIPTION_PATHS" in api_server
    and "if request.path in LEGACY_SUBSCRIPTION_PATHS:" in api_server,
    "legacy seller subscription paths are not intercepted at the API server boundary",
)

need(
    "SELLER_SUBSCRIPTION_MOVED_TO_DZ_SELLER" in api_server
    and 'SELLER_BOT_URL = "https://t.me/dz_seller_bot"' in api_server
    and '"recurring": False' in api_server
    and "status=410" in api_server,
    "legacy seller subscription tombstone contract is incomplete",
)

need(
    'STARS_PROVIDER = "telegram_stars"' in stars_checkout,
    "DZ Seller canonical Telegram Stars provider contract missing",
)
need(
    'STARS_CURRENCY = "XTR"' in stars_checkout,
    "DZ Seller canonical XTR currency contract missing",
)
need(
    "self.bot.send_invoice(" in stars_checkout
    and "currency=STARS_CURRENCY" in stars_checkout,
    "DZ Seller canonical Telegram Stars invoice path missing",
)
need(
    '"dz_finalize_telegram_stars_payment"' in stars_checkout,
    "DZ Seller trusted Stars payment finalizer missing",
)
need(
    "Stars financial truth was not recorded" in stars_checkout,
    "DZ Seller Stars checkout does not fail closed on missing financial truth",
)
need(
    re.search(r'SELLER_BOT_BUILD\s*=\s*"P3\.\d+"', seller_bot) is not None
    and "Telegram Stars" in seller_bot,
    "DZ Seller P3.x replacement ownership contract missing",
)

# ---------------------------------------------------------------------------
# 5. CI itself is least-privilege and permanently executes security checks.
# ---------------------------------------------------------------------------
need("permissions:\n  contents: read" in workflow, "CI permissions are not read-only")
for token in (
    "stage17_3_permanent_security_gate_regression_check.py",
    "dependency_lock_check.py",
    "release_security_gate_frontend_check.js",
):
    need(token in workflow, f"CI does not permanently run security check: {token}")

if failures:
    print("STAGE17_3_PERMANENT_SECURITY_GATE: FAILED")
    for failure in failures:
        print(f"- {failure}")
    raise SystemExit(1)

print(
    "STAGE17_3_PERMANENT_SECURITY_GATE_OK: browser secrets/direct privileged Supabase access are blocked; "
    "backend keys fail closed; seller/superadmin authority remains server-side; atomic checkout/order transitions, "
    "legacy payment fail-closed behavior and permanent CI security checks are enforced."
)
