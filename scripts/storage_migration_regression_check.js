#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const storageModule = require(path.join(__dirname, '..', 'webapp', 'js', 'storage-migrations.js'));

class MemoryStorage {
    constructor(initial = {}) {
        this.values = new Map(Object.entries(initial).map(([key, value]) => [key, String(value)]));
    }
    getItem(key) {
        return this.values.has(key) ? this.values.get(key) : null;
    }
    setItem(key, value) {
        this.values.set(key, String(value));
    }
    removeItem(key) {
        this.values.delete(key);
    }
}

const legacyOrder = {
    id: 'NV-OLD',
    createdAt: '2026-07-01T10:00:00Z',
    items: [{ name: 'Старый товар', qty: 1, price: 1000 }],
    total: 1000,
    status: 'Принят',
    name: 'Иван',
    phone: '+79990000000',
    address: 'Секретный адрес'
};

const storage = new MemoryStorage({
    [storageModule.KEYS.orderHistory]: JSON.stringify([legacyOrder]),
    [storageModule.KEYS.cart]: JSON.stringify({ invalid: true }),
    [storageModule.KEYS.favorites]: JSON.stringify(['44', '44', 45, '']),
    [storageModule.KEYS.seenNotifications]: '{broken-json',
    [storageModule.KEYS.filters]: JSON.stringify([]),
    [storageModule.KEYS.pendingCheckout]: JSON.stringify({ id: '', signature: '', createdAt: 0 })
});

const first = storageModule.runMigrations(storage);
assert.equal(first.ok, true);
assert.equal(storage.getItem(storageModule.STORAGE_SCHEMA_KEY), String(storageModule.STORAGE_SCHEMA_VERSION));

const migratedOrders = JSON.parse(storage.getItem(storageModule.KEYS.orderHistory));
assert.equal(migratedOrders.length, 1);
assert.equal(Array.isArray(migratedOrders[0].subOrders), true);
assert.equal(migratedOrders[0].subOrders.length, 1);
assert.equal(migratedOrders[0].subOrders[0].status, '📦 В сборке');
assert.equal(migratedOrders[0].subOrders[0].items[0].name, 'Старый товар');

assert.deepEqual(JSON.parse(storage.getItem(storageModule.KEYS.cart)), []);
assert.deepEqual(JSON.parse(storage.getItem(storageModule.KEYS.favorites)), ['44', '45']);
assert.deepEqual(JSON.parse(storage.getItem(storageModule.KEYS.seenNotifications)), []);
assert.deepEqual(JSON.parse(storage.getItem(storageModule.KEYS.filters)), { sortBy: 'newest' });
assert.equal(storage.getItem(storageModule.KEYS.pendingCheckout), null);
assert.ok(storage.getItem(storageModule.STORAGE_BACKUP_PREFIX + storageModule.KEYS.seenNotifications));
assert.equal(storage.getItem(storageModule.STORAGE_BACKUP_PREFIX + storageModule.KEYS.orderHistory), null);
assert.ok(storage.getItem(storageModule.STORAGE_BACKUP_PREFIX + storageModule.KEYS.cart));
assert.equal(Object.hasOwn(migratedOrders[0], 'name'), false);
assert.equal(Object.hasOwn(migratedOrders[0], 'phone'), false);
assert.equal(Object.hasOwn(migratedOrders[0], 'address'), false);

const snapshot = Object.fromEntries(storage.values.entries());
const second = storageModule.runMigrations(storage);
assert.equal(second.ok, true);
assert.deepEqual(Object.fromEntries(storage.values.entries()), snapshot, 'Migration must be idempotent');

const malformed = storageModule.normalizeOrderHistoryCollection([
    { id: 'NV-MALFORMED', subOrders: undefined, items: null, status: null }
]);
assert.equal(malformed.length, 1);
assert.equal(Array.isArray(malformed[0].subOrders), true);

console.log('Storage migration regression: PASSED');
