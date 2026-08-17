from pathlib import Path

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
