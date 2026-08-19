from pathlib import Path
import json
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime_path = "webapp/js/dz-buyer-merchandising.js"
styles_path = "webapp/css/dz-buyer-merchandising.css"
manifest_path = "webapp/css/dz-ui-ownership.json"
p2_12a_check_path = "scripts/stage_p2_12a_buyer_discovery_merchandising_regression_check.py"
p2_16a_workflow_path = ".github/workflows/stage-p2-16a-ui-foundation-consolidation.yml"
workflow_path = ".github/workflows/stage-p2-16b-catalog-categories-rebuild.yml"
report_path = "STAGE_P2_16B_CATALOG_CATEGORIES_REBUILD_REPORT.md"
script_path = "scripts/stage_p2_16b_catalog_categories_rebuild_regression_check.py"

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
        runtime_path,
        styles_path,
        manifest_path,
        p2_12a_check_path,
        p2_16a_workflow_path,
        workflow_path,
        report_path,
        script_path,
    }
    require(changed == expected, f"unexpected P2.16B scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.16B must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.16B must not change backend/bot")
    require(not any(path.endswith(".html") for path in changed), "P2.16B uses runtime-owned catalog shell; page source must stay stable")
    require("webapp/js/frontend-composition.js" not in changed, "P2.16B must reuse the existing merchandising loader")

runtime = read(runtime_path)
styles = read(styles_path)
manifest = json.loads(read(manifest_path))
p2_12a_check = read(p2_12a_check_path)
p2_16a_workflow = read(p2_16a_workflow_path)

# P2.12A stays intact and remains the trusted discovery/merchandising owner.
for marker in (
    "const BUILD = 'P2.12A.0'",
    "const ENDPOINT = '/public/merchandising'",
    "MAX_PER_CATEGORY = 2",
    "applyEmptyCategoryVisibility(counts, document)",
    "wrapAllCategories(counts)",
    "window.openProductDirect",
    "Сейчас выбирают",
):
    require(marker in runtime, f"P2.12A inherited behavior missing: {marker}")

# P2.16B is presentation only and reuses existing catalog/category authorities.
for marker in (
    "const DZ_CATALOG_REBUILD_BUILD = 'P2.16B.0'",
    "function catalogConfig(category)",
    "typeof HOME_CATEGORY_CONFIG !== 'undefined'",
    "function catalogSummary(category, config)",
    "typeof getHomeCategorySubcategories === 'function'",
    "function renderCatalogHub()",
    "page.replaceChildren(header, search, section)",
    "dz-catalog-category-row",
    "Поиск товаров, брендов и магазинов",
    "function upgradeCategoryPages()",
    "header.className = 'dz-category-head'",
    "search.className = 'dz-category-search-entry'",
    "function wrapCatalogEntry()",
    "window.openCatalog = wrapped",
    "document.documentElement.dataset.dzCatalogRebuild = DZ_CATALOG_REBUILD_BUILD",
):
    require(marker in runtime, f"P2.16B behavior missing: {marker}")

# The old duplicate Catalog Hub quick-choice block must not be reproduced by the
# runtime rebuild. Category filters may still use their own useful quick group.
catalog_section = runtime.split("/* P2.16B — Catalog / Categories Rebuild.", 1)[1]
require("Быстрый выбор" not in catalog_section, "P2.16B reintroduced duplicate Catalog quick-choice navigation")
require("const HOME_CATEGORY_CONFIG" not in catalog_section, "P2.16B duplicated category configuration instead of consuming existing config")
require("/public-catalog" not in catalog_section, "P2.16B must not create a second catalog data path")

# No new browser authority, polling, or direct database access. Match actual
# Supabase surfaces rather than generic JS helpers such as Array.from(...).
require(runtime.count("window.apiJson(") == 1, "P2.16B changed merchandising API authority surface")
for forbidden in (
    "apiFetch(",
    "createClient(",
    "supabase.from(",
    "window.supabase",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "MutationObserver",
    "setInterval(",
    "seller_id",
    "admin_id",
):
    require(forbidden not in runtime, f"P2.16B browser gained forbidden authority/polling: {forbidden}")

# Catalog shell must use the P2.16A foundation and avoid decorative commerce UI.
for marker in (
    "#catalogHubPage.dz-catalog-hub-page",
    ".dz-catalog-search-entry",
    ".dz-catalog-category-list",
    ".dz-catalog-category-row",
    ".dz-category-head",
    ".dz-category-search-entry",
    "min-height: 46px",
    "min-height: 76px",
    "var(--dz-page-inline",
    "var(--dz-radius-lg",
    "var(--dz-shadow-card, none)",
    "env(safe-area-inset-bottom",
):
    require(marker in styles, f"P2.16B style contract missing: {marker}")

p2_16b_css = styles.split("/* P2.16B — Catalog navigation shell.", 1)[1]
for forbidden in ("linear-gradient", "backdrop-filter", "#34c759", "#ff3b30", "#ff9500"):
    require(forbidden not in p2_16b_css, f"P2.16B introduced decorative/state styling into catalog shell: {forbidden}")
require(".native-catalog-header" not in p2_16b_css, "P2.16B must not fight the legacy category header selector")

# Ownership explicitly separates navigation shell from product/detail owner.
components = manifest.get("components") or {}
shell = components.get("catalog_navigation_shell") or {}
require(shell.get("owner") == styles_path, "Catalog navigation shell CSS owner mismatch")
require(shell.get("runtime") == runtime_path, "Catalog navigation shell runtime owner mismatch")
require(shell.get("status") == "canonical-P2.16B", "Catalog navigation shell status mismatch")
product = components.get("catalog_product") or {}
require(product.get("owner") == "webapp/css/nevo-native-catalog-product.css", "P2.16B must not steal product/detail ownership")

# Ancestor guards remain strict on their own PRs but must be invariant-safe for
# descendants that intentionally extend their owned surfaces.
require('"supabase.from("' in p2_12a_check or '"supabase.from(",' in p2_12a_check,
        "P2.12A authority guard must match real Supabase calls")
require('"window.supabase"' in p2_12a_check, "P2.12A Supabase window guard missing")
require('".from("' not in p2_12a_check and '".from(",' not in p2_12a_check,
        "P2.12A generic .from guard would reject safe Array.from descendants")
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-15b1-cascade-ownership-repair" ]; then' in p2_16a_workflow,
    "P2.16A native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_16a_ui_foundation_consolidation_regression_check.py" in p2_16a_workflow,
    "P2.16A descendant invariant mode missing",
)

print("STAGE_P2_16B_CATALOG_CATEGORIES_REBUILD_OK")
