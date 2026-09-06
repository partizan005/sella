const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const readinessCss = fs.readFileSync(path.join(ROOT, 'webapp/css/payment-readiness.css'), 'utf8');
const brandRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-brand-runtime.js'), 'utf8');

test('seller entry, tariffs and documents are moved into one neutral seller hub card', () => {
  assert.match(brandRuntime, /function ensureProfileSellerHub\(/);
  assert.match(brandRuntime, /className = 'dz-profile-seller-hub'/);
  assert.match(brandRuntime, /insertBefore\(hub, buyerLinks\)/);
  assert.match(brandRuntime, /hub\.appendChild\(entry\)/);
  assert.match(brandRuntime, /hub\.appendChild\(tariffs\)/);
  assert.match(brandRuntime, /hub\.appendChild\(documents\)/);
  assert.match(readinessCss, /#profilePage \.dz-profile-seller-hub\s*\{/);
  assert.match(readinessCss, /background:\s*var\(--nevo-ref-card\)/);
});

test('seller hub rows share calm ordinary profile typography and no full-row blue fill', () => {
  assert.match(readinessCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry > button[\s\S]*?background:\s*transparent\s*!important/);
  assert.match(readinessCss, /#profilePage \.dz-profile-seller-hub strong[\s\S]*?font-weight:\s*500/);
  assert.match(readinessCss, /#profilePage \.dz-profile-seller-hub small[\s\S]*?font-weight:\s*400/);
});

test('support and settings keep their own separate profile card with breathing room', () => {
  assert.match(readinessCss, /#profilePage \.nevo-ref-bottom-links\s*\{/);
  assert.match(readinessCss, /margin-top:\s*14px/);
  assert.match(readinessCss, /border-radius:\s*var\(--nevo-ref-radius\)/);
});

test('orders overview uses a blue receipt icon instead of the beige package cube', () => {
  assert.match(readinessCss, /\.nevo-ref-orders-overview-head \.nevo-ref-inline-icon\.is-brown/);
  assert.match(readinessCss, /background:\s*rgba\(10,\s*132,\s*255,\s*\.10\)/);
  assert.match(readinessCss, /color:\s*var\(--nevo-ref-blue\)/);
  assert.match(readinessCss, /\.nevo-ref-orders-overview-head \.nevo-ref-inline-icon\.is-brown > svg[\s\S]*?display:\s*none/);
  assert.match(readinessCss, /-webkit-mask-image:\s*url\("data:image\/svg\+xml/);
});
