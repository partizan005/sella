'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const homeSource = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-home-v2.js'), 'utf8');
const marketplaceSource = fs.readFileSync(path.join(ROOT, 'webapp/js/marketplace-app.js'), 'utf8');
const indexSource = fs.readFileSync(path.join(ROOT, 'webapp/index.html'), 'utf8');
const catalogCssSource = fs.readFileSync(path.join(ROOT, 'webapp/css/nevo-native-catalog-product.css'), 'utf8');
const referenceCssSource = fs.readFileSync(path.join(ROOT, 'webapp/css/nevo-reference-final.css'), 'utf8');
const home = require(path.join(ROOT, 'webapp/js/dz-home-v2.js'));
const controlPlane = fs.readFileSync(path.join(ROOT, 'webapp/js/control-plane-runtime.js'), 'utf8');
const sql = fs.readFileSync(path.join(ROOT, 'sql/20260919052512_superadmin2c_home_promo_control.sql'), 'utf8');

function product(id, price, previousPrice) {
  return {
    id,
    category: 'clothes',
    price,
    previous_price: previousPrice,
    stock: 2,
    extra_fields: { is_published: true }
  };
}

test('Home promo derives the advertised percent from real product prices', () => {
  const products = [
    product('p1', 500, 1000), // 50%
    product('p2', 800, 1000), // 20%
    product('p3', 950, 1000)  // 5%
  ];
  const promo = home.derivePromoModel(products, 'all', {
    enabled: true,
    headline_prefix: 'Скидки до',
    min_discount_percent: 10,
    min_product_count: 2,
    product_limit: 6,
    max_discount_percent: 99
  });

  assert.equal(promo.visible, true);
  assert.equal(promo.maxDiscount, 50);
  assert.equal(promo.title, 'Скидки до 50%');
  assert.equal(promo.products.length, 2);
  assert.equal(promo.productLimit, 6);
});

test('Home promo visibility obeys Control Plane rules without trusting a manual percent', () => {
  const products = [product('p1', 500, 1000), product('p2', 800, 1000)];

  assert.equal(home.derivePromoModel(products, 'all', {
    enabled: false,
    min_discount_percent: 1,
    min_product_count: 1
  }).visible, false);

  assert.equal(home.derivePromoModel(products, 'all', {
    enabled: true,
    min_discount_percent: 10,
    min_product_count: 3
  }).visible, false);

  assert.equal(home.derivePromoModel(products, 'all', {
    enabled: true,
    headline_prefix: 'До',
    min_discount_percent: 1,
    min_product_count: 1,
    max_discount_percent: 90
  }).title, 'До 50%');
});

test('Superadmin owns promo settings but has no manual max-discount field', () => {
  assert.match(controlPlane, /\/control\/home\/promo\/save/);
  assert.match(controlPlane, /Процент считается автоматически/);
  assert.match(controlPlane, /min_discount_percent/);
  assert.doesNotMatch(controlPlane, /max_discount_percent/);
});

test('promo migration is server-only, singleton and non-deletable by service role', () => {
  assert.match(sql, /create table if not exists public\.home_promo_settings/);
  assert.match(sql, /check \(id = 'discounts'\)/);
  assert.match(sql, /home_promo_settings_deny_all/);
  assert.match(sql, /revoke all on table public\.home_promo_settings from public, anon, authenticated/);
  assert.match(sql, /revoke delete on table public\.home_promo_settings from service_role/);
  assert.match(sql, /grant select, insert, update on table public\.home_promo_settings to service_role/);
  assert.doesNotMatch(sql, /max_discount_percent/);
});

test('promo CTA opens a dedicated discount PLP without mutating Home', () => {
  assert.match(homeSource, /root\.openDiscountsLanding/);
  assert.doesNotMatch(homeSource, /querySelector\('#dzHomeV2 \.dz-home-primary'\)/);
  assert.match(indexSource, /id="discountsPage"/);
  assert.match(indexSource, /id="discountsGrid"/);
  assert.match(marketplaceSource, /function openDiscountsLanding/);
  assert.match(marketplaceSource, /function closeDiscountsLanding/);
  assert.match(marketplaceSource, /currentCategory = 'discounts'/);
  assert.match(marketplaceSource, /sortBy: 'discount'/);
  assert.match(marketplaceSource, /minDiscountPercent/);
  assert.match(marketplaceSource, /restoreProductReturnPosition\('discountsPage'\)/);
  assert.match(marketplaceSource, /homeScrollY/);
  assert.match(marketplaceSource, /setDiscountLandingFilter/);
});

test('discount landing renders its own count safely and uses a compact heading', () => {
  assert.match(marketplaceSource, /function formatDiscountLandingCount/);
  assert.doesNotMatch(marketplaceSource, /formatRussianCount\(filteredItems/);
  assert.match(indexSource, /class="native-discounts-heading"/);
  assert.doesNotMatch(indexSource, /id="discountsPage"[\s\S]{0,800}native-catalog-header-symbol/);
  assert.match(catalogCssSource, /native-discounts-heading/);
  assert.match(marketplaceSource, /visibleMaxDiscount/);
});

test('bottom navigation tap feedback keeps icon size stable', () => {
  assert.doesNotMatch(referenceCssSource, /nevoRefTabTap[^\n]*scale\(/);
  assert.match(referenceCssSource, /nevoRefTabTap[^\n]*translateY/);
});
