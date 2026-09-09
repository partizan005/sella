'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const home = require(runtimePath);
const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
const style = fs.readFileSync(stylePath, 'utf8');

test('recommendation and store headings expose the approved merchandising copy', () => {
    assert.deepEqual(home.MERCHANDISING_COPY, {
        recommendationTitle: 'Рекомендуем для тебя',
        recommendationSubtitle: 'На основе твоих интересов',
        storesTitle: 'Лучшие магазины',
        promoEyebrow: 'Выгодно сейчас',
        promoSubtitle: 'На товары со сниженной ценой'
    });
    assert.doesNotMatch(runtimeSource, /Стоит посмотреть/, 'legacy Home recommendation heading must not render');
});

test('eligible category counts use correct Russian product pluralization', () => {
    assert.equal(typeof home.formatProductCount, 'function');
    assert.equal(home.formatProductCount(1), '1 товар');
    assert.equal(home.formatProductCount(2), '2 товара');
    assert.equal(home.formatProductCount(5), '5 товаров');
    assert.equal(home.formatProductCount(11), '11 товаров');
    assert.equal(home.formatProductCount(21), '21 товар');

    const categories = home.deriveCategoryModel([
        { id: 1, category: 'clothes', stock: 1, extra_fields: { audience: 'women' } },
        { id: 2, category: 'clothes', stock: 2, extra_fields: { audience: 'unisex' } },
        { id: 3, category: 'clothes', stock: 0, extra_fields: { audience: 'women' } },
        { id: 4, category: 'clothes', stock: 3, extra_fields: { audience: 'women', is_published: false } },
        { id: 5, category: 'shoes', stock: 1, extra_fields: { audience: 'men' } }
    ], 'women');
    assert.deepEqual(categories.map(({ key, count }) => ({ key, count })), [{ key: 'clothes', count: 2 }]);
    assert.match(runtimeSource, /dz-home-category-count/, 'category cards must render their derived eligible count');
});

test('product card model uses only real brand, store and product review fields', () => {
    assert.equal(typeof home.getProductCardModel, 'function');
    assert.deepEqual(home.getProductCardModel({
        id: 10,
        name: 'Шёлковый платок',
        brand: 'Noor',
        price: 4000,
        previous_price: 5000,
        _avgStars: '4.7',
        _reviewCount: 23,
        sellers: { shop_name: 'Noor Store', rating_avg: 5, reviews_count: 500 }
    }), {
        brand: 'Noor',
        title: 'Шёлковый платок',
        price: 4000,
        previousPrice: 5000,
        discount: 20,
        storeName: 'Noor Store',
        rating: 4.7,
        reviewsCount: 23,
        showRating: true
    });

    assert.deepEqual(home.getProductCardModel({
        id: 11,
        name: 'Кардиган',
        price: 2700,
        extra_fields: { brand: 'Atelier' },
        sellers: { shop_name: 'Atelier Shop' }
    }).brand, 'Atelier', 'an existing extra-field brand may be presented');

    const missing = home.getProductCardModel({
        id: 12,
        name: 'Без бренда',
        price: 1900,
        sellers: { shop_name: 'Честный магазин', rating_avg: 4.9, reviews_count: 80 }
    });
    assert.equal(missing.brand, '', 'missing brand must remain omitted');
    assert.equal(missing.showRating, false, 'seller rating must not masquerade as missing product reviews');
    assert.equal(missing.reviewsCount, 0, 'missing product review count must remain omitted');
});

test('store ordering justifies the Best Stores heading deterministically', () => {
    const product = (id, seller, audience = 'women') => ({
        id,
        category: 'clothes',
        stock: 1,
        extra_fields: { audience },
        seller_id: seller.id,
        sellers: seller
    });
    const sellers = {
        audienceLow: { id: 1, slug: 'audience-low', shop_name: 'Audience Low', rating_avg: 4, reviews_count: 1 },
        otherHigh: { id: 2, slug: 'other-high', shop_name: 'Other High', rating_avg: 5, reviews_count: 50 },
        ratedHigh: { id: 3, slug: 'rated-high', shop_name: 'Rated High', rating_avg: 4.9, reviews_count: 2 },
        more: { id: 4, slug: 'more-products', shop_name: 'More Products', rating_avg: 4.8, reviews_count: 2 },
        alpha: { id: 5, slug: 'alpha', shop_name: 'Alpha', rating_avg: 4.8, reviews_count: 2 },
        beta: { id: 6, slug: 'beta', shop_name: 'Beta', rating_avg: 4.8, reviews_count: 2 },
        noRating: { id: 7, slug: 'no-rating', shop_name: 'No Rating', rating_avg: 0, reviews_count: 0 }
    };
    const ranked = home.deriveStoreModel([
        product(1, sellers.audienceLow),
        product(2, sellers.otherHigh, 'men'),
        product(3, sellers.ratedHigh),
        product(4, sellers.more),
        product(5, sellers.more),
        product(6, sellers.alpha),
        product(7, sellers.beta),
        product(8, sellers.noRating),
        product(9, sellers.noRating),
        product(10, sellers.noRating)
    ], 'women');
    assert.deepEqual(ranked.map(store => store.slug), [
        'rated-high',
        'more-products',
        'alpha',
        'beta',
        'audience-low',
        'no-rating',
        'other-high'
    ]);
});

test('promo remains data-derived and owns the reference gift and percent treatment', () => {
    const promo = home.derivePromoModel([
        { id: 20, category: 'clothes', stock: 1, price: 4000, previous_price: 10000 },
        { id: 21, category: 'shoes', stock: 1, price: 7500, previous_price: 10000 }
    ], 'all');
    assert.equal(promo.title, 'Скидки до 60%');
    assert.equal(promo.maxDiscount, 60);
    assert.match(runtimeSource, /icon\('gift'\)/, 'promo must use the local gift glyph');
    assert.match(runtimeSource, /dz-home-promo-percent/, 'promo must render a decorative percent owner');
    assert.match(style, /\.dz-home-promo-percent\s*\{/, 'promo percent decoration must have scoped Home styling');
    assert.match(style, /body\.theme-dark-premium \.dz-home-promo\s*\{/, 'promo must provide an explicit restrained dark treatment');
});

test('product cards expose every reference merchandising slot', () => {
    [
        'dz-home-product-brand',
        'dz-home-product-name',
        'dz-home-product-price',
        'dz-home-product-old-price',
        'dz-home-product-store',
        'dz-home-product-rating'
    ].forEach(className => {
        assert.match(runtimeSource, new RegExp(className), `${className} must be rendered by the Home card`);
        assert.match(style, new RegExp(`\\.${className}(?:[,\\s\\{])`), `${className} must have a scoped visual owner`);
    });
});
