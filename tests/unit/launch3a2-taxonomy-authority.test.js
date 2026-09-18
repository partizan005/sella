'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');

function read(relative) {
  return fs.readFileSync(path.join(ROOT, relative), 'utf8');
}

test('buyer composition loads taxonomy before buyer category owners and then composes merchandising authority', () => {
  const composition = read('webapp/js/dz-buyer-experience-composition.js');
  const taxonomy = composition.indexOf('dz-taxonomy-registry.js');
  const home = composition.indexOf('dz-home-v2.js');
  const catalog = composition.indexOf('dz-catalog-hub-v2.js');
  const merchandising = composition.indexOf('dz-taxonomy-merchandising.js');
  assert.ok(taxonomy !== -1, 'taxonomy registry must be loaded');
  assert.ok(taxonomy < home, 'taxonomy registry must load before Home');
  assert.ok(taxonomy < catalog, 'taxonomy registry must load before Catalog');
  assert.ok(merchandising > home, 'merchandising authority composes over approved Home');
  assert.ok(merchandising > catalog, 'merchandising authority composes over approved Catalog');
});

test('taxonomy merchandising uses registry order and keeps zero-product categories off buyer surfaces', () => {
  const source = read('webapp/js/dz-taxonomy-merchandising.js');
  assert.match(source, /DZ_TAXONOMY_REGISTRY/);
  assert.match(source, /items\.length/);
  assert.match(source, /rankHomeCategories\(categories\(\)\)/);
  assert.match(source, /data-catalog-category/);
  assert.match(source, /category\.image_url/);
  assert.match(source, /category\.summary/);
});

test('seller bridge uses trusted seller taxonomy and supports dynamic subcategories', () => {
  const source = read('webapp/js/dz-seller-taxonomy-bridge.js');
  assert.match(source, /\/seller\/taxonomy/);
  assert.match(source, /product_type/);
  assert.match(source, /subcategories/);
  assert.match(source, /nevo:seller-product-editor-open/);
  assert.match(source, /скрыта администратором/);
  assert.match(source, /editorIsExistingProduct/);
  assert.doesNotMatch(source, /clothes.*shoes.*beauty.*accessories.*perfume/);
});

test('category Control Plane supports trusted category and subcategory lifecycle', () => {
  const source = read('webapp/js/dz-category-control-plane.js');
  assert.match(source, /\/control\/categories\/list/);
  assert.match(source, /\/control\/categories\/create/);
  assert.match(source, /\/control\/categories\/save/);
  assert.match(source, /\/control\/categories\/archive/);
  assert.match(source, /\/control\/subcategories\/create/);
  assert.match(source, /\/control\/subcategories\/save/);
  assert.match(source, /\/control\/subcategories\/archive/);
  assert.match(source, /X-Control-Media-Kind/);
  assert.match(source, /\+ Добавить категорию/);
  assert.match(source, /Доступна продавцам/);
  assert.match(source, /Нет доступных товаров/);
});

test('superadmin composition loads category Control Plane with shared taxonomy registry', () => {
  const composition = read('webapp/js/dz-buyer-experience-composition.js');
  assert.match(composition, /dz-category-control-plane\.css\?v=SUPERADMIN2B\.0/);
  assert.match(composition, /dz-category-control-plane\.js\?v=SUPERADMIN2B\.0/);
  assert.match(composition, /dz-taxonomy-registry\.js\?v=SUPERADMIN2B\.0/);
});
