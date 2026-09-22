'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6 isolates canonical product-card styling from legacy surface classes', () => {
  const card = source('webapp/js/dz-product-card.js');
  const cardCss = source('webapp/css/dz-product-card.css');
  const home = source('webapp/js/dz-home-v2.js');
  const marketplace = source('webapp/js/marketplace-app.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(card, /const BUILD = 'PILOT3\.1\.6B'/);
  assert.match(cardCss, /aspect-ratio:\s*3\s*\/\s*4/);
  assert.match(cardCss, /\.dz-product-card-favorite \{[\s\S]*background:\s*transparent/);
  assert.match(cardCss, /\.dz-product-card-favorite svg \{[\s\S]*width:\s*20px/);

  assert.match(home, /surface:\s*'home'/);
  assert.doesNotMatch(home, /className:\s*'dz-home-product-card'/);
  assert.match(marketplace, /surface:\s*'catalog'/);
  assert.doesNotMatch(marketplace, /className:\s*'product-card nv-catalog-card'/);
  assert.match(storefront, /surface:\s*'storefront'/);
  assert.doesNotMatch(storefront, /className:\s*'dz-storefront-v2-product-card'/);
});

test('PILOT-3.1.6 gives Category and Storefront one controls presentation owner', () => {
  const controls = source('webapp/js/dz-product-list-controls.js');
  const controlsCss = source('webapp/css/dz-plp-filter-architecture.css');
  const runtime = source('webapp/js/dz-plp-filter-runtime.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(controls, /const BUILD = 'PILOT3\.1\.6B'/);
  assert.match(controls, /dz-product-list-actions/);
  assert.match(controls, /dz-product-list-action/);
  assert.match(controls, /dz-product-list-count/);
  assert.match(controls, /dz-product-list-chips/);
  assert.match(controlsCss, /\.dz-product-list-actions/);
  assert.match(controlsCss, /grid-template-columns:\s*minmax\(0, 1fr\) minmax\(0, 1fr\)/);
  assert.match(runtime, /controlsApi\.createActions/);
  assert.match(storefront, /controlsApi\.createActions/);
  assert.doesNotMatch(storefront, /function filterBadge\(/);
  assert.doesNotMatch(storefront, /if \(filter\) filterBadge\(filter\)/);
});

test('PILOT-3.1.6 retires the legacy shop follow owner and localizes audience filters', () => {
  const marketplace = source('webapp/js/marketplace-app.js');
  const frontend = source('webapp/js/frontend-composition.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');
  const storefrontCss = source('webapp/css/dz-storefront-v2.css');
  const filters = source('webapp/js/dz-plp-filter-architecture.js');

  assert.match(frontend, /window\.DZ_CANONICAL_STOREFRONT = BUILD/);
  assert.match(marketplace, /function canonicalStorefrontOwnsShopUi\(\)/);
  assert.match(marketplace, /function hideLegacyShopUi\(\)/);
  assert.match(marketplace, /Legacy fallback only when the canonical Storefront runtime is unavailable/);

  assert.match(storefront, /node\('button', 'dz-store-follow'\)/);
  assert.match(storefront, /findInPage\('\.dz-store-follow'\)/);
  assert.doesNotMatch(storefront, /node\('button', 'dz-storefront-v2-subscribe'\)/);
  assert.match(storefrontCss, /\.dz-store-follow \{[\s\S]*min-height:\s*46px[\s\S]*font-size:\s*17px/);
  assert.match(storefrontCss, /\.dz-store-follow svg \{[\s\S]*width:\s*20px/);

  assert.match(filters, /labelAudience:\s*labelAudience/);
  assert.match(storefront, /plpApi\.labelAudience\(value\)/);
});

test('PILOT-3.1.6 rebalances Home rails instead of shrinking the canonical card', () => {
  const homeCss = source('webapp/css/dz-home-v2.css');

  assert.doesNotMatch(homeCss, /\.dz-home-primary \.dz-home-product-rail \{[\s\S]{0,180}grid-template-columns:\s*repeat\(3/);
  assert.match(homeCss, /\.dz-home-product-rail > \.dz-product-card \{[\s\S]*calc\(50vw - var\(--dz-home-inline\) - 5px\)/);
  assert.match(homeCss, /\.dz-home-section-head h2 \{[\s\S]*font-size:\s*17px[\s\S]*font-weight:\s*650/);
  assert.match(homeCss, /\.dz-home-section-head p \{[\s\S]*font-size:\s*12px[\s\S]*font-weight:\s*450/);
});
