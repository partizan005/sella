const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const hubCssPath = path.join(ROOT, 'webapp/css/dz-profile-seller-hub.css');
const hubRuntimePath = path.join(ROOT, 'webapp/js/dz-profile-seller-hub.js');
const hubCss = fs.existsSync(hubCssPath) ? fs.readFileSync(hubCssPath, 'utf8') : '';
const hubRuntime = fs.existsSync(hubRuntimePath) ? fs.readFileSync(hubRuntimePath, 'utf8') : '';
const readinessCss = fs.readFileSync(path.join(ROOT, 'webapp/css/payment-readiness.css'), 'utf8');
const brandRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-brand-runtime.js'), 'utf8');
const notificationProfile = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-buyer-notification-preference.js'), 'utf8');

function getCssRule(css, selector) {
  const start = css.indexOf(selector);
  assert.notEqual(start, -1, `Missing CSS rule: ${selector}`);
  const open = css.indexOf('{', start);
  const close = css.indexOf('}', open);
  assert.notEqual(open, -1, `Missing rule body: ${selector}`);
  assert.notEqual(close, -1, `Unclosed rule body: ${selector}`);
  return css.slice(start, close + 1);
}


test('notifications and favorites share one Telegram-style grouped profile card', () => {
  assert.match(notificationProfile, /function ensureProfilePriorityLinks\(/);
  assert.match(notificationProfile, /className = '[^']*dz-profile-priority-links'/);
  assert.match(notificationProfile, /notificationRow\.addEventListener\('click', \(\) => window\.openNotifications\(\)\)/);
  assert.match(notificationProfile, /priority\.appendChild\(notificationRow\)/);
  assert.match(notificationProfile, /priority\.appendChild\(favoriteButton\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-priority-links\s*\{/);
  assert.match(hubCss, /#profilePage \.dz-profile-priority-links > button \+ button[\s\S]*?border-top:/);
});

test('seller area is a calm Telegram-native grouped surface with a section label outside it', () => {
  assert.match(brandRuntime, /function ensureProfileSellerHub\(/);
  assert.match(notificationProfile, /sellerTitle\.textContent = 'Центр продавца'/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub\s*\{/);
  assert.match(hubCss, /border:\s*\.5px solid var\(--nevo-ref-line\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub::before[\s\S]*?content:\s*'ПРОДАВЕЦ'/);
  assert.doesNotMatch(hubCss, /border[^;]*var\(--nevo-ref-blue\)/);
  assert.doesNotMatch(hubCss, /box-shadow:[^;]*rgba\(10,\s*132,\s*255/);
});

test('seller center option five uses existing verified metrics without a duplicate network request', () => {
  assert.match(hubRuntime, /function ensureSellerSummary\(/);
  assert.match(hubRuntime, /document\.getElementById\('profileSellerProducts'\)/);
  assert.match(hubRuntime, /document\.getElementById\('profileSellerOrders'\)/);
  assert.match(hubRuntime, /window\._currentSellerProfile/);
  assert.match(hubRuntime, /className = 'dz-profile-seller-summary'/);
  assert.match(hubRuntime, /className = 'dz-profile-seller-actions'/);
  assert.doesNotMatch(hubRuntime, /apiJson\(|apiFetch\(|fetch\(/);
  assert.doesNotMatch(hubRuntime, /12\s*товар|3\s*заказ/);
});

test('seller snapshot keeps products orders and live store status visible in a compact three-part summary', () => {
  assert.match(hubCss, /#profilePage \.dz-profile-seller-summary\s*\{[\s\S]*?grid-template-columns:/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-summary-status/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-status-dot/);
  assert.match(hubRuntime, /Магазин активен/);
  assert.match(hubRuntime, /Требует внимания/);
});

test('tariffs and documents become two secondary actions below the seller snapshot', () => {
  assert.match(hubRuntime, /actions\.appendChild\(tariffs\)/);
  assert.match(hubRuntime, /actions\.appendChild\(documents\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-actions\s*\{[\s\S]*?grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-actions > \[data-dz-compliance-link\]/);
});

test('seller center remains structurally primary without promo styling', () => {
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry > button[\s\S]*?min-height:\s*68px/);
  assert.match(hubCss, /#profilePage \.dz-profile-seller-hub \.nevo-ref-seller-entry-copy strong[\s\S]*?font-weight:\s*600/);
  assert.doesNotMatch(hubCss, /\.nevo-ref-seller-entry-copy strong::before/);
  assert.doesNotMatch(hubCss, /\.nevo-ref-seller-entry > button \.nevo-ref-chevron[\s\S]*?border-radius:\s*50%/);
});

test('support and settings keep their own separate profile card with breathing room', () => {
  assert.match(hubCss, /#profilePage \.nevo-ref-bottom-links\s*\{/);
  assert.match(hubCss, /margin-top:\s*14px/);
  assert.match(hubCss, /border-radius:\s*var\(--nevo-ref-radius\)/);
});

test('orders overview keeps its blue receipt line-icon without a background tile', () => {
  const rule = getCssRule(hubCss, '#profilePage .nevo-ref-orders-overview-head .nevo-ref-inline-icon.is-brown');
  assert.match(rule, /background:\s*transparent\s*!important/);
  assert.match(rule, /color:\s*var\(--nevo-ref-blue\)/);
  assert.match(hubCss, /\.nevo-ref-orders-overview-head \.nevo-ref-inline-icon\.is-brown > svg[\s\S]*?display:\s*none/);
  assert.match(hubCss, /-webkit-mask-image:\s*var\(--dz-icon-profile-receipt-mask\)/);
  assert.doesNotMatch(hubCss, /data:image\/svg\+xml/);
});

test('profile presentation loads the dedicated seller hub stylesheet revision and runtime', () => {
  assert.match(notificationProfile, /function ensureSellerHubAssets\(/);
  assert.match(notificationProfile, /data-dz-profile-seller-hub/);
  assert.match(notificationProfile, /\.\/css\/dz-profile-seller-hub\.css\?v=LAUNCH3C\.0/);
  assert.match(notificationProfile, /data-dz-profile-seller-hub-runtime/);
  assert.match(notificationProfile, /\.\/js\/dz-profile-seller-hub\.js\?v=LAUNCH3C\.0/);
});

test('profile clean icon overrides are cascade-safe against theme tile rules', () => {
  [
    '#profilePage .dz-profile-priority-links .nevo-ref-line-icon.is-blue',
    '#profilePage .dz-profile-priority-links .nevo-ref-line-icon.is-red',
    '#profilePage .dz-profile-seller-hub .nevo-ref-icon-tile.is-blue',
    '#profilePage .dz-profile-seller-actions .nevo-ref-line-icon.is-blue',
    '#profilePage .nevo-ref-bottom-links .nevo-ref-line-icon',
    '#profilePage .nevo-ref-orders-overview-head .nevo-ref-inline-icon.is-brown',
  ].forEach(selector => {
    const rule = getCssRule(hubCss, selector);
    assert.match(rule, /background:\s*transparent\s*!important/);
    assert.match(rule, /box-shadow:\s*none\s*!important/);
  });
});

test('payment readiness remains limited to payment and compliance styling', () => {
  assert.doesNotMatch(readinessCss, /DZ UI-16B/);
  assert.doesNotMatch(readinessCss, /#profilePage \.nevo-ref-seller-entry/);
});
