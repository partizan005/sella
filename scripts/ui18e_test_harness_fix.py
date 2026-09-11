from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
end_marker = "print('UI18E legacy Home source patch completed')"
addition = r'''# Proven baseline test-harness regression: the fake PLP adapter must implement
# the newest sort that the test itself asserts.
rel = 'tests/unit/ui18e-storefront-interactions.test.js'
text = read(rel)
old = """      if (state.filters && state.filters.onlyDiscount) out=out.filter(item => Number(item.previous_price)>Number(item.price));
      if (state.sortBy==='price_asc') out=out.slice().sort((a,b)=>Number(a.price)-Number(b.price));"""
new = """      if (state.filters && state.filters.onlyDiscount) out=out.filter(item => Number(item.previous_price)>Number(item.price));
      if (state.sortBy==='newest') out=out.slice().sort((a,b)=>String(b.created_at||'').localeCompare(String(a.created_at||'')));
      if (state.sortBy==='price_asc') out=out.slice().sort((a,b)=>Number(a.price)-Number(b.price));"""
text = replace_once(text, old, new, 'Storefront interactions mock newest sort contract')
write(rel, text)

'''
if text.count(end_marker) != 1:
    raise SystemExit('UI18E test-harness fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, addition + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::storefront-test-harness-aligned')
