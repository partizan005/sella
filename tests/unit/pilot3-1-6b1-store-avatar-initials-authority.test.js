'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

function identityRuntime() {
  const code = source('webapp/js/dz-seller-identity.js');
  const sandbox = {
    URL,
    window: {
      location: { origin: 'https://example.test' },
      safeHttpsUrl(value) {
        const raw = String(value || '');
        return raw.startsWith('https://') ? raw : '';
      },
      DZ_ICONS: {
        create() {
          return { setAttribute() {} };
        }
      }
    },
    document: {}
  };
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  return sandbox.window;
}

test('PILOT-3.1.6B.1 centralizes canonical store initials semantics', () => {
  const runtime = identityRuntime();
  const initials = runtime.DZ_STORE_INITIALS;

  assert.equal(typeof initials, 'function');
  assert.equal(initials('Leroi Men'), 'LM');
  assert.equal(initials('Gencore'), 'G');
  assert.equal(initials('My magazine'), 'MM');
  assert.equal(initials('WindRose'), 'WR');
  assert.equal(initials('foo-bar'), 'FB');
  assert.equal(initials('foo_bar'), 'FB');
  assert.equal(initials('foo.bar'), 'FB');
  assert.equal(initials(''), 'DZ');
  assert.equal(runtime.DZ_SELLER_IDENTITY.initials, initials);
});

test('PILOT-3.1.6B.1 Store list and Storefront consume one initials authority', () => {
  const stores = source('webapp/js/dz-stores-index.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(stores, /rootRef\.DZ_STORE_INITIALS\(store\.name\)/);
  assert.match(storefront, /rootRef\.DZ_STORE_INITIALS\(shop\.name\)/);
  assert.doesNotMatch(storefront, /function storeInitials\(value\)/);
  assert.doesNotMatch(stores, /cleanText\(store\.name, 1\)\.toUpperCase\(\) \|\| 'D'[\s\S]*dz-store-card-avatar-fallback[\s\S]*cleanText\(store\.name, 1\)/);
});

test('PILOT-3.1.6B.1 refreshes the store identity cache chain', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const identity = source('webapp/js/dz-seller-identity.js');
  const stores = source('webapp/js/dz-stores-index.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(identity, /const BUILD = 'PILOT3\.1\.6B\.1'/);
  assert.match(stores, /const BUILD = 'PILOT3\.1\.6B\.1'/);
  assert.match(storefront, /const BUILD = 'PILOT3\.1\.6B\.1'/);
  assert.match(index, /dz-seller-identity\.js\?v=PILOT3\.1\.6B\.1/);
  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.1/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.1'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.1'/);
  assert.match(buyer, /dz-stores-index\.js\?v=PILOT3\.1\.6B\.1/);
  assert.match(buyer, /dz-storefront-v2\.js\?v=PILOT3\.1\.6B\.1/);
});
