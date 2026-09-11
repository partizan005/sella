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
        print((result.stdout or '')[-18000:])
        raise SystemExit(result.returncode or 1)
    if not expect_success and result.returncode == 0:
        print(f'UI18E_FAIL::{label}::unexpected-green')
        print((result.stdout or '')[-18000:])
        raise SystemExit(1)
    print(f'UI18E_PASS::{label}::exit={result.returncode}')
    return result

run('red-retirement-contract', ['node', '--test', 'tests/unit/ui18e-legacy-home-retirement.test.js'], expect_success=False)
print('UI18E_RED_CONFIRMED')

patch_path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
patch_source = patch_path.read_text(encoding='utf-8')

# 1) Generic selector suffix so light + dark Home V2 selectors both retire shop mode.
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

# 2) remove_function must consume the async keyword as part of an async function.
old_remove_function = """def remove_function(text, name):
    start, end = function_span(text, name)
    return text[:start] + text[end:]
"""
new_remove_function = """def remove_function(text, name):
    start, end = function_span(text, name)
    async_prefix = 'async '
    async_start = start - len(async_prefix)
    if async_start >= 0 and text[async_start:start] == async_prefix:
        start = async_start
    return text[:start] + text[end:]
"""
if patch_source.count(old_remove_function) != 1:
    raise SystemExit('UI18E_FAIL::remove-function-source')
patch_source = patch_source.replace(old_remove_function, new_remove_function, 1)

# 3) Legacy catalog retry can no longer render into deleted #homePicks.
retry_patch = """text = replace_function(text, 'renderCatalogRetry', r'''function renderCatalogRetry(error) {
    clearCatalogSkeleton();
    console.error('[marketplace] catalog unavailable after retries:', error);
    if (window.NEVO_RUNTIME && typeof window.NEVO_RUNTIME.setStatus === 'function') {
        window.NEVO_RUNTIME.setStatus('Не удалось загрузить каталог');
    }
}''')
"""
strong_guard_marker = '# Strong root-removal guards.\n'
if patch_source.count(strong_guard_marker) != 1:
    raise SystemExit('UI18E_FAIL::retry-marker')
patch_source = patch_source.replace(strong_guard_marker, retry_patch + strong_guard_marker, 1)

# 4) Remove the second embedded legacy shop renderer, while preserving verified data below it.
legacy_shop_retirement = """# Remove the second embedded legacy shop banner renderer. Storefront V2 owns
# shop presentation; verified seller/review data below remains intact.
legacy_shop_start = '''    if (window._currentShop) {
        const shop = window._currentShop;
        const shopKicker = document.getElementById('shopKicker');
'''
legacy_shop_end = '    // Verified rating summaries are served by the backend; the browser never reads reviews directly.\\n'
start = text.find(legacy_shop_start)
end = text.find(legacy_shop_end, start)
if start < 0 or end < 0:
    raise RuntimeError('second legacy embedded shop banner block markers missing')
text = text[:start] + text[end:]
"""
review_marker = '# Review summaries remain, but legacy shop statistics rendering does not.\n'
if patch_source.count(review_marker) != 1:
    raise SystemExit('UI18E_FAIL::legacy-shop-marker')
patch_source = patch_source.replace(review_marker, legacy_shop_retirement + review_marker, 1)

# TEMP-only richer guard; restored before final patch helper is emitted.
guard_old = """    if retired in text:
        raise RuntimeError(f'marketplace-app still contains retired Home symbol: {retired}')"""
guard_debug = """    if retired in text:
        at = text.find(retired)
        context = text[max(0, at - 220):at + 360]
        raise RuntimeError(f'marketplace-app still contains retired Home symbol: {retired}; context={context!r}')"""
if patch_source.count(guard_old) != 1:
    raise SystemExit('UI18E_FAIL::guard-marker')
patch_source = patch_source.replace(guard_old, guard_debug, 1)
patch_path.write_text(patch_source, encoding='utf-8')
print('UI18E_PASS::patch-script-repairs+debug')

run('apply-surgical-patch', [sys.executable, 'scripts/ui18e_retire_legacy_home_patch.py'])

# Remove TEMP diagnostics from the deterministic patch helper before export.
final_patch_source = patch_path.read_text(encoding='utf-8')
if final_patch_source.count(guard_debug) != 1:
    raise SystemExit('UI18E_FAIL::guard-restore')
patch_path.write_text(final_patch_source.replace(guard_debug, guard_old, 1), encoding='utf-8')
print('UI18E_PASS::patch-script-finalized')

# VERIFY: syntax gate.
for rel in [
    'webapp/js/marketplace-app.js',
    'webapp/js/dz-home-v2.js',
    'webapp/js/dz-stores-routing.js',
    'webapp/js/dz-storefront-v2.js',
    'webapp/js/dz-storefront-pdp-return.js',
    'webapp/js/frontend-composition.js',
]:
    run(f'node-check:{rel}', ['node', '--check', rel])

# Targeted + full UI18E regression.
ordered_tests = [
    'tests/unit/ui18e-legacy-home-retirement.test.js',
    'tests/unit/ui17-home-v2-contract.test.js',
    'tests/unit/ui18c-stores-routing.test.js',
]
for rel in sorted(glob.glob(str(ROOT / 'tests/unit/ui18e*.test.js'))):
    rel = str(Path(rel).relative_to(ROOT))
    if rel not in ordered_tests:
        ordered_tests.append(rel)
for rel in ordered_tests:
    run(f'node-test:{rel}', ['node', '--test', rel])

# Existing architecture retirement regressions.
for rel in [
    'scripts/stage17_6_frontend_composition_regression_check.py',
    'scripts/stage17_6b_css_layer_retirement_regression_check.py',
    'scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py',
    'scripts/stage17_6b5_v15_buyer_detach_regression_check.py',
    'scripts/stage17_6b6_v15_final_retirement_regression_check.py',
]:
    run(f'architecture:{rel}', [sys.executable, rel])

# Renderable Legacy Home residue gate.
residue = re.compile(
    r'id=[\"\'](?:shopBanner|heroSlider|homeCategories|homePicks|allShopsBtn)[\"\']'
    r'|dz-home-v2-shop-mode'
    r'|function\s+renderHomePicks\s*\('
    r'|function\s+renderShopStats\s*\('
)
violations = []
for path in (ROOT / 'webapp').rglob('*'):
    if not path.is_file():
        continue
    try:
        source = path.read_text(encoding='utf-8')
    except (UnicodeDecodeError, OSError):
        continue
    match = residue.search(source)
    if match:
        violations.append(f'{path.relative_to(ROOT)}::{match.group(0)}')
if violations:
    print('UI18E_FAIL::legacy-residue')
    print('\n'.join(violations[:50]))
    raise SystemExit(1)
print('UI18E_PASS::legacy-residue')
run('git-diff-check', ['git', 'diff', '--check'])

# Export only real Stage files, never temp gate/Vercel config.
paths = [
    'scripts/ui18e_retire_legacy_home_patch.py',
    'webapp/index.html',
    'webapp/css/dz-home-v2.css',
    'webapp/css/nevo-native-home-search.css',
    'webapp/js/dz-home-v2.js',
    'webapp/js/dz-stores-routing.js',
    'webapp/js/marketplace-app.js',
    'tests/unit/ui17-home-v2-contract.test.js',
    'tests/unit/ui18c-stores-routing.test.js',
]
chunk_size = 18000
for rel in paths:
    data = (ROOT / rel).read_bytes()
    encoded = base64.b64encode(data).decode('ascii')
    chunks = [encoded[i:i + chunk_size] for i in range(0, len(encoded), chunk_size)] or ['']
    digest = hashlib.sha256(data).hexdigest()
    print(f'UI18E_META::{rel}::{len(data)}::{digest}::{len(chunks)}')
    total = len(chunks)
    for index, chunk in enumerate(chunks, 1):
        print(f'UI18E_BLOB::{rel}::{index:03d}/{total:03d}::{chunk}')
print('UI18E_GATE_OK')
