'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const source = rel => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('PILOT-4.2 unifies seller editor control surfaces', () => {
  const css = source('webapp/css/seller-workspace-products.css');

  assert.match(css, /--sw-control-bg: color-mix\(in srgb, var\(--bg, #f5f6fa\) 58%, var\(--surface, #fff\)\)/);
  assert.match(css, /--sw-control-border: var\(--border, rgba\(34,38,55,.10\)\)/);
  assert.match(css, /\.swp-input,[\s\S]*background: var\(--sw-control-bg/);
  assert.match(css, /\.swe-stock-step \{[\s\S]*background: var\(--sw-control-bg\)/);
  assert.match(css, /\.swe-price-input \{[\s\S]*background: var\(--sw-control-bg\) !important/);
  assert.match(css, /-webkit-text-fill-color: var\(--sw-control-text\) !important/);
});

test('PILOT-4.2 refreshes only seller products runtime cache ownership', () => {
  const seller = source('webapp/js/seller-workspace-products.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(seller, /const BUILD = 'PILOT4\.2'/);
  assert.match(core, /DZ_SELLER_PRODUCTS_BUILD = 'PILOT4\.2'/);
});
