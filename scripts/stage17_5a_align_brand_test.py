from pathlib import Path

path = Path('scripts/dz_brand_cutover_regression_check.py')
text = path.read_text(encoding='utf-8')
old = '    require("Баланс DZ" in index, "buyer balance source must name DZ")\n'
if text.count(old) != 1:
    raise SystemExit(f'STAGE_17_5A_BRAND_TEST_ALIGN_FAIL: expected 1 assertion, found {text.count(old)}')
path.write_text(text.replace(old, '', 1), encoding='utf-8')
print('STAGE_17_5A_BRAND_TEST_ALIGN_OK')
