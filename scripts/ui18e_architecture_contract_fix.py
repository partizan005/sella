from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
end_marker = "print('UI18E legacy Home source patch completed')"
addition = r"""# The Stage 13.8 embedded shop-banner stylesheet is dead once its markup/runtime
# is retired. Remove it up to (but not including) the still-live Catalog Hub owner.
rel = 'webapp/css/nevo-native-home-search.css'
text = read(rel)
text = remove_between(
    text,
    '/* Stage 13.8 — shop banner ownership moved from inline declarations. */',
    '/* ==========================================================================\n   DZ Stage 17.6B.5 — Catalog Hub ownership extracted from v15.',
    'legacy shop banner post-sheet CSS',
    keep_end=True
)
write(rel, text)

# UI18E updates the historical Stage 17.6B.4 architecture contract to current
# ownership: buyer notifications live in dz-buyer-notifications.css and the
# embedded shopBanner fallback is intentionally retired with Legacy Home.
rel = 'scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py'
text = read(rel)
text = replace_once(
    text,
    'notifications = text("webapp/css/navigation-refinement.css")',
    'notifications = text("webapp/css/dz-buyer-notifications.css")',
    'Stage17.6B.4 canonical notification owner'
)
text = replace_once(
    text,
    '    "./css/navigation-refinement.css",',
    '    "./css/dz-buyer-notifications.css",',
    'Stage17.6B.4 notification stylesheet index owner'
)
text = replace_once(
    text,
    '''require("Stage 17.6B.4 — shop banner fallback" in home, "shop banner fallback missing")
require("#shopBannerAvatar" in home, "shop banner avatar selector missing")''',
    '''require("Stage 17.6B.4 — shop banner fallback" not in home, "retired shop banner fallback returned")
require("#shopBannerAvatar" not in home, "retired shop banner selector returned")''',
    'Stage17.6B.4 retired shop banner contract'
)
text = replace_once(
    text,
    '# Notifications remain explicitly owned by navigation-refinement.css.',
    '# Notifications remain explicitly owned by the canonical DZ buyer notification layer.',
    'Stage17.6B.4 notification ownership comment'
)
write(rel, text)

"""
if text.count(end_marker) != 1:
    raise SystemExit('UI18E architecture-contract fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, addition + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::architecture-contract-aligned')
