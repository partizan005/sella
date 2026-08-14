from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
source = (root / 'scripts/stage16_5_6_apply.py').read_text(encoding='utf-8')
old = """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''    background: var(--dzv-separator);\\n}''',\n    '''    background: color-mix(in srgb, var(--dzv-text) 18%, transparent);\\n}''',\n)"""
new = """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''.swp-editor-sheet .swp-grid > .swp-field:not(:last-child)::after,\\n.swp-editor-sheet .swe-characteristic-row:not(:last-child)::after {\\n    content: '';\\n    position: absolute;\\n    left: 14px;\\n    right: 0;\\n    bottom: 0;\\n    height: .5px;\\n    background: var(--dzv-separator);\\n}''',\n    '''.swp-editor-sheet .swp-grid > .swp-field:not(:last-child)::after,\\n.swp-editor-sheet .swe-characteristic-row:not(:last-child)::after {\\n    content: '';\\n    position: absolute;\\n    left: 14px;\\n    right: 0;\\n    bottom: 0;\\n    height: .5px;\\n    background: color-mix(in srgb, var(--dzv-text) 18%, transparent);\\n}''',\n)"""
if source.count(old) != 1:
    raise SystemExit(f'RUNNER_GUARD expected 1 helper block, found {source.count(old)}')
patched = source.replace(old, new, 1)
temp = root / 'scripts/.stage16_5_6_apply_v2_tmp.py'
temp.write_text(patched, encoding='utf-8')
try:
    subprocess.run([sys.executable, str(temp)], cwd=root, check=True)
finally:
    temp.unlink(missing_ok=True)
print('STAGE16_5_6_RUNNER_OK')
