'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const read = relative => fs.readFileSync(path.join(ROOT, relative), 'utf8');

const catalogCss = read('webapp/css/dz-catalog-hub-v2.css');
const catalogJs = read('webapp/js/dz-catalog-hub-v2.js');
const densityCss = read('webapp/css/dz-product-discovery-density.css');

assert.match(
    catalogCss,
    /\.dz-home-audience\s*\{[^}]*grid-template-columns:\s*repeat\(3,/s,
    'Home audience rail must use exactly three equal columns after removing Unisex'
);

assert.match(catalogCss, /--dz-ui18b-page:\s*#11161c;/i, 'UI18B dark page token must match canonical buyer background');
assert.match(catalogCss, /--dz-ui18b-surface:\s*#1b222a;/i, 'UI18B dark surface token must match canonical buyer surface');
assert.match(
    catalogCss,
    /\.nv-catalog-hub,[\s\S]*\.native-catalog-page[\s\S]*background:\s*var\(--dz-ui18b-page\)\s*!important;/,
    'Catalog hub and PLP must explicitly defeat the legacy reference background cascade'
);

assert.match(catalogJs, /categoryOrigin/, 'Catalog navigation provenance state is missing');
assert.match(catalogJs, /wrappedGoBack/, 'Catalog-aware Back bridge is missing');
assert.match(catalogJs, /getVisibleCatalogCategoryPage/, 'Catalog-aware Back must inspect the visible PLP before intercepting');
assert.match(catalogJs, /rootRef\.openCatalog\(\)/, 'Catalog-aware Back must return to Catalog Hub');

assert.match(
    densityCss,
    /native-catalog-heading p[\s\S]*?-webkit-line-clamp:\s*2;/,
    'PLP subtitle should allow two lines instead of truncating mid-copy on one line'
);

console.log('UI18B UAT polish contract: PASS');
