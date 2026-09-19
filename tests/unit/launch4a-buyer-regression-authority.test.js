'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

const PDP_E2E_FILES = [
  'tests/e2e/buyer-trust-conversion.spec.js',
  'tests/e2e/pdp-trust-panel-integrity.spec.js',
  'tests/e2e/product-page-telegram-native.spec.js',
  'tests/e2e/product-page-post-merge-polish.spec.js',
  'tests/e2e/product-color-media.spec.js',
  'tests/e2e/ui10-buyer-modal-lifecycle.spec.js',
  'tests/e2e/ui9-share-sheet-lifecycle.spec.js',
];

test('PDP-focused buyer E2E no longer depends on retired Home picks ownership', () => {
  for (const relativePath of PDP_E2E_FILES) {
    const body = source(relativePath);
    assert.doesNotMatch(body, /#homePicks\s+\.home-pick-card/, relativePath);
    assert.doesNotMatch(body, /\.home-pick-card/, relativePath);
  }
});

test('shared Telegram fixture owns the canonical direct PDP opener', () => {
  const body = source('tests/e2e/telegram-fixture.js');
  assert.match(body, /async function waitForDzBuyerReady\(page\)/);
  assert.match(body, /document\.documentElement\.classList\.contains\('nevo-runtime-ready'\)/);
  assert.match(body, /typeof window\.openProductDirect === 'function'/);
  assert.match(body, /async function openBuyerProductDirect\(page, productId = BUYER_PRODUCT\.id\)/);
  assert.match(body, /openBuyerProductDirect,/);
});

test('buyer journey alone protects the canonical Home -> PDP path and Telegram Back recovery', () => {
  const body = source('tests/e2e/buyer-journey.spec.js');
  assert.match(body, /#dzHomeV2 \.dz-home-primary \.dz-home-product-card/);
  assert.match(body, /Telegram Back returns PDP to the canonical Home owner/);
  assert.match(body, /window\.__DZ_E2E__\.pressBack\(\)/);
});

test('marketplace still owns product return-state capture and restoration', () => {
  const body = source('webapp/js/marketplace-app.js');
  assert.match(body, /function captureProductReturnState\(/);
  assert.match(body, /function restoreProductReturnPosition\(/);
  assert.match(body, /restoreProductReturnPosition\('homePage'\)/);
  assert.match(body, /restoreProductReturnPosition\('searchPage'\)/);
  assert.match(body, /restoreProductReturnPosition\('discountsPage'\)/);
});
