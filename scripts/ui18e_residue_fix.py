from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
end_marker = "print('UI18E legacy Home source patch completed')"
addition = r'''# Retire the final CSS guards for the deleted embedded shop mode. These owners
# remain live; only the obsolete :not(.dz-home-v2-shop-mode) qualifier disappears.
for rel in ('webapp/css/dz-catalog-hub-v2.css', 'webapp/css/dz-home-v2-interactions.css'):
    owner = read(rel)
    old = '.dz-home-v2-ready:not(.dz-home-v2-shop-mode)'
    if old not in owner:
        raise RuntimeError(f'{rel}: expected legacy shop-mode qualifier missing')
    owner = owner.replace(old, '.dz-home-v2-ready')
    if 'dz-home-v2-shop-mode' in owner:
        raise RuntimeError(f'{rel}: legacy shop-mode residue remains')
    write(rel, owner)

'''
if text.count(end_marker) != 1:
    raise SystemExit('UI18E residue fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, addition + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::legacy-css-residue-fix-staged')
