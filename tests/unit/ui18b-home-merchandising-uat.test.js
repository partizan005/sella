'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const home = require(path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js'));
const catalog = require(path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js'));
const homeCss = fs.readFileSync(path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css'), 'utf8');

function product(id, category, audience, sellerId) {
    return {
        id,
        category,
        stock: 2,
        price: 1000 + id,
        previous_price: id % 2 ? 1400 + id : null,
        created_at: `2026-09-${String(20 - id).padStart(2, '0')}T10:00:00Z`,
        extra_fields: { audience },
        sellers: { id: sellerId, slug: `shop-${sellerId}`, shop_name: `Shop ${sellerId}` }
    };
}

const products = [
    product(1, 'clothes', 'men', 1),
    product(2, 'shoes', 'men', 2),
    product(3, 'accessories', 'unisex', 3),
    product(4, 'perfume', 'men', 4),
    product(5, 'beauty', 'men', 5),
    product(6, 'clothes', 'unisex', 6),
    product(7, 'shoes', 'men', 7),
    product(8, 'accessories', 'men', 8)
];

const model = home.buildHomeModel(products, 'men');
assert.ok(model.categories.length <= 4, 'Home must expose at most four popular categories');
assert.ok(model.primary.length <= 3, 'Recommended for you must expose at most three products');

let navigation = null;
const opened = catalog.openCatalogCategory({
    navigateToCategory(category, options) {
        navigation = { category, options };
    }
}, 'shoes');
assert.equal(opened, true);
assert.deepEqual(navigation, {
    category: 'shoes',
    options: { subcategory: '', presetKey: '', presetLabel: '' }
}, 'Parent category must explicitly clear a previously selected subcategory/preset');

assert.match(homeCss, /\.dz-home-category-rail\s*\{[^}]*grid-template-columns:\s*repeat\(4,\s*minmax\(0,\s*1fr\)\)/s,
    'Popular categories should fit four stable columns in one viewport');
assert.match(homeCss, /\.dz-home-primary\s+\.dz-home-product-rail\s*\{[^}]*grid-template-columns:\s*repeat\(3,\s*minmax\(0,\s*1fr\)\)/s,
    'Recommended rail should render as three equal columns without a fourth-card peek');
assert.doesNotMatch(homeCss, /\.dz-home-section-head h2\s*\{[^}]*font-weight:\s*900/s,
    'Home section headings must not use the previous heavy 900 weight');

console.log('UI18B Home merchandising UAT contract: PASS');
