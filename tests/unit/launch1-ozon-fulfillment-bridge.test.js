'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const nativeRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/seller-workspace-telegram.js'), 'utf8');
const nativeCss = fs.readFileSync(path.join(ROOT, 'webapp/css/seller-workspace-telegram.css'), 'utf8');
const icons = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-icons.js'), 'utf8');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-core-composition.js'), 'utf8');
const sql = fs.readFileSync(path.join(ROOT, 'sql/20260914_launch1_ozon_fulfillment_bridge.sql'), 'utf8');

test('canonical Telegram-native seller Orders owns the Ozon fulfillment bridge', () => {
  assert.match(nativeRuntime, /const BUILD = 'LAUNCH1R\.0'/);
  assert.match(nativeRuntime, /function isOzonOrder\(order\)/);
  assert.match(nativeRuntime, /deliveryMethod\(order\) === 'ozon'/);
  assert.match(nativeRuntime, /function renderOzonBridge\(order\)/);
  assert.match(nativeRuntime, /'Ozon Доставка'/);
  assert.match(nativeRuntime, /ozonHandover: Object\.freeze\(\{ label: 'Передал в Ozon', status: '🚚 Отправлен'/);
  assert.match(nativeRuntime, /post\('\/update-order-status'/);
  assert.doesNotMatch(nativeRuntime, /declared_value\s*:/, 'browser must never submit shipment declared value authority');
});

test('delivery-specific status options do not offer pickup semantics to Ozon orders', () => {
  assert.match(nativeRuntime, /if \(method === 'pickup'\) options\.push\(STATUS_OPTIONS\.pickup\)/);
  assert.match(nativeRuntime, /else if \(method === 'ozon'\) options\.push\(STATUS_OPTIONS\.ozonHandover\)/);
  assert.match(nativeRuntime, /else options\.push\(STATUS_OPTIONS\.shipped\)/);
  assert.match(nativeRuntime, /statusOptions\(order\)\.forEach/);
});

test('Ozon copy controls use DZ icon authority and accessible 44x44 targets', () => {
  assert.match(nativeRuntime, /const button = el\('button', 'sn-ozon-copy-button'\)/);
  assert.match(nativeRuntime, /button\.setAttribute\('aria-label', ariaLabel\)/);
  assert.match(nativeRuntime, /button\.appendChild\(icon\('copy'\)\)/);
  assert.match(nativeCss, /\.sn-ozon-copy-button\s*\{[\s\S]*?min-width:\s*44px;[\s\S]*?min-height:\s*44px;/);
  assert.match(icons, /^\s*copy:\s*'<rect /m, 'copy icon must live in DZ_ICONS');
});

test('seller handoff values come only from the authoritative seller-order payload', () => {
  for (const field of ['buyer_name', 'buyer_phone', 'buyer_address', 'order && order.total']) {
    assert.ok(nativeRuntime.includes(field), `Ozon bridge must derive ${field} from seller order payload`);
  }
  assert.match(nativeRuntime, /Размер, категорию, тариф, страховку и фото выберите непосредственно в Ozon\./);
});

test('composition cache-busts the reconciled native seller assets', () => {
  assert.match(composition, /const DZ_SELLER_TELEGRAM_BUILD = 'LAUNCH1R\.0'/);
  assert.match(composition, /seller-workspace-telegram\.css\?v=' \+ encodeURIComponent\(DZ_SELLER_TELEGRAM_BUILD\)/);
  assert.match(composition, /seller-workspace-telegram\.js\?v=' \+ encodeURIComponent\(DZ_SELLER_TELEGRAM_BUILD\)/);
});

test('restored LAUNCH-1 SQL preserves backend-only atomic outbound projection', () => {
  assert.match(sql, /Do NOT reapply this SQL to current production/);
  assert.match(sql, /create table public\.shipments/i);
  assert.match(sql, /alter table public\.shipments enable row level security/i);
  assert.match(sql, /create policy shipments_deny_all[\s\S]*?using \(false\)[\s\S]*?with check \(false\)/i);
  assert.match(sql, /revoke all on table public\.shipments from anon, authenticated/i);
  assert.match(sql, /where direction = 'outbound'/);
  assert.match(sql, /new\.total::bigint/);
  assert.match(sql, /btrim\(new\.buyer_phone\)/);
  assert.match(sql, /after update of status on public\.orders/i);
  assert.match(sql, /new_code = 'shipped'[\s\S]*?'handed_over'/);
  assert.match(sql, /new_code = 'done'[\s\S]*?status = 'completed'/);
  assert.match(sql, /new_code = 'cancelled'[\s\S]*?status = 'cancelled'/);
});
