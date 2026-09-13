'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js');
const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-catalog-hub-v2.css');
const compositionPath = path.join(ROOT, 'webapp', 'js', 'frontend-composition.js');
const homePath = path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js');
const trustStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');

assert.equal(fs.existsSync(runtimePath), true, 'UI18B must have a dedicated Catalog Hub V2 runtime');
const catalog = require(runtimePath);

assert.doesNotMatch(runtimeSource, /renderCategoryCounts|wrappedCategoryCounts/, 'Catalog V2 must not depend on the retired legacy Home renderer');
assert.match(runtimeSource, /addEventListener\('dz:catalog-loaded'/, 'Catalog V2 must subscribe to the canonical catalog lifecycle');

assert.deepEqual(
    catalog.CATEGORY_ORDER,
    ['clothes', 'shoes', 'beauty', 'accessories', 'perfume']
);
assert.equal(catalog.CATEGORY_META.beauty.label, 'Косметика');
assert.match(catalog.CATEGORY_META.accessories.image, /ChatGPT%20acces\.png\?v=2$/);
assert.match(catalog.CATEGORY_META.perfume.image, /ChatGPT%20parfem\.png\?v=2$/);

const sample = [
    { id: 1, category: 'clothes', subcategory: ' Брюки ', stock: 1 },
    { id: 2, category: 'clothes', subcategory: 'Брюки', stock: 2 },
    { id: 3, category: 'clothes', subcategory: 'Пальто', stock: 1 },
    { id: 4, category: 'clothes', subcategory: 'Рубашки', stock: 1 },
    { id: 5, category: 'clothes', subcategory: 'Куртки', stock: 1 },
    { id: 6, category: 'clothes', subcategory: 'Джинсы', stock: 1 },
    { id: 7, category: 'shoes', subcategory: '', stock: 1 },
    { id: 8, category: 'perfume', subcategory: 'Женский', stock: 1 },
    { id: 9, category: 'beauty', subcategory: 'Уход', stock: 0 },
    { id: 10, category: 'accessories', subcategory: '', stock: 0, stock_status: 'out_of_stock' }
];

const model = catalog.deriveCatalogModel(sample);
assert.deepEqual(model.map(item => item.key), ['clothes', 'shoes', 'perfume']);

const clothes = model.find(item => item.key === 'clothes');
assert.equal(clothes.count, 6);
assert.deepEqual(clothes.subcategories, ['Брюки', 'Пальто', 'Рубашки', 'Куртки']);
assert.equal(clothes.moreCount, 1);

const shoes = model.find(item => item.key === 'shoes');
assert.equal(shoes.count, 1);
assert.deepEqual(shoes.subcategories, []);
assert.equal(shoes.moreCount, 0);

assert.equal(model.some(item => item.key === 'beauty'), false, 'zero-stock category must be hidden');
assert.equal(model.some(item => item.key === 'accessories'), false, 'out-of-stock category must be hidden');
assert.equal(clothes.subcategories.includes('Худи'), false, 'renderer must never invent a subcategory');

let navigation = null;
catalog.openCatalogSubcategory({
    navigateToCategory(category, options) {
        navigation = { category, options };
    }
}, 'shoes', 'Кроссовки');
assert.deepEqual(navigation, { category: 'shoes', options: { subcategory: 'Кроссовки' } });

assert.equal(fs.existsSync(stylePath), true, 'UI18B must have a dedicated Catalog CSS owner');
const style = fs.readFileSync(stylePath, 'utf8');
assert.match(style, /\.dz-catalog-v2-list\s*\{[^}]*display:\s*grid;/s);
assert.match(style, /\.dz-catalog-v2-card\s*\{[^}]*min-height:\s*116px;/s);
assert.match(style, /\.dz-catalog-v2-media\s*\{[^}]*width:\s*82px;[^}]*height:\s*82px;/s);
assert.match(style, /\.dz-catalog-v2-chip,[\s\S]*?\.dz-catalog-v2-more\s*\{[^}]*min-height:\s*28px;/s);
assert.doesNotMatch(style, /linear-gradient/i, 'Catalog must not introduce editorial gradients');

const composition = fs.readFileSync(compositionPath, 'utf8');
assert.match(composition, /DZ_CATALOG_HUB_V2_BUILD\s*=\s*'UI18B\.2'/);
assert.match(composition, /dz-catalog-hub-v2\.css/);
assert.match(composition, /dz-catalog-hub-v2\.js/);

const home = require(homePath);
assert.deepEqual(home.AUDIENCES, ['men', 'women', 'all']);
assert.equal(home.normalizeAudience('unisex'), 'all');
assert.equal(home.matchesAudience({ category: 'clothes', extra_fields: { audience: 'unisex' } }, 'men'), true);
assert.equal(home.matchesAudience({ category: 'clothes', extra_fields: { audience: 'unisex' } }, 'women'), true);

const trustStyle = fs.readFileSync(trustStylePath, 'utf8');
assert.match(
    trustStyle,
    /\.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*width:\s*52px;[^}]*height:\s*40px;[^}]*border-radius:\s*16px;/s
);

console.log('UI18B Catalog Hub V2 contract: PASS');
