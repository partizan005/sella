const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');
const densityPath = path.join(ROOT, 'webapp/css/dz-product-discovery-density.css');
const densityCss = fs.existsSync(densityPath) ? fs.readFileSync(densityPath, 'utf8') : '';

test('frontend composition loads the product discovery density owner on marketplace', () => {
  assert.match(composition, /const DZ_PRODUCT_DISCOVERY_DENSITY_BUILD = 'UI16A\.0';/);
  assert.match(composition, /function loadDzProductDiscoveryDensity\(\)/);
  assert.match(composition, /\.\/css\/dz-product-discovery-density\.css\?v=/);
  assert.match(composition, /loadDzProductDiscoveryDensity\(\);/);
});

test('all commerce category pages use the compact PLP header and search density', () => {
  assert.match(densityCss, /\.native-catalog-page:not\(\.native-favorites-page\) \.native-catalog-header/);
  assert.match(densityCss, /min-height:\s*82px/);
  assert.match(densityCss, /grid-template-columns:\s*minmax\(0,\s*1fr\)\s*58px/);
  assert.match(densityCss, /\.native-catalog-page:not\(\.native-favorites-page\) \.native-catalog-search\.top-search-bar/);
  assert.match(densityCss, /min-height:\s*44px/);
  assert.match(densityCss, /-webkit-line-clamp:\s*1/);
});

test('favorites keeps one strong empty-state surface by flattening its page header', () => {
  assert.match(densityCss, /\.native-favorites-page \.native-catalog-header/);
  assert.match(densityCss, /border:\s*0/);
  assert.match(densityCss, /background:\s*transparent/);
  assert.match(densityCss, /box-shadow:\s*none/);
});
