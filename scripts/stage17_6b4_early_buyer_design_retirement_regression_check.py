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

# Live residual rules were extracted to focused owners.
require("Stage 17.6B.4 — shop banner fallback" in home, "shop banner fallback missing")
require("#shopBannerAvatar" in home, "shop banner avatar selector missing")
require("!important" not in home, "native home/search owner must remain free of !important")
require("Stage 17.6B.4 — cart toast feedback" in cart, "cart toast owner missing")
require("#cart-toast" in cart, "cart toast selector missing")
require("Stage 17.6B.4 — Returns shell" in returns, "Returns shell extraction missing")
require("#returnsPage .order-history-hero" in returns, "Returns hero owner missing")
require("#returnsPage .profile-card" in returns, "Returns card owner missing")

# Notifications remain explicitly owned by navigation-refinement.css.
for marker in (".notification-overlay", ".notification-panel", ".notification-item"):
    require(marker in notifications, f"notification owner lost: {marker}")

print("Stage 17.6B.4 early buyer design retirement regression: PASS")
