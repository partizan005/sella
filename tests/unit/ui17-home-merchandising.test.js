'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const interactionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');
const home = require(runtimePath);
const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
const style = fs.readFileSync(stylePath, 'utf8');
const interactionStyle = fs.readFileSync(interactionStylePath, 'utf8');

test('recommendation and store headings expose the approved merchandising copy', () => {
    assert.deepEqual(home.MERCHANDISING_COPY, {
        recommendationTitle: 'Рекомендуем для тебя',
        recommendationSubtitle: 'Подборка из актуального ассортимента',
        storesTitle: 'Лучшие магазины',
        promoEyebrow: 'Выгодно сейчас',
        promoSubtitle: 'На товары со сниженной ценой'
    });
    assert.doesNotMatch(runtimeSource, /Стоит посмотреть/, 'legacy Home recommendation heading must not render');
    assert.doesNotMatch(runtimeSource, /На основе твоих интересов/, 'Home must not imply personalization its ranking does not provide');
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
    }).brand, 'Atelier', 'a real brand may remain available in the model without becoming a Home card row');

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

test('product cards expose the compact second-reference hierarchy without a brand row', () => {
    [
        'dz-home-product-name',
        'dz-home-product-price',
        'dz-home-product-old-price',
        'dz-home-product-price-discount',
        'dz-home-product-store',
        'dz-home-product-rating'
    ].forEach(className => {
        assert.match(runtimeSource, new RegExp(className), `${className} must be rendered by the Home card`);
        assert.match(style, new RegExp(`\\.${className}(?:[,\\s\\{])`), `${className} must have a scoped visual owner`);
    });

    const productCardSource = runtimeSource.match(/function productCard\(product\)\s*\{[\s\S]*?\n    \}/);
    assert.ok(productCardSource, 'Home product card renderer must remain locally inspectable');
    assert.doesNotMatch(productCardSource[0], /node\('span', 'dz-home-product-brand'/, 'Home must not render a dedicated brand row');
    assert.doesNotMatch(style, /\.dz-home-product-brand/, 'removed Home brand row must not retain a dead visual owner');
    assert.doesNotMatch(productCardSource[0], /media\.appendChild\([^\n]*dz-home-product-(?:price-)?discount/, 'discount must not float over the product image');
    assert.match(productCardSource[0], /dz-home-product-price-meta[\s\S]*dz-home-product-old-price[\s\S]*dz-home-product-price-discount/, 'old price and discount must share the pricing area');
    assert.match(productCardSource[0], /if \(model\.showRating\)/, 'real product rating and reviews remain conditional');
});

test('product card density, image and favorite treatment match the second reference', () => {
    assert.match(style, /--dz-home-card-width:\s*clamp\(104px,\s*29vw,\s*120px\)/, 'responsive width must preserve the current three-card iPhone density');
    assert.match(style, /\.dz-home-product-rail\s*\{[^}]*gap:\s*7px;/, 'compact cards need the reference rail density');
    assert.match(style, /\.dz-home-product-media\s*\{[^}]*aspect-ratio:\s*1\s*\/\s*1;/, 'Home product image must be square');
    assert.match(style, /\.dz-home-product-favorite\s*\{[^}]*width:\s*34px;[^}]*height:\s*34px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'favorite keeps its tap target without a white disc');
    assert.match(interactionStyle, /\.dz-home-product-favorite\.active,[\s\S]*?\.dz-home-product-favorite\.is-active\s*\{[^}]*background:\s*transparent;/, 'later interaction styling must not restore an active favorite disc');
    assert.doesNotMatch(interactionStyle, /\.dz-home-product-favorite(?:\.active|\.is-active)[\s\S]*?\{[^}]*background:\s*var\(--dz-home-red\)/, 'active favorite state may color the glyph but not its tap target');
    const discountRule = style.match(/\.dz-home-product-price-discount\s*\{([^}]*)\}/);
    assert.ok(discountRule, 'pricing area must own a compact discount treatment');
    assert.doesNotMatch(discountRule[1], /position:\s*absolute/, 'pricing discount must not be image-positioned');
});

test('trust icons retain their semantics inside the current neutral tile system', () => {
    assert.deepEqual(home.TRUST_ITEMS.map(({ icon }) => icon), [
        'truck',
        'shield-check',
        'gift',
        'message-circle'
    ]);
    const trustIconRule = interactionStyle.match(/\.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{([^}]*)\}/);
    assert.ok(trustIconRule, 'Home trust icon owner must remain scoped');
    assert.match(trustIconRule[1], /background:\s*#E9EDF1/, 'trust icon background must preserve the current neutral tile');
    ['delivery', 'verified', 'offers', 'support'].forEach((key) => {
        const rule = interactionStyle.match(new RegExp(`\\.dz-home-trust-item\\[data-trust="${key}"\\] \\.dz-home-trust-icon[,\\s\\{]`));
        assert.ok(rule, `${key} keeps an explicit semantic glyph color owner`);
    });
});
