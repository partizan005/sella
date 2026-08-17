from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'webapp/index.html'
DESIGN_SYSTEM = ROOT / 'webapp/css/design-system.css'
DESIGN_REFINEMENT = ROOT / 'webapp/css/design-refinement.css'
HOME = ROOT / 'webapp/css/nevo-native-home-search.css'
CART = ROOT / 'webapp/css/nevo-native-cart-checkout.css'
RETURNS = ROOT / 'webapp/css/buyer-reviews-returns.css'
REG = ROOT / 'scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py'


def read(path):
    return path.read_text(encoding='utf-8')


def write(path, text):
    path.write_text(text, encoding='utf-8')


def require(cond, message):
    if not cond:
        raise SystemExit(f'Stage 17.6B.4 guard failed: {message}')


index = read(INDEX)
require(DESIGN_SYSTEM.exists(), 'design-system.css is already absent')
require(DESIGN_REFINEMENT.exists(), 'design-refinement.css is already absent')
require(index.count('./css/design-system.css?v=3C.34.0') == 1, 'design-system link mismatch')
require(index.count('./css/design-refinement.css?v=3C.34.0') == 1, 'design-refinement link mismatch')

# Retire only the two proven early design links.
index = index.replace('    <link rel="stylesheet" href="./css/design-system.css?v=3C.34.0">\n', '')
index = index.replace('    <link rel="stylesheet" href="./css/design-refinement.css?v=3C.34.0">\n', '')
write(INDEX, index)

# Preserve the live shop-avatar fallback that previously lived in design-system.css.
home = read(HOME)
home_marker = '/* DZ Stage 17.6B.4 — shop banner fallback extracted from retired design-system.css. */'
require(home_marker not in home, 'home extraction already present')
home += '''\n\n/* DZ Stage 17.6B.4 — shop banner fallback extracted from retired design-system.css. */\nbody.nevo-native-app #shopBannerAvatar {\n    background: linear-gradient(145deg, var(--nevo-navy-800), var(--nevo-indigo-600));\n    color: #fff;\n}\n'''
write(HOME, home)

# Preserve the live cart-toast appearance without keeping the global early-design layer.
cart = read(CART)
cart_marker = '/* DZ Stage 17.6B.4 — cart toast feedback extracted from retired design-system.css. */'
require(cart_marker not in cart, 'cart extraction already present')
cart += '''\n\n/* DZ Stage 17.6B.4 — cart toast feedback extracted from retired design-system.css. */\nbody.nevo-native-app #cart-toast,\nbody.nevo-native-app .toast {\n    background: color-mix(in srgb, var(--nevo-navy-900) 94%, transparent);\n    border: 1px solid rgba(255,255,255,0.10);\n    box-shadow: 0 18px 42px rgba(16,19,33,0.28);\n}\n'''
write(CART, cart)

# Preserve the live Returns shell previously refined by design-refinement.css.
returns = read(RETURNS)
returns_marker = '/* DZ Stage 17.6B.4 — Returns shell extracted from retired design-refinement.css. */'
require(returns_marker not in returns, 'returns extraction already present')
returns += '''\n\n/* DZ Stage 17.6B.4 — Returns shell extracted from retired design-refinement.css. */\n#returnsPage .order-history-hero {\n    border: 1px solid rgba(255,255,255,0.08);\n    border-radius: 22px;\n    background:\n        radial-gradient(circle at 92% 0%, rgba(108,99,255,0.33), transparent 32%),\n        linear-gradient(145deg, #292F50, #1C1F33 62%, #121625);\n    box-shadow: 0 18px 42px rgba(18,22,43,0.18);\n}\n\n#returnsPage .profile-card,\n#returnsPage .order-history-card {\n    border: 1px solid rgba(28,31,51,0.055);\n    border-radius: 19px;\n    background: var(--surface);\n    box-shadow: var(--buyer-shadow-soft, 0 10px 30px rgba(23,27,52,0.065));\n}\n'''
write(RETURNS, returns)

# The legacy sources are now fully retired.
DESIGN_SYSTEM.unlink()
DESIGN_REFINEMENT.unlink()

regression = r'''from pathlib import Path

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
'''
write(REG, regression)

print('Stage 17.6B.4 guarded patch applied')
