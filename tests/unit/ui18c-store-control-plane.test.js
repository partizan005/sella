'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp/js/dz-store-control-plane.js');
const storesControl = require(runtimePath);
const source = fs.readFileSync(runtimePath, 'utf8');

const normalized = storesControl.normalizeControlStore({
  seller_id: 7,
  shop_name: ' Test Shop ',
  slug: 'test-shop',
  logo: 'https://cdn.test/logo.png',
  product_count: 0,
  merchandising: { is_visible: true, is_featured: false, position: 1000, version: 0 }
});
assert.equal(normalized.sellerId, '7');
assert.equal(normalized.name, 'Test Shop');
assert.equal(normalized.productCount, 0);
assert.equal(normalized.version, 0);

assert.deepEqual(storesControl.buildSavePayload(normalized, {
  isVisible: true,
  isFeatured: true,
  position: 12
}), {
  seller_id: '7',
  is_visible: true,
  is_featured: true,
  position: 12,
  expected_version: 0
});

assert.ok(source.includes("'/control/stores/list'"));
assert.ok(source.includes("'/control/stores/save'"));
assert.equal(source.includes('supabase.table'), false);
assert.equal(source.includes('SUPABASE_KEY'), false);
assert.ok(source.includes('VERSION_CONFLICT'));
assert.ok(source.includes('Магазины'));
assert.ok(source.includes('DOMContentLoaded'), 'control extension waits for the superadmin body shell');

console.log('UI18C Store Control Plane contract: PASS');
