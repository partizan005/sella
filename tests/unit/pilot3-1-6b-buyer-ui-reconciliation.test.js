'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B turns appearance selection into a max-radius segmented toggle', () => {
  const css = source('webapp/css/theme-appearance.css');

  assert.match(css, /\.theme-inline-segment \{[\s\S]*border-radius:\s*999px/);
  assert.match(css, /\.theme-inline-option \{[\s\S]*min-height:\s*44px[\s\S]*border-radius:\s*999px/);
  assert.match(css, /\.theme-inline-option\.is-active \{[\s\S]*background:\s*var\(--nv-surface\)/);
});

test('PILOT-3.1.6B keeps canonical cards equal-height across Home Category and Storefront', () => {
  const card = source('webapp/css/dz-product-card.css');
  const home = source('webapp/css/dz-home-v2.css');
  const marketplace = source('webapp/js/marketplace-app.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(card, /\.dz-product-card-body \{[\s\S]*height:\s*134px[\s\S]*flex:\s*0 0 134px/);
  assert.match(home, /\.dz-home-product-rail > \.dz-product-card \{[\s\S]*calc\(50vw - var\(--dz-home-inline\) - 5px\)/);
  assert.match(marketplace, /surface:\s*'catalog'/);
  assert.match(storefront, /surface:\s*'storefront'/);
});

test('PILOT-3.1.6B reconciles Storefront identity actions with buyer neutral UI', () => {
  const js = source('webapp/js/dz-storefront-v2.js');
  const css = source('webapp/css/dz-storefront-v2.css');

  assert.doesNotMatch(js, /function storeInitials\(value\)/);
  assert.match(js, /rootRef\.DZ_STORE_INITIALS\(shop\.name\)/);
  assert.match(css, /\.dz-storefront-v2-logo \{[\s\S]*width:\s*48px[\s\S]*height:\s*48px[\s\S]*border-radius:\s*14px/);
  assert.match(css, /\.dz-storefront-v2-share \{[\s\S]*border-radius:\s*999px[\s\S]*background:\s*var\(--nv-surface-strong\)/);
  assert.match(css, /\.dz-store-follow \{[\s\S]*border-radius:\s*999px/);
  assert.match(css, /\.dz-store-follow\.is-subscribed \{[\s\S]*background:\s*var\(--nv-surface-strong\)/);
});

test('PILOT-3.1.6B uses a real sort icon and a compact selected-value label', () => {
  const icons = source('webapp/js/dz-icons.js');
  const controls = source('webapp/js/dz-product-list-controls.js');

  assert.match(icons, /'arrow-down-up':\s*'plp-sort-mask'/);
  assert.match(controls, /const BUILD = 'PILOT3\.1\.6B'/);
  assert.match(controls, /const sortLabel = String\(settings\.sortLabel \|\| 'Новые'\)/);
  assert.match(controls, /actionButton\(sortLabel, 'arrow-down-up'/);
  assert.doesNotMatch(controls, /Сортировка ·/);
  assert.match(controls, /aria-label', 'Сортировка: ' \+ sortLabel/);
});

test('PILOT-3.1.6B cache chain refreshes every changed visual owner', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');

  assert.match(index, /theme-appearance\.css\?v=PILOT3\.1\.6B/);
  assert.match(index, /dz-icons\.js\?v=PILOT3\.1\.6B/);
  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.4/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.4'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.4'/);
  assert.match(buyer, /dz-home-v2\.css\?v=PILOT3\.1\.6B\.4/);
  assert.match(buyer, /dz-storefront-v2\.css\?v=PILOT3\.1\.6B/);
  assert.match(buyer, /dz-storefront-v2\.js\?v=PILOT3\.1\.6B\.1/);
  assert.match(buyer, /dz-product-card\.css\?v=PILOT3\.1\.6B/);
});
