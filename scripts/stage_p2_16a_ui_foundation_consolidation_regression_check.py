from pathlib import Path
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


tokens_path = "webapp/css/tokens.css"
manifest_path = "webapp/css/dz-ui-ownership.json"
workflow_path = ".github/workflows/stage-p2-16a-ui-foundation-consolidation.yml"
report_path = "STAGE_P2_16A_UI_FOUNDATION_CONSOLIDATION_REPORT.md"
script_path = "scripts/stage_p2_16a_ui_foundation_consolidation_regression_check.py"
core_path = "webapp/css/nevo-native-core.css"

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
    expected = {tokens_path, manifest_path, workflow_path, report_path, script_path}
    require(changed == expected, f"unexpected P2.16A scope: {sorted(changed)}")
    require(not any(path.endswith(".sql") for path in changed), "P2.16A must not change SQL")
    require(not any(path.startswith("bot/") for path in changed), "P2.16A must not change backend/bot")
    require(not any(path.startswith("webapp/js/") for path in changed), "P2.16A must not change frontend runtime JS")
    require(not any(path.endswith(".html") for path in changed), "P2.16A must not change page information architecture")
    css_changes = {path for path in changed if path.endswith(".css")}
    require(css_changes == {tokens_path}, f"P2.16A runtime CSS scope must be tokens-only: {sorted(css_changes)}")


tokens = read(tokens_path)
core = read(core_path)
manifest = json.loads(read(manifest_path))

# Canonical DZ foundation contract.
canonical_markers = (
    '--dz-font-ui: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, Arial, sans-serif;',
    '--dz-radius-xs: 8px;',
    '--dz-radius-sm: 10px;',
    '--dz-radius-md: 12px;',
    '--dz-radius-lg: 14px;',
    '--dz-page-inline: 12px;',
    '--dz-section-gap: 18px;',
    '--dz-row-height: 52px;',
    '--dz-touch-target: 44px;',
    '--dz-motion-fast: 160ms;',
    '--dz-motion-normal: 240ms;',
    '--dz-shadow-card: none;',
    '--dz-bg: var(--tg-theme-secondary-bg-color, #f2f2f7);',
    '--dz-surface: var(--tg-theme-bg-color, #ffffff);',
    '--dz-text: var(--tg-theme-text-color, #111111);',
    '--dz-text-secondary: var(--tg-theme-hint-color, #8e8e93);',
    '--dz-accent: var(--tg-theme-button-color, #007aff);',
    '--dz-accent-text: var(--tg-theme-button-text-color, #ffffff);',
    '--dz-positive: #34c759;',
    '--dz-danger: #ff3b30;',
    '--dz-favorite: #ff2d55;',
    '--dz-warning: #ff9500;',
    '--dz-bg: #18181a;',
    '--dz-accent: var(--tg-theme-button-color, #0a84ff);',
)
for marker in canonical_markers:
    require(marker in tokens, f"DZ foundation token missing: {marker}")

# Legacy nv namespace must resolve through the canonical DZ contract at the
# theme-owning selectors, so older component CSS cannot silently reintroduce
# a different shared palette or geometry.
for alias in (
    '--nv-font: var(--dz-font-ui) !important;',
    '--nv-radius-xs: var(--dz-radius-xs) !important;',
    '--nv-radius-sm: var(--dz-radius-sm) !important;',
    '--nv-radius-md: var(--dz-radius-md) !important;',
    '--nv-radius-lg: var(--dz-radius-lg) !important;',
    '--nv-page-inline: var(--dz-page-inline) !important;',
    '--nv-row-height: var(--dz-row-height) !important;',
    '--nv-shadow-card: var(--dz-shadow-card) !important;',
    '--nv-bg: var(--dz-bg) !important;',
    '--nv-surface: var(--dz-surface) !important;',
    '--nv-text: var(--dz-text) !important;',
    '--nv-text-secondary: var(--dz-text-secondary) !important;',
    '--nv-accent: var(--dz-accent) !important;',
    '--nv-positive: var(--dz-positive) !important;',
    '--nv-danger: var(--dz-danger) !important;',
    '--nv-warning: var(--dz-warning) !important;',
):
    require(tokens.count(alias) >= 2, f"theme-scoped DZ→nv alias missing: {alias}")

# New canonical section must stay free of old brand typography/indigo authority.
canonical_section = tokens.split('/* Frozen legacy palette.', 1)[0]
for forbidden in ('Manrope', '#5B5CE2', '#5b5ce2', '--brand-indigo-', 'linear-gradient', 'backdrop-filter'):
    require(forbidden not in canonical_section, f"legacy/decorative authority leaked into DZ foundation: {forbidden}")
require('/* Frozen legacy palette. Do not use for new DZ components. */' in tokens,
        "legacy palette must remain explicitly quarantined")

# The old core mirror remains compatibility-only in this Stage. P2.16A does
# not rewrite component primitives or page layout while establishing token authority.
for marker in (
    'DZ Stage 17.6B.5 — v15 buyer foundation ownership.',
    '--nv-bg: var(--tg-theme-secondary-bg-color, #f2f2f7);',
    '--nv-accent: var(--tg-theme-button-color, #007aff);',
    '--nv-radius-md: 12px;',
    '--nv-shadow-card: none;',
):
    require(marker in core, f"native-core compatibility mirror changed unexpectedly: {marker}")

# Ownership manifest must be machine-readable and point to real owners.
require(manifest.get('stage') == 'P2.16A.0', 'ownership manifest stage mismatch')
require(manifest.get('principle') == 'one-component-one-visual-owner', 'ownership principle mismatch')
require(manifest.get('foundation', {}).get('canonical_tokens') == tokens_path, 'tokens owner mismatch')
components = manifest.get('components') or {}
required_components = {
    'home_search', 'catalog_product', 'cart_checkout', 'theme_appearance',
    'seller_orders', 'buyer_orders', 'seller_admin', 'superadmin',
    'buyer_reference_profile_navigation',
}
require(required_components <= set(components), f"ownership manifest missing components: {sorted(required_components - set(components))}")
for name, spec in components.items():
    owner = str(spec.get('owner') or '')
    require(owner and (ROOT / owner).is_file(), f"owner file missing for {name}: {owner}")

seller_orders = components['seller_orders']
require(seller_orders.get('owner') == 'webapp/css/seller-workspace-telegram.css', 'seller order owner drifted')
owner_css = read(seller_orders['owner'])
for selector in seller_orders.get('guard_selectors') or []:
    require(selector in owner_css, f"seller order owner lost selector: {selector}")
for forbidden_owner in seller_orders.get('forbidden_owners') or []:
    text = read(forbidden_owner)
    for selector in seller_orders.get('guard_selectors') or []:
        pattern = re.compile(r"#sellerWorkspacePage\s+" + re.escape(selector) + r"(?:\b|\s|,|\{|:)")
        require(not pattern.search(text), f"duplicate seller-order owner returned: {forbidden_owner} -> {selector}")

# Foundation rules explicitly preserve the planned screen stages rather than
# swallowing their information-architecture work into this token Stage.
rules_text = '\n'.join(str(item) for item in manifest.get('rules') or [])
require('44px' in rules_text, 'touch-target rule missing')
require('terminal override stylesheet' in rules_text, 'no-terminal-override rule missing')
require('semantic green red orange' in rules_text, 'semantic-color rule missing')
require('P2.16B' in json.dumps(manifest), 'Catalog rebuild boundary must remain explicit')
require('P2.16C' in json.dumps(manifest), 'Cart refinement boundary must remain explicit')
require('P2.17' in json.dumps(manifest), 'Control Plane expansion boundary must remain explicit')

print('STAGE_P2_16A_UI_FOUNDATION_CONSOLIDATION_OK')
