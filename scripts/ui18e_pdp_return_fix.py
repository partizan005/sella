from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
end_marker = "print('UI18E legacy Home source patch completed')"
addition = r'''# Regression found during UI18E verification: legacy direct-product handlers often
# navigate successfully without returning true. Treat only explicit false as failure,
# matching the bridge wrapper semantics below.
rel = 'webapp/js/dz-storefront-pdp-return.js'
text = read(rel)
text = replace_once(
    text,
    "            if (originalOpenProductDirect) return originalOpenProductDirect.call(rootRef, productId);",
    "            if (originalOpenProductDirect) return originalOpenProductDirect.call(rootRef, productId) !== false;",
    'Storefront PDP direct-product fallback success semantics'
)
write(rel, text)

'''
if text.count(end_marker) != 1:
    raise SystemExit('UI18E PDP-return fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, addition + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::pdp-return-fallback-fix-staged')
