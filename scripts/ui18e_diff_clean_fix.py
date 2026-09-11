from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
needle = """if 'renderHomePicks' in text or 'dz-home-v2-shop-mode' in text or 'setShopMode' in text:
    raise RuntimeError('Home V2 runtime still references retired Home')
write(rel, text)
"""
replacement = """if 'renderHomePicks' in text or 'dz-home-v2-shop-mode' in text or 'setShopMode' in text:
    raise RuntimeError('Home V2 runtime still references retired Home')
# Keep generated JS diff-clean without altering non-blank source lines.
text = re.sub(r'(?m)^[ \\t]+$', '', text)
write(rel, text)
"""
if text.count(needle) != 1:
    raise SystemExit('UI18E diff-clean fixer: Home V2 write marker missing')
path.write_text(text.replace(needle, replacement, 1), encoding='utf-8')
print('UI18E_PASS::diff-clean-generator-fix-staged')
