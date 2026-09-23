const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-4 product card resolves optional exact-SKU price with product fallback', () => {
  const api = require(path.join(ROOT, 'webapp/js/dz-product-card.js'));
  const product = {
    price: 2000,
    variants: [
      { size: 'M', color: 'Black', stock: 3, is_unassigned: false, price_override: null },
      { size: 'L', color: 'Black', stock: 2, is_unassigned: false, price_override: 2500 },
      { size: 'XL', color: 'Black', stock: 0, is_unassigned: false, price_override: 1800 }
    ]
  };
  assert.deepEqual(api.priceSummary(product), { min: 2000, max: 2500, varies: true, count: 2 });
  assert.equal(api.resolvePrice(product, 'M', 'black'), 2000);
  assert.equal(api.resolvePrice(product, 'L', 'Black'), 2500);
});

test('PILOT-4 ignores out-of-stock SKU when deriving buyer from-price if sellable SKUs exist', () => {
  const api = require(path.join(ROOT, 'webapp/js/dz-product-card.js'));
  const product = {
    price: 3000,
    variants: [
      { size: 'M', color: 'White', stock: 0, is_unassigned: false, price_override: 1500 },
      { size: 'L', color: 'White', stock: 2, is_unassigned: false, price_override: 3200 }
    ]
  };
  assert.deepEqual(api.priceSummary(product), { min: 3200, max: 3200, varies: false, count: 1 });
});

test('PILOT-4 wires one price authority through seller, buyer and checkout paths', () => {
  const seller = source('webapp/js/seller-workspace-products.js');
  const card = source('webapp/js/dz-product-card.js');
  const buyer = source('webapp/js/marketplace-app.js');
  const readService = source('bot/fastapi_read_service.py');
  const orderService = source('bot/fastapi_order_mutation_service.py');
  const migration = source('sql/20260923_pilot4_sku_price_authority.sql');

  assert.match(seller, /price_override/);
  assert.match(seller, /Цена варианта/);
  assert.match(card, /function priceSummary\(product\)/);
  assert.match(card, /function resolvePrice\(product, size, color\)/);
  assert.match(buyer, /buyerProductEffectivePrice/);
  assert.match(buyer, /availability\.price/);
  assert.match(readService, /price_override/);
  assert.match(orderService, /raw_price_override/);
  assert.match(migration, /add column if not exists price_override bigint/);
  assert.match(migration, /create or replace function public\.dz_create_checkout_reservation/);
});
