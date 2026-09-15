'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const buyer = require(path.join(ROOT, 'webapp/js/buyer-returns-runtime.js'));
const seller = require(path.join(ROOT, 'webapp/js/seller-workspace-returns.js'));
const marketplace = fs.readFileSync(path.join(ROOT, 'webapp/js/marketplace-app.js'), 'utf8');
const sellerRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/seller-workspace-returns.js'), 'utf8');
const index = fs.readFileSync(path.join(ROOT, 'webapp/index.html'), 'utf8');

test('buyer lifecycle exposes only approved actions and human labels', () => {
  assert.deepEqual(buyer.actionsFor({ status: 'requested', request_type: 'return' }), ['cancel_requested']);
  assert.deepEqual(buyer.actionsFor({ status: 'approved', request_type: 'return' }), ['mark_return_handed_over']);
  assert.deepEqual(buyer.actionsFor({ status: 'exchange_in_transit', request_type: 'exchange' }), ['confirm_exchange_received']);
  assert.deepEqual(buyer.actionsFor({ status: 'received', refund_status: 'seller_marked_refunded' }), ['confirm_refund_received', 'report_refund_problem']);
  assert.equal(buyer.statusLabel({ status: 'requested' }), 'Ожидает продавца');
  assert.notEqual(buyer.statusLabel({ status: 'return_in_transit' }), 'return_in_transit');
});

test('active returns badge excludes terminal requests', () => {
  const requests = [
    { status: 'requested' },
    { status: 'exchange_in_transit' },
    { status: 'completed' },
    { status: 'cancelled' },
    { status: 'rejected' },
  ];
  assert.equal(buyer.activeCount(requests), 2);
  assert.equal(typeof buyer.refreshBadge, 'function');
  assert.match(marketplace, /DZ_BUYER_RETURNS\.refreshBadge\(\)/);
});

test('remaining return quantity counts active and completed units but ignores rejected or cancelled requests', () => {
  const requests = [
    { order_id: 'o1', status: 'requested', items: [{ order_item_index: 0, quantity: 1 }] },
    { order_id: 'o1', status: 'completed', items: [{ order_item_index: 0, quantity: 1 }] },
    { order_id: 'o1', status: 'rejected', items: [{ order_item_index: 0, quantity: 5 }] },
    { order_id: 'o1', status: 'cancelled', items: [{ order_item_index: 0, quantity: 5 }] },
    { order_id: 'o1', status: 'requested', items: [{ order_item_index: 1, quantity: 9 }] },
    { order_id: 'o2', status: 'requested', items: [{ order_item_index: 0, quantity: 9 }] },
  ];
  assert.equal(buyer.remainingReturnQuantity(requests, 'o1', 0, 3), 1);
  assert.equal(buyer.remainingReturnQuantity(requests, 'o1', 0, 2), 0);
});

test('buyer draft keeps one idempotency key across HTTP retries', () => {
  let generated = 0;
  const draft = buyer.createDraft(
    { order: { id: 'o1' }, itemIndex: 0 },
    () => { generated += 1; return '11111111-1111-4111-8111-111111111111'; },
  );
  assert.equal(draft.idempotencyKey, '11111111-1111-4111-8111-111111111111');
  assert.equal(draft.idempotencyKey, '11111111-1111-4111-8111-111111111111');
  assert.equal(generated, 1);
});

test('exchange selector keeps same product in-stock variants and removes source', () => {
  const variants = [
    { product_id: 'p1', size: 'M', color: 'Black', stock: 4 },
    { product_id: 'p1', size: 'L', color: 'Black', stock: 2 },
    { product_id: 'p1', size: 'XL', color: 'Black', stock: 0 },
    { product_id: 'p2', size: 'L', color: 'Black', stock: 9 },
  ];
  assert.deepEqual(
    buyer.exchangeVariants(variants, { product_id: 'p1', size: 'M', color: 'Black' }),
    [{ product_id: 'p1', size: 'L', color: 'Black', stock: 2 }],
  );
});

test('seller lifecycle exposes only approved controls', () => {
  assert.deepEqual(seller.actionsFor({ status: 'requested' }), ['approve', 'reject']);
  assert.deepEqual(seller.actionsFor({ status: 'return_in_transit' }), ['mark_received']);
  assert.deepEqual(seller.actionsFor({ status: 'received', request_type: 'return', refund_status: 'pending' }), ['mark_refunded']);
  assert.deepEqual(seller.actionsFor({ status: 'received', request_type: 'exchange' }), ['mark_exchange_preparing']);
  assert.deepEqual(seller.actionsFor({ status: 'exchange_preparing' }), ['mark_exchange_handed_over']);
  assert.match(sellerRuntime, /Покупатель передал товар/);
  assert.match(sellerRuntime, /Вариант зарезервирован для этого обмена/);
  assert.doesNotMatch(sellerRuntime, /contact_[^'"\n]*encodeURIComponent\(target\)/);
  assert.match(sellerRuntime, /https:\/\/t\.me\/dz_app_bot\?start=seller_contact_/);
});

test('seller hides impossible restock when source SKU no longer exists', () => {
  assert.deepEqual(seller.restockOptionsFor({ source_variant_exists: true }), ['restock', 'non_sellable']);
  assert.deepEqual(seller.restockOptionsFor({ source_variant_exists: false }), ['non_sellable']);
  assert.deepEqual(seller.restockOptionsFor({}), ['restock', 'non_sellable']);
  assert.match(sellerRuntime, /больше не продаётся/);
  assert.match(sellerRuntime, /автоматически вернуть в остаток нельзя/);
});

test('marketplace integration is minimal and scripts are composed before use', () => {
  assert.match(marketplace, /openReturnRequestForOrder/);
  assert.match(marketplace, /window\.DZ_BUYER_RETURNS/);
  assert.match(marketplace, /sellerTelegramId:\s*order\.seller_telegram_id/);
  assert.match(marketplace, /subOrder\s*&&\s*subOrder\.sellerTelegramId/);
  assert.match(index, /\.\/js\/buyer-returns-runtime\.js\?v=/);
  assert.match(index, /\.\/js\/seller-workspace-returns\.js\?v=/);
  assert.doesNotMatch(marketplace, /seller_marked_refunded\s*===\s*['"]Деньги возвращены['"]/);
});
