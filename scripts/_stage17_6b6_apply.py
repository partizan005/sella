from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[1]
V15 = ROOT / "webapp/css/nevo-telegram-native-v15.css"
ADMIN_HTML = ROOT / "webapp/admin.html"
SUPERADMIN_HTML = ROOT / "webapp/superadmin.html"
ADMIN_CSS = ROOT / "webapp/css/nevo-native-admin.css"
SUPERADMIN_CSS = ROOT / "webapp/css/nevo-native-superadmin.css"
B5 = ROOT / "scripts/stage17_6b5_v15_buyer_detach_regression_check.py"
B6 = ROOT / "scripts/stage17_6b6_v15_final_retirement_regression_check.py"

EXPECTED_V15_SHA = "5e2e614ea23a9c6c996dbcf0d35536c2d6998da0"
ADMIN_LINK = '    <link rel="stylesheet" href="./css/nevo-telegram-native-v15.css?v=15.2.0">\n'
SUPERADMIN_LINK = '    <link rel="stylesheet" href="./css/nevo-telegram-native-v15.css?v=15.2.0">\n'
ADMIN_MARKER = "/* DZ Stage 17.6B.6 — final v15 Admin ownership extraction. */"
SUPERADMIN_MARKER = "/* DZ Stage 17.6B.6 — final v15 Superadmin ownership extraction. */"


def fail(message: str) -> None:
    raise SystemExit(f"STAGE_17_6B6_APPLY_FAIL: {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, value: str) -> None:
    path.write_text(value.rstrip() + "\n", encoding="utf-8")


def replace_once(value: str, old: str, new: str, label: str) -> str:
    count = value.count(old)
    if count != 1:
        fail(f"{label}: expected exactly one marker, found {count}")
    return value.replace(old, new, 1)


if not V15.exists():
    fail("v15 file is already absent")
if hashlib.sha1(f"blob {V15.stat().st_size}\0".encode() + V15.read_bytes()).hexdigest() != EXPECTED_V15_SHA:
    fail("v15 blob SHA drifted from audited main")

admin_html = read(ADMIN_HTML)
superadmin_html = read(SUPERADMIN_HTML)
admin_css = read(ADMIN_CSS)
superadmin_css = read(SUPERADMIN_CSS)
b5 = read(B5)

if ADMIN_MARKER in admin_css or SUPERADMIN_MARKER in superadmin_css:
    fail("B.6 ownership marker already exists")
if admin_html.count(ADMIN_LINK) != 1:
    fail("Admin v15 link drifted")
if superadmin_html.count(SUPERADMIN_LINK) != 1:
    fail("Superadmin v15 link drifted")

old_b5 = '''v15_path = ROOT / "webapp/css/nevo-telegram-native-v15.css"\nv15 = v15_path.read_text(encoding="utf-8")\n\nrequire("nevo-telegram-native-v15.css" not in buyer, "Buyer must not load the mixed v15 layer")\nrequire("nevo-telegram-native-v15.css" in admin, "Seller Admin must keep v15 until its own extraction stage")\nrequire("nevo-telegram-native-v15.css" in superadmin, "Superadmin must keep v15 until its own extraction stage")\nrequire(admin.index("nevo-telegram-native-v15.css") > admin.index("nevo-native-admin.css"), "Admin v15 load order changed")\nrequire(superadmin.index("nevo-telegram-native-v15.css") > superadmin.index("nevo-native-superadmin.css"), "Superadmin v15 load order changed")\nrequire(v15_path.exists(), "v15 file must remain for Admin/Superadmin")\nrequire("body.nevo-native-admin .admin-order-card" in v15, "Admin compatibility block disappeared from retained v15")\n'''
new_b5 = '''v15_path = ROOT / "webapp/css/nevo-telegram-native-v15.css"\n\nrequire("nevo-telegram-native-v15.css" not in buyer, "Buyer must not load the mixed v15 layer")\nrequire("nevo-telegram-native-v15.css" not in admin, "Seller Admin must not reload retired v15")\nrequire("nevo-telegram-native-v15.css" not in superadmin, "Superadmin must not reload retired v15")\nrequire(not v15_path.exists(), "retired v15 file returned")\n'''
b5 = replace_once(b5, old_b5, new_b5, "B.5 retained-v15 contract")

admin_block = r'''
/* DZ Stage 17.6B.6 — final v15 Admin ownership extraction. */
body.admin-app.admin-theme-light.nevo-native-admin {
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
    --nv-ref-page: var(--tg-theme-secondary-bg-color, #f4f4f7);
    --nv-ref-card: var(--tg-theme-bg-color, #ffffff);
    --nv-ref-line: rgba(60, 60, 67, 0.16);
    --nv-ref-muted: var(--tg-theme-hint-color, #8e8e93);
    --nv-ref-blue: var(--tg-theme-button-color, #007aff);
    --nv-ref-card-radius: 13px;
    --nv-ref-small-radius: 10px;
    background: var(--nv-ref-page);
    font-family: var(--nv-font);
}

body.admin-app.admin-theme-dark.nevo-native-admin {
    --nv-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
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
    --nv-ref-page: var(--tg-theme-secondary-bg-color, #18181a);
    --nv-ref-card: var(--tg-theme-bg-color, #1c1c1e);
    --nv-ref-line: rgba(84, 84, 88, 0.48);
    --nv-ref-muted: var(--tg-theme-hint-color, #98989d);
    --nv-ref-blue: var(--tg-theme-button-color, #0a84ff);
    --nv-ref-card-radius: 13px;
    --nv-ref-small-radius: 10px;
    background: var(--nv-ref-page);
    font-family: var(--nv-font);
}

body.admin-app.nevo-native-admin button,
body.admin-app.nevo-native-admin input,
body.admin-app.nevo-native-admin textarea,
body.admin-app.nevo-native-admin select {
    font-family: var(--nv-font);
}

body.admin-app.nevo-native-admin .admin-topbar {
    border-bottom: 0.5px solid var(--nv-ref-line);
    background: var(--nv-ref-card);
    box-shadow: none;
}

body.admin-app.nevo-native-admin .admin-container {
    max-width: 760px;
    padding: 10px 12px 90px;
}

body.admin-app.nevo-native-admin .admin-page-header {
    margin-bottom: 10px;
    padding: 0 2px;
}

body.admin-app.nevo-native-admin .admin-page-eyebrow,
body.admin-app.nevo-native-admin .admin-page-header > div > p {
    display: none;
}

body.admin-app.nevo-native-admin .admin-page-header h1 {
    margin: 0;
    font-size: 22px;
    line-height: 27px;
    letter-spacing: -0.02em;
}

body.admin-app.nevo-native-admin .admin-icon-button,
body.admin-app.nevo-native-admin .admin-add-button {
    width: 34px;
    height: 34px;
    border: 0.5px solid var(--nv-ref-line);
    border-radius: 10px;
    background: var(--nv-ref-card);
    box-shadow: none;
}

body.admin-app.nevo-native-admin .admin-order-toolbar {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 8px;
    margin-bottom: 8px;
}

body.admin-app.nevo-native-admin .admin-order-search {
    min-height: 36px;
    border: 0;
    border-radius: 9px;
    background: rgba(118, 118, 128, 0.12);
}

body.admin-app.nevo-native-admin .admin-order-search input {
    font-size: 13px;
}

body.admin-app.nevo-native-admin .admin-order-overview {
    display: none;
}

body.admin-app.nevo-native-admin .admin-order-filter-rail {
    display: flex;
    gap: 3px;
    margin: 0 0 10px;
    padding: 2px;
    overflow-x: auto;
    border: 0.5px solid var(--nv-ref-line);
    border-radius: 10px;
    background: var(--nv-ref-card);
    scrollbar-width: none;
}

body.admin-app.nevo-native-admin .admin-order-filter-rail::-webkit-scrollbar {
    display: none;
}

body.admin-app.nevo-native-admin .admin-order-filter-rail button {
    min-height: 32px;
    flex: 0 0 auto;
    padding: 0 10px;
    border: 0;
    border-radius: 8px;
    background: transparent;
    font-size: 12px;
    font-weight: 500;
    white-space: nowrap;
}

body.admin-app.nevo-native-admin .admin-order-filter-rail button.active {
    color: #ffffff;
    background: var(--nv-ref-blue);
}

body.admin-app.nevo-native-admin .admin-orders-list {
    display: grid;
    gap: 8px;
}

body.admin-app.nevo-native-admin .admin-order-card {
    overflow: hidden;
    margin: 0;
    padding: 11px;
    border: 0.5px solid var(--nv-ref-line);
    border-radius: 13px;
    background: var(--nv-ref-card);
    box-shadow: none;
}

body.admin-app.nevo-native-admin .admin-order-card-header {
    align-items: flex-start;
    margin-bottom: 8px;
}

body.admin-app.nevo-native-admin .admin-order-number {
    font-size: 15px;
    line-height: 19px;
    font-weight: 650;
}

body.admin-app.nevo-native-admin .admin-order-date {
    margin-top: 1px;
    color: var(--nv-ref-muted);
    font-size: 10.5px;
}

body.admin-app.nevo-native-admin .admin-order-header-badges {
    gap: 4px;
}

body.admin-app.nevo-native-admin .admin-order-delivery-badge,
body.admin-app.nevo-native-admin .admin-order-status-badge {
    min-height: 23px;
    padding: 3px 7px;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 550;
}

body.admin-app.nevo-native-admin .admin-order-buyer-card,
body.admin-app.nevo-native-admin .admin-order-logistics,
body.admin-app.nevo-native-admin .admin-order-items {
    border: 0;
    border-radius: 0;
    background: transparent;
    box-shadow: none;
}

body.admin-app.nevo-native-admin .admin-order-buyer-card {
    min-height: 42px;
    padding: 7px 0;
    border-top: 0.5px solid var(--nv-ref-line);
}

body.admin-app.nevo-native-admin .admin-order-buyer-icon {
    width: 32px;
    height: 32px;
    border-radius: 8px;
}

body.admin-app.nevo-native-admin .admin-order-buyer-copy strong {
    font-size: 12.5px;
}

body.admin-app.nevo-native-admin .admin-order-logistics {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
    padding: 7px 0;
    border-top: 0.5px solid var(--nv-ref-line);
}

body.admin-app.nevo-native-admin .admin-order-items {
    padding: 7px 0;
    border-top: 0.5px solid var(--nv-ref-line);
}

body.admin-app.nevo-native-admin .admin-order-items-title {
    margin-bottom: 5px;
    color: var(--nv-ref-muted);
    font-size: 10px;
    text-transform: none;
    letter-spacing: 0;
}

body.admin-app.nevo-native-admin .admin-order-total-row {
    min-height: 34px;
    padding: 7px 0;
    border-top: 0.5px solid var(--nv-ref-line);
}

body.admin-app.nevo-native-admin .admin-order-actions {
    gap: 6px;
    padding-top: 8px;
    border-top: 0.5px solid var(--nv-ref-line);
}

body.admin-app.nevo-native-admin .admin-order-action {
    min-height: 34px;
    border-radius: 9px;
    font-size: 11px;
}

body.admin-app.nevo-native-admin .admin-metric-card,
body.admin-app.nevo-native-admin .admin-dashboard-section,
body.admin-app.nevo-native-admin .form-card,
body.admin-app.nevo-native-admin .admin-product-editor,
body.admin-app.nevo-native-admin .admin-profile-card {
    border: 0.5px solid var(--nv-ref-line);
    border-radius: var(--nv-ref-card-radius);
    background: var(--nv-ref-card);
    box-shadow: none;
}

body.admin-app.admin-theme-dark.nevo-native-admin .admin-control-dock {
    background: rgba(28, 28, 30, 0.98);
}

@media (max-width: 390px) {
    body.admin-app.nevo-native-admin .admin-order-logistics {
        grid-template-columns: 1fr;
    }
}
'''

superadmin_block = r'''
/* DZ Stage 17.6B.6 — final v15 Superadmin ownership extraction. */
body.superadmin-app.superadmin-theme-light.nevo-native-superadmin {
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
    --nv-warning: #ff9500;
    --nv-ref-page: var(--tg-theme-secondary-bg-color, #f4f4f7);
    --nv-ref-card: var(--tg-theme-bg-color, #ffffff);
    --nv-ref-line: rgba(60, 60, 67, 0.16);
    --nv-ref-card-radius: 13px;
    background: var(--nv-ref-page);
    font-family: var(--nv-font);
}

body.superadmin-app.superadmin-theme-dark.nevo-native-superadmin {
    --nv-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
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
    --nv-warning: #ff9f0a;
    --nv-ref-page: var(--tg-theme-secondary-bg-color, #18181a);
    --nv-ref-card: var(--tg-theme-bg-color, #1c1c1e);
    --nv-ref-line: rgba(84, 84, 88, 0.48);
    --nv-ref-card-radius: 13px;
    background: var(--nv-ref-page);
    font-family: var(--nv-font);
}

body.superadmin-app.nevo-native-superadmin button,
body.superadmin-app.nevo-native-superadmin input,
body.superadmin-app.nevo-native-superadmin textarea,
body.superadmin-app.nevo-native-superadmin select {
    font-family: var(--nv-font);
}

body.superadmin-app.nevo-native-superadmin .seller-card {
    border: 0.5px solid var(--nv-ref-line);
    border-radius: var(--nv-ref-card-radius);
    background: var(--nv-ref-card);
    box-shadow: none;
}
'''

admin_html = replace_once(admin_html, ADMIN_LINK, "", "Admin v15 link")
superadmin_html = replace_once(superadmin_html, SUPERADMIN_LINK, "", "Superadmin v15 link")

if not admin_css.endswith("\n") or not superadmin_css.endswith("\n"):
    fail("native owner EOF contract drifted")
admin_css = admin_css.rstrip() + "\n\n" + admin_block.strip() + "\n"
superadmin_css = superadmin_css.rstrip() + "\n\n" + superadmin_block.strip() + "\n"

b6 = r'''from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"Stage 17.6B.6 regression failed: {message}")


buyer = text("webapp/index.html")
admin = text("webapp/admin.html")
superadmin = text("webapp/superadmin.html")
admin_css = text("webapp/css/nevo-native-admin.css")
superadmin_css = text("webapp/css/nevo-native-superadmin.css")
v15 = ROOT / "webapp/css/nevo-telegram-native-v15.css"

require(not v15.exists(), "retired mixed v15 file returned")
for name, html in (("Buyer", buyer), ("Admin", admin), ("Superadmin", superadmin)):
    require("nevo-telegram-native-v15.css" not in html, f"{name} still references retired v15")

require(admin.index("nevo-native-admin.css") > admin.index("nevo-native-core.css"), "Admin owner load order changed")
require(superadmin.index("nevo-native-superadmin.css") > superadmin.index("nevo-native-core.css"), "Superadmin owner load order changed")

require("DZ Stage 17.6B.6 — final v15 Admin ownership extraction." in admin_css, "Admin ownership marker missing")
for marker in (
    "body.admin-app.admin-theme-light.nevo-native-admin {",
    "--nv-ref-blue: var(--tg-theme-button-color, #007aff);",
    "body.admin-app.nevo-native-admin .admin-order-card {",
    "body.admin-app.nevo-native-admin .admin-order-filter-rail {",
    "body.admin-app.nevo-native-admin .admin-order-logistics {",
):
    require(marker in admin_css, f"Admin extracted ownership missing: {marker}")

require("DZ Stage 17.6B.6 — final v15 Superadmin ownership extraction." in superadmin_css, "Superadmin ownership marker missing")
for marker in (
    "body.superadmin-app.superadmin-theme-light.nevo-native-superadmin {",
    "--nv-accent: var(--tg-theme-button-color, #007aff);",
    "body.superadmin-app.superadmin-theme-dark.nevo-native-superadmin {",
    "body.superadmin-app.nevo-native-superadmin .seller-card {",
):
    require(marker in superadmin_css, f"Superadmin extracted ownership missing: {marker}")

for name, css in (("Admin", admin_css), ("Superadmin", superadmin_css)):
    require("!important" not in css, f"{name} owner reintroduced !important cascade debt")
    require(not re.search(r"backdrop-filter\s*:", css, flags=re.I), f"{name} owner reintroduced backdrop blur")
    require(not re.search(r"filter\s*:\s*blur\(", css, flags=re.I), f"{name} owner reintroduced blur filter")
    require(not css.endswith("\n\n"), f"{name} owner has extra blank EOF")

print("Stage 17.6B.6 v15 final retirement regression: PASS")
'''

write(ADMIN_HTML, admin_html)
write(SUPERADMIN_HTML, superadmin_html)
write(ADMIN_CSS, admin_css)
write(SUPERADMIN_CSS, superadmin_css)
write(B5, b5)
write(B6, b6)
V15.unlink()

print("Stage 17.6B.6 guarded apply: PASS")
