'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const plp = require(path.join(ROOT, 'webapp/js/dz-plp-filter-architecture.js'));
const home = require(path.join(ROOT, 'webapp/js/dz-home-v2.js'));
const storefront = require(path.join(ROOT, 'webapp/js/dz-storefront-v2.js'));

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

function product(id, audience, category = 'clothes') {
  return {
    id,
    name: String(id),
    category,
    stock: 1,
    extra_fields: { audience, is_published: true }
  };
}

const catalog = [
  product('men', 'men'),
  product('women', 'women'),
  product('unisex', 'unisex'),
  product('kids', 'kids')
];

test('canonical audience authority keeps unisex shared and kids exact', () => {
  assert.equal(plp.normalizeBuyerAudience('men'), 'men');
  assert.equal(plp.normalizeBuyerAudience('all'), '');
  assert.equal(plp.matchesAudience(catalog[0], 'men'), true);
  assert.equal(plp.matchesAudience(catalog[2], 'men'), true);
  assert.equal(plp.matchesAudience(catalog[2], 'women'), true);
  assert.equal(plp.matchesAudience(catalog[3], 'kids'), true);
  assert.equal(plp.matchesAudience(catalog[2], 'kids'), false);

  const menState = { category: 'clothes', filters: { audience: 'men' }, sortBy: 'newest' };
  assert.deepEqual(
    plp.applyCatalogState(catalog, menState, 'clothes').map(row => row.id).sort(),
    ['men', 'unisex']
  );
});

test('buyer Home exposes three tabs while all remains server fallback only', () => {
  assert.deepEqual(home.AUDIENCES, ['men', 'women', 'kids']);
  assert.deepEqual(home.HOME_AUDIENCES, ['men', 'women', 'kids', 'all']);
  assert.equal(home.normalizeBuyerAudience('all'), '');
  assert.equal(home.matchesAudience(catalog[2], 'women'), true);
  assert.equal(home.matchesAudience(catalog[3], 'kids'), true);
});

test('kids hero selects exact authority then all fallback', () => {
  const exact = home.chooseHero({
    banners: [
      { id: 'all', audience: 'all', target_type: 'none' },
      { id: 'kids', audience: 'kids', target_type: 'none' }
    ]
  }, { audience: 'kids', categories: [] });
  assert.equal(exact.id, 'kids');

  const fallback = home.chooseHero({
    banners: [{ id: 'all', audience: 'all', target_type: 'none' }]
  }, { audience: 'kids', categories: [] });
  assert.equal(fallback.id, 'all');
});

test('Storefront all-category filter uses the same audience semantics', () => {
  const men = storefront.filterStoreProducts(catalog, {
    category: 'all',
    filters: { audience: 'men' },
    sortBy: 'newest'
  });
  assert.deepEqual(men.map(row => row.id).sort(), ['men', 'unisex']);

  const kids = storefront.filterStoreProducts(catalog, {
    category: 'all',
    filters: { audience: 'kids' },
    sortBy: 'newest'
  });
  assert.deepEqual(kids.map(row => row.id), ['kids']);
});

test('routing inherits buyer audience and storefront has a local show-all escape', () => {
  const routing = source('webapp/js/dz-stores-routing.js');
  const storefrontSource = source('webapp/js/dz-storefront-v2.js');

  assert.match(routing, /defaultStorefrontView\(storedBuyerAudience\(\)\)/);
  assert.match(routing, /options && options\.audience/);
  assert.match(storefrontSource, /Показать все товары магазина/);
  assert.match(storefrontSource, /applyFilters\(\{ audience: '' \}\)/);
});

test('seller accessories and Home migration include kids without replacing all fallback', () => {
  const admin = source('webapp/admin.html');
  const migration = source('sql/20260920200244_launch4e5_kids_audience_authority.sql');

  assert.match(admin, /\{value:'kids',label:'Детская'\}/);
  assert.match(migration, /audience in \('men', 'women', 'kids', 'all'\)/);
  assert.match(migration, /'discounts:kids'/);
  assert.match(migration, /source\.audience = 'all'/);
  assert.doesNotMatch(migration, /grant\s+/i);
  assert.doesNotMatch(migration, /create policy/i);
});
