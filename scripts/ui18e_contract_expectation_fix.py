from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
marker = """rel = 'tests/unit/ui17-home-v2-contract.test.js'
text = read(rel)
"""
addition = """rel = 'tests/unit/ui17-home-v2-contract.test.js'
text = read(rel)
text = replace_once(
    text,
    \"assert.equal(home.BUILD, 'UI18B.0', 'Home V2 runtime must expose the UI18B build');\",
    \"assert.equal(home.BUILD, 'UI18B.2', 'Home V2 runtime must expose the current UI18B build');\",
    'Home V2 current build contract'
)
"""
if text.count(marker) != 1:
    raise SystemExit('UI18E build-contract fixer: expected test marker once')
path.write_text(text.replace(marker, addition, 1), encoding='utf-8')
print('UI18E_PASS::home-build-contract-fix')
