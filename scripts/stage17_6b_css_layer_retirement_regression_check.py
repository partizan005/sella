from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "webapp" / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "webapp" / "js" / "marketplace-app.js").read_text(encoding="utf-8")
REF = (ROOT / "webapp" / "css" / "nevo-reference-final.css").read_text(encoding="utf-8")
THEME = (ROOT / "webapp" / "css" / "theme-appearance.css").read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STAGE_17_6B_CSS_RETIREMENT_FAIL: {message}")


for retired in (
    "webapp/css/profile-v2.css",
    "webapp/css/nevo-native-navigation.css",
    "scripts/native_animated_navigation_regression_check.js",
):
    require(not (ROOT / retired).exists(), f"retired layer returned: {retired}")

require('./css/profile-v2.css' not in INDEX, "legacy profile-v2 stylesheet link returned")
require('./css/nevo-native-navigation.css' not in INDEX, "legacy Stage 13 navigation link returned")
require('./css/theme-appearance.css?v=17.6B.1' in INDEX, "canonical appearance stylesheet is not linked")

require('class="nevo-ref-tabbar" id="bottomNav"' in INDEX, "canonical tabbar must remain")
for key in ("home", "catalog", "cart", "orders", "profile"):
    require(f'data-nav="{key}"' in INDEX, f"canonical tabbar item missing: {key}")
require('<nav class="bottom-nav nv-bottom-nav"' not in INDEX, "retired four-item navigation markup returned")
require(".nevo-ref-tabbar-item" in APP, "runtime must target canonical tabbar items")
require(".profile-v2-home-divider" not in APP, "stale profile-v2 lookup returned")

for token in (
    '#bottomNav.nevo-ref-tabbar',
    '.nevo-ref-tabbar-item',
    '@keyframes nevoRefTabTap',
    '@media(prefers-reduced-motion:reduce)',
):
    require(token in REF, f"canonical tabbar owner missing: {token}")

for token in (
    '.theme-appearance-overlay',
    '.theme-appearance-sheet',
    '.theme-appearance-option',
    '.theme-appearance-check',
    'body.theme-appearance-open',
    '@media (prefers-reduced-motion: reduce)',
):
    require(token in THEME, f"appearance behavior/style missing: {token}")
for forbidden in ('.profile-v2-', '.seller-profile-', '.bottom-nav', '.nav-item'):
    require(forbidden not in THEME, f"appearance owner contains legacy selector: {forbidden}")

require((ROOT / "webapp" / "css" / "nevo-native-profile-orders.css").exists(), "reviews/returns mixed layer must not be retired in 17.6B.1")

print("STAGE_17_6B_CSS_RETIREMENT_OK")
