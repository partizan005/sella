const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const cssPath = path.join(__dirname, '../../webapp/css/dz-storefront-v2.css');

test('storefront stylesheet defines isolated mobile product-first geometry', () => {
  assert.ok(fs.existsSync(cssPath), 'Storefront V2 stylesheet must exist');
  const css = fs.readFileSync(cssPath, 'utf8');
  assert.match(css, /\.dz-storefront-v2-page\s*\{/);
  assert.match(css, /\.dz-storefront-v2-category-rail[\s\S]*overflow-x:\s*auto/);
  assert.match(css, /\.dz-storefront-v2-product-flow[\s\S]*display:\s*grid/);
  assert.match(css, /\.dz-storefront-v2-product-flow[\s\S]*grid-template-columns:\s*repeat\(2,/);
  assert.match(css, /\.dz-storefront-v2-promo[\s\S]*grid-column:\s*1\s*\/\s*-1/);
  assert.match(css, /min-height:\s*44px/);
  assert.match(css, /var\(--tg-theme-bg-color/);
});

test('storefront stylesheet stays namespaced and does not restyle Home surface globally', () => {
  assert.ok(fs.existsSync(cssPath), 'Storefront V2 stylesheet must exist');
  const css = fs.readFileSync(cssPath, 'utf8');
  assert.doesNotMatch(css, /(^|\n)\s*\.dz-home-v2\s*\{/);
  assert.doesNotMatch(css, /(^|\n)\s*\.home-page\s*\{/);
});
