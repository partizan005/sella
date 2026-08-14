from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
source = (root / 'scripts/stage16_5_6_apply.py').read_text(encoding='utf-8')

replacements = [
    (
        """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''    background: var(--dzv-separator);\\n}''',\n    '''    background: color-mix(in srgb, var(--dzv-text) 18%, transparent);\\n}''',\n)""",
        """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''.swp-editor-sheet .swp-grid > .swp-field:not(:last-child)::after,\\n.swp-editor-sheet .swe-characteristic-row:not(:last-child)::after {\\n    content: '';\\n    position: absolute;\\n    left: 14px;\\n    right: 0;\\n    bottom: 0;\\n    height: .5px;\\n    background: var(--dzv-separator);\\n}''',\n    '''.swp-editor-sheet .swp-grid > .swp-field:not(:last-child)::after,\\n.swp-editor-sheet .swe-characteristic-row:not(:last-child)::after {\\n    content: '';\\n    position: absolute;\\n    left: 14px;\\n    right: 0;\\n    bottom: 0;\\n    height: .5px;\\n    background: color-mix(in srgb, var(--dzv-text) 18%, transparent);\\n}''',\n)""",
    ),
    (
        """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''    font-size: 15px !important;\\n    font-weight: 500 !important;\\n}''',\n    '''    font-size: 15px !important;\\n    font-weight: 600 !important;\\n}''',\n)""",
        """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''.swp-editor-sheet .swp-field > span,\\n.swp-editor-sheet .swe-characteristic-row > span {\\n    color: var(--dzv-text) !important;\\n    font-size: 15px !important;\\n    font-weight: 500 !important;\\n}''',\n    '''.swp-editor-sheet .swp-field > span,\\n.swp-editor-sheet .swe-characteristic-row > span {\\n    color: var(--dzv-text) !important;\\n    font-size: 15px !important;\\n    font-weight: 600 !important;\\n}''',\n)""",
    ),
    (
        """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''    font-size: 16px !important;\\n}\\n\\n.swp-editor-sheet .swp-grid .swp-input:focus,''',\n    '''    font-size: 16px !important;\\n    font-weight: 500 !important;\\n}\\n\\n.swp-editor-sheet .swp-grid .swp-input:focus,''',\n)""",
        """replace_once(\n    'webapp/css/stage16-5-2-editor-canonical.css',\n    '''.swp-editor-sheet .swp-grid .swp-input,\\n.swp-editor-sheet .swp-grid .swp-select,\\n.swp-editor-sheet .swe-characteristic-input {\\n    min-height: 44px !important;\\n    padding: 8px 0 !important;\\n    border: 0 !important;\\n    border-radius: 0 !important;\\n    outline: 0 !important;\\n    background: transparent !important;\\n    color: var(--dzv-text) !important;\\n    box-shadow: none !important;\\n    font-size: 16px !important;\\n}''',\n    '''.swp-editor-sheet .swp-grid .swp-input,\\n.swp-editor-sheet .swp-grid .swp-select,\\n.swp-editor-sheet .swe-characteristic-input {\\n    min-height: 44px !important;\\n    padding: 8px 0 !important;\\n    border: 0 !important;\\n    border-radius: 0 !important;\\n    outline: 0 !important;\\n    background: transparent !important;\\n    color: var(--dzv-text) !important;\\n    box-shadow: none !important;\\n    font-size: 16px !important;\\n    font-weight: 500 !important;\\n}''',\n)""",
    ),
]

patched = source
for index, (old, new) in enumerate(replacements, start=1):
    count = patched.count(old)
    if count != 1:
        raise SystemExit(f'RUNNER_GUARD block {index}: expected 1 helper block, found {count}')
    patched = patched.replace(old, new, 1)

temp = root / 'scripts/.stage16_5_6_apply_v5_tmp.py'
temp.write_text(patched, encoding='utf-8')
try:
    subprocess.run([sys.executable, str(temp)], cwd=root, check=True)
    css = root / 'webapp/css/stage16-5-2-editor-canonical.css'
    css.write_text(css.read_text(encoding='utf-8').rstrip() + '\n', encoding='utf-8')
finally:
    temp.unlink(missing_ok=True)
print('STAGE16_5_6_RUNNER_OK')
