from pathlib import Path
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
