from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0 and new in text:
        return
    if count != 1:
        raise SystemExit(f"expected one match in {path}: {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


index = ROOT / "webapp" / "index.html"
replace_once(
    index,
    '    <link rel="stylesheet" href="./css/nevo-native-navigation.css?v=3C.34.0">\n',
    '',
)
replace_once(
    index,
    '    <link rel="stylesheet" href="./css/profile-v2.css?v=3C.34.0">\n',
    '    <link rel="stylesheet" href="./css/theme-appearance.css?v=17.6B.1">\n',
)

app = ROOT / "webapp" / "js" / "marketplace-app.js"
replace_once(
    app,
    "    const divider = document.querySelector('.profile-v2-home-divider');\n    if (divider)\n        divider.style.display = supported ? 'block' : 'none';\n",
    '',
)

theme_css = r'''/* Stage 17.6B.1 — canonical buyer appearance sheet.\n * Extracted from the retired Stage 13 profile-v2 layer.\n * This file owns only the live theme appearance sheet.\n */\n\n.theme-appearance-overlay button {\n    font-family: var(--nv-font);\n    -webkit-tap-highlight-color: transparent;\n}\n\n.theme-appearance-overlay {\n    position: fixed;\n    z-index: 2500;\n    inset: 0;\n    display: flex;\n    align-items: flex-end;\n    justify-content: center;\n    padding: 12px;\n    visibility: hidden;\n    pointer-events: none;\n    background: rgba(8, 12, 20, 0.38);\n    opacity: 0;\n    transition: opacity var(--nv-motion-normal) ease,\n                visibility var(--nv-motion-normal) ease;\n}\n\n.theme-appearance-overlay.is-open {\n    visibility: visible;\n    pointer-events: auto;\n    opacity: 1;\n}\n\nbody.theme-appearance-open {\n    overflow: hidden;\n}\n\n.theme-appearance-sheet {\n    width: min(100%, 520px);\n    max-height: min(76vh, 560px);\n    padding: 8px 12px calc(14px + env(safe-area-inset-bottom));\n    overflow: auto;\n    border: 1px solid var(--nv-border);\n    border-radius: 24px;\n    color: var(--nv-text);\n    background: var(--nv-bg);\n    box-shadow: var(--nv-shadow-floating);\n    transform: translateY(22px);\n    transition: transform var(--nv-motion-normal) ease;\n}\n\n.theme-appearance-overlay.is-open .theme-appearance-sheet {\n    transform: translateY(0);\n}\n\n.theme-appearance-handle {\n    width: 38px;\n    height: 4px;\n    margin: 2px auto 10px;\n    border-radius: var(--nv-radius-pill);\n    background: var(--nv-text-secondary);\n    opacity: 0.35;\n}\n\n.theme-appearance-header {\n    display: flex;\n    align-items: center;\n    justify-content: space-between;\n    gap: 12px;\n    padding: 4px 4px 12px;\n}\n\n.theme-appearance-eyebrow {\n    color: var(--nv-text-secondary);\n    font-size: 10px;\n    font-weight: 800;\n    letter-spacing: 0.08em;\n    text-transform: uppercase;\n}\n\n.theme-appearance-header h2 {\n    margin: 2px 0 0;\n    color: var(--nv-text);\n    font-size: 20px;\n    font-weight: 800;\n}\n\n.theme-appearance-close {\n    display: grid;\n    width: 34px;\n    height: 34px;\n    place-items: center;\n    border: 0;\n    border-radius: 11px;\n    color: var(--nv-text-secondary);\n    background: var(--nv-surface-strong);\n}\n\n.theme-appearance-close svg {\n    width: 18px;\n    height: 18px;\n}\n\n.theme-appearance-options {\n    overflow: hidden;\n    border: 1px solid var(--nv-border);\n    border-radius: var(--nv-radius-md);\n    background: var(--nv-surface);\n}\n\n.theme-appearance-option {\n    position: relative;\n    display: grid;\n    width: 100%;\n    min-height: 66px;\n    grid-template-columns: 40px minmax(0, 1fr) 24px;\n    align-items: center;\n    gap: 11px;\n    padding: 11px 14px;\n    border: 0;\n    color: var(--nv-text);\n    background: transparent;\n    text-align: left;\n}\n\n.theme-appearance-option + .theme-appearance-option::before {\n    content: "";\n    position: absolute;\n    top: 0;\n    right: 14px;\n    left: 65px;\n    height: 1px;\n    background: var(--nv-separator);\n}\n\n.theme-appearance-option-icon {\n    display: grid;\n    width: 40px;\n    height: 40px;\n    place-items: center;\n    border-radius: 12px;\n}\n\n.theme-appearance-option-icon:not(.nv-semantic-icon) {\n    color: var(--nv-accent);\n    background: var(--nv-accent-soft);\n}\n\n.theme-appearance-option-icon svg {\n    width: 19px;\n    height: 19px;\n}\n\n.theme-appearance-option-copy {\n    display: flex;\n    min-width: 0;\n    flex-direction: column;\n    gap: 3px;\n}\n\n.theme-appearance-option-copy strong {\n    color: var(--nv-text);\n    font-size: 14px;\n    font-weight: 750;\n}\n\n.theme-appearance-option-copy small {\n    color: var(--nv-text-secondary);\n    font-size: 11px;\n    font-weight: 550;\n}\n\n.theme-appearance-check {\n    display: grid;\n    width: 21px;\n    height: 21px;\n    place-items: center;\n    border: 1.5px solid var(--nv-text-secondary);\n    border-radius: 50%;\n    color: transparent;\n}\n\n.theme-appearance-option.is-active .theme-appearance-check {\n    border-color: var(--nv-accent);\n    color: var(--nv-accent-text);\n    background: var(--nv-accent);\n}\n\n.theme-appearance-check svg {\n    width: 13px;\n    height: 13px;\n}\n\nbody.theme-dark-premium .theme-appearance-sheet {\n    border-color: var(--nv-border);\n}\n\n@media (prefers-reduced-motion: reduce) {\n    .theme-appearance-overlay,\n    .theme-appearance-sheet {\n        transition: none;\n    }\n}\n'''
(ROOT / "webapp" / "css" / "theme-appearance.css").write_text(theme_css, encoding="utf-8")

for relative in (
    "webapp/css/profile-v2.css",
    "webapp/css/nevo-native-navigation.css",
    "scripts/native_animated_navigation_regression_check.js",
):
    target = ROOT / relative
    if target.exists():
        target.unlink()

regression = r'''from pathlib import Path\n\nROOT = Path(__file__).resolve().parents[1]\nINDEX = (ROOT / "webapp" / "index.html").read_text(encoding="utf-8")\nAPP = (ROOT / "webapp" / "js" / "marketplace-app.js").read_text(encoding="utf-8")\nREF = (ROOT / "webapp" / "css" / "nevo-reference-final.css").read_text(encoding="utf-8")\nTHEME = (ROOT / "webapp" / "css" / "theme-appearance.css").read_text(encoding="utf-8")\n\n\ndef require(condition: bool, message: str) -> None:\n    if not condition:\n        raise SystemExit(f"STAGE_17_6B_CSS_RETIREMENT_FAIL: {message}")\n\n\nfor retired in (\n    "webapp/css/profile-v2.css",\n    "webapp/css/nevo-native-navigation.css",\n    "scripts/native_animated_navigation_regression_check.js",\n):\n    require(not (ROOT / retired).exists(), f"retired layer returned: {retired}")\n\nrequire('./css/profile-v2.css' not in INDEX, "legacy profile-v2 stylesheet link returned")\nrequire('./css/nevo-native-navigation.css' not in INDEX, "legacy Stage 13 navigation link returned")\nrequire('./css/theme-appearance.css?v=17.6B.1' in INDEX, "canonical appearance stylesheet is not linked")\n\nrequire('class="nevo-ref-tabbar" id="bottomNav"' in INDEX, "canonical tabbar must remain")\nfor key in ("home", "catalog", "cart", "orders", "profile"):\n    require(f'data-nav="{key}"' in INDEX, f"canonical tabbar item missing: {key}")\nrequire('<nav class="bottom-nav nv-bottom-nav"' not in INDEX, "retired four-item navigation markup returned")\nrequire(".nevo-ref-tabbar-item" in APP, "runtime must target canonical tabbar items")\nrequire(".profile-v2-home-divider" not in APP, "stale profile-v2 lookup returned")\n\nfor token in (\n    '#bottomNav.nevo-ref-tabbar',\n    '.nevo-ref-tabbar-item',\n    '@keyframes nevoRefTabTap',\n    '@media(prefers-reduced-motion:reduce)',\n):\n    require(token in REF, f"canonical tabbar owner missing: {token}")\n\nfor token in (\n    '.theme-appearance-overlay',\n    '.theme-appearance-sheet',\n    '.theme-appearance-option',\n    '.theme-appearance-check',\n    'body.theme-appearance-open',\n    '@media (prefers-reduced-motion: reduce)',\n):\n    require(token in THEME, f"appearance behavior/style missing: {token}")\nfor forbidden in ('.profile-v2-', '.seller-profile-', '.bottom-nav', '.nav-item'):\n    require(forbidden not in THEME, f"appearance owner contains legacy selector: {forbidden}")\n\nrequire((ROOT / "webapp" / "css" / "nevo-native-profile-orders.css").exists(), "reviews/returns mixed layer must not be retired in 17.6B.1")\n\nprint("STAGE_17_6B_CSS_RETIREMENT_OK")\n'''
(ROOT / "scripts" / "stage17_6b_css_layer_retirement_regression_check.py").write_text(regression, encoding="utf-8")

print("STAGE_17_6B_PATCH_OK")
