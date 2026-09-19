'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const read = (relative) => fs.readFileSync(path.join(ROOT, relative), 'utf8');

test('seller product editor no longer owns hardcoded category or subcategory taxonomy', () => {
  const source = read('webapp/js/seller-workspace-products.js');
  assert.doesNotMatch(source, /const SUBCATEGORIES\s*=/);
  assert.doesNotMatch(source, /\['clothes','Одежда'\]/);
  assert.match(source, /DZ_SELLER_TAXONOMY_BRIDGE/);
  assert.match(source, /productType/);
});

test('seller taxonomy bridge has a trusted runtime endpoint and dynamic subcategory authority', () => {
  const source = read('webapp/js/dz-seller-taxonomy-bridge.js');
  assert.match(source, /\/seller\/taxonomy/);
  assert.match(source, /subcategories/);
  assert.match(source, /product_type/);
  assert.match(source, /dz:seller-taxonomy-sync/);
});

test('buyer registry carries product type, availability and canonical subcategories', () => {
  const source = read('webapp/js/dz-taxonomy-registry.js');
  assert.match(source, /SUPERADMIN2B\.0/);
  assert.match(source, /product_type/);
  assert.match(source, /available_product_count/);
  assert.match(source, /subcategories/);
});

test('buyer catalog supports reusable dynamic category routing', () => {
  const html = read('webapp/index.html');
  const app = read('webapp/js/marketplace-app.js');
  const hub = read('webapp/js/dz-catalog-hub-v2.js');
  assert.match(html, /id="dynamicCategoryPage"/);
  assert.match(html, /id="dynamicCategoryGrid"/);
  assert.match(app, /buyerCategoryPageId/);
  assert.match(app, /configureDynamicCategoryPage/);
  assert.match(app, /dynamicCategoryPage/);
  assert.match(hub, /taxonomyRows/);
  assert.match(hub, /dynamicCategoryPage/);
});

test('Home category merchandising works for runtime taxonomy instead of five fixed keys', () => {
  const source = read('webapp/js/dz-taxonomy-merchandising.js');
  assert.match(source, /rankHomeCategories\(categories\(\)\)/);
  assert.match(source, /String\(product && product\.category \|\| ''\) !== code/);
  assert.match(source, /homeOwner\.matchesAudience/);
  assert.match(source, /homeOwner\.hasPositiveStock/);
});

test('Superadmin exposes create, computed storefront state and nested subcategories', () => {
  const source = read('webapp/js/dz-category-control-plane.js');
  assert.match(source, /\+ Добавить категорию/);
  assert.match(source, /Доступна продавцам/);
  assert.match(source, /На витрине/);
  assert.match(source, /Нет доступных товаров/);
  assert.match(source, /\+ Добавить/);
  assert.match(source, /\/control\/subcategories\/create/);
});

test('PLP and size-fit inherit category product type', () => {
  const filters = read('webapp/js/dz-plp-filter-architecture.js');
  const buyerSize = read('webapp/js/dz-buyer-size-fit.js');
  const sellerSize = read('webapp/js/stage16-5-seller-size-fit.js');
  assert.match(filters, /registry\.productType/);
  assert.match(buyerSize, /registry\.productType/);
  assert.match(sellerSize, /productTypeForCategory/);
});

test('composition cache-busts all taxonomy V2 owners', () => {
  const buyer = read('webapp/js/dz-buyer-experience-composition.js');
  const core = read('webapp/js/frontend-core-composition.js');
  const html = read('webapp/index.html');
  assert.match(buyer, /dz-taxonomy-registry\.js\?v=SUPERADMIN2B\.0/);
  assert.match(buyer, /dz-catalog-hub-v2\.js\?v=SUPERADMIN2B\.0/);
  assert.match(buyer, /dz-category-control-plane\.js\?v=SUPERADMIN2B\.0/);
  assert.match(core, /DZ_SELLER_PRODUCTS_BUILD = 'SUPERADMIN2B\.0'/);
  assert.match(core, /DZ_STAGE16_5_BUILD = 'SUPERADMIN2B\.0'/);
  assert.match(html, /marketplace-app\.js\?v=SUPERADMIN2B\.0/);
});

test('Home category media is owned only by category authority, never by a random product photo', () => {
  const home = read('webapp/js/dz-home-v2.js');
  const merchandising = read('webapp/js/dz-taxonomy-merchandising.js');
  const interactions = read('webapp/css/dz-home-v2-interactions.css');
  const homeCss = read('webapp/css/dz-home-v2.css');

  assert.match(home, /categoryAuthorityImage/);
  assert.match(home, /row && row\.image_url/);
  assert.doesNotMatch(home, /image:\s*productImage\(withImage\)/);

  assert.match(merchandising, /image:\s*safeUrl\(category\.image_url\)/);
  assert.doesNotMatch(merchandising, /productWithImage/);

  assert.doesNotMatch(interactions, /Bottom navigation correction is intentionally Home-only/);
  assert.doesNotMatch(interactions, /#homePage\.dz-home-v2-ready[^\n]*#bottomNav/);

  assert.match(homeCss, /aspect-ratio:\s*1\s*\/\s*\.98/);
});
