'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const source = rel => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('PILOT-4.1 keeps SKU price input compact and readable in dark/light themes', () => {
  const css = source('webapp/css/seller-workspace-products.css');

  assert.match(css, /\.swp-variant-price-wrap \{[\s\S]*grid-template-columns: auto 128px/);
  assert.match(css, /\.swe-price-input \{[\s\S]*width: 128px/);
  assert.match(css, /\.swe-price-input \{[\s\S]*color: var\(--text, #111\) !important/);
  assert.match(css, /-webkit-text-fill-color: var\(--text, #111\) !important/);
  assert.match(css, /caret-color: var\(--accent, #007aff\)/);
  assert.match(css, /\.swe-price-input::placeholder \{[\s\S]*opacity: 1/);
  assert.match(css, /font-variant-numeric: tabular-nums/);
});

test('PILOT-4.1 refreshes the seller runtime/cache owner only', () => {
  const seller = source('webapp/js/seller-workspace-products.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(seller, /const BUILD = 'PILOT4\.1'/);
  assert.match(seller, /seller-workspace-products\.css\?v=' \+ encodeURIComponent\(BUILD\)/);
  assert.match(core, /DZ_SELLER_PRODUCTS_BUILD = 'PILOT4\.1'/);
});
