const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');
const brandRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-brand-runtime.js'), 'utf8');
const cssPath = path.join(ROOT, 'webapp/css/dz-profile-seller-hub.css');
const hubCss = fs.existsSync(cssPath) ? fs.readFileSync(cssPath, 'utf8') : '';

test('frontend composition loads the profile seller hub owner', () => {
  assert.match(composition, /const DZ_PROFILE_SELLER_HUB_BUILD = 'UI16B\.0';/);
  assert.match(composition, /function loadDzProfileSellerHub\(\)/);
  assert.match(composition, /\.\/css\/dz-profile-seller-hub\.css\?v=/);
  assert.match(composition, /loadDzProfileSellerHub\(\);/);
});

test('seller entry, tariffs and documents share one profile card', () => {
  assert.match(brandRuntime, /function ensureProfileSellerHub\(/);
  assert.match(brandRuntime, /dz-profile-seller-hub/);
  assert.match(brandRuntime, /profileSellerEntry/);
  assert.match(brandRuntime, /data-dz-compliance-link="tariffs"/);
  assert.match(brandRuntime, /data-dz-compliance-link="documents"/);
  assert.match(brandRuntime, /hub\.appendChild\(entry\)/);
  assert.match(brandRuntime, /hub\.appendChild\(tariffs\)/);
  assert.match(brandRuntime, /hub\.appendChild\(documents\)/);
});

test('seller hub uses calm list typography instead of bold promotional labels', () => {
  assert.match(hubCss, /\.dz-profile-seller-hub/);
  assert.match(hubCss, /font-weight:\s*500/);
  assert.match(hubCss, /font-weight:\s*400/);
  assert.match(hubCss, /background:\s*transparent/);
});
