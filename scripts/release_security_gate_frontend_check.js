#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const storageModule = require(path.join(__dirname, '..', 'webapp', 'js', 'storage-migrations.js'));

class MemoryStorage {
    constructor(initial = {}) {
        this.values = new Map(Object.entries(initial).map(([key, value]) => [key, String(value)]));
    }
    getItem(key) { return this.values.has(key) ? this.values.get(key) : null; }
    setItem(key, value) { this.values.set(key, String(value)); }
    removeItem(key) { this.values.delete(key); }
}

const storage = new MemoryStorage({
    [storageModule.KEYS.orderHistory]: JSON.stringify([{
        id: 'NV-PII',
        name: 'Buyer Name',
        phone: '+79990000000',
        address: 'Buyer Address',
        buyer_name: 'Buyer Name',
        buyer_phone: '+79990000000',
        buyer_address: 'Buyer Address',
        items: [{ name: 'Product Name', qty: 1, price: 1000 }],
        status: 'pending'
    }]),
    [storageModule.KEYS.pendingCheckout]: JSON.stringify({
        id: 'checkout-legacy',
        signature: JSON.stringify({ buyer_phone: '+79990000000', delivery_address: 'Buyer Address' }),
        createdAt: Date.now()
    }),
    ['nevo_storage_backup_v2_' + storageModule.KEYS.orderHistory]: 'legacy-sensitive-backup',
    ['nevo_storage_backup_v2_' + storageModule.KEYS.pendingCheckout]: 'legacy-sensitive-backup'
});

const result = storageModule.runMigrations(storage);
assert.equal(result.ok, true);
assert.equal(storageModule.STORAGE_SCHEMA_VERSION, 3);
const history = JSON.parse(storage.getItem(storageModule.KEYS.orderHistory));
assert.equal(history.length, 1);
assert.equal(history[0].subOrders[0].items[0].name, 'Product Name');
for (const key of ['name', 'phone', 'address', 'buyer_name', 'buyer_phone', 'buyer_address']) {
    assert.equal(Object.hasOwn(history[0], key), false, `PII field persisted: ${key}`);
}
assert.equal(storage.getItem(storageModule.KEYS.pendingCheckout), null, 'legacy raw checkout signature must be removed');
assert.equal(storage.getItem('nevo_storage_backup_v2_' + storageModule.KEYS.orderHistory), null);
assert.equal(storage.getItem('nevo_storage_backup_v2_' + storageModule.KEYS.pendingCheckout), null);

console.log('Stage 13.12 frontend privacy regression: PASSED');
