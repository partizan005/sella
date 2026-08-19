from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


sql_path = "sql/20260819_stage_p2_12c_merchandising_collections.sql"
backend_path = "bot/merchandising_collections.py"
api_server_path = "bot/api_server.py"
buyer_path = "webapp/js/dz-merchandising-collections.js"
control_path = "webapp/js/dz-merchandising-control-plane.js"
buyer_css_path = "webapp/css/dz-merchandising-collections.css"
control_css_path = "webapp/css/dz-merchandising-control-plane.css"
api_client_path = "webapp/js/api-client.js"
composition_path = "webapp/js/frontend-composition.js"
p2_12b_workflow_path = ".github/workflows/stage-p2-12b-category-search-conversion.yml"
p2_10d_gate_path = "scripts/stage_p2_10d_release_composition_regression_check.py"

sql = read(sql_path)
backend = read(backend_path)
api_server = read(api_server_path)
buyer = read(buyer_path)
control = read(control_path)
buyer_css = read(buyer_css_path)
control_css = read(control_css_path)
api_client = read(api_client_path)
composition = read(composition_path)
p2_12b_workflow = read(p2_12b_workflow_path)
p2_10d_gate = read(p2_10d_gate_path)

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
        ".github/workflows/stage-p2-12b-category-search-conversion.yml",
        ".github/workflows/stage-p2-12c-merchandising-collections.yml",
        "STAGE_P2_12C_MERCHANDISING_COLLECTIONS_REPORT.md",
        api_server_path,
        backend_path,
        p2_10d_gate_path,
        sql_path,
        "scripts/stage_p2_12c_merchandising_collections_regression_check.py",
        buyer_css_path,
        control_css_path,
        api_client_path,
        buyer_path,
        control_path,
        composition_path,
    }
    require(changed == expected, f"unexpected P2.12C scope: {sorted(changed)}")
    sql_files = sorted(path for path in changed if path.endswith(".sql"))
    require(sql_files == [sql_path], f"unexpected P2.12C SQL scope: {sql_files}")

# Migration must remain a single server-only aggregate table. Browser roles get
# no policy and no grants; the service role is the only database principal used
# by the trusted API for this feature.
for marker in (
    "create table if not exists public.merchandising_collections",
    "product_ids bigint[] not null default '{}'::bigint[]",
    "cardinality(product_ids) <= 24",
    "0 < all(product_ids)",
    "surface = 'home'",
    "version integer not null default 1",
    "archived_at timestamp with time zone null",
    "create unique index if not exists merchandising_collections_surface_key_active_uq",
    "where archived_at is null",
    "alter table public.merchandising_collections enable row level security",
    "revoke all on table public.merchandising_collections from anon, authenticated",
    "grant select, insert, update, delete on table public.merchandising_collections to service_role",
):
    require(marker in sql, f"P2.12C migration invariant missing: {marker}")

for forbidden in (
    "create policy",
    "grant select on table public.merchandising_collections to anon",
    "grant select on table public.merchandising_collections to authenticated",
    "insert into public.merchandising_collections",
):
    require(forbidden not in sql.lower(), f"P2.12C migration gained forbidden behavior: {forbidden}")

# Backend authority: verified superadmin, bounded inputs, product validation,
# optimistic locking and required audit terminal outcomes.
for marker in (
    'COLLECTIONS_PUBLIC_ROUTE = "/public/collections"',
    'COLLECTIONS_VERSION = "P2.12C.0"',
    "MAX_ACTIVE_COLLECTIONS = 4",
    "MAX_TOTAL_COLLECTIONS = 20",
    "MAX_PRODUCT_IDS = 24",
    "MIN_ACTIVE_PRODUCT_IDS = 2",
    "parse_and_verify_init_data(init_data)",
    "str(telegram_id) != str(admin_chat_id)",
    'supabase.table("products")',
    '.select("id,extra_fields")',
    'extra.get("is_published") is False',
    "_ensure_key_available(supabase, key, collection_id)",
    "_count_other_active(supabase, collection_id) >= MAX_ACTIVE_COLLECTIONS",
    'action = "merchandising_collection.create" if not current else "merchandising_collection.update"',
    'action="merchandising_collection.archive"',
    'outcome="requested"',
    'outcome="success"',
    'outcome="failure"',
    "required=True",
    '.eq("version", expected_version)',
    '"code": "VERSION_CONFLICT"',
    '"schema_ready": False',
    '"catalog_authority": "/public-catalog"',
):
    require(marker in backend, f"P2.12C backend invariant missing: {marker}")

# Public payload must stay identifiers + presentation metadata. No buyer/seller,
# payment, stock, contact, secret or privilege fields may be serialized by the
# collection endpoint.
public_segment = backend.split("def _public_payload", 1)[1].split("def _control_payload", 1)[0]
for marker in ('"id"', '"key"', '"title"', '"subtitle"', '"position"', '"product_ids"'):
    require(marker in public_segment, f"P2.12C public payload missing: {marker}")
for forbidden in (
    "telegram_id",
    "seller_id",
    "buyer_telegram_id",
    "price",
    "stock",
    "phone",
    "username",
    "payment",
    "service_role",
    "secret",
):
    require(forbidden not in public_segment, f"P2.12C public payload leaked field: {forbidden}")

# Route composition must register before the router freezes and protect the
# buyer endpoint with the same Telegram initData middleware as the catalog.
for marker in (
    "from merchandising_collections import register_merchandising_collections",
    "register_merchandising_collections(",
    '"/public/collections",',
    '"/public/merchandising",',
):
    require(marker in api_server, f"P2.12C API registration/auth invariant missing: {marker}")
require(
    api_server.index("register_merchandising_collections(") < api_server.index("TELEGRAM_ONLY_PUBLIC_PATHS"),
    "P2.12C routes must register before middleware/runtime startup",
)

# The shared browser client must mirror every Telegram-only buyer route. This
# also permanently closes the P2.12A merchandising-header regression discovered
# during the P2.12C audit.
for path in ("/public-catalog", "/public/home", "/public/merchandising", "/public/collections"):
    require(f"'{path}'" in api_client, f"shared Telegram route missing from api-client: {path}")
require("attachTelegramOnlyHeader(url, headers)" in api_client, "shared Telegram header attachment missing")
require("headers.set('X-Telegram-Init-Data', initData)" in api_client, "Telegram initData header missing")

# Buyer runtime consumes only IDs from collections, intersects them with the
# trusted catalog and filters unavailable inventory using established helpers.
for marker in (
    "const BUILD = 'P2.12C.0'",
    "const ENDPOINT = '/public/collections'",
    "const MAX_COLLECTIONS = 4",
    "const MAX_PRODUCT_IDS = 24",
    "const MIN_VISIBLE = 2",
    "function catalog()",
    "Array.isArray(window._catalog)",
    "function resolveProducts(collection, items)",
    "const byId = new Map",
    "byId.get(String(productId))",
    "explicitUnavailable(product)",
    "if (products.length < MIN_VISIBLE) return null",
    "products.slice(0, MAX_VISIBLE)",
    "window.DZ_MERCHANDISING_COLLECTIONS = Object.freeze",
    "catalogAuthority: '/public-catalog'",
):
    require(marker in buyer, f"P2.12C buyer invariant missing: {marker}")

for forbidden in (
    "createClient(",
    "window.supabase",
    "supabase.from(",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "seller_id",
    "admin_id",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in buyer, f"P2.12C buyer gained forbidden authority/polling: {forbidden}")

# Superadmin UI may call only trusted backend endpoints for collection changes.
for marker in (
    "const BUILD = 'P2.12C.0'",
    "Подборки",
    "До 4 активных коллекций",
    "MAX_PRODUCTS = 24",
    "selectedIds",
    "/control/merchandising/collections/list",
    "/control/merchandising/collections/save",
    "/control/merchandising/collections/archive",
    "expected_version",
    "getTelegramInitData",
    "VERSION_CONFLICT",
    "Подборка сохранена. Deploy не требуется.",
):
    require(marker in control, f"P2.12C Control Plane invariant missing: {marker}")

for forbidden in (
    "createClient(",
    "window.supabase",
    "supabase.from(",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in control, f"P2.12C Control Plane gained forbidden authority/polling: {forbidden}")

# UI contract: Telegram-native sheets, safe-area, dark surfaces and reduced motion.
for marker in (
    ".dz-collection-overlay",
    ".dz-collection-sheet",
    ".dz-collection-sheet-grid",
    "env(safe-area-inset-bottom)",
    "@media (prefers-reduced-motion: reduce)",
):
    require(marker in buyer_css, f"P2.12C buyer CSS invariant missing: {marker}")
for marker in (
    ".dz-merch-control-panel",
    ".dz-merch-editor-overlay",
    ".dz-merch-editor-sheet",
    ".dz-merch-switch",
    ".dz-merch-product-row.is-selected",
    "env(safe-area-inset-bottom)",
    "@media (prefers-reduced-motion: reduce)",
):
    require(marker in control_css, f"P2.12C Control Plane CSS invariant missing: {marker}")

# Keep raw decorative emoji out until the DZ custom emoji pack is produced.
for raw_emoji in ("🔥", "✨", "🎁", "💸", "⚡", "💎", "📍", "☪"):
    require(raw_emoji not in buyer and raw_emoji not in control, f"P2.12C introduced raw decorative emoji: {raw_emoji}")

# Frontend composition remains the single loader owner.
for marker in (
    "const DZ_MERCHANDISING_COLLECTIONS_BUILD = 'P2.12C.0'",
    "function loadDzMerchandisingCollections()",
    "'./css/dz-merchandising-collections.css?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD)",
    "'./js/dz-merchandising-collections.js?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD)",
    "'./css/dz-merchandising-control-plane.css?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD)",
    "'./js/dz-merchandising-control-plane.js?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD)",
    "document.documentElement.dataset.dzMerchandisingCollections = DZ_MERCHANDISING_COLLECTIONS_BUILD",
):
    require(marker in composition, f"P2.12C composition invariant missing: {marker}")
require(composition.count("loadDzMerchandisingCollections();") == 1, "P2.12C loader duplicated")
require(
    composition.index("loadDzCategorySearchConversion();") < composition.index("loadDzMerchandisingCollections();"),
    "P2.12C must compose after P2.12B",
)
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# P2.12B must remain exact on its own PR and invariant-only for descendants.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-12a-buyer-discovery-merchandising" ]; then'
    in p2_12b_workflow,
    "P2.12B native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_12b_category_search_conversion_regression_check.py"
    in p2_12b_workflow,
    "P2.12B descendant invariant mode missing",
)

# P2.10D must keep its exact two-SQL release proof on the native main PR, but
# allow later reviewed Stages to add their own migration candidates while still
# running every P2.10D architectural invariant.
for marker in (
    'base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()',
    'strict_release_sql_scope = not base_ref or base_ref == "main"',
    "if strict_release_sql_scope:",
    '"sql/20260818_stage_p2_7_seller_trial_lifecycle.sql"',
    '"sql/20260818_stage_p2_10b_trial_entitlement_guard.sql"',
):
    require(marker in p2_10d_gate, f"P2.10D descendant SQL-scope guard missing: {marker}")

print("STAGE_P2_12C_MERCHANDISING_COLLECTIONS_OK")
