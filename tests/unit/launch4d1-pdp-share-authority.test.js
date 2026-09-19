'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

test('PDP markup owns exactly one product share trigger', () => {
  const html = source('webapp/index.html');
  const matches = html.match(/id="productShareBtn"/g) || [];
  assert.equal(matches.length, 1);
  assert.match(html, /id="productShareBtn"[^>]*onclick="shareProduct\(\)"/);
});

test('buyer composition no longer loads the legacy share accessibility restorer', () => {
  const composition = source('webapp/js/dz-buyer-experience-composition.js');
  assert.doesNotMatch(composition, /dz-pdp-share-accessibility/);
  assert.doesNotMatch(composition, /dzPdpShareAccessibility/);
});

test('canonical PDP runtime preserves the share trigger during decoration', () => {
  const runtime = source('webapp/js/dz-buyer-product.js');
  assert.doesNotMatch(runtime, /removeStandaloneShare/);
  assert.match(runtime, /const BUILD = 'LAUNCH4D1R1\.0'/);
});

test('canonical buyer product CSS owns share geometry and visibility', () => {
  const css = source('webapp/css/dz-buyer-product.css');
  assert.match(css, /#productPage \.product-media-actions \{/);
  assert.match(css, /#productPage #productShareBtn \{/);
  assert.match(css, /display:grid;/);
  assert.match(css, /width:44px;/);
  assert.match(css, /height:44px;/);
  assert.match(css, /border-radius:999px;/);
  assert.doesNotMatch(css, /#productShareBtn \{\s*display:none !important;/);
});

test('existing product share flow remains wired to one share sheet', () => {
  const app = source('webapp/js/marketplace-app.js');
  const html = source('webapp/index.html');

  assert.match(app, /function shareProduct\(\)/);
  assert.match(app, /openShareSheet\(\)/);
  assert.match(html, /id="shareSheet"/);
  assert.match(html, /Поделиться товаром/);
});

test('LAUNCH-4D.1 cache chain advances without loading a second share owner', () => {
  const html = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');
  const buyerComposition = source('webapp/js/dz-buyer-experience-composition.js');

  assert.match(html, /frontend-composition\.js\?v=LAUNCH4D1R1\.0/);
  assert.match(frontend, /RECON\.10-LAUNCH4D1R1/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'LAUNCH4D1R1\.0'/);
  assert.match(buyerComposition, /const BUILD = 'LAUNCH4D1\.0'/);
});
