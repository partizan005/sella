from pathlib import Path
import subprocess

EXPECTED_V15_BLOB = "5e2e614ea23a9c6c996dbcf0d35536c2d6998da0"


def read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def write(path: str, value: str) -> None:
    Path(path).write_text(value, encoding="utf-8")


def require_once(value: str, needle: str, label: str) -> None:
    count = value.count(needle)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one marker, found {count}")


actual_v15_blob = subprocess.check_output(
    ["git", "hash-object", "webapp/css/nevo-telegram-native-v15.css"],
    text=True,
).strip()
if actual_v15_blob != EXPECTED_V15_BLOB:
    raise SystemExit(
        f"v15 source guard failed: expected {EXPECTED_V15_BLOB}, got {actual_v15_blob}"
    )

index_path = "webapp/index.html"
core_path = "webapp/css/nevo-native-core.css"
home_path = "webapp/css/nevo-native-home-search.css"
returns_path = "webapp/css/buyer-reviews-returns.css"
workflow_path = ".github/workflows/nevo-regression.yml"
regression_path = "scripts/stage17_6b5_v15_buyer_detach_regression_check.py"

index = read(index_path)
v15_link = '    <link rel="stylesheet" href="./css/nevo-telegram-native-v15.css?v=15.9E3">\n'
require_once(index, v15_link, "buyer v15 link")
index = index.replace(v15_link, "", 1)
write(index_path, index)

core = read(core_path)
core_marker = "DZ Stage 17.6B.5 — v15 buyer foundation ownership."
if core_marker in core:
    raise SystemExit("core Stage 17.6B.5 marker already exists")
core_block = r'''

/* ==========================================================================
   DZ Stage 17.6B.5 — v15 buyer foundation ownership.
   Preserves the effective Telegram-native foundation after Buyer detaches
   from nevo-telegram-native-v15.css. Admin/Superadmin still load v15 later.
   ========================================================================== */
:root,
html[data-nevo-theme="light"],
body.theme-neutral,
body.admin-theme-light,
body.superadmin-theme-light {
    --nv-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
    --nv-bg: var(--tg-theme-secondary-bg-color, #f2f2f7);
    --nv-surface: var(--tg-theme-bg-color, #ffffff);
    --nv-surface-soft: var(--tg-theme-secondary-bg-color, #f2f2f7);
    --nv-surface-strong: #e9e9ee;
    --nv-text: var(--tg-theme-text-color, #111111);
    --nv-text-secondary: var(--tg-theme-hint-color, #8e8e93);
    --nv-border: rgba(60, 60, 67, 0.16);
    --nv-separator: rgba(60, 60, 67, 0.20);
    --nv-accent: var(--tg-theme-button-color, #007aff);
    --nv-accent-text: var(--tg-theme-button-text-color, #ffffff);
    --nv-accent-soft: rgba(0, 122, 255, 0.10);
    --nv-positive: #34c759;
    --nv-positive-soft: rgba(52, 199, 89, 0.12);
    --nv-danger: #ff3b30;
    --nv-favorite: #ff2d55;
    --nv-favorite-soft: rgba(255, 45, 85, 0.12);
    --nv-warning: #ff9500;
    --nv-radius-xs: 8px;
    --nv-radius-sm: 10px;
    --nv-radius-md: 12px;
    --nv-radius-lg: 14px;
    --nv-radius-pill: 999px;
    --nv-page-inline: 12px;
    --nv-section-gap: 18px;
    --nv-row-height: 52px;
    --nv-shadow-card: none;
    --nv-shadow-floating: 0 8px 30px rgba(0, 0, 0, 0.12);
    --bg: var(--nv-bg);
    --bg-secondary: var(--nv-bg);
    --surface: var(--nv-surface);
    --surface-2: var(--nv-surface-soft);
    --text: var(--nv-text);
    --text-secondary: var(--nv-text-secondary);
    --border: var(--nv-border);
    --accent: var(--nv-accent);
    --accent-soft: var(--nv-accent-soft);
    --button: var(--nv-accent);
    --card-bg: var(--nv-surface);
    --card-border: var(--nv-border);
}

html[data-nevo-theme="dark"],
body.theme-dark-premium,
body.admin-theme-dark,
body.superadmin-theme-dark {
    --nv-bg: #18181a;
    --nv-surface: var(--tg-theme-bg-color, #1c1c1e);
    --nv-surface-soft: #2c2c2e;
    --nv-surface-strong: #3a3a3c;
    --nv-text: var(--tg-theme-text-color, #ffffff);
    --nv-text-secondary: var(--tg-theme-hint-color, #98989d);
    --nv-border: rgba(84, 84, 88, 0.48);
    --nv-separator: rgba(84, 84, 88, 0.60);
    --nv-accent: var(--tg-theme-button-color, #0a84ff);
    --nv-accent-text: var(--tg-theme-button-text-color, #ffffff);
    --nv-accent-soft: rgba(10, 132, 255, 0.16);
    --nv-positive: #30d158;
    --nv-positive-soft: rgba(48, 209, 88, 0.16);
    --nv-danger: #ff453a;
    --nv-favorite: #ff375f;
    --nv-favorite-soft: rgba(255, 55, 95, 0.16);
    --nv-warning: #ff9f0a;
    --nv-shadow-card: none;
    --nv-shadow-floating: 0 10px 34px rgba(0, 0, 0, 0.34);
}

html,
body,
button,
input,
textarea,
select {
    font-family: var(--nv-font) !important;
}

body.nevo-native-app,
body.nevo-native-admin,
body.nevo-native-superadmin {
    background: var(--nv-bg);
    color: var(--nv-text);
}

/* Live generic buyer section labels formerly finalized by v15. */
.nv-section-label {
    margin: 0 4px 7px 16px;
    color: var(--nv-text-secondary);
    font-size: 13px;
    font-weight: 400;
    letter-spacing: 0;
    text-transform: none;
}

/* Live semantic icon tiles formerly finalized by the v15 Stage 15.6 layer. */
.nv-semantic-icon {
    width: 34px !important;
    height: 34px !important;
    flex: 0 0 34px !important;
    border: 0 !important;
    border-radius: 9px !important;
    box-shadow: none !important;
}

.nv-semantic-icon svg {
    width: 19px !important;
    height: 19px !important;
    stroke-width: 1.85 !important;
}

.nv-semantic-blue {
    background: rgba(0, 122, 255, 0.105) !important;
    color: #007aff !important;
}

.nv-semantic-red {
    background: rgba(255, 59, 48, 0.10) !important;
    color: #ff3b30 !important;
}

.nv-semantic-orange {
    background: rgba(255, 149, 0, 0.105) !important;
    color: #ff9500 !important;
}

.nv-semantic-purple {
    background: rgba(175, 82, 222, 0.10) !important;
    color: #af52de !important;
}

.nv-semantic-green {
    background: rgba(52, 199, 89, 0.10) !important;
    color: #34c759 !important;
}
'''
write(core_path, core.rstrip() + core_block + "\n")

home = read(home_path)
home_marker = "DZ Stage 17.6B.5 — Catalog Hub ownership extracted from v15."
if home_marker in home:
    raise SystemExit("home Stage 17.6B.5 marker already exists")
home_block = r'''

/* ==========================================================================
   DZ Stage 17.6B.5 — Catalog Hub ownership extracted from v15.
   Catalog Hub is buyer category navigation/search, so Home/Search is its owner.
   ========================================================================== */
body.nevo-native-app .nv-catalog-hub {
    min-height: 100vh;
    padding: 10px 12px 88px;
    background: var(--nv-bg);
}

body.nevo-native-app .nv-catalog-hub-header {
    padding: 4px 4px 9px;
}

body.nevo-native-app .nv-catalog-hub-kicker {
    display: none;
    color: var(--nv-accent);
    font-size: 12px;
    font-weight: 600;
}

body.nevo-native-app .nv-catalog-hub-header h1 {
    margin: 2px 0;
    color: var(--nv-text);
    font-size: 24px;
    line-height: 29px;
    font-weight: 700;
    letter-spacing: -0.03em;
}

body.nevo-native-app .nv-catalog-hub-header p {
    display: none;
    margin: 0;
    color: var(--nv-text-secondary);
    font-size: 14px;
}

body.nevo-native-app .nv-catalog-search-entry {
    display: flex;
    width: 100%;
    min-height: 36px;
    align-items: center;
    gap: 8px;
    margin: 0 0 14px;
    padding: 8px 11px;
    border: 0;
    border-radius: 9px;
    color: var(--nv-text-secondary);
    background: rgba(118, 118, 128, 0.12);
    text-align: left;
}

body.nevo-native-app .nv-catalog-search-entry svg {
    width: 18px;
    height: 18px;
}

body.nevo-native-app .nv-catalog-hub-section {
    margin-top: 14px;
}

body.nevo-native-app .nv-catalog-hub-section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 0 4px 8px;
}

body.nevo-native-app .nv-catalog-hub-section-head h2 {
    margin: 0;
    color: var(--nv-text);
    font-size: 18px;
    line-height: 22px;
    font-weight: 700;
    letter-spacing: -0.02em;
}

body.nevo-native-app .nv-catalog-hub-section-head button {
    border: 0;
    color: var(--nv-accent);
    background: transparent;
    font-size: 14px;
    font-weight: 500;
}

body.nevo-native-app .nv-catalog-category-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
}

body.nevo-native-app .nv-catalog-category-grid > button {
    overflow: hidden;
    min-height: 118px;
    padding: 0;
    border: 0.5px solid var(--nv-border);
    border-radius: 13px;
    color: var(--nv-text);
    background: var(--nv-surface);
    text-align: left;
}

body.nevo-native-app .nv-catalog-category-grid > button img,
body.nevo-native-app .nv-catalog-category-placeholder {
    display: block;
    width: 100%;
    height: 82px;
    object-fit: cover;
    background: var(--nv-surface-soft);
}

body.nevo-native-app .nv-catalog-category-placeholder {
    display: grid;
    place-items: center;
    color: var(--nv-accent);
    background:
        linear-gradient(145deg, rgba(0, 122, 255, 0.08), rgba(0, 122, 255, 0.02)),
        var(--nv-surface);
}

body.nevo-native-app .nv-catalog-category-placeholder svg {
    width: 31px;
    height: 31px;
}

body.nevo-native-app .nv-catalog-category-grid > button > span:last-child {
    display: block;
    padding: 7px 10px 9px;
    font-size: 13px;
    font-weight: 600;
}

body.nevo-native-app .nv-catalog-quick-list {
    overflow: hidden;
    border: 0.5px solid var(--nv-border);
    border-radius: 12px;
    background: var(--nv-surface);
}

body.nevo-native-app .nv-catalog-quick-list button {
    display: flex;
    width: 100%;
    min-height: 47px;
    align-items: center;
    justify-content: space-between;
    padding: 9px 13px;
    border: 0;
    border-bottom: 0.5px solid var(--nv-separator);
    color: var(--nv-text);
    background: transparent;
    text-align: left;
}

body.nevo-native-app .nv-catalog-quick-list button:last-child {
    border-bottom: 0;
}

body.nevo-native-app .nv-catalog-quick-list button > span:first-child {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 15px;
    font-weight: 400;
}

body.nevo-native-app .nv-catalog-quick-list button svg {
    width: 19px;
    height: 19px;
    color: var(--nv-accent);
}

body.nevo-native-app .nv-catalog-quick-list button > span:last-child {
    color: #c7c7cc;
    font-size: 20px;
}
'''
write(home_path, home.rstrip() + home_block + "\n")

returns = read(returns_path)
returns_marker = "DZ Stage 17.6B.5 — preserve v15 effective flat Returns surface."
if returns_marker in returns:
    raise SystemExit("returns Stage 17.6B.5 marker already exists")
returns_block = r'''

/* DZ Stage 17.6B.5 — preserve v15 effective flat Returns surface. */
#returnsPage .profile-card,
#returnsPage .order-history-card {
    box-shadow: none !important;
    -webkit-backdrop-filter: none !important;
    backdrop-filter: none !important;
}
'''
write(returns_path, returns.rstrip() + returns_block + "\n")

regression = r'''from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"Stage 17.6B.5 regression failed: {message}")


buyer = text("webapp/index.html")
admin = text("webapp/admin.html")
superadmin = text("webapp/superadmin.html")
core = text("webapp/css/nevo-native-core.css")
home = text("webapp/css/nevo-native-home-search.css")
returns = text("webapp/css/buyer-reviews-returns.css")
reference = text("webapp/css/nevo-reference-final.css")
v15_path = ROOT / "webapp/css/nevo-telegram-native-v15.css"
v15 = v15_path.read_text(encoding="utf-8")

require("nevo-telegram-native-v15.css" not in buyer, "Buyer must not load the mixed v15 layer")
require("nevo-telegram-native-v15.css" in admin, "Seller Admin must keep v15 until its own extraction stage")
require("nevo-telegram-native-v15.css" in superadmin, "Superadmin must keep v15 until its own extraction stage")
require(admin.index("nevo-telegram-native-v15.css") > admin.index("nevo-native-admin.css"), "Admin v15 load order changed")
require(superadmin.index("nevo-telegram-native-v15.css") > superadmin.index("nevo-native-superadmin.css"), "Superadmin v15 load order changed")
require(v15_path.exists(), "v15 file must remain for Admin/Superadmin")
require("body.nevo-native-admin .admin-order-card" in v15, "Admin compatibility block disappeared from retained v15")

for dead in ("profile-v2-", "seller-reference-", 'class="bottom-nav', "nv-context-cart"):
    require(dead not in buyer, f"Legacy buyer family returned to index.html: {dead}")

for canonical in ("nevo-ref-profile", "nevo-ref-seller-page", "nevo-ref-tabbar"):
    require(canonical in buyer, f"Canonical buyer contract missing: {canonical}")
require("legacy profile-v2 / seller-reference / bottom-nav" in reference, "Canonical reference ownership declaration missing")

require("DZ Stage 17.6B.5 — v15 buyer foundation ownership." in core, "Core ownership marker missing")
for marker in (
    '--nv-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;',
    ".nv-section-label {",
    ".nv-semantic-icon {",
    ".nv-semantic-blue {",
    "background: rgba(0, 122, 255, 0.105) !important;",
):
    require(marker in core, f"Core v15 migration marker missing: {marker}")

require("DZ Stage 17.6B.5 — Catalog Hub ownership extracted from v15." in home, "Catalog owner marker missing")
for marker in (
    "body.nevo-native-app .nv-catalog-hub {",
    "body.nevo-native-app .nv-catalog-category-grid {",
    "body.nevo-native-app .nv-catalog-quick-list {",
):
    require(marker in home, f"Catalog Hub structural ownership missing: {marker}")
require('class="nv-catalog-hub"' in buyer, "Live Catalog Hub markup disappeared")

require("DZ Stage 17.6B.5 — preserve v15 effective flat Returns surface." in returns, "Returns preservation marker missing")
require("#returnsPage .profile-card" in returns and "box-shadow: none !important;" in returns, "Returns flat surface not preserved")
require(buyer.index("nevo-reference-final.css") > buyer.index("buyer-reviews-returns.css"), "Canonical reference must remain the final buyer stylesheet")

print("Stage 17.6B.5 v15 buyer detach regression: PASS")
'''
Path(regression_path).write_text(regression, encoding="utf-8")

workflow = read(workflow_path)
syntax_anchor = "            scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py\n"
require_once(workflow, syntax_anchor, "CI syntax anchor")
workflow = workflow.replace(
    syntax_anchor,
    syntax_anchor + "            scripts/stage17_6b5_v15_buyer_detach_regression_check.py\n",
    1,
)
step_anchor = '''      - name: Stage 17.6B.4 early buyer design retirement regression
        run: python scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py

      - name: Payment readiness regression
'''
require_once(workflow, step_anchor, "CI step anchor")
workflow = workflow.replace(
    step_anchor,
    '''      - name: Stage 17.6B.4 early buyer design retirement regression
        run: python scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py

      - name: Stage 17.6B.5 v15 buyer detach regression
        run: python scripts/stage17_6b5_v15_buyer_detach_regression_check.py

      - name: Payment readiness regression
''',
    1,
)
write(workflow_path, workflow)

print("Stage 17.6B.5 guarded apply: PATCHED")
