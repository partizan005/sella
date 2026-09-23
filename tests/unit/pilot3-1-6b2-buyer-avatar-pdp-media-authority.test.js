'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B.2 Stores Index delegates logo and fallback rendering to seller identity authority', () => {
  const stores = source('webapp/js/dz-stores-index.js');
  const identity = source('webapp/js/dz-seller-identity.js');

  assert.match(stores, /const BUILD = 'PILOT3\.1\.6B\.2'/);
  assert.match(stores, /const identity = rootRef && rootRef\.DZ_SELLER_IDENTITY/);
  assert.match(stores, /identity\.render\(avatar, \{/);
  assert.match(stores, /shop_name: store\.name/);
  assert.match(stores, /logo: store\.logo/);
  assert.match(identity, /image\.addEventListener\('error', \(\) => \{/);
  assert.match(identity, /render\(target, Object\.assign\(\{\}, seller \|\| \{\}, \{ logo: '' \}\)\)/);
});

test('PILOT-3.1.6B.2 PDP seller card consumes the same identity authority without local initials duplication', () => {
  const product = source('webapp/js/dz-buyer-product.js');

  assert.match(product, /const BUILD = 'PILOT3\.1\.6B\.3'/);
  assert.doesNotMatch(product, /function initials\(value\)/);
  assert.match(product, /const identity = window\.DZ_SELLER_IDENTITY/);
  assert.match(product, /identity\.render\(icon, \{/);
  assert.match(product, /shop_name: name/);
  assert.match(product, /logo: sellerField\(product, 'logo'\)/);
});

test('PILOT-3.1.6B.2 makes canonical PDP media full bleed without cropping product imagery', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /#productPage \.dz-product-media \{[\s\S]*width:100%;[\s\S]*margin:0;[\s\S]*border-radius:0;/);
  assert.match(css, /#productPage \.dz-product-media-frame img,[\s\S]*#productPage \.dz-product-media-frame video \{[\s\S]*width:100%;[\s\S]*height:100%;[\s\S]*object-fit:contain !important;/);
  assert.match(css, /#productPage \.product-media-actions \{[\s\S]*position:absolute/);
  assert.match(css, /#productPage \.dz-product-media \.photo-dots \{[\s\S]*bottom:14px/);
});

test('PILOT-3.1.6B.2 refreshes Stores and canonical PDP asset cache chain', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.3/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.3'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.2'/);
  assert.match(buyer, /dz-stores-index\.js\?v=PILOT3\.1\.6B\.2/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.3'/);
});
