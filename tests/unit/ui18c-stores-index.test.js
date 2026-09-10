'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const stores = require(path.join(ROOT, 'webapp', 'js', 'dz-stores-index.js'));

const products = [
  { id: 1, category: 'clothes', seller_id: 1, sellers: { id: 1, slug: 'alpha', shop_name: 'Альфа', rating_avg: 4.9, reviews_count: 3, merchandising: { visible: true, featured: false, position: 20 } } },
  { id: 2, category: 'shoes', seller_id: 1, sellers: { id: 1, slug: 'alpha', shop_name: 'Альфа', rating_avg: 4.9, reviews_count: 3, merchandising: { visible: true, featured: false, position: 20 } } },
  { id: 3, category: 'beauty', seller_id: 2, sellers: { id: 2, slug: 'beta', shop_name: 'Бета', rating_avg: 0, reviews_count: 0, merchandising: { visible: true, featured: true, position: 50 } } },
  { id: 4, category: 'perfume', seller_id: 3, sellers: { id: 3, slug: 'hidden', shop_name: 'Скрытый', merchandising: { visible: false, featured: false, position: 1 } } },
  { id: 5, category: 'unknown', seller_id: 4, sellers: { id: 4, slug: 'gamma', shop_name: 'Гамма', merchandising: { visible: true, featured: false, position: 10 } } },
  { id: 6, category: 'accessories', seller_id: 5, sellers: { id: 5, slug: '', shop_name: 'Без slug', merchandising: { visible: true, featured: true, position: 1 } } },
];

const model = stores.deriveStores(products);
assert.deepEqual(model.map(item => item.slug), ['beta', 'gamma', 'alpha']);
assert.equal(model[0].featured, true);
assert.equal(model[0].productCount, 1);
assert.equal(model[0].showRating, false);
assert.deepEqual(model[1].categories, []);
assert.equal(model[2].productCount, 2);
assert.deepEqual(model[2].categories, ['Одежда', 'Обувь']);
assert.equal(model[2].showRating, true);
assert.equal(model[2].rating, 4.9);
assert.equal(model[2].reviewsCount, 3);
assert.equal(model.some(item => item.slug === 'hidden'), false);
assert.equal(model.some(item => item.name === 'Без slug'), false);

const oneProduct = stores.deriveStores([products[2]]);
assert.equal(oneProduct.length, 1);
assert.equal(oneProduct[0].slug, 'beta');

console.log('UI18C Stores Index model contract: PASS');
