'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '..', '..');

const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');
const storesCss = fs.readFileSync(path.join(ROOT, 'webapp/css/dz-stores-index.css'), 'utf8');
const routing = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-stores-routing.js'), 'utf8');

assert.ok(composition.includes("const DZ_STORES_INDEX_BUILD = 'UI18C.0'"));
assert.ok(composition.includes("'./css/dz-stores-index.css?v=' + encodeURIComponent(DZ_STORES_INDEX_BUILD)"));
assert.ok(composition.includes("'./js/dz-stores-index.js?v=' + encodeURIComponent(DZ_STORES_INDEX_BUILD)"));
assert.ok(composition.includes("'./js/dz-stores-routing.js?v=' + encodeURIComponent(DZ_STORES_INDEX_BUILD)"));
assert.ok(composition.includes("document.addEventListener('DOMContentLoaded', loadStoresRuntime"), 'Stores runtime installs after marketplace-app has declared its legacy globals');
assert.ok(composition.includes('if (!isMarketplace) return;'));
assert.ok(storesCss.includes('var(--nv-bg'));
assert.ok(storesCss.includes('var(--nv-surface'));
assert.ok(storesCss.includes('min-height: 44px'));
assert.ok(routing.includes("page.id = 'storesPage'"));
assert.ok(routing.includes("rootRef.openAllShops = function () { return open(); };"));
assert.equal(routing.includes('sella-chi.vercel.app'), false);

console.log('UI18C Stores composition contract: PASS');
