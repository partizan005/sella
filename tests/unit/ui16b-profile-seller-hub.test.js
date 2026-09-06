const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const hubCssPath = path.join(ROOT, 'webapp/css/dz-profile-seller-hub.css');
const hubCss = fs.existsSync(hubCssPath) ? fs.readFileSync(hubCssPath, 'utf8') : '';
const readinessCss = fs.readFileSync(path.join(ROOT, 'webapp/css/payment-readiness.css'), 'utf8');
const brandRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-brand-runtime.js'), 'utf8');

test('seller entry, tariffs and documents are moved into one neutral seller hub card', () => {
  assert.match(brandRuntime, /function ensureProfileSellerHub\(/);
  assert.match(brandRuntime, /className = 'dz-profile-seller-hub'/);
  assert.match(brandRuntime, /buyerLinks\.parentNode\.insertBefore\(hub, buyerLinks\)/);
  assert.doesNotMatch(brandRuntime, /profilePage\.insertBefore\(hub, buyerLinks\)/);
  assert.match(brandRuntime, /hub\.appendChild\(entry\)/);
  assert.match(brandRuntime, /hub\.appendChild\(tariffs\)/);
  assert.match(brandRuntime, /hub\.appendChild\(documents\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub\s*\{/);
  assert.match(hubCss, /background:\s*var\(--nevo-ref-card\)/);
});

test('seller hub rows share calm ordinary profile typography and no full-row blue fill', () => {
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry > button[\s\S]*?background:/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub small[\s\S]*?font-weight:\s*400/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub > \[data-dz-compliance-link\][\s\S]*?background:\s*transparent\s*!important/);
});

test('seller center entry is visually prioritized without turning secondary actions into promos', () => {
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry > button\s*\{[\s\S]*?min-height:\s*82px/);
  assert.match(hubCss, /background:\s*linear-gradient\(/);
  assert.match(hubCss, /\.nevo-ref-seller-entry-copy strong::before[\s\S]*?content:\s*'ПРОДАВЕЦ'/);
  assert.match(hubCss, /\.nevo-ref-seller-entry-copy strong\s*\{[\s\S]*?font-weight:\s*600/);
  assert.match(hubCss, /\.nevo-ref-seller-entry > button \.nevo-ref-chevron[\s\S]*?border-radius:\s*50%/);
});

test('support and settings keep their own separate profile card with breathing room', () => {
  assert.match(hubCss, /#profilePage \.nevo-ref-bottom-links\s*\{/);
  assert.match(hubCss, /margin-top:\s*14px/);
  assert.match(hubCss, /border-radius:\s*var\(--nevo-ref-radius\)/);
});

test('orders overview uses a blue receipt icon instead of the beige package cube', () => {
  assert.match(hubCss, /\.nevo-ref-orders-overview-head \.nevo-ref-inline-icon\.is-brown/);
  assert.match(hubCss, /background:\s*rgba\(10,\s*132,\s*255,\s*\.10\)/);
  assert.match(hubCss, /color:\s*var\(--nevo-ref-blue\)/);
  assert.match(hubCss, /\.nevo-ref-orders-overview-head \.nevo-ref-inline-icon\.is-brown > svg[\s\S]*?display:\s*none/);
  assert.match(hubCss, /-webkit-mask-image:\s*url\("data:image\/svg\+xml/);
});

test('brand runtime loads the dedicated profile seller hub stylesheet after readiness styles', () => {
  assert.match(brandRuntime, /data-dz-profile-seller-hub/);
  assert.match(brandRuntime, /\.\/css\/dz-profile-seller-hub\.css\?v=UI16B\.1/);
});

test('payment readiness remains limited to payment and compliance styling', () => {
  assert.doesNotMatch(readinessCss, /DZ UI-16B/);
  assert.doesNotMatch(readinessCss, /#profilePage \.nevo-ref-seller-entry/);
});
