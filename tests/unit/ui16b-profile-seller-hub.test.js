const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const hubCssPath = path.join(ROOT, 'webapp/css/dz-profile-seller-hub.css');
const hubCss = fs.existsSync(hubCssPath) ? fs.readFileSync(hubCssPath, 'utf8') : '';
const readinessCss = fs.readFileSync(path.join(ROOT, 'webapp/css/payment-readiness.css'), 'utf8');
const brandRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-brand-runtime.js'), 'utf8');

test('notifications and favorites share one Telegram-style grouped profile card', () => {
  assert.match(brandRuntime, /function ensureProfilePriorityLinks\(/);
  assert.match(brandRuntime, /className = 'dz-profile-priority-links'/);
  assert.match(brandRuntime, /notificationRow\.addEventListener\('click', \(\) => window\.openNotifications\(\)\)/);
  assert.match(brandRuntime, /priority\.appendChild\(notificationRow\)/);
  assert.match(brandRuntime, /priority\.appendChild\(favoriteButton\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-priority-links\s*\{/);
  assert.match(hubCss, /#profilePage \.dz-profile-priority-links > button \+ button[\s\S]*?border-top:/);
});

test('seller entry, tariffs and documents live in one neutral grouped card with a separate section label', () => {
  assert.match(brandRuntime, /function ensureProfileSellerHub\(/);
  assert.match(brandRuntime, /className = 'dz-profile-seller-hub'/);
  assert.match(brandRuntime, /className = 'dz-profile-section-label'/);
  assert.match(brandRuntime, /label\.textContent = 'ПРОДАВЕЦ'/);
  assert.match(brandRuntime, /sellerTitle\.textContent = 'Центр продавца'/);
  assert.match(brandRuntime, /hub\.appendChild\(entry\)/);
  assert.match(brandRuntime, /hub\.appendChild\(tariffs\)/);
  assert.match(brandRuntime, /hub\.appendChild\(documents\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub\s*\{/);
  assert.match(hubCss, /background:\s*var\(--nevo-ref-card\)/);
  assert.doesNotMatch(hubCss, /background:\s*linear-gradient\(/);
  assert.doesNotMatch(hubCss, /content:\s*'ПРОДАВЕЦ'/);
});

test('seller center uses structure rather than promo effects for priority', () => {
  assert.match(hubCss, /#profilePage \.dz-profile-section-label[\s\S]*?font-size:\s*11px/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry > button[\s\S]*?min-height:\s*64px/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry-copy strong[\s\S]*?font-weight:\s*600/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub > \[data-dz-compliance-link\][\s\S]*?background:\s*transparent\s*!important/);
  assert.doesNotMatch(hubCss, /border-radius:\s*50%[\s\S]*?nevo-ref-chevron/);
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
