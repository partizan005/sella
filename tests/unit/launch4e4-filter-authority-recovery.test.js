'use strict';

// Vercel preview retry marker after the account build-rate-limit cleared.
// Runtime code is intentionally unchanged; this commit only retriggers exact-candidate verification.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

test('LAUNCH-4E.4 restores one late-bound PLP filter runtime owner', () => {
  const runtime = source('webapp/js/dz-plp-filter-runtime.js');
  const composition = source('webapp/js/dz-buyer-experience-composition.js');
  const app = source('webapp/js/marketplace-app.js');

  assert.match(runtime, /const BUILD = 'PILOT3\.1\.3'/);
  assert.match(runtime, /root\.openPlpFilterSheet = openPlpFilterSheet/);
  assert.match(runtime, /root\.openPlpSortSheet = openPlpSortSheet/);
  assert.match(runtime, /root\.applyCategoryFilters = function/);
  assert.match(runtime, /root\.renderCategoryFilters = renderCategoryControls/);
  assert.doesNotMatch(app, /function openPlpFilterSheet\(/);

  assert.match(composition, /loadFilterRecoveryRuntime/);
  assert.match(composition, /typeof window\.loadProducts === 'function'/);
  assert.match(composition, /window\.DZ_PLP_FILTERS/);
  assert.match(composition, /dz-plp-filter-runtime\.js\?v=PILOT3\.1\.3/);
});

test('Home filter button is wired to recovered PLP authority', () => {
  const home = source('webapp/js/dz-home-v2.js');
  const runtime = source('webapp/js/dz-plp-filter-runtime.js');

  assert.match(home, /window\.openPlpFilterSheet/);
  assert.match(home, /source:\s*'home'/);
  assert.match(home, /navigateOnApply:\s*true/);
  assert.match(runtime, /options && options\.source === 'home'/);
  assert.match(runtime, /context\.source === 'home' && context\.navigateOnApply/);
});

test('Recovered sheet uses canonical UI16C schema facets instead of legacy chip-only filters', () => {
  const runtime = source('webapp/js/dz-plp-filter-runtime.js');
  const architecture = source('webapp/js/dz-plp-filter-architecture.js');
  const css = source('webapp/css/dz-plp-filter-architecture.css');

  assert.match(runtime, /filterApi\.getCategorySchema/);
  assert.match(runtime, /filterApi\.getFacetOptions/);
  assert.match(runtime, /filterApi\.getFacetOrder/);
  assert.match(runtime, /appendMultiField/);
  assert.match(runtime, /appendPriceField/);
  assert.match(runtime, /filterApi\.encodePriceRange/);
  assert.match(runtime, /sizes/);
  assert.match(runtime, /colors/);
  assert.match(runtime, /brands/);

  assert.match(architecture, /DZ_TAXONOMY_REGISTRY/);
  assert.match(architecture, /productMatchesVariantSelections/);
  assert.match(css, /\.dz-plp-sheet-overlay/);
  assert.match(css, /\.dz-plp-facet-chip-grid/);
  assert.match(css, /\.dz-plp-price-fields/);
});

test('Storefront category filters keep the same canonical schema authority', () => {
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(storefront, /rootRef\.DZ_PLP_FILTERS/);
  assert.match(storefront, /plpApi\.getCategorySchema\(category\)/);
  assert.match(storefront, /plpApi\.getFacetOptions\(category, state\.products\)/);
  assert.match(storefront, /source:\s*category === 'all' \? 'storefront-shared' : 'canonical-plp'/);
  assert.match(storefront, /filter\.addEventListener\('click', openFilterSheet\)/);
});

test('LAUNCH-4E.4 preserves dynamic taxonomy category compatibility', () => {
  const runtime = source('webapp/js/dz-plp-filter-runtime.js');
  const app = source('webapp/js/marketplace-app.js');

  assert.match(app, /buyerTaxonomyCategory/);
  assert.match(app, /dynamicCategoryPage/);
  assert.match(runtime, /buyerCategoryPageId/);
  assert.match(runtime, /dynamicCategoryPage/);
  assert.match(runtime, /filterApi\.getCategorySchema\(key\)/);
});


test('PILOT-3.1.3 keeps filter and sort separate, exposes applied filters, and adds honest rating sort', () => {
  const runtime = source('webapp/js/dz-plp-filter-runtime.js');
  const architecture = source('webapp/js/dz-plp-filter-architecture.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');
  const css = source('webapp/css/dz-storefront-v2.css');
  const composition = source('webapp/js/dz-buyer-experience-composition.js');

  assert.match(runtime, /Сортировка ·/);
  assert.match(runtime, /\['rating', 'По рейтингу'\]/);
  assert.match(architecture, /SORT_VALUES = new Set\(\['newest', 'price_asc', 'price_desc', 'rating', 'discount'\]\)/);
  assert.match(architecture, /normalized\.sortBy === 'rating'/);

  assert.match(storefront, /filter\.addEventListener\('click', openFilterSheet\)/);
  assert.match(storefront, /sort\.addEventListener\('click', openSortSheet\)/);
  assert.match(storefront, /activeFiltersRail/);
  assert.match(storefront, /removeActiveFilter/);
  assert.match(storefront, /sort === 'rating'/);
  assert.doesNotMatch(storefront, /best[_-]?sell|sales_count|sold_count/i);

  assert.match(css, /PILOT-3\.1\.3 — Baymard-aligned filter\/sort ownership/);
  assert.match(css, /\.dz-storefront-v2-active-filter/);
  assert.match(composition, /dz-storefront-v2\.js\?v=PILOT3\.1\.4/);
  assert.match(composition, /dz-plp-filter-runtime\.js\?v=PILOT3\.1\.3/);
  assert.match(composition, /dz-plp-filter-architecture\.js\?v=PILOT3\.1\.3/);
});


test('PILOT-3.1.4 restores sort controls after every storefront refresh and clarifies single-card/subscription UI', () => {
  const storefront = source('webapp/js/dz-storefront-v2.js');
  const css = source('webapp/css/dz-storefront-v2.css');
  const composition = source('webapp/js/dz-buyer-experience-composition.js');

  assert.match(storefront, /const BUILD = 'PILOT3\.1\.4'/);
  assert.match(storefront, /function replaceResultsToolbar\(page, model\)/);
  assert.ok((storefront.match(/replaceResultsToolbar\(page, model\)/g) || []).length >= 3);
  assert.match(storefront, /stopImmediatePropagation/);
  assert.match(storefront, /closeForeignPlpSheets/);
  assert.match(storefront, /model\.products\.length === 1/);
  assert.match(storefront, /\+ Подписаться/);
  assert.match(storefront, /✓ Подписаны/);
  assert.match(storefront, /Отписаться от магазина/);

  assert.match(css, /PILOT-3\.1\.4 — persistent storefront controls/);
  assert.match(css, /\.dz-storefront-v2-product-flow\.is-single/);
  assert.match(css, /font-size:\s*15\.5px/);
  assert.match(css, /font-size:\s*18\.5px/);
  assert.match(css, /\.dz-storefront-v2-subscribe\.is-subscribed/);
  assert.match(composition, /dz-storefront-v2\.js\?v=PILOT3\.1\.4/);
  assert.match(composition, /dz-storefront-v2\.css\?v=PILOT3\.1\.4/);
});
