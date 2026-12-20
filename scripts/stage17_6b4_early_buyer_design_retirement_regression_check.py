from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def text(path):
    return (ROOT / path).read_text(encoding="utf-8")

def require(condition, message):
    if not condition:
        raise SystemExit(f"Stage 17.6B.4 regression failed: {message}")

index = text("webapp/index.html")
home = text("webapp/css/nevo-native-home-search.css")
cart = text("webapp/css/nevo-native-cart-checkout.css")
returns = text("webapp/css/buyer-reviews-returns.css")
tokens = text("webapp/css/tokens.css")
notifications = text("webapp/css/navigation-refinement.css")
notification_sheet = text("webapp/css/dz-buyer-notifications.css")
reconciliation = text("webapp/css/dz-reconciliation.css")

require(not (ROOT / "webapp/css/design-system.css").exists(), "design-system.css must stay retired")
require(not (ROOT / "webapp/css/design-refinement.css").exists(), "design-refinement.css must stay retired")
require("design-system.css" not in index, "index must not load design-system.css")
require("design-refinement.css" not in index, "index must not load design-refinement.css")

# Canonical/shared owners retained.
for marker in (
    "./css/tokens.css",
    "./css/navigation-refinement.css",
    "./css/nevo-native-core.css",
    "./css/nevo-native-home-search.css",
    "./css/nevo-native-catalog-product.css",
    "./css/nevo-native-cart-checkout.css",
    "./css/buyer-reviews-returns.css",
    "./css/nevo-reference-final.css",
):
    require(marker in index, f"required live owner missing from index: {marker}")

# Compatibility variables now belong to tokens.css, not the retired design layer.
for marker in ("--nevo-navy-900", "--nevo-indigo-600", "--nevo-success"):
    require(marker in tokens, f"compatibility token missing: {marker}")

# Live residual rules were extracted to focused owners; Home V2 hides the legacy shop banner.
require("#homePage.dz-home-v2-ready #shopBanner" in reconciliation and "display: none !important" in reconciliation, "Home V2 must hide the legacy shop banner fallback")
require('id="shopBannerAvatar"' in index and 'id="shopBannerName"' in index, "legacy shop banner compatibility shell missing")
require("!important" not in home, "native home/search owner must remain free of !important")
require("Stage 17.6B.4 — cart toast feedback" in cart, "cart toast owner missing")
require("#cart-toast" in cart, "cart toast selector missing")
require("Stage 17.6B.4 — Returns shell" in returns, "Returns shell extraction missing")
require("#returnsPage .order-history-hero" in returns, "Returns hero owner missing")
require("#returnsPage .profile-card" in returns, "Returns card owner missing")

# Notifications remain explicitly owned by dz-buyer-notifications.css via navigation-refinement.css.
require('@import url("./dz-buyer-notifications.css?v=UI17.4")' in notifications, "notification owner import missing")
for marker in (".notification-overlay", ".notification-panel", ".notification-item"):
    require(marker in notification_sheet, f"notification owner lost: {marker}")

print("Stage 17.6B.4 early buyer design retirement regression: PASS")
