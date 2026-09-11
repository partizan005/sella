'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.join(__dirname, '../..');
const bridge = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-storefront-pdp-return.js'), 'utf8');
const storefront = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-storefront-v2.js'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/dz-storefront-v2.css'), 'utf8');

test('UI18E direct product open uses the canonical PDP renderer instead of the stale legacy alias', () => {
  assert.match(bridge, /openProductDetail/);
  assert.match(bridge, /_catalog/);
});

test('UI18E keeps share direct and compact', () => {
  assert.match(bridge, /shareStoreDirect/);
  assert.match(bridge, /share-2/);
  assert.doesNotMatch(bridge, /dzStorefrontActionsOverlay/);
});

test('UI18E subscription is secondary and cannot steal title width', () => {
  assert.match(bridge, /placeSubscriptionUnderIdentity/);
  assert.match(bridge, /font-size:\s*13px\s*!important/);
  assert.match(bridge, /font-weight:\s*600\s*!important/);
  assert.match(bridge, /\+ Подписаться/);
  assert.match(bridge, /Подписаны/);
  assert.doesNotMatch(bridge, /\.dz-storefront-v2-subscribe::before/);
  assert.doesNotMatch(bridge, /content:\s*['"]✓['"]/);
});

test('UI18E reuses the real canonical PLP filter sheet instead of cloning its markup', () => {
  assert.match(bridge, /rootRef\.openPlpFilterSheet/);
  assert.match(bridge, /dzPlpFilterBody/);
  assert.match(bridge, /dzPlpFilterApply/);
  assert.doesNotMatch(bridge, /const overlay = node\(['"]div['"], ['"]dz-plp-sheet-overlay is-open['"]\)/);
  assert.doesNotMatch(bridge, /dzStorefrontFilterOverlay/);
});

test('UI18E keeps sorting inside the canonical filter body without a competing sheet header', () => {
  assert.match(bridge, /injectStorefrontSortGroup/);
  assert.match(bridge, /data-storefront-sort/);
  assert.doesNotMatch(bridge, /dzStorefrontSortOverlay/);
});

test('UI18E removes pickup only from storefront discovery and keeps boolean defaults off', () => {
  assert.match(bridge, /removePickupFacet/);
  assert.match(bridge, /delete next\.pickupCity/);
  assert.doesNotMatch(bridge, /dz-plp-sheet-toggle/);
  assert.match(storefront, /onlyDiscount:\s*false/);
  assert.match(storefront, /inStock:\s*false/);
});

test('UI18E preserves the canonical DZ buyer blue', () => {
  assert.match(css, /--dz-storefront-accent:\s*var\(--nv-accent,\s*#1685f8\)/i);
  assert.match(css, /\.dz-storefront-v2-category-chip\.is-active\s*\{[\s\S]*background:\s*var\(--dz-storefront-accent\)/);
});
