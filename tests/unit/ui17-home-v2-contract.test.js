'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const interactionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');
const compositionPath = path.join(ROOT, 'webapp', 'js', 'frontend-composition.js');
const marketplacePath = path.join(ROOT, 'webapp', 'js', 'marketplace-app.js');
const iconsPath = path.join(ROOT, 'webapp', 'js', 'nevo-icons.js');
const indexPath = path.join(ROOT, 'webapp', 'index.html');

assert.equal(fs.existsSync(runtimePath), true, 'UI17 must have a dedicated dz-home-v2.js runtime');

const home = require(runtimePath);

assert.deepEqual(home.TRUST_ITEMS, [
    { key: 'delivery', icon: 'truck', title: 'Быстрая', subtitle: 'доставка' },
    { key: 'verified', icon: 'shield-check', title: 'Проверенные', subtitle: 'магазины' },
    { key: 'offers', icon: 'gift', title: 'Выгодные', subtitle: 'предложения' },
    { key: 'support', icon: 'message-circle', title: 'Поддержка', subtitle: 'в Telegram' }
], 'Home trust renderer must consume the four approved labels and local glyphs');
assert.deepEqual(home.AUDIENCES, ['men', 'women', 'unisex', 'all'], 'all four approved audience segments remain present');
assert.deepEqual(home.AUDIENCE_LABELS, {
    men: 'Мужчинам', women: 'Женщинам', unisex: 'Унисекс', all: 'Все'
}, 'audience segment labels remain unchanged');
assert.equal(home.BUILD, 'UI17.5C', 'Home V2 runtime must expose the UI17.5C build');

assert.equal(home.normalizeAudience('men'), 'men');
assert.equal(home.normalizeAudience('women'), 'women');
assert.equal(home.normalizeAudience('unisex'), 'unisex');
assert.equal(home.normalizeAudience('all'), 'all');
assert.equal(home.normalizeAudience('unexpected'), 'all');

const men = { id: 1, category: 'clothes', extra_fields: { audience: 'men' }, price: 4000 };
const women = { id: 2, category: 'clothes', extra_fields: { audience: 'women' }, price: 5000 };
const unisex = { id: 3, category: 'clothes', extra_fields: { audience: 'unisex' }, price: 6000 };
const unknown = { id: 4, category: 'clothes', extra_fields: {}, price: 7000 };
const perfumeWomen = { id: 5, category: 'perfume', subcategory: 'Женский', extra_fields: {}, price: 8000 };

assert.equal(home.getProductAudience(men), 'men');
assert.equal(home.getProductAudience(perfumeWomen), 'women', 'legacy perfume audience may use a known safe subcategory');
assert.equal(home.getProductAudience(unknown), '');
assert.equal(home.matchesAudience(men, 'men'), true);
assert.equal(home.matchesAudience(unisex, 'men'), true, 'unisex belongs in the men storefront');
assert.equal(home.matchesAudience(women, 'men'), false);
assert.equal(home.matchesAudience(unknown, 'men'), false, 'unknown audience must not be guessed into men');
assert.equal(home.matchesAudience(unknown, 'all'), true, 'unknown audience remains discoverable in all');
assert.equal(home.matchesAudience(unisex, 'women'), true, 'unisex belongs in the women storefront');
assert.equal(home.matchesAudience(men, 'unisex'), false);
assert.equal(home.matchesAudience(unisex, 'unisex'), true);

const categoryModel = home.deriveCategoryModel([
    men,
    { id: 6, category: 'shoes', extra_fields: { audience: 'men' }, price: 9000 },
    { id: 7, category: 'accessories', extra_fields: {}, price: 3000 }
], 'men');
assert.deepEqual(categoryModel.map(item => item.key), ['clothes', 'shoes'], 'empty/ineligible categories must collapse');

assert.equal(home.discountPercent({ price: 5000, previous_price: 10000 }), 50);
assert.equal(home.discountPercent({ price: 6000, previous_price: 5000 }), 0, 'invalid previous price must never render a discount');
assert.equal(home.discountPercent({ price: 4000, previous_price: 10000 }), 60, 'discount is derived from real prices');

const promo = home.derivePromoModel([
    { id: 10, category: 'clothes', extra_fields: { audience: 'men' }, price: 4000, previous_price: 10000 },
    { id: 11, category: 'clothes', extra_fields: { audience: 'men' }, price: 8000, previous_price: 10000 },
    { id: 12, category: 'shoes', extra_fields: { audience: 'men' }, price: 9000, previous_price: 12000 }
], 'men');
assert.equal(promo.visible, true);
assert.equal(promo.maxDiscount, 60);
assert.match(promo.title, /60%/, 'promo copy must reflect the real maximum discount, not a hard-coded 50%');

const thinPromo = home.derivePromoModel([
    { id: 13, category: 'clothes', extra_fields: { audience: 'men' }, price: 4000, previous_price: 5000 }
], 'men');
assert.equal(thinPromo.visible, false, 'a one-product discount rail must not create noisy promo merchandising');

const productsWithSellers = [
    {
        id: 20,
        category: 'clothes',
        extra_fields: { audience: 'men' },
        seller_id: 1,
        sellers: { id: 1, shop_name: 'Live Shop', slug: 'live-shop', rating_avg: 4.8, reviews_count: 12 }
    },
    {
        id: 21,
        category: 'clothes',
        extra_fields: { audience: 'women' },
        seller_id: 2,
        sellers: { id: 2, shop_name: 'Other Shop', slug: 'other-shop', rating_avg: 5, reviews_count: 2 }
    }
];
const stores = home.deriveStoreModel(productsWithSellers, 'men');
assert.equal(stores.length, 2, 'audience must prioritize stores instead of hiding otherwise eligible stores');
assert.equal(stores[0].slug, 'live-shop', 'a store matching the active audience must rank first');
assert.equal(stores[0].showRating, true);

const audienceRankedStores = home.deriveStoreModel([
    {
        id: 30, category: 'clothes', extra_fields: { audience: 'men' }, stock: 2, seller_id: 4,
        sellers: { id: 4, shop_name: 'Men Only', slug: 'men-only', rating_avg: 5, reviews_count: 80 }
    },
    {
        id: 31, category: 'accessories', extra_fields: { audience: 'unisex' }, stock: 1, seller_id: 5,
        sellers: { id: 5, shop_name: 'Unisex First', slug: 'unisex-first', rating_avg: 4.1, reviews_count: 2 }
    },
    {
        id: 32, category: 'shoes', extra_fields: { audience: 'women', is_published: false }, stock: 3, seller_id: 6,
        sellers: { id: 6, shop_name: 'Unpublished', slug: 'unpublished', rating_avg: 5, reviews_count: 10 }
    },
    {
        id: 33, category: 'perfume', extra_fields: { audience: 'unisex' }, stock_status: 'out_stock', stock: 0, seller_id: 7,
        sellers: { id: 7, shop_name: 'Sold Out', slug: 'sold-out', rating_avg: 5, reviews_count: 10 }
    }
], 'unisex');
assert.deepEqual(
    audienceRankedStores.map(store => store.slug),
    ['unisex-first', 'men-only'],
    'unisex selection keeps unrelated eligible stores, prioritizes a unisex match, and hides zero-eligible stores'
);

const deterministicAllStores = home.deriveStoreModel([
    { id: 40, category: 'clothes', stock: 1, seller_id: 8, sellers: { id: 8, shop_name: 'Beta', slug: 'beta', rating_avg: 4.8, reviews_count: 2 } },
    { id: 41, category: 'shoes', stock: 1, seller_id: 8, sellers: { id: 8, shop_name: 'Beta', slug: 'beta', rating_avg: 4.8, reviews_count: 2 } },
    { id: 42, category: 'beauty', stock: 1, seller_id: 9, sellers: { id: 9, shop_name: 'Alpha', slug: 'alpha', rating_avg: 4.8, reviews_count: 2 } },
    { id: 43, category: 'accessories', stock: 1, seller_id: 10, sellers: { id: 10, shop_name: 'Gamma', slug: 'gamma', rating_avg: 0, reviews_count: 0 } }
], 'all');
assert.deepEqual(
    deterministicAllStores.map(store => store.slug),
    ['beta', 'alpha', 'gamma'],
    'All keeps deterministic rating, eligible-product-count, then stable-name ordering'
);

const noRatingStore = home.deriveStoreModel([
    {
        id: 22,
        category: 'clothes',
        extra_fields: { audience: 'men' },
        seller_id: 3,
        sellers: { id: 3, shop_name: 'New Shop', slug: 'new-shop', rating_avg: 0, reviews_count: 0 }
    }
], 'men')[0];
assert.equal(noRatingStore.showRating, false, 'zero/no-review rating must not be presented as social proof');

assert.equal(typeof home.chooseHero, 'function', 'hero selection must be testable as a pure policy');
const sampleHeroPayload = {
    banners: [{ id: 'hero-1', target_type: 'category', target_value: 'clothes', title: 'Generic clothes hero' }]
};
assert.equal(
    home.chooseHero(sampleHeroPayload, { audience: 'men', categories: [{ key: 'clothes' }] }),
    null,
    'legacy Control Plane hero without audience metadata must not be reused inside a segmented storefront'
);
assert.equal(
    home.chooseHero(sampleHeroPayload, { audience: 'all', categories: [{ key: 'clothes' }] }).id,
    'hero-1',
    'legacy Control Plane hero remains valid in the unsegmented All storefront'
);

assert.equal(fs.existsSync(stylePath), true, 'UI17 must have a dedicated dz-home-v2.css owner');
assert.equal(fs.existsSync(interactionStylePath), true, 'UI17 filter interactions must have a bounded CSS owner');
const style = fs.readFileSync(stylePath, 'utf8');
const interactionStyle = fs.readFileSync(interactionStylePath, 'utf8');
const allHomeStyles = style + '\n' + interactionStyle;
assert.match(style, /\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\)/, 'legacy Home hiding must be scoped away from dedicated shop storefront mode');
assert.match(style, /body\.theme-dark-premium/, 'Home V2 must have a canonical dark-theme owner');
assert.match(style, /\.dz-home-promo-cta/, 'approved promo CTA must have an explicit style owner');
assert.match(allHomeStyles, /\.dz-home-product-favorite\.active/, 'canonical favorite refresh state must have a visible style');
assert.match(interactionStyle, /\.dz-home-search-filter/, 'approved search filter action must have a dedicated style owner');
assert.doesNotMatch(interactionStyle, /\.dz-home-filter-(?:overlay|sheet|option)/, 'retired Home intermediate sheet CSS must not remain');

assert.match(
    style,
    /body\.nevo-native-app \.home-page\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\)\s*\{[^}]*--dz-home-page:\s*#f4f6f8;[^}]*--dz-home-surface:\s*#fff;[^}]*--dz-home-surface-strong:\s*#eef1f4;[^}]*background:\s*var\(--dz-home-page\)\s*!important;/,
    'light Home V2 must own the cohesive reference surface without changing other pages'
);
assert.match(
    style,
    /body\.theme-dark-premium\.nevo-native-app \.home-page\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\)\s*\{[^}]*--dz-home-page:\s*#11161c;[^}]*--dz-home-surface:\s*#1b222a;[^}]*--dz-home-surface-strong:\s*#242c35;[^}]*background:\s*var\(--dz-home-page\)\s*!important;/,
    'dark Home V2 must own the cohesive reference surface without changing other pages'
);
assert.match(style, /--dz-home-audience-all:\s*#17191e/, 'All uses the approved dark active surface');
assert.match(style, /\.dz-home-audience\s*\{[^}]*min-height:\s*46px;[^}]*gap:\s*4px;[^}]*padding:\s*4px;[^}]*border-radius:\s*18px;/, 'audience rail uses the spacious rounded reference geometry');
assert.match(style, /\.dz-home-audience-option\s*\{[^}]*min-height:\s*38px;[^}]*border-radius:\s*15px;/, 'audience pill uses the spacious rounded reference geometry');
const audienceActiveRule = style.match(/\.dz-home-audience-option\.is-active\s*\{([^}]*)\}/);
assert.ok(audienceActiveRule, 'audience segmented control must style its selected segment');
assert.match(audienceActiveRule[1], /color:\s*#fff/, 'selected audience text remains legible in both themes');
assert.match(audienceActiveRule[1], /box-shadow:\s*none/, 'selected audience keeps the flat native reference treatment');
assert.match(style, /--dz-home-audience-women:\s*#e56b82/, 'women uses the approved calm pink/coral token');
assert.match(style, /--dz-home-audience-unisex:\s*#7566b3/, 'unisex uses the approved calm plum/indigo token');
[
    ['men', 'blue'],
    ['women', 'audience-women'],
    ['unisex', 'audience-unisex'],
    ['all', 'audience-all']
].forEach(([audience, token]) => {
    assert.match(
        style,
        new RegExp(`\\.dz-home-audience-option\\[data-audience="${audience}"\\]\\.is-active\\s*\\{[^}]*background:\\s*var\\(--dz-home-${token}\\)`),
        `${audience} active state must use its explicit scoped Home token`
    );
});

const trustItemRule = style.match(/\.dz-home-trust-item\s*\{([^}]*)\}/);
assert.ok(trustItemRule, 'Home must own trust item geometry');
assert.match(trustItemRule[1], /min-height:\s*76px/, 'trust items give the reference icon-over-copy composition enough air');
assert.match(trustItemRule[1], /border:\s*0/, 'trust shortcuts use a light surface without a heavy outline');
assert.match(trustItemRule[1], /border-radius:\s*16px/, 'trust shortcuts use the reference rounded tile geometry');
assert.match(trustItemRule[1], /background:\s*var\(--dz-home-surface-strong\)/, 'trust shortcuts use the scoped Home surface');
const trustIconRule = style.match(/\.dz-home-trust-icon\s*\{([^}]*)\}/);
assert.ok(trustIconRule, 'Home must own compact trust icon geometry');
assert.match(trustIconRule[1], /width:\s*32px/);
assert.match(trustIconRule[1], /height:\s*32px/);
assert.match(trustIconRule[1], /background:\s*transparent/, 'trust glyphs must not sit on colored inner tiles');
assert.match(style, /\.dz-home-trust-icon svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;/, 'trust glyphs use the larger reference scale');
['delivery', 'verified', 'offers', 'support'].forEach((key) => {
    assert.match(style, new RegExp(`\\.dz-home-trust-item\\[data-trust="${key}"\\] \\.dz-home-trust-icon`), `${key} trust accent must be explicitly scoped`);
});
const topIconRule = style.match(/\.buyer-icon-btn svg\s*\{([^}]*)\}/);
assert.ok(topIconRule, 'Home V2 must own top action icon geometry');
assert.match(topIconRule[1], /width:\s*24px/);
assert.match(topIconRule[1], /height:\s*24px/, 'the shared icon baseline must remain compact');
assert.match(style, /\.buyer-icon-btn\s*\{[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'top actions must not have visible background tiles');
assert.match(style, /\.buyer-icon-btn:active\s*\{[^}]*background:\s*transparent;/, 'pressed top actions must stay tile-free');
assert.match(style, /\.notification-trigger svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.55;[^}]*transform:\s*scale\(1\.33,\s*1\.11\);[^}]*transform-origin:\s*center;/, 'bell receives measured two-axis path-bound and stroke compensation inside the common 24px box');
assert.match(style, /\.dz-home-top-favorite svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.8;/, 'heart and bell share nominal size and line weight');

const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
assert.doesNotMatch(runtimeSource, /['"](?:badge-check|package-check|badge-percent)['"]/, 'Home trust renderer must not request retired ambiguous glyphs');
assert.match(runtimeSource, /dz-home-v2-shop-mode/, 'runtime must explicitly toggle dedicated shop storefront mode');
assert.match(runtimeSource, /Больше, чем покупки в Telegram/, 'approved Home V2 value caption must be preserved');
assert.match(runtimeSource, /data-dz-home-filter|dzHomeFilter/, 'global search must expose a filter trigger');
assert.match(runtimeSource, /openPlpFilterSheet/, 'Home filter action must reuse the canonical PLP filter sheet instead of duplicating filter business logic');
assert.doesNotMatch(runtimeSource, /ensureFilterOverlay|openCategoryFilter|dzHomeFilterOverlay/, 'Home must not keep a second intermediate filter sheet runtime');
assert.equal(typeof home.createHomeFilterLaunch, 'function', 'Home filter launch policy must be independently testable');
assert.deepEqual(home.createHomeFilterLaunch([
    { id: 50, category: 'clothes', stock: 1, extra_fields: { audience: 'men' } },
    { id: 51, category: 'shoes', stock: 1, extra_fields: { audience: 'men' } }
], 'men'), {
    category: 'clothes',
    options: { source: 'home', categories: ['clothes', 'shoes'], navigateOnApply: true }
}, 'multiple eligible categories are selected inside one canonical sheet');
assert.match(runtimeSource, /home-favorite-btn/, 'Home product favorite buttons must participate in the canonical favorite refresh contract');
assert.doesNotMatch(runtimeSource, /DZ_PLP_SHEET_SWIPE\.bindSheet/, 'Home must not register a second swipe owner for the canonical PLP sheet');

const composition = fs.readFileSync(compositionPath, 'utf8');
const marketplaceSource = fs.readFileSync(marketplacePath, 'utf8');
const iconsSource = fs.readFileSync(iconsPath, 'utf8');
const indexSource = fs.readFileSync(indexPath, 'utf8');

assert.match(composition, /const BUILD\s*=\s*['"]17\.7\.24['"]/);
assert.match(composition, /DZ_HOME_V2_BUILD\s*=\s*['"]UI17\.5C['"]/);
assert.match(composition, /dz-home-v2\.css\?v=/);
assert.match(composition, /dz-home-v2-interactions\.css\?v=/);
assert.match(composition, /dz-home-v2\.js\?v=/);
assert.match(indexSource, /id="topSearchInput"[^>]*placeholder="Поиск товаров, брендов и магазинов…"/, 'global Home search has one stable approved placeholder');
assert.doesNotMatch(marketplaceSource, /const hints\s*=\s*\['Искать платье…'/, 'legacy rotating Home placeholders must be removed');
assert.doesNotMatch(marketplaceSource, /input\.placeholder\s*=\s*hints\[hi\]/, 'marketplace runtime must not rotate the global Home placeholder');
assert.match(marketplaceSource, /'Искать в '\s*\+\s*getPlpCategoryLabel\(category\)/, 'UI16C category-scoped search copy must remain');
assert.match(iconsSource, /['"]sliders-horizontal['"]\s*:/, 'local icon registry must own sliders-horizontal instead of falling back');
assert.match(indexSource, /frontend-composition\.js\?v=17\.7\.24/);
assert.match(indexSource, /nevo-icons\.js\?v=3C\.34\.1-UI17\.4\.1/);
assert.match(indexSource, /dz-plp-filter-architecture\.js\?v=UI16C\.0-UI17\.3/, 'narrow UI16C sheet extension must invalidate Telegram WebView cache');
assert.match(indexSource, /marketplace-app\.js\?v=UI16C\.0-UI17\.4/);
assert.match(indexSource, /dz-buyer-notifications\.css\?v=UI17\.4/, 'notification styling must have one dedicated cache-busted owner');

console.log('UI17 Home V2 contract: PASS');
