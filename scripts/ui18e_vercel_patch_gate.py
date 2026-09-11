from pathlib import Path
import base64
import glob
import hashlib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(label, command, expect_success=True):
    result = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if expect_success and result.returncode != 0:
        print(f'UI18E_FAIL::{label}::exit={result.returncode}')
        print((result.stdout or '')[-14000:])
        raise SystemExit(result.returncode or 1)
    if not expect_success and result.returncode == 0:
        print(f'UI18E_FAIL::{label}::unexpected-green')
        print((result.stdout or '')[-14000:])
        raise SystemExit(1)
    print(f'UI18E_PASS::{label}::exit={result.returncode}')
    return result

run('red-retirement-contract', ['node', '--test', 'tests/unit/ui18e-legacy-home-retirement.test.js'], expect_success=False)
print('UI18E_RED_CONFIRMED')

patch_path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
patch_source = patch_path.read_text(encoding='utf-8')
old_selector_patch = """text = text.replace(
    'body.nevo-native-app .home-page.dz-home-v2-ready:not(.dz-home-v2-shop-mode)',
    'body.nevo-native-app .home-page.dz-home-v2-ready'
)"""
new_selector_patch = """text = text.replace(
    '.home-page.dz-home-v2-ready:not(.dz-home-v2-shop-mode)',
    '.home-page.dz-home-v2-ready'
)"""
if patch_source.count(old_selector_patch) != 1:
    raise SystemExit('UI18E_FAIL::selector-source')
patch_source = patch_source.replace(old_selector_patch, new_selector_patch, 1)
retry_patch = """text = replace_function(text, 'renderCatalogRetry', r'''function renderCatalogRetry(error) {
    clearCatalogSkeleton();
    console.error('[marketplace] catalog unavailable after retries:', error);
    if (window.NEVO_RUNTIME && typeof window.NEVO_RUNTIME.setStatus === 'function') {
        window.NEVO_RUNTIME.setStatus('Не удалось загрузить каталог');
    }
}''')
"""
marker = '# Strong root-removal guards.\n'
if patch_source.count(marker) != 1:
    raise SystemExit('UI18E_FAIL::retry-marker')
patch_source = patch_source.replace(marker, retry_patch + marker, 1)
# TEMP diagnostic only: enrich the guard failure with post-transform context.
guard_old = """    if retired in text:
        raise RuntimeError(f'marketplace-app still contains retired Home symbol: {retired}')"""
guard_new = """    if retired in text:
        at = text.find(retired)
        context = text[max(0, at - 220):at + 320]
        raise RuntimeError(f'marketplace-app still contains retired Home symbol: {retired}; context={context!r}')"""
if patch_source.count(guard_old) != 1:
    raise SystemExit('UI18E_FAIL::debug-guard-marker')
patch_source = patch_source.replace(guard_old, guard_new, 1)
patch_path.write_text(patch_source, encoding='utf-8')
print('UI18E_PASS::patch-script-repairs+debug')
run('apply-surgical-patch', [sys.executable, 'scripts/ui18e_retire_legacy_home_patch.py'])

# Reached only after patch is clean; keep the real verification path identical.
for rel in ['webapp/js/marketplace-app.js','webapp/js/dz-home-v2.js','webapp/js/dz-stores-routing.js','webapp/js/dz-storefront-v2.js','webapp/js/dz-storefront-pdp-return.js','webapp/js/frontend-composition.js']:
    run(f'node-check:{rel}', ['node','--check',rel])
ordered_tests = ['tests/unit/ui18e-legacy-home-retirement.test.js','tests/unit/ui17-home-v2-contract.test.js','tests/unit/ui18c-stores-routing.test.js']
for rel in sorted(glob.glob(str(ROOT / 'tests/unit/ui18e*.test.js'))):
    rel = str(Path(rel).relative_to(ROOT))
    if rel not in ordered_tests: ordered_tests.append(rel)
for rel in ordered_tests: run(f'node-test:{rel}', ['node','--test',rel])
for rel in ['scripts/stage17_6_frontend_composition_regression_check.py','scripts/stage17_6b_css_layer_retirement_regression_check.py','scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py','scripts/stage17_6b5_v15_buyer_detach_regression_check.py','scripts/stage17_6b6_v15_final_retirement_regression_check.py']:
    run(f'architecture:{rel}', [sys.executable,rel])
residue = re.compile(r'id=[\"\'](?:shopBanner|heroSlider|homeCategories|homePicks|allShopsBtn)[\"\']|dz-home-v2-shop-mode|function\s+renderHomePicks\s*\(|function\s+renderShopStats\s*\(')
violations=[]
for path in (ROOT/'webapp').rglob('*'):
    if not path.is_file(): continue
    try: source=path.read_text(encoding='utf-8')
    except (UnicodeDecodeError,OSError): continue
    m=residue.search(source)
    if m: violations.append(f'{path.relative_to(ROOT)}::{m.group(0)}')
if violations:
    print('UI18E_FAIL::legacy-residue'); print('\n'.join(violations[:50])); raise SystemExit(1)
print('UI18E_PASS::legacy-residue')
run('git-diff-check',['git','diff','--check'])
paths=['scripts/ui18e_retire_legacy_home_patch.py','webapp/index.html','webapp/css/dz-home-v2.css','webapp/css/nevo-native-home-search.css','webapp/js/dz-home-v2.js','webapp/js/dz-stores-routing.js','webapp/js/marketplace-app.js','tests/unit/ui17-home-v2-contract.test.js','tests/unit/ui18c-stores-routing.test.js']
for rel in paths:
    data=(ROOT/rel).read_bytes(); encoded=base64.b64encode(data).decode('ascii'); chunks=[encoded[i:i+18000] for i in range(0,len(encoded),18000)] or ['']; digest=hashlib.sha256(data).hexdigest(); print(f'UI18E_META::{rel}::{len(data)}::{digest}::{len(chunks)}'); total=len(chunks)
    for index,chunk in enumerate(chunks,1): print(f'UI18E_BLOB::{rel}::{index:03d}/{total:03d}::{chunk}')
print('UI18E_GATE_OK')
