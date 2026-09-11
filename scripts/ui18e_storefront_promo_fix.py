from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'scripts/ui18e_retire_legacy_home_patch.py'
text = path.read_text(encoding='utf-8')
end_marker = "print('UI18E legacy Home source patch completed')"
addition = r'''# Regression found during verification: promoBlock is valid for exactly four products,
# but productFlow previously inserted it only before index 4 (fifth product). Preserve
# the approved "after first four" placement by appending it after the fourth card when
# the visible assortment has exactly four items.
rel = 'webapp/js/dz-storefront-v2.js'
text = read(rel)
old = """            model.products.forEach(function (product, index) {
                if (promo && index === 4) flow.appendChild(promo);
                flow.appendChild(productCard(product));
            });
            return flow;"""
new = """            model.products.forEach(function (product, index) {
                if (promo && index === 4) flow.appendChild(promo);
                flow.appendChild(productCard(product));
            });
            if (promo && model.products.length === 4) flow.appendChild(promo);
            return flow;"""
text = replace_once(text, old, new, 'Storefront four-product promo placement')
write(rel, text)

'''
if text.count(end_marker) != 1:
    raise SystemExit('UI18E storefront-promo fixer: patch completion marker missing')
path.write_text(text.replace(end_marker, addition + end_marker, 1), encoding='utf-8')
print('UI18E_PASS::storefront-four-product-promo-fix-staged')
