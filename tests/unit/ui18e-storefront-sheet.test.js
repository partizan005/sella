'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.join(__dirname, '../..');
const bridge = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-storefront-pdp-return.js'), 'utf8');

test('storefront delegates filter opening to the canonical DZ PLP sheet', () => {
  assert.match(bridge, /function openCanonicalStorefrontFilterSheet/);
  assert.match(bridge, /canonicalOpenPlpFilterSheet\.call\(rootRef, category, options\)/);
  assert.match(bridge, /openFilterSheet:\s*openCanonicalStorefrontFilterSheet/);
  assert.match(bridge, /openSortSheet:\s*openCanonicalStorefrontFilterSheet/);
  assert.doesNotMatch(bridge, /dzStorefrontFilterOverlay/);
});

test('sort is a first canonical sheet group rather than a second modal', () => {
  assert.match(bridge, /function injectStorefrontSortGroup/);
  assert.match(bridge, /section\.dataset\.storefrontSort\s*=\s*['"]true['"]/);
  assert.match(bridge, /dz-plp-sheet-option/);
  assert.doesNotMatch(bridge, /dzStorefrontSortOverlay/);
});

test('storefront filter application remains local and never invokes catalog loading', () => {
  assert.match(bridge, /function applyStorefrontFilters/);
  assert.match(bridge, /baseController\.setSort/);
  assert.match(bridge, /baseController\.applyFilters/);
  assert.doesNotMatch(bridge, /loadProducts\(/);
});

test('pickup is removed from storefront discovery without changing the shared PLP schema', () => {
  assert.match(bridge, /function removePickupFacet/);
  assert.match(bridge, /key === ['"]pickupCity['"]/);
  assert.match(bridge, /delete next\.pickupCity/);
});
