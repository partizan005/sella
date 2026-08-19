from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


backend = read("bot/buyer_merchandising.py")
api_server = read("bot/api_server.py")
frontend = read("webapp/js/dz-buyer-merchandising.js")
composition = read("webapp/js/frontend-composition.js")
p2_11_workflow = read(".github/workflows/stage-p2-11-entitlement-origin-safety.yml")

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
        ".github/workflows/stage-p2-11-entitlement-origin-safety.yml",
        ".github/workflows/stage-p2-12a-buyer-discovery-merchandising.yml",
        "STAGE_P2_12A_BUYER_DISCOVERY_MERCHANDISING_REPORT.md",
        "bot/api_server.py",
        "bot/buyer_merchandising.py",
        "scripts/stage_p2_12a_buyer_discovery_merchandising_regression_check.py",
        "webapp/css/dz-buyer-merchandising.css",
        "webapp/js/dz-buyer-merchandising.js",
        "webapp/js/frontend-composition.js",
    }
    require(changed == expected, f"unexpected P2.12A scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.12A must not change SQL")

# Read-only ranking authority: telemetry insert is the only database write in
# this module and exists solely to restore the already-emitted `share` event.
for forbidden in (".update(", ".delete(", ".upsert(", ".rpc("):
    require(forbidden not in backend, f"merchandising backend gained forbidden mutation: {forbidden}")
require(backend.count('.insert({') == 1, "P2.12A must contain exactly one telemetry insert")
require('supabase.table("product_events").insert({' in backend,
        "the only P2.12A insert must target product_events")
for forbidden_table in (
    'table("sellers").insert',
    'table("sellers").update',
    'table("products").update',
    'table("orders").update',
    'table("subscription_payments").',
    'table("seller_subscription_orders").',
):
    require(forbidden_table not in backend, f"P2.12A gained business mutation: {forbidden_table}")

for marker in (
    'MERCHANDISING_ROUTE = "/public/merchandising"',
    'MERCHANDISING_VERSION = "P2.12A.0"',
    'EVENT_WINDOW_DAYS = 30',
    'ORDER_WINDOW_DAYS = 90',
    'CACHE_SECONDS = 120',
    '"view": 1.0',
    '"favorite": 4.0',
    '"cart": 6.0',
    '"share": 3.0',
    'seen_event_signals: set[tuple[str, str, str, str]] = set()',
    'bucket = "7d" if age <= timedelta(days=7) else "30d"',
    'order_weight = 12.0 if age <= timedelta(days=30) else 4.0',
    '"trending_product_ids": _score_products(event_rows, order_rows, now)',
    '"read_only": True',
    'if str(data.get("event_type") or "").strip().lower() != "share":',
    'parse_and_verify_init_data(data.get("init_data", ""))',
    'f"event:{telegram_id}:{product_id}:share"',
    'window=300',
):
    require(marker in backend, f"merchandising safety marker missing: {marker}")

# The public response may compute from internal event/order variables, but it
# must never serialize buyer identities, raw counts, or those internal rows as
# response keys. Test quoted mapping keys rather than plain variable names.
public_payload_start = backend.index('return {\n        "ok": True,\n        "trending_product_ids"')
public_payload_end = backend.index('\n    }', public_payload_start) + 6
public_payload = backend[public_payload_start:public_payload_end]
for sensitive_key in (
    '"telegram_id":',
    '"viewer":',
    '"viewers":',
    '"carter":',
    '"carters":',
    '"favoriter":',
    '"favoriters":',
    '"raw_count":',
    '"event_rows":',
    '"order_rows":',
):
    require(
        sensitive_key not in public_payload,
        f"public ranking leaked sensitive/internal key: {sensitive_key}",
    )

# API composition: ranking is Telegram-only and share compatibility remains
# behind verified initData rather than frontend authority.
for marker in (
    "from buyer_merchandising import (",
    "register_buyer_merchandising(",
    '"/public/merchandising",',
    "build_share_event_compatibility_middleware(",
):
    require(marker in api_server, f"P2.12A api composition marker missing: {marker}")
require(
    api_server.index("register_seller_entitlement_origin(")
    < api_server.index("register_buyer_merchandising(")
    < api_server.index("register_seller_workspace(app)"),
    "P2.12A route registration order changed",
)
require(
    api_server.index("app.middlewares.append(telegram_only_public_middleware)")
    < api_server.index("app.middlewares.append(build_share_event_compatibility_middleware("),
    "share compatibility must remain inside the established public middleware stack",
)

# Buyer runtime must consume only trusted APIs/current catalog and remain free of
# direct Supabase authority or polling/observer behavior.
for marker in (
    "const BUILD = 'P2.12A.0'",
    "const ENDPOINT = '/public/merchandising'",
    "window.NEVO_MARKETPLACE_BOOT",
    "window._catalog",
    "Сейчас выбирают",
    "Товары с живым интересом покупателей DZ.",
    "MAX_PER_CATEGORY = 2",
    "applyEmptyCategoryVisibility(counts, document)",
    "wrapAllCategories(counts)",
    "window.openProductDirect",
):
    require(marker in frontend, f"P2.12A buyer marker missing: {marker}")
# Match actual Supabase/browser client surfaces rather than generic JS helpers
# such as Array.from(...), which is safe and intentionally used by descendants.
for forbidden in (
    "createClient(",
    "supabase.from(",
    "window.supabase",
    "@supabase/",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "seller_id",
    "admin_id",
    "telegram_id",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in frontend, f"P2.12A browser gained authority/polling: {forbidden}")

require("const DZ_BUYER_MERCHANDISING_BUILD = 'P2.12A.0'" in composition,
        "P2.12A composition build missing")
require("function loadDzBuyerMerchandising()" in composition,
        "P2.12A composition loader missing")
require(composition.count("loadDzBuyerMerchandising();") == 1,
        "P2.12A loader duplicated")
require(
    "'./js/dz-buyer-merchandising.js?v=' + encodeURIComponent(DZ_BUYER_MERCHANDISING_BUILD)"
    in composition,
    "P2.12A JS is not cache-busted",
)
require(
    "'./css/dz-buyer-merchandising.css?v=' + encodeURIComponent(DZ_BUYER_MERCHANDISING_BUILD)"
    in composition,
    "P2.12A CSS is not cache-busted",
)
for forbidden in ("apiFetch(", "apiJson(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# Parent CI remains exact on its native PR but stack-safe for descendants.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-8b-seller-approval-first-product-handoff" ]; then'
    in p2_11_workflow,
    "P2.11 native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_11_entitlement_origin_safety_regression_check.py"
    in p2_11_workflow,
    "P2.11 descendant invariant mode missing",
)

for ddl in ("CREATE TABLE", "ALTER TABLE", "DROP TABLE", "CREATE FUNCTION"):
    require(ddl not in backend.upper(), f"P2.12A unexpectedly contains DDL: {ddl}")

print("STAGE_P2_12A_BUYER_DISCOVERY_MERCHANDISING_OK")
