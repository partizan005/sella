from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


runtime = read("webapp/js/dz-category-search-conversion.js")
styles = read("webapp/css/dz-category-search-conversion.css")
composition = read("webapp/js/frontend-composition.js")
p2_12a_workflow = read(".github/workflows/stage-p2-12a-buyer-discovery-merchandising.yml")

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
        ".github/workflows/stage-p2-12a-buyer-discovery-merchandising.yml",
        ".github/workflows/stage-p2-12b-category-search-conversion.yml",
        "STAGE_P2_12B_CATEGORY_SEARCH_CONVERSION_REPORT.md",
        "scripts/stage_p2_12b_category_search_conversion_regression_check.py",
        "webapp/css/dz-category-search-conversion.css",
        "webapp/js/dz-category-search-conversion.js",
        "webapp/js/frontend-composition.js",
    }
    require(changed == expected, f"unexpected P2.12B scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.12B must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.12B must not change backend")

# The conversion layer may consume only the already trusted browser catalog and
# established UI functions. It must never become a data or privilege authority.
# Match actual Supabase/browser client surfaces rather than generic JS methods
# such as Array.from(...), which is safe and intentionally used by facet code.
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
    "SUPABASE_",
    "apiFetch(",
    "apiJson(",
    "fetch(",
    "XMLHttpRequest",
    "MutationObserver",
    "setInterval(",
):
    require(forbidden not in runtime, f"P2.12B browser gained forbidden authority/polling: {forbidden}")

for marker in (
    "const BUILD = 'P2.12B.0'",
    "const extendedFilters = Object.create(null)",
    "function applyExtended(items, category)",
    "function facetData(items)",
    "brands: unique(items.map",
    "sizes: unique(items.flatMap",
    "colors: unique(items.flatMap",
    "priceUseful: prices.length > 1 && minPrice < maxPrice",
    "function upgradeCategoryBar(category, allItems, filteredCount)",
    "data-dz-open-filter",
    "data-dz-open-sort",
    "dz-applied-filters",
    "function openFilterSheet(category, items)",
    "function openSortSheet(category)",
    "function resetAll(category)",
    "window.navigateToCategory(category, nextLegacy)",
    "function searchMatches(query)",
    "searchContext.scopeCategory",
    "originCategory: category, scopeCategory: category",
    "function restoreSearchOrigin()",
    "window.navigateToCategory(category, savedLegacy)",
    "function ensureSearchSubmit()",
    "event.key === 'Enter'",
    "function pruneSearchSuggestions()",
    "button.remove()",
    "window.getSearchMatches = matches",
    "window.renderSearchResults = render",
    "window.DZ_CATEGORY_SEARCH_CONVERSION = Object.freeze",
    "selectionChanged()",
):
    require(marker in runtime, f"P2.12B required behavior missing: {marker}")

# Facets must remain useful-only: option groups require at least two choices and
# price/quick filters require real variation rather than decorative controls.
require("if (values.length < 2) return '';" in runtime, "P2.12B option usefulness guard missing")
require("discountUseful: discounted > 0 && discounted < items.length" in runtime, "discount usefulness guard missing")
require("stockUseful: stocked > 0 && stocked < items.length" in runtime, "stock usefulness guard missing")
require("facets.cities.length >= 2" in runtime, "pickup city usefulness guard missing")

# Scoped search must retain an escape hatch to global DZ search while Back
# restores the originating category and its filter snapshot.
require("По всему DZ" in runtime, "scoped search global escape missing")
require("searchContext.scopeCategory = ''" in runtime, "scoped search escape does not clear scope")
require("const savedLegacy = Object.assign({}, legacy)" in runtime, "category return does not snapshot filters")
require("returnScrollY" in runtime and "window.scrollTo({ top: scroll" in runtime, "category return position restoration missing")

# New UI is Telegram-native but icon-based until the dedicated DZ custom emoji
# assets exist. Do not introduce raw decorative emoji into this runtime.
for raw_emoji in ("🔥", "✨", "🎁", "💸", "⚡", "💎", "📍", "☪"):
    require(raw_emoji not in runtime, f"P2.12B introduced raw decorative emoji: {raw_emoji}")

for css_marker in (
    ".dz-category-tools",
    ".dz-applied-filters",
    ".dz-conversion-overlay",
    ".dz-conversion-sheet",
    ".dz-filter-option.is-active",
    ".dz-filter-apply-button",
    ".dz-sort-option.is-active",
    ".dz-search-scope",
    ".dz-search-submit",
    "env(safe-area-inset-bottom)",
    "@media (prefers-reduced-motion: reduce)",
):
    require(css_marker in styles, f"P2.12B style contract missing: {css_marker}")

# Composition remains the only loader owner and P2.12B is cache-busted.
for marker in (
    "const DZ_CATEGORY_SEARCH_CONVERSION_BUILD = 'P2.12B.0'",
    "function loadDzCategorySearchConversion()",
    "'./css/dz-category-search-conversion.css?v=' + encodeURIComponent(DZ_CATEGORY_SEARCH_CONVERSION_BUILD)",
    "'./js/dz-category-search-conversion.js?v=' + encodeURIComponent(DZ_CATEGORY_SEARCH_CONVERSION_BUILD)",
    "document.documentElement.dataset.dzCategorySearchConversion = DZ_CATEGORY_SEARCH_CONVERSION_BUILD",
):
    require(marker in composition, f"P2.12B composition marker missing: {marker}")
require(composition.count("loadDzCategorySearchConversion();") == 1, "P2.12B loader duplicated")
require(
    composition.index("loadDzBuyerMerchandising();") < composition.index("loadDzCategorySearchConversion();"),
    "P2.12B must compose after P2.12A merchandising",
)
for forbidden in ("apiJson(", "apiFetch(", "createClient(", ".rpc(", "service_role", "sb_secret_", "MutationObserver", "setInterval("):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# P2.12A must stay exact on its native PR and invariant-only on descendant PRs.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-11-entitlement-origin-safety" ]; then'
    in p2_12a_workflow,
    "P2.12A native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_12a_buyer_discovery_merchandising_regression_check.py"
    in p2_12a_workflow,
    "P2.12A descendant invariant mode missing",
)

print("STAGE_P2_12B_CATEGORY_SEARCH_CONVERSION_OK")
