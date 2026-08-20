from pathlib import Path
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


backend_path = "bot/category_taxonomy.py"
api_server_path = "bot/api_server.py"
sql_path = "sql/20260820_stage_p2_17a_marketplace_categories.sql"
runtime_path = "webapp/js/dz-category-taxonomy.js"
generic_routing_path = "webapp/js/dz-generic-category-routing.js"
css_path = "webapp/css/dz-category-control-plane.css"
composition_path = "webapp/js/frontend-composition.js"
manifest_path = "webapp/css/dz-ui-ownership.json"
p2_15a_workflow_path = ".github/workflows/stage-p2-15a-buyer-product-media-grid-consistency.yml"
workflow_path = ".github/workflows/stage-p2-17a-control-plane-categories.yml"
report_path = "STAGE_P2_17A_CONTROL_PLANE_CATEGORIES_REPORT.md"
script_path = "scripts/stage_p2_17a_control_plane_categories_regression_check.py"

base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref == "stage-p2-16d-product-detail-refinement":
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
        backend_path,
        api_server_path,
        sql_path,
        runtime_path,
        css_path,
        composition_path,
        manifest_path,
        p2_15a_workflow_path,
        workflow_path,
        report_path,
        script_path,
    }
    require(changed == expected, f"unexpected P2.17A scope: {sorted(changed)}")
    for forbidden in (
        "bot/api.py",
        "bot/bot.py",
        "webapp/index.html",
        "webapp/admin.html",
        "webapp/superadmin.html",
        "webapp/js/marketplace-app.js",
        "webapp/js/control-plane-runtime.js",
        "webapp/js/dz-merchandising-control-plane.js",
    ):
        require(forbidden not in changed, f"P2.17A must preserve existing authority surface: {forbidden}")

backend = read(backend_path)
api_server = read(api_server_path)
sql = read(sql_path)
runtime = read(runtime_path)
generic_routing = read(generic_routing_path)
css = read(css_path)
composition = read(composition_path)
manifest = json.loads(read(manifest_path))
p2_15a_workflow = read(p2_15a_workflow_path)
marketplace = read("webapp/js/marketplace-app.js")
control_plane = read("bot/control_plane.py")
collections = read("bot/merchandising_collections.py")

codes = ("clothes", "shoes", "beauty", "accessories", "perfume")
sql_executable = "\n".join(line.split("--", 1)[0] for line in sql.splitlines())

# Database candidate: metadata authority only. Existing product category values stay untouched.
for marker in (
    "Candidate migration only",
    "create table if not exists public.marketplace_categories",
    "code text primary key",
    "media_asset_id uuid references public.control_media_assets(id) on delete set null",
    "is_visible boolean not null default true",
    "is_featured boolean not null default false",
    "version integer not null default 1",
    "alter table public.marketplace_categories enable row level security",
    "revoke all privileges on table public.marketplace_categories from anon, authenticated",
    "grant select, insert, update, delete on table public.marketplace_categories to service_role",
    "kind in ('home_banner', 'category_image')",
    "kind = 'category_image'",
    "width between 256 and 6000",
    "height between 256 and 6000",
    "kind = 'home_banner'",
    "width between 1200 and 12000",
    "height between 500 and 12000",
    "on conflict (code) do nothing",
):
    require(marker in sql, f"P2.17A SQL contract missing: {marker}")
for code in codes:
    require(f"'{code}'" in sql, f"P2.17A seed missing route-compatible code: {code}")
for forbidden in (
    "alter table public.products",
    "drop table public.products",
    "on delete cascade",
    "delete from public.products",
    "update public.products",
    "alter table public.orders",
    "alter table public.sellers",
    "payment",
    "platega",
):
    require(forbidden not in sql_executable.lower(), f"P2.17A SQL crossed protected boundary: {forbidden}")

# Trusted backend: superadmin mutation authority, optimistic version and audit stay server-side.
for marker in (
    'CATEGORY_VERSION = "P2.17A.0"',
    'PUBLIC_ROUTE = "/public/categories"',
    "ROUTE_COMPATIBLE_CODES = (",
    'app.router.add_get(PUBLIC_ROUTE, public_categories)',
    'app.router.add_post("/control/categories/list", control_list)',
    'app.router.add_post("/control/categories/save", control_save)',
    'app.router.add_post("/control/categories/archive", control_archive)',
    'app.router.add_post("/control/categories/media/upload", control_media_upload)',
    "parse_and_verify_init_data(init_data)",
    "str(telegram_id) != str(admin_chat_id)",
    "check_rate_limit(",
    'supabase.table("marketplace_categories")',
    'supabase.table("control_media_assets")',
    'eq("kind", "category_image")',
    'eq("version", expected_version)',
    '"VERSION_CONFLICT"',
    'action="marketplace_category.update"',
    'action="marketplace_category.archive"',
    'action="marketplace_category.media_upload"',
    "required=True",
    '"CATEGORY_IN_USE"',
    '"new_code_creation": False',
):
    require(marker in backend, f"P2.17A backend contract missing: {marker}")
for code in codes:
    require(f'"{code}"' in backend, f"backend route code missing: {code}")
for forbidden in (
    "service_role",
    "sb_secret_",
    "SUPABASE_SERVICE_ROLE",
    "seller_id = data",
    "admin_id = data",
):
    require(forbidden not in backend, f"P2.17A backend gained unsafe authority surface: {forbidden}")

# API route must remain Telegram-only on the public buyer surface.
for marker in (
    "from category_taxonomy import register_category_taxonomy",
    "register_category_taxonomy(",
    '"/public/categories"',
    "TELEGRAM_ONLY_PUBLIC_PATHS",
):
    require(marker in api_server, f"P2.17A API composition missing: {marker}")

# Buyer/superadmin taxonomy runtime consumes backend APIs and never talks to Supabase directly.
for marker in (
    "const BUILD = 'P2.17A.0'",
    "const PUBLIC_ENDPOINT = '/public/categories'",
    "const FROZEN = Object.freeze([",
    "function loadBuyerTaxonomy()",
    "function refreshBuyer()",
    "function installControlPlane()",
    "'/control/categories/list'",
    "'/control/categories/save'",
    "'/control/categories/media/upload'",
    "codeInput.readOnly = true",
    "schema_ready === true",
    "window.DZ_CATEGORY_TAXONOMY",
    "window.DZ_CATEGORY_CONTROL_PLANE",
):
    require(marker in runtime, f"P2.17A browser runtime marker missing: {marker}")
for code in codes:
    require(f"code: '{code}'" in runtime, f"frozen fallback code missing: {code}")
for forbidden in (
    "createClient(",
    "supabase.from(",
    "window.supabase",
    "@supabase/",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "MutationObserver",
    "setInterval(",
    "seller_telegram_id",
    "admin_id:",
    "Новая категория",
    "Создать категорию",
):
    require(forbidden not in runtime, f"P2.17A browser runtime gained authority/polling/new-code UI: {forbidden}")

# P2.17A.1 may advance navigation, but P2.17A authority itself stays frozen-five.
for marker in (
    "const BUILD = 'P2.17A.1'",
    "const SAFE_CODE = /^[a-z0-9][a-z0-9_-]{1,39}$/",
    "const LOGICAL_PAGE_ID = 'categoryPage'",
    "function ensureShell()",
    "duplicate.remove()",
    "function syncShell(value)",
    "function genericLoadProducts(value)",
    "function installNavigationAdapter()",
    "window.DZ_GENERIC_CATEGORY_ROUTING = Object.freeze",
):
    require(marker in generic_routing, f"P2.17A.1 generic routing marker missing: {marker}")
for forbidden in (
    "apiJson(",
    "apiFetch(",
    "fetch(",
    "createClient(",
    "supabase.from(",
    "window.supabase",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in generic_routing, f"generic routing gained data/privilege authority: {forbidden}")
require("function navigateToCategory(type, options = {})" in marketplace,
        "legacy marketplace navigation contract unexpectedly disappeared")
require("const HOME_CATEGORY_CONFIG = {" in marketplace,
        "legacy five-code fallback metadata disappeared before P2.17A.2")
require('"new_code_creation": False' in backend,
        "P2.17A.1 must not enable new category authority")

# Existing Home banners and P2.12C collections remain separate proven owners, not duplicated.
require("home_banners" in control_plane and "control_media_assets" in control_plane,
        "existing Home Control Plane authority changed")
require("merchandising_collections" in collections,
        "existing Collections authority changed")
require("home_banners" not in backend, "P2.17A must not duplicate Home banner authority")
require("merchandising_collections" not in backend, "P2.17A must not duplicate Collections authority")

# P2.15A keeps exact-scope enforcement on its native PR and invariant mode on descendants.
require('GITHUB_BASE_REF}" = "stage-p2-14-post-order-confidence-communication"' in p2_15a_workflow,
        "P2.15A workflow lost native-base exact guard")
require("GITHUB_BASE_REF= python scripts/stage_p2_15a_buyer_product_media_grid_consistency_regression_check.py" in p2_15a_workflow,
        "P2.15A descendant invariant mode missing")

# Explicit frontend composition remains loader-only and owns both taxonomy and routing load order.
for marker in (
    "const DZ_CATEGORY_TAXONOMY_BUILD = 'P2.17A.0'",
    "const DZ_GENERIC_CATEGORY_ROUTING_BUILD = 'P2.17A.1'",
    "function loadDzGenericCategoryRouting()",
    "dz-generic-category-routing.js",
    "function loadDzCategoryTaxonomy()",
    "dz-category-control-plane.css",
    "dz-category-taxonomy.js",
    "loadDzGenericCategoryRouting();",
    "loadDzCategoryTaxonomy();",
    "dataset.dzGenericCategoryRouting = DZ_GENERIC_CATEGORY_ROUTING_BUILD",
    "dataset.dzCategoryTaxonomy = DZ_CATEGORY_TAXONOMY_BUILD",
):
    require(marker in composition, f"P2.17A/P2.17A.1 composition marker missing: {marker}")
require(
    composition.index("loadDzGenericCategoryRouting();") < composition.index("loadDzBuyerMerchandising();")
    < composition.index("loadDzCategorySearchConversion();"),
    "generic routing must compose before inherited category presentation wrappers",
)
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "setInterval(", "MutationObserver"):
    require(forbidden not in composition, f"composition gained business authority: {forbidden}")

# Control Plane styling consumes the DZ foundation and stays Telegram-native.
for marker in (
    ".dz-category-control-panel",
    ".dz-category-control-card",
    ".dz-category-editor-sheet",
    "var(--dz-touch-target, 44px)",
    "var(--dz-shadow-card, none)",
    "box-shadow: var(--dz-shadow-card, none)",
):
    require(marker in css, f"P2.17A CSS contract missing: {marker}")
require("linear-gradient(" not in css, "P2.17A must not add decorative gradients")
require("backdrop-filter" not in css, "P2.17A must not add decorative glass")

owner = manifest.get("components", {}).get("control_plane_categories", {})
require(owner.get("owner") == css_path, "Category Control Plane visual owner missing")
require(owner.get("runtime") == runtime_path, "Category Control Plane runtime owner missing")
require(owner.get("status") == "canonical-P2.17A", "Category Control Plane ownership status missing")
require(set(owner.get("guard_selectors") or []) == {
    ".dz-category-control-panel",
    ".dz-category-control-card",
    ".dz-category-editor-sheet",
}, "Category Control Plane ownership guards incomplete")
require("does not create new category codes" in owner.get("authority_contract", ""),
        "P2.17A new-code safety contract missing")

print("STAGE_P2_17A_CONTROL_PLANE_CATEGORIES_OK")
