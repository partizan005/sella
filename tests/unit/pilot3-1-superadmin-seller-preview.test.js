'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const superadmin = fs.readFileSync('webapp/superadmin.html', 'utf8');
const preview = fs.readFileSync('webapp/js/superadmin-seller-preview.js', 'utf8');
const css = fs.readFileSync('webapp/css/superadmin-control-center-v2.css', 'utf8');
const storefrontCss = fs.readFileSync('webapp/css/dz-storefront-v2.css', 'utf8');
const routing = fs.readFileSync('webapp/js/dz-stores-routing.js', 'utf8');
const composition = fs.readFileSync('webapp/js/dz-buyer-experience-composition.js', 'utf8');
const backend = fs.readFileSync('bot/fastapi_admin_read_service.py', 'utf8');

test('Superadmin uses read-only seller preview instead of seller impersonation', () => {
  assert.match(superadmin, /Просмотр продавца/);
  assert.match(superadmin, /openSellerPreview/);
  assert.doesNotMatch(superadmin, /openSellerAdmin/);
  assert.doesNotMatch(superadmin, /admin\.html\?seller_id=/);
});

test('seller identity copy separates authority from order contact and storefront stays in Telegram WebView', () => {
  assert.match(preview, /Telegram ID владельца/);
  assert.match(preview, /Контакт для заказов/);
  assert.match(preview, /window\.location\.assign\(url\.href\)/);
  assert.match(preview, /seller_preview/);
  assert.doesNotMatch(preview, /tg\.openLink\(url\.href\)/);
  assert.doesNotMatch(preview, /window\.open\(url\.href/);
});

test('Superadmin storefront preview is audience-neutral and returns to the same seller preview', () => {
  assert.match(routing, /superadminPreviewContext/);
  assert.match(routing, /source.*superadmin_preview/);
  assert.match(routing, /previewContext\.active \? 'superadmin' : 'home'/);
  assert.match(routing, /defaultStorefrontView\(previewContext\.active \? '' : storedBuyerAudience\(\)\)/);
  assert.match(routing, /origin === 'superadmin'/);
  assert.match(routing, /returnToSuperadminPreview/);
  assert.match(preview, /restoreRequestedPreview/);
  assert.match(preview, /preview_seller/);
  assert.match(composition, /dz-storefront-v2\.css\?v=PILOT3\.1\.6B/);
  assert.match(composition, /dz-stores-routing\.js\?v=PILOT3\.1\.6B\.5/);
});

test('seller preview mobile typography uses size before blanket bold', () => {
  assert.match(css, /PILOT-3\.1\.2 — balanced hierarchy/);
  assert.match(css, /\.seller-preview-check strong[\s\S]*?font-size:\s*16px;[\s\S]*?font-weight:\s*600/);
  assert.match(css, /\.seller-preview-check small[\s\S]*?font-size:\s*14px;[\s\S]*?font-weight:\s*450/);
  assert.match(css, /\.seller-preview-fact strong[\s\S]*?font-size:\s*15px;[\s\S]*?font-weight:\s*550/);
  assert.match(css, /\.seller-preview-row small,[\s\S]*?font-size:\s*14px;[\s\S]*?font-weight:\s*450/);
  assert.match(css, /\.seller-preview-button[\s\S]*?font-size:\s*16px;[\s\S]*?font-weight:\s*650/);
  assert.match(storefrontCss, /PILOT-3\.1\.2 — storefront typography balance/);
  assert.match(storefrontCss, /\.dz-storefront-v2-category-chip[\s\S]*?font-size:\s*15px;[\s\S]*?font-weight:\s*550/);
});

test('seller preview bundle has no seller mutation endpoints', () => {
  assert.match(preview, /BUILD = 'PILOT5\.0'/);
  assert.match(preview, /DZ_SUPERADMIN_SELLER_PREVIEW_BUILD/);
  assert.match(superadmin, /Открыть витрину/);
  assert.doesNotMatch(preview, /\/seller-action/);
  assert.doesNotMatch(preview, /\/update-shop/);
  assert.doesNotMatch(preview, /\/add-product/);
  assert.doesNotMatch(preview, /\/delete-product/);
  assert.doesNotMatch(preview, /\/update-order-status/);
});

test('backend preview payload is capped and strips buyer PII', () => {
  assert.match(backend, /def _seller_preview_payload/);
  assert.match(backend, /safe_products\[:8\]/);
  assert.match(backend, /safe_orders\[:5\]/);
  const previewOrder = backend.slice(
    backend.indexOf('def _preview_order'),
    backend.indexOf('def _preview_sort_key')
  );
  assert.doesNotMatch(previewOrder, /buyer_name|buyer_phone/);
});

test('preview uses canonical Control Plane tokens', () => {
  assert.match(css, /seller-preview-overlay/);
  assert.match(css, /seller-preview-security-note/);
  assert.match(css, /var\(--sa-positive\)/);
  assert.match(css, /var\(--sa-accent\)/);
});

test('PILOT-3.1.2 cache markers load the preview bundle', () => {
  assert.match(superadmin, /superadmin-control-center-v2\.css\?v=PILOT3\.1\.2/);
  assert.match(superadmin, /superadmin-seller-preview\.js\?v=PILOT5\.0/);
});
