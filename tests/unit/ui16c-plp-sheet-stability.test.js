const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-plp-filter-architecture.js'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/dz-plp-filter-architecture.css'), 'utf8');
let plp;
try {
    plp = require('../../webapp/js/dz-plp-filter-architecture.js');
}
catch (_) {
    plp = null;
}

test('UI16C.3 stability render signature depends on facet availability, not draft selections', () => {
    assert.ok(plp);
    assert.equal(typeof plp.getFacetRenderSignature, 'function');
    const facets = {
        audience: [{ value: 'men', label: 'Мужской' }, { value: 'women', label: 'Женский' }],
        sizes: ['41', '42'],
        colors: ['Белый', 'Чёрный'],
        brands: ['Armani', 'BOSS'],
        priceBands: [{ value: '5000_10000', label: '5 000–10 000 ₽' }],
        seasons: ['Зима'],
        fits: [],
        concentrations: []
    };
    const before = plp.getFacetRenderSignature('shoes', facets);
    facets.draft = { sizes: ['42'], colors: ['Чёрный'], priceBand: 'range:25000:' };
    const after = plp.getFacetRenderSignature('shoes', facets);
    assert.equal(after, before);
});

test('UI16C.3 stability preserves sheet scroll across core draft rerenders', () => {
    assert.match(source, /pendingSheetScrollTop/);
    assert.match(source, /captureSheetScrollTop\(/);
    assert.match(source, /restorePendingSheetScroll\(/);
});

test('UI16C.3 stability does not reorder already ordered facet nodes on every observer pass', () => {
    assert.match(source, /function sameNodeOrder\(/);
    assert.match(source, /if \(!sameNodeOrder\(currentOrder, desiredOrder\)\)/);
});

test('UI16C.3.2 keeps the focused price editor above the keyboard footer', () => {
    assert.match(css, /\.dz-plp-price-group:focus-within\s*\{/);
    assert.match(css, /position:\s*sticky/);
    assert.match(css, /bottom:\s*8px/);
    assert.match(css, /z-index:\s*4/);
});
