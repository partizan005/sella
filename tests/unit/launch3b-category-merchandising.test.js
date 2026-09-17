'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');

function read(relative) {
  return fs.readFileSync(path.join(ROOT, relative), 'utf8');
}

function loadMerchandising() {
  const source = read('webapp/js/dz-taxonomy-merchandising.js');
  const window = {
    DZ_TAXONOMY_REGISTRY: { getAll() { return []; } },
    addEventListener() {},
    requestAnimationFrame() {},
    setTimeout() {},
    localStorage: { getItem() { return 'all'; } }
  };
  const document = {
    addEventListener() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    documentElement: { dataset: {} }
  };
  vm.runInNewContext(source, { window, document, localStorage: window.localStorage, URL, Map, Set });
  return window.DZ_TAXONOMY_MERCHANDISING;
}

test('featured categories rank first on Home while preserving position order within groups', () => {
  const merchandising = loadMerchandising();
  assert.equal(typeof merchandising.rankHomeCategories, 'function');

  const ranked = merchandising.rankHomeCategories([
    { code: 'clothes', position: 10, is_featured: false },
    { code: 'shoes', position: 20, is_featured: false },
    { code: 'beauty', position: 30, is_featured: false },
    { code: 'accessories', position: 40, is_featured: true },
    { code: 'perfume', position: 50, is_featured: true }
  ]);

  assert.deepEqual(
    Array.from(ranked, (row) => row.code),
    ['accessories', 'perfume', 'clothes', 'shoes', 'beauty']
  );
});

test('Home category ranking is unchanged when no category is featured', () => {
  const merchandising = loadMerchandising();
  const ranked = merchandising.rankHomeCategories([
    { code: 'clothes', position: 10, is_featured: false },
    { code: 'shoes', position: 20, is_featured: false },
    { code: 'beauty', position: 30, is_featured: false }
  ]);
  assert.deepEqual(Array.from(ranked, (row) => row.code), ['clothes', 'shoes', 'beauty']);
});

test('category Control Plane exposes featured Home priority with buyer-facing explanation', () => {
  const source = read('webapp/js/dz-category-control-plane.js');
  assert.match(source, /Приоритет на главной/);
  assert.match(source, /до 4 категорий/);
  assert.doesNotMatch(source, /featured\.row\.hidden\s*=\s*true/);
});

test('featured ranking is scoped to Home and Catalog continues to use taxonomy order', () => {
  const source = read('webapp/js/dz-taxonomy-merchandising.js');
  assert.match(source, /rankHomeCategories\(categories\(\)\)/);
  assert.match(source, /function patchCatalogCategories\(\)[\s\S]*categories\(\)\.forEach/);
});
