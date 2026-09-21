'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const plans = fs.readFileSync('bot/dz_seller_plans.py', 'utf8');
const selector = fs.readFileSync('bot/dz_seller_payment_selector.py', 'utf8');
const stars = fs.readFileSync('bot/dz_seller_stars_checkout.py', 'utf8');
const admin = fs.readFileSync('webapp/admin.html', 'utf8');
const superadmin = fs.readFileSync('webapp/superadmin.html', 'utf8');
const terms = fs.readFileSync('webapp/terms.html', 'utf8');
const earlyTariffs = fs.readFileSync('webapp/js/dz-early-launch-tariffs.js', 'utf8');
const sellerProfile = fs.readFileSync('webapp/js/seller-workspace-profile.js', 'utf8');
const sellerRuntime = fs.readFileSync('webapp/js/seller-workspace-runtime.js', 'utf8');
const sellerTelegram = fs.readFileSync('webapp/js/seller-workspace-telegram.js', 'utf8');
const brandRuntime = fs.readFileSync('webapp/js/dz-brand-runtime.js', 'utf8');
const composition = fs.readFileSync('webapp/js/frontend-core-composition.js', 'utf8');
const index = fs.readFileSync('webapp/index.html', 'utf8');
const paymentSuccess = fs.readFileSync('webapp/payment-success.html', 'utf8');

test('public seller catalog exposes canonical Start and Growth offers', () => {
  assert.match(plans, /title="Start"/);
  assert.match(plans, /price_label="9 900 ₽"/);
  assert.match(plans, /title="Growth"/);
  assert.match(plans, /price_label="19 900 ₽"/);
  assert.match(plans, /stars_label="9 000 ⭐"/);
  assert.match(plans, /stars_label="18 500 ⭐"/);
});

test('DZ Seller prioritizes RUB checkout while preserving Stars alternative', () => {
  assert.ok(
    selector.indexOf('f"Оплатить {offer.price_label}"')
      < selector.indexOf('f"Оплатить {offer.stars_label}"')
  );
  assert.match(selector, /if self\.platega_enabled:/);
});

test('DZ Seller visible plan names resolve from the authoritative offer catalog', () => {
  assert.match(stars, /f"\{business\.title\} · \{business\.access_days\} дней"/);
  assert.match(stars, /f"\{pro\.title\} · \{pro\.access_days\} дней"/);
  assert.doesNotMatch(stars, /f"Business · \{business\.access_days\} дней"/);
  assert.doesNotMatch(stars, /f"Pro · \{pro\.access_days\} дней"/);
});

test('Seller Workspace delegates commercial checkout to DZ Seller without duplicated prices', () => {
  assert.ok(!admin.includes('1290 ⭐'));
  assert.ok(!admin.includes('2490 ⭐'));
  assert.ok(!admin.includes('/subscription-invoice'));
  assert.ok(!admin.includes('/subscription-renewal'));
  assert.match(admin, /https:\/\/t\.me\/dz_seller_bot/);
  assert.match(admin, /Growth — без лимита товаров и AI/);

  assert.match(earlyTariffs, /name: 'Start'/);
  assert.match(earlyTariffs, /name: 'Growth'/);
  assert.doesNotMatch(earlyTariffs, /9 000 ⭐|18 500 ⭐|9 900 ₽|19 900 ₽|19 990 ₽/);
  assert.doesNotMatch(earlyTariffs, /Telegram Stars/);
  assert.match(earlyTariffs, /Актуальная стоимость и доступные способы оплаты показываются в DZ Seller/);
  assert.doesNotMatch(earlyTariffs, /аналитика · 0% комиссии'/);
});

test('all Seller Workspace owners use the same public entitlement names', () => {
  for (const source of [sellerProfile, sellerRuntime, sellerTelegram]) {
    assert.match(source, /Start/);
    assert.match(source, /Growth/);
  }
  assert.match(brandRuntime, /Start и Growth/);
  assert.doesNotMatch(brandRuntime, /Business и Pro/);
  assert.match(paymentSuccess, /Доступ Start или Growth/);
});

test('PILOT-1 asset markers prevent stale commercial UI from surviving cache', () => {
  assert.match(composition, /DZ_BRAND_BUILD = 'PILOT1\.0'/);
  assert.match(composition, /DZ_EARLY_LAUNCH_BUILD = 'PILOT1\.0'/);
  assert.match(composition, /DZ_SELLER_TELEGRAM_BUILD = 'PILOT1\.0'/);
  assert.match(composition, /seller-workspace-runtime\.js\?v=PILOT1\.0/);
  assert.match(composition, /seller-workspace-profile\.js\?v=PILOT1\.0/);
  assert.match(index, /frontend-composition\.js\?v=PILOT1\.0/);
});

test('Control Plane keeps manual entitlement authority including Pilot-10 duration', () => {
  assert.match(superadmin, /Start · 90 дней/);
  assert.match(superadmin, /Growth · 90 дней · Pilot-10/);
  assert.match(superadmin, /access_days: accessDays/);
});

test('public terms match the canonical seller catalog', () => {
  assert.match(terms, /Start — 9 900 ₽ за 30 дней/);
  assert.match(terms, /Growth — 19 900 ₽ за 30 дней/);
  assert.match(terms, /На текущих тарифах комиссия DZ/);
});
