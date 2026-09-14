'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/seller-workspace-runtime.js'), 'utf8');
const css = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/seller-workspace-v2.css'), 'utf8');
const sql = fs.readFileSync(path.resolve(__dirname, '../../sql/20260914_launch1_ozon_fulfillment_bridge.sql'), 'utf8');

test('Ozon seller bridge is scoped to Ozon orders and reuses authoritative order status mutation', () => {
  assert.match(runtime, /delivery_method\s*\|\|\s*['"]['"]\)\.toLowerCase\(\)\s*!==\s*['"]ozon['"]/, 'Ozon bridge must not render for other delivery methods');
  assert.match(runtime, /post\(['"]\/update-order-status['"]/, 'seller handover must reuse the existing trusted order mutation endpoint');
  assert.match(runtime, /\['Передал в Ozon',\s*'🚚 Отправлен'\]/, 'Ozon action must map to the existing shipped state');
  assert.doesNotMatch(runtime, /declared_value\s*:/, 'browser must never submit a declared value authority');
});

test('copy controls are icon-only accessible 44x44 actions', () => {
  assert.match(runtime, /seller-order-copy-button/, 'runtime must render a dedicated copy control');
  assert.match(runtime, /button\.setAttribute\(['"]aria-label['"],\s*ariaLabel\)/, 'copy controls need accessible labels');
  assert.match(runtime, /button\.appendChild\(iconSvg\(['"]copy['"]\)\)/, 'copy action must render only the copy icon');
  assert.doesNotMatch(runtime, /node\(['"]button['"],\s*['"]seller-order-copy-button['"],\s*['"]Скопировать/, 'visible copy text must not be rendered');
  assert.match(css, /\.seller-order-copy-button\s*\{[\s\S]*?min-width:\s*44px;[\s\S]*?min-height:\s*44px;/, 'copy target must be at least 44x44');
});

test('seller bridge copies only order-authoritative Ozon handoff values', () => {
  for (const field of ['buyer_name', 'buyer_phone', 'buyer_address', 'order.total']) {
    assert.ok(runtime.includes(field), `bridge must derive ${field} from seller order payload`);
  }
  assert.match(runtime, /Размер, категорию, тариф, страховку и фото выберите непосредственно в Ozon\./, 'Ozon-owned logistics details must stay in Ozon');
});

test('shipments schema is backend-only and projects outbound Ozon lifecycle atomically', () => {
  assert.match(sql, /create table public\.shipments/i);
  assert.match(sql, /alter table public\.shipments enable row level security/i);
  assert.match(sql, /create policy shipments_deny_all[\s\S]*?using \(false\)[\s\S]*?with check \(false\)/i);
  assert.match(sql, /revoke all on table public\.shipments from anon, authenticated/i);
  assert.match(sql, /where direction = 'outbound'/, 'only one outbound shipment may exist per order');
  assert.match(sql, /new\.total::bigint/, 'declared value must come from authoritative order total');
  assert.match(sql, /btrim\(new\.buyer_phone\)/, 'recipient phone must be snapshotted from the order');
  assert.match(sql, /after update of status on public\.orders/i, 'shipment lifecycle must be in the same DB transaction as order transition');
  assert.match(sql, /new_code = 'shipped'[\s\S]*?'handed_over'/, 'shipped order must project handed-over shipment state');
  assert.match(sql, /new_code = 'done'[\s\S]*?status = 'completed'/, 'completed order must complete shipment');
  assert.match(sql, /new_code = 'cancelled'[\s\S]*?status = 'cancelled'/, 'cancelled order must cancel shipment projection');
});
