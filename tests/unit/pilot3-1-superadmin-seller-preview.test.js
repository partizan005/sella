'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const superadmin = fs.readFileSync('webapp/superadmin.html', 'utf8');
const preview = fs.readFileSync('webapp/js/superadmin-seller-preview.js', 'utf8');
const css = fs.readFileSync('webapp/css/superadmin-control-center-v2.css', 'utf8');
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
  assert.doesNotMatch(preview, /tg\.openLink\(url\.href\)/);
  assert.doesNotMatch(preview, /window\.open\(url\.href/);
});

test('seller preview mobile typography avoids microtext', () => {
  assert.match(css, /PILOT-3\.1\.1 — readable mobile typography/);
  assert.match(css, /\.seller-preview-check strong[\s\S]*?font-size:\s*15px/);
  assert.match(css, /\.seller-preview-check small[\s\S]*?font-size:\s*13px/);
  assert.match(css, /\.seller-preview-fact strong[\s\S]*?font-size:\s*14px/);
  assert.match(css, /\.seller-preview-row small,[\s\S]*?font-size:\s*12\.5px/);
  assert.match(css, /\.seller-preview-button[\s\S]*?font-size:\s*15\.5px/);
});

test('seller preview bundle has no seller mutation endpoints', () => {
  assert.match(preview, /BUILD = 'PILOT3\.1\.1'/);
  assert.match(preview, /DZ_SUPERADMIN_SELLER_PREVIEW_BUILD/);
  assert.match(preview, /Открыть витрину/);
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

test('PILOT-3.1.1 cache markers load the preview bundle', () => {
  assert.match(superadmin, /superadmin-control-center-v2\.css\?v=PILOT3\.1\.1/);
  assert.match(superadmin, /superadmin-seller-preview\.js\?v=PILOT3\.1\.1/);
});
