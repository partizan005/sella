from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def section(text: str, start: str, end: str | None = None) -> str:
    start_index = text.index(start)
    if end is None:
        return text[start_index:]
    end_index = text.index(end, start_index)
    return text[start_index:end_index]


style_path = "webapp/css/dz-product-media-grid-consistency.css"
composition_path = "webapp/js/frontend-composition.js"
parent_workflow_path = ".github/workflows/stage-p2-14-post-order-confidence-communication.yml"
workflow_path = ".github/workflows/stage-p2-15a-buyer-product-media-grid-consistency.yml"
report_path = "STAGE_P2_15A_BUYER_PRODUCT_MEDIA_GRID_CONSISTENCY_REPORT.md"
script_path = "scripts/stage_p2_15a_buyer_product_media_grid_consistency_regression_check.py"

styles = read(style_path)
composition = read(composition_path)
parent_workflow = read(parent_workflow_path)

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
        style_path,
        composition_path,
        parent_workflow_path,
        workflow_path,
        report_path,
        script_path,
    }
    require(changed == expected, f"unexpected P2.15A scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.15A must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.15A must not change backend/bot code")

# Category/favorites previews: fixed 3:4 viewport, controlled cover crop, stable card rhythm.
catalog = section(
    styles,
    "/* Category/favorites cards:",
    "/* Product detail:",
)
for marker in (
    "body.nevo-native-app .native-products-grid",
    "align-items: stretch;",
    "body.nevo-native-app .nv-catalog-card",
    "align-self: stretch;",
    "height: 100%;",
    "body.nevo-native-app .nv-catalog-media",
    "aspect-ratio: 3 / 4;",
    "body.nevo-native-app .nv-catalog-media > img",
    "object-fit: cover;",
    "object-position: center;",
    "body.nevo-native-app .nv-catalog-card-body",
    "min-height: 124px;",
    "body.nevo-native-app .nv-catalog-card .product-name",
    "min-height: calc(1.28em * 2);",
    "body.nevo-native-app .nv-catalog-card .nv-catalog-rating",
    "min-height: 18px;",
    "body.nevo-native-app .nv-catalog-card-footer",
    "margin-top: auto;",
):
    require(marker in catalog, f"P2.15A catalog consistency invariant missing: {marker}")
require("object-fit: contain;" not in catalog, "catalog previews must not use contain")

# Product detail preserves the whole source inside a stable swipe frame.
detail = section(
    styles,
    "/* Product detail:",
    '/* Native Home "Новинки":',
)
for marker in (
    "body.nevo-native-app .nv-product-media .product-detail-img",
    "aspect-ratio: 4 / 5;",
    "max-height: min(72dvh, 640px);",
    "body.nevo-native-app .nv-product-media .photo-slider",
    "body.nevo-native-app .nv-product-media .photo-slide",
    "body.nevo-native-app .nv-product-media .product-detail-img img",
    "body.nevo-native-app .nv-product-media .photo-slide img",
    "object-fit: contain;",
    "object-position: center;",
):
    require(marker in detail, f"P2.15A product detail media invariant missing: {marker}")
require("object-fit: cover;" not in detail, "product detail must never crop product media")

# Home native arrivals: same 3:4 preview contract and bottom-aligned price row.
home = section(
    styles,
    '/* Native Home "Новинки":',
    "/* P2.12A/P2.12C merchandising cards",
)
for marker in (
    "body.nevo-native-app .home-pick-card",
    "body.nevo-native-app .home-pick-media",
    "aspect-ratio: 3 / 4;",
    "body.nevo-native-app .home-pick-media > img",
    "object-fit: cover;",
    "object-position: center;",
    "body.nevo-native-app .home-pick-name",
    "min-height: 31px;",
    "body.nevo-native-app .home-pick-price-row",
    "margin-top: auto;",
):
    require(marker in home, f"P2.15A home media invariant missing: {marker}")

# P2.12A/P2.12C cards power Home merchandising and curated collection sheets.
merch = section(
    styles,
    "/* P2.12A/P2.12C merchandising cards",
    "/* Search is compact",
)
for marker in (
    ".dz-merchandising-grid",
    ".dz-collection-sheet-grid",
    "align-items: stretch;",
    ".dz-merch-card",
    "display: flex;",
    ".dz-merch-card-media",
    "aspect-ratio: 3 / 4;",
    ".dz-merch-card-media img",
    "object-fit: cover;",
    "object-position: center;",
    ".dz-merch-card-copy",
    "min-height: 102px;",
    ".dz-merch-card-name",
    ".dz-merch-card-price-row",
    "margin-top: auto;",
):
    require(marker in merch, f"P2.15A merchandising media invariant missing: {marker}")

# Compact search thumbnails use the same preview rule without changing search layout.
search = section(styles, "/* Search is compact", "@media (min-width: 700px)")
for marker in (
    "body.nevo-native-app .inline-search-result-item > img",
    "body.nevo-native-app .search-result-img img",
    "object-fit: cover;",
    "object-position: center;",
):
    require(marker in search, f"P2.15A search media invariant missing: {marker}")

require("object-position: center top" not in styles, "P2.15A must not reintroduce top-biased product positioning")
require(styles.count("object-fit: cover;") >= 4, "preview media contract must use cover across buyer surfaces")
require(styles.count("object-fit: contain;") == 1, "contain must be owned by product detail only")

# Composition is the single loader owner. P2.15A stays last among presentation layers
# so older compatibility CSS cannot override the terminal media contract.
for marker in (
    "const DZ_PRODUCT_MEDIA_GRID_BUILD = 'P2.15A.0';",
    "function loadDzProductMediaGridConsistency()",
    "'./css/dz-product-media-grid-consistency.css?v=' + encodeURIComponent(DZ_PRODUCT_MEDIA_GRID_BUILD)",
    "'dzProductMediaGridStyle'",
    "loadDzProductMediaGridConsistency();",
    "document.documentElement.dataset.dzProductMediaGridConsistency = DZ_PRODUCT_MEDIA_GRID_BUILD;",
):
    require(marker in composition, f"P2.15A composition invariant missing: {marker}")
require(composition.count("loadDzProductMediaGridConsistency();") == 1, "P2.15A loader duplicated")
require(
    composition.index("loadDzStage16_5();") < composition.index("loadDzProductMediaGridConsistency();"),
    "P2.15A media contract must load after Stage16.5 compatibility styles",
)
for forbidden in (
    "apiJson(",
    "apiFetch(",
    "createClient(",
    ".rpc(",
    "service_role",
    "sb_secret_",
    "new MutationObserver(",
    "setInterval(",
):
    require(forbidden not in composition, f"frontend composition gained authority/polling: {forbidden}")

# P2.14 stays exact on its native child-of-P2.13A PR and invariant-only for descendants.
require(
    'if [ "${GITHUB_BASE_REF}" = "stage-p2-13a-home-launch-content-finalization" ]; then'
    in parent_workflow,
    "P2.14 native-base scope guard missing",
)
require(
    "GITHUB_BASE_REF= python scripts/stage_p2_14_post_order_confidence_regression_check.py"
    in parent_workflow,
    "P2.14 descendant invariant mode missing",
)

print("STAGE_P2_15A_BUYER_PRODUCT_MEDIA_GRID_CONSISTENCY_OK")
