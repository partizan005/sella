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

assert.equal(home.BUILD, 'UI17.2', 'Home V2 runtime must expose the UI17.2 build');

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
assert.equal(stores.length, 1, 'stores without eligible products for the active storefront must collapse');
assert.equal(stores[0].slug, 'live-shop');
assert.equal(stores[0].showRating, true);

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
assert.match(interactionStyle, /\.dz-home-filter-sheet/, 'Home filter category chooser must have a native sheet style');

assert.match(
    style,
    /body\.theme-dark-premium\.nevo-native-app[\s\S]*?\.home-page\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\)[\s\S]*?background:\s*var\(--dz-home-page\)/,
    'dark Home V2 must own a darker page background without changing other pages'
);
const audienceActiveRule = style.match(/\.dz-home-audience-option\.is-active\s*\{([^}]*)\}/);
assert.ok(audienceActiveRule, 'audience segmented control must style its selected segment');
assert.match(audienceActiveRule[1], /background:\s*var\(--dz-home-surface\)/, 'selected audience uses a neutral native surface');
assert.doesNotMatch(audienceActiveRule[1], /dz-home-blue/, 'selected audience must not use a blue active pill');
const topIconRule = style.match(/\.buyer-icon-btn svg\s*\{([^}]*)\}/);
assert.ok(topIconRule, 'Home V2 must own top action icon geometry');
assert.match(topIconRule[1], /width:\s*24px/);
assert.match(topIconRule[1], /height:\s*24px/, 'notification and favorite icons must share the same 24px geometry');
assert.match(style, /\.buyer-icon-btn\s*\{[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'top actions must not have visible background tiles');
assert.match(style, /\.buyer-icon-btn:active\s*\{[^}]*background:\s*transparent;/, 'pressed top actions must stay tile-free');

const runtimeSource = fs.readFileSync(runtimePath, 'utf8');
assert.match(runtimeSource, /dz-home-v2-shop-mode/, 'runtime must explicitly toggle dedicated shop storefront mode');
assert.match(runtimeSource, /Больше, чем покупки в Telegram/, 'approved Home V2 value caption must be preserved');
assert.match(runtimeSource, /data-dz-home-filter|dzHomeFilter/, 'global search must expose a filter trigger');
assert.match(runtimeSource, /openPlpFilterSheet/, 'Home filter action must reuse the canonical PLP filter sheet instead of duplicating filter business logic');
assert.match(runtimeSource, /home-favorite-btn/, 'Home product favorite buttons must participate in the canonical favorite refresh contract');
assert.match(runtimeSource, /DZ_PLP_SHEET_SWIPE\.bindSheet/, 'new Home filter sheet must reuse the canonical swipe-down gesture engine');

const composition = fs.readFileSync(compositionPath, 'utf8');
const marketplaceSource = fs.readFileSync(marketplacePath, 'utf8');
const iconsSource = fs.readFileSync(iconsPath, 'utf8');
const indexSource = fs.readFileSync(indexPath, 'utf8');

assert.match(composition, /const BUILD\s*=\s*['"]17\.7\.18['"]/);
assert.match(composition, /DZ_HOME_V2_BUILD\s*=\s*['"]UI17\.2['"]/);
assert.match(composition, /dz-home-v2\.css\?v=/);
assert.match(composition, /dz-home-v2-interactions\.css\?v=/);
assert.match(composition, /dz-home-v2\.js\?v=/);
assert.match(indexSource, /id="topSearchInput"[^>]*placeholder="Поиск товаров, брендов и магазинов…"/, 'global Home search has one stable approved placeholder');
assert.doesNotMatch(marketplaceSource, /const hints\s*=\s*\['Искать платье…'/, 'legacy rotating Home placeholders must be removed');
assert.doesNotMatch(marketplaceSource, /input\.placeholder\s*=\s*hints\[hi\]/, 'marketplace runtime must not rotate the global Home placeholder');
assert.match(marketplaceSource, /'Искать в '\s*\+\s*getPlpCategoryLabel\(category\)/, 'UI16C category-scoped search copy must remain');
assert.match(iconsSource, /['"]sliders-horizontal['"]\s*:/, 'local icon registry must own sliders-horizontal instead of falling back');
assert.match(indexSource, /frontend-composition\.js\?v=17\.7\.18/);
assert.match(indexSource, /nevo-icons\.js\?v=3C\.34\.1-UI17\.2/);
assert.match(indexSource, /marketplace-app\.js\?v=UI16C\.0-UI17\.2/);

console.log('UI17 Home V2 contract: PASS');
