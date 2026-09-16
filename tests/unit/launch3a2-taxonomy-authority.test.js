'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');

function read(relative) {
  return fs.readFileSync(path.join(ROOT, relative), 'utf8');
}

test('buyer composition loads one taxonomy registry before Home and Catalog owners', () => {
  const composition = read('webapp/js/dz-buyer-experience-composition.js');
  const taxonomy = composition.indexOf('dz-taxonomy-registry.js');
  const home = composition.indexOf('dz-home-v2.js');
  const catalog = composition.indexOf('dz-catalog-hub-v2.js');
  assert.ok(taxonomy !== -1, 'taxonomy registry must be loaded');
  assert.ok(taxonomy < home, 'taxonomy registry must load before Home');
  assert.ok(taxonomy < catalog, 'taxonomy registry must load before Catalog');
});

test('Home and Catalog read taxonomy from the shared registry instead of owning five-category metadata', () => {
  const home = read('webapp/js/dz-home-v2.js');
  const catalog = read('webapp/js/dz-catalog-hub-v2.js');
  assert.match(home, /DZ_TAXONOMY_REGISTRY/);
  assert.match(catalog, /DZ_TAXONOMY_REGISTRY/);
  assert.doesNotMatch(home, /const CATEGORY_ORDER/);
  assert.doesNotMatch(home, /const CATEGORY_META/);
  assert.doesNotMatch(catalog, /const CATEGORY_ORDER/);
  assert.doesNotMatch(catalog, /const CATEGORY_META/);
  assert.doesNotMatch(catalog, /const CATEGORY_PAGE_IDS/);
});

test('seller category selector is taxonomy-driven while preserving current category-specific product fields', () => {
  const seller = read('webapp/js/seller-workspace-products.js');
  assert.match(seller, /DZ_TAXONOMY_REGISTRY/);
  assert.match(seller, /taxonomyCategoryOptions/);
  assert.doesNotMatch(seller, /\['clothes','Одежда'\],\['shoes','Обувь'\]/);
  assert.match(seller, /const SUBCATEGORIES/);
  assert.match(seller, /const CATEGORY_EXTRAS/);
});

test('marketplace navigation resolves category pages by data-catalog-category rather than a five-code page map', () => {
  const app = read('webapp/js/marketplace-app.js');
  assert.match(app, /data-catalog-category/);
  assert.match(app, /catalogCategoryPageId/);
  assert.doesNotMatch(app, /const pageMap = \{\s*clothes:/);
});

test('Control Plane no longer validates banner categories with a private five-code allowlist', () => {
  const control = read('webapp/js/control-plane-runtime.js');
  assert.doesNotMatch(control, /const KNOWN_CATEGORIES = new Set/);
  assert.match(control, /DZ_TAXONOMY_REGISTRY/);
  assert.match(control, /Категории/);
});
