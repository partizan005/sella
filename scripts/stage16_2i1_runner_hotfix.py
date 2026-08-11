from pathlib import Path

path = Path('scripts/stage16_2i1_apply_consolidation.py')
text = path.read_text(encoding='utf-8')

old = "h_css = replace_once(h_css, \"  border-radius: 16px !important;\\n  background: var(--s2h-surface) !important;\", \"  border-radius: var(--sw-radius-card, 24px) !important;\\n  background: var(--s2h-surface) !important;\", \"analytics standalone radius\")"
new = "h_css = sub_once(h_css, r\"(#sellerWorkspacePage \\\.sn-metric-cell \\\{.*?border-radius:) 16px !important;\", r\"\\1 var(--sw-radius-card, 24px) !important;\", \"analytics standalone radius\", re.S)"

count = text.count(old)
if count != 1:
    raise RuntimeError(f'runner hotfix expected 1 target, found {count}')

path.write_text(text.replace(old, new, 1), encoding='utf-8')
print('RUNNER_HOTFIX_ANALYTICS_RADIUS=PASS')
