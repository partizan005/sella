'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const homeSource = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-home-v2.js'), 'utf8');
const controlSource = fs.readFileSync(path.join(ROOT, 'webapp/js/control-plane-runtime.js'), 'utf8');
const mutationSource = fs.readFileSync(path.join(ROOT, 'bot/fastapi_control_mutation_service.py'), 'utf8');
const promoServiceSource = fs.readFileSync(path.join(ROOT, 'bot/home_promo_service.py'), 'utf8');
const sql = fs.readFileSync(path.join(ROOT, 'sql/20260919093723_superadmin2d_audience_home_authority.sql'), 'utf8');
const home = require(path.join(ROOT, 'webapp/js/dz-home-v2.js'));

test('hero authority selects exact audience then all fallback', () => {
  const model = { audience: 'women', categories: [] };
  const payload = {
    banners: [
      { id: 'all', audience: 'all', target_type: 'none', target_value: null },
      { id: 'women', audience: 'women', target_type: 'none', target_value: null }
    ]
  };
  assert.equal(home.chooseHero(payload, model).id, 'women');
  assert.equal(home.chooseHero(payload, { audience: 'men', categories: [] }).id, 'all');
  assert.equal(home.chooseHero(payload, { audience: 'kids', categories: [] }).id, 'all');
});

test('hero fallback never borrows a product image', () => {
  const fallback = home.heroFallbackForAudience('men');
  assert.equal(fallback.audience, 'men');
  assert.equal(fallback.image_url, '');
  assert.equal(fallback.target_type, 'none');
  assert.doesNotMatch(homeSource, /visualProduct\s*=.*model\.primary/);
});

test('promo configs are audience-scoped with all as safe fallback', () => {
  const configs = home.normalizePromoConfigs({
    men: { enabled: true, headline_prefix: 'Мужчинам до', min_discount_percent: 5 },
    all: { enabled: true, headline_prefix: 'Скидки до', min_discount_percent: 1 }
  });
  assert.equal(configs.men.headlinePrefix, 'Мужчинам до');
  assert.equal(configs.all.headlinePrefix, 'Скидки до');
  assert.equal(configs.women, undefined);
});

test('Superadmin owns audience cards while buyer overlay is retired', () => {
  assert.match(controlSource, /AUDIENCE_ORDER = Object\.freeze\(\['men', 'women', 'kids', 'all'\]\)/);
  assert.match(controlSource, /Hero · /);
  assert.match(controlSource, /Скидочный блок · /);
  assert.doesNotMatch(controlSource, /else \{\s*hydrateBuyerHome\(\);\s*\}/);
  assert.match(controlSource, /dzBuyerHeroOwner = 'dz-home-v2'/);
});

test('browser cannot reassign hero or promo audience identity', () => {
  assert.match(mutationSource, /Audience is immutable/);
  assert.match(mutationSource, /AUDIENCE_IMMUTABLE/);
  assert.match(promoServiceSource, /Audience is immutable/);
  assert.match(promoServiceSource, /PROMO_ID_BY_AUDIENCE/);
});

test('migration creates fixed hero and promo audience authority', () => {
  assert.match(sql, /add column if not exists audience text/);
  assert.match(sql, /home_banners_audience_check/);
  assert.match(sql, /home_banners_active_audience_uq/);
  assert.match(sql, /discounts:men/);
  assert.match(sql, /discounts:women/);
  assert.match(sql, /discounts:all/);
  assert.match(sql, /home_promo_settings_id_audience_check/);
  assert.match(sql, /home_promo_settings_audience_uq/);
  assert.doesNotMatch(sql, /max_discount_percent/);
});
