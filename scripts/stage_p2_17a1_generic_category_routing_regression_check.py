from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime_path = "webapp/js/dz-generic-category-routing.js"
composition_path = "webapp/js/frontend-composition.js"
p2_17a_check_path = "scripts/stage_p2_17a_control_plane_categories_regression_check.py"
workflow_path = ".github/workflows/stage-p2-17a1-generic-category-routing.yml"
report_path = "STAGE_P2_17A1_GENERIC_CATEGORY_ROUTING_REPORT.md"
script_path = "scripts/stage_p2_17a1_generic_category_routing_regression_check.py"

base_ref = str(os.getenv("GITHUB_BASE_REF") or "").strip()
if base_ref == "stage-p2-17a-control-plane-categories":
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
        runtime_path,
        composition_path,
        p2_17a_check_path,
        workflow_path,
        report_path,
        script_path,
    }
    require(changed == expected, f"unexpected P2.17A.1 scope: {sorted(changed)}")
    for forbidden in (
        "bot/",
        "sql/",
        "webapp/admin.html",
        "webapp/superadmin.html",
        "webapp/index.html",
        "webapp/js/marketplace-app.js",
        "webapp/js/dz-category-taxonomy.js",
        "webapp/css/",
    ):
        require(not any(path.startswith(forbidden) if forbidden.endswith('/') else path == forbidden for path in changed),
                f"P2.17A.1 crossed protected scope: {forbidden}")

runtime = read(runtime_path)
composition = read(composition_path)
p2_17a_check = read(p2_17a_check_path)
marketplace = read("webapp/js/marketplace-app.js")
search = read("webapp/js/dz-category-search-conversion.js")
merchandising = read("webapp/js/dz-buyer-merchandising.js")
taxonomy = read("webapp/js/dz-category-taxonomy.js")
backend = read("bot/category_taxonomy.py")
admin = read("webapp/admin.html")

# The routing layer is presentation/navigation only and shares the schema-safe code grammar.
for marker in (
    "const BUILD = 'P2.17A.1'",
    "const SAFE_CODE = /^[a-z0-9][a-z0-9_-]{1,39}$/",
    "const LOGICAL_PAGE_ID = 'categoryPage'",
    "const LOGICAL_GRID_ID = 'categoryGrid'",
    "function normalizeCode(value)",
    "function metadataFor(value)",
    "function categoryExists(value)",
    "function ensureShell()",
    "duplicate.remove()",
    "shell.dataset.dzGenericCategoryPage = 'true'",
    "function syncCompatibilityIds(code)",
    "LEGACY_PAGE_IDS[code] || LOGICAL_PAGE_ID",
    "function syncShell(value)",
    "function genericRenderCategoryFilters(category, allItems, filteredCount)",
    "async function genericLoadProducts(value)",
    "window._products[code] = filtered",
    "function installNavigationAdapter()",
    "window.updatePage(LOGICAL_PAGE_ID)",
    "function installBackAdapter()",
    "window.restoreProductReturnPosition(LOGICAL_PAGE_ID)",
    "window.DZ_GENERIC_CATEGORY_ROUTING = Object.freeze",
    "logicalPageId: LOGICAL_PAGE_ID",
    "document.documentElement.dataset.dzGenericCategoryRouting = BUILD",
):
    require(marker in runtime, f"generic routing contract missing: {marker}")

for forbidden in (
    "apiJson(",
    "apiFetch(",
    "fetch(",
    "XMLHttpRequest",
    "createClient(",
    "supabase.from(",
    "window.supabase",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "SUPABASE_",
    "MutationObserver",
    "setInterval(",
    "seller_id",
    "admin_id",
    "telegram_id",
):
    require(forbidden not in runtime, f"generic routing gained forbidden authority/polling: {forbidden}")

# Runtime consolidation removes four duplicate live pages while reusing the reviewed clothes shell.
for code in ("shoes", "beauty", "accessories", "perfume"):
    require(f"LEGACY_PAGE_IDS[code]" in runtime, f"duplicate retirement missing for {code}")
require("LEGACY_CODES.slice(1).forEach" in runtime, "duplicate category shell retirement missing")
require("duplicate.remove()" in runtime, "duplicate category pages are not retired at runtime")

# Existing trusted catalog/filter/product functions are reused rather than copied as a second data authority.
for marker in (
    "typeof window.loadCatalog === 'function' ? await window.loadCatalog()",
    "window.applyCategoryFilters(allInCategory)",
    "window.renderCategoryFilters(code, allInCategory, filtered.length)",
    "window.renderProductsGrid(productGrid, filtered, code)",
    "window.openProductDetail(item)",
):
    require(marker in runtime, f"trusted marketplace reuse missing: {marker}")
require("async function loadProducts(category)" in marketplace, "trusted marketplace catalog runtime missing")
require("function applyCategoryFilters(items)" in marketplace, "trusted filter runtime missing")
require("function renderProductsGrid(grid, items, category)" in marketplace, "trusted product-grid runtime missing")

# P2.12B remains untouched and owns advanced filter/scoped-search behavior for the current authority codes.
for marker in (
    "const BUILD = 'P2.12B.0'",
    "function visibleCategory()",
    "function restoreSearchOrigin()",
    "window.navigateToCategory(category, savedLegacy)",
    "returnScrollY",
    "По всему DZ",
    "wrapped.__dzP212B = true; window.navigateToCategory = wrapped",
):
    require(marker in search, f"P2.12B compatibility missing: {marker}")

# P2.16B stays the visual/catalog-shell owner; no second catalog data request is added here.
for marker in (
    "const DZ_CATALOG_REBUILD_BUILD = 'P2.16B.0'",
    "function upgradeCategoryPages()",
    "function renderCatalogHub()",
):
    require(marker in merchandising, f"P2.16B catalog shell contract missing: {marker}")
require("/public-catalog" not in runtime, "generic routing created duplicate public-catalog authority")

# P2.17A remains frozen-five: generic routing does not prematurely expose creation.
require('"new_code_creation": False' in backend, "P2.17A.1 must not enable new-code backend authority")
require("codeInput.readOnly = true" in taxonomy, "Control Plane category code must remain read-only")
require("Новая категория" not in taxonomy and "Создать категорию" not in taxonomy,
        "P2.17A.1 must not expose incomplete category creation UI")
for code in ("clothes", "shoes", "beauty", "accessories", "perfume"):
    require(f'"{code}"' in backend, f"frozen authority code missing: {code}")

# Seller product editor is still hardcoded and therefore explicitly deferred to P2.17A.2.
require('id="pCategory"' in admin, "seller product category editor missing")
for value in ("clothes", "beauty", "shoes", "accessories", "perfume"):
    require(f'<option value="{value}">' in admin, f"seller fallback category missing: {value}")
require("const SUBCATEGORIES = {" in admin, "seller subcategory fallback missing")

# Composition must load routing before P2.16B/P2.12B wrappers so they wrap the generic functions.
for marker in (
    "const DZ_GENERIC_CATEGORY_ROUTING_BUILD = 'P2.17A.1'",
    "function loadDzGenericCategoryRouting()",
    "dz-generic-category-routing.js",
    "loadDzGenericCategoryRouting();",
    "dataset.dzGenericCategoryRouting = DZ_GENERIC_CATEGORY_ROUTING_BUILD",
):
    require(marker in composition, f"generic routing composition missing: {marker}")
require(
    composition.index("loadDzGenericCategoryRouting();") < composition.index("loadDzBuyerMerchandising();")
    < composition.index("loadDzCategorySearchConversion();"),
    "generic routing must load before category presentation wrappers",
)
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"composition gained authority/polling: {forbidden}")

# The inherited P2.17A gate must now test generic routing while preserving frozen authority.
for marker in (
    'generic_routing_path = "webapp/js/dz-generic-category-routing.js"',
    "P2.17A.1 may advance navigation, but P2.17A authority itself stays frozen-five",
    '"new_code_creation": False',
    "loadDzGenericCategoryRouting();",
):
    require(marker in p2_17a_check, f"P2.17A inherited invariant not advanced: {marker}")

print("STAGE_P2_17A1_GENERIC_CATEGORY_ROUTING_OK")
