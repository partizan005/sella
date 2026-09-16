'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');

test('reconciliation forwards production loadCatalog completion to Home V2 catalog event', async () => {
  const listeners = new Map();
  const emitted = [];
  const document = {
    readyState: 'loading',
    documentElement: { dataset: {} },
    head: { appendChild() {} },
    write() {},
    createElement() {
      return { addEventListener() {} };
    },
    addEventListener(type, callback) {
      listeners.set(type, callback);
    }
  };
  class CustomEvent {
    constructor(type, init = {}) {
      this.type = type;
      this.detail = init.detail;
    }
  }
  const window = {
    document,
    CustomEvent,
    _currentShop: { id: 'seller-1' },
    dispatchEvent(event) { emitted.push(event); }
  };
  const context = { window, document, CustomEvent, console };
  vm.runInNewContext(source, context, { filename: 'frontend-composition.js' });

  assert.ok(listeners.has('DOMContentLoaded'), 'reconciliation must install the catalog bridge before marketplace boot');

  const products = [{ id: 'p1' }];
  window.loadCatalog = async () => products;
  listeners.get('DOMContentLoaded')();

  const result = await window.loadCatalog({ throwOnError: true });
  assert.equal(result, products, 'bridge must preserve loadCatalog return value');
  assert.equal(emitted.length, 1);
  assert.equal(emitted[0].type, 'dz:catalog-loaded');
  assert.equal(emitted[0].detail.products, products);
  assert.equal(emitted[0].detail.shop, window._currentShop);
  assert.equal(emitted[0].detail.error, null);
});

test('reconciliation preserves production loadCatalog errors and signals Home V2 failure', async () => {
  const listeners = new Map();
  const emitted = [];
  const document = {
    readyState: 'loading',
    documentElement: { dataset: {} },
    head: { appendChild() {} },
    write() {},
    createElement() { return { addEventListener() {} }; },
    addEventListener(type, callback) { listeners.set(type, callback); }
  };
  class CustomEvent {
    constructor(type, init = {}) { this.type = type; this.detail = init.detail; }
  }
  const window = {
    document,
    CustomEvent,
    dispatchEvent(event) { emitted.push(event); }
  };
  vm.runInNewContext(source, { window, document, CustomEvent, console }, { filename: 'frontend-composition.js' });

  const boom = new Error('catalog failed');
  window.loadCatalog = async () => { throw boom; };
  listeners.get('DOMContentLoaded')();

  await assert.rejects(() => window.loadCatalog({ throwOnError: true }), /catalog failed/);
  assert.equal(emitted.length, 1);
  assert.equal(emitted[0].type, 'dz:catalog-loaded');
  assert.equal(Array.isArray(emitted[0].detail.products), true);
  assert.equal(emitted[0].detail.products.length, 0);
  assert.equal(emitted[0].detail.error, boom);
});
