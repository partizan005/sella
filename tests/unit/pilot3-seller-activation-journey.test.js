'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const authority = fs.readFileSync('bot/seller_pilot_onboarding.py', 'utf8');
const analytics = fs.readFileSync('bot/fastapi_review_read_service.py', 'utf8');
const server = fs.readFileSync('bot/fastapi_server.py', 'utf8');
const native = fs.readFileSync('webapp/js/seller-workspace-telegram.js', 'utf8');
const nativeCss = fs.readFileSync('webapp/css/seller-workspace-telegram.css', 'utf8');
const superadmin = fs.readFileSync('webapp/superadmin.html', 'utf8');
const superadminCss = fs.readFileSync('webapp/css/superadmin-control-center-v2.css', 'utf8');
const composition = fs.readFileSync('webapp/js/frontend-core-composition.js', 'utf8');
const index = fs.readFileSync('webapp/index.html', 'utf8');
const profile = fs.readFileSync('webapp/js/seller-workspace-profile.js', 'utf8');
const profileService = fs.readFileSync('bot/fastapi_seller_profile_mutation_service.py', 'utf8');
const profileAdapter = fs.readFileSync('bot/fastapi_seller_profile_mutations.py', 'utf8');

test('PILOT-3 activation authority owns five seller-controlled launch tasks', () => {
  assert.match(authority, /PILOT3_VERSION = "PILOT3\.0"/);
  for (const key of ['identity', 'contact', 'fulfillment', 'returns', 'catalog']) {
    assert.match(authority, new RegExp(`key="${key}"`));
  }
  assert.match(authority, /stage = "live"/);
  assert.match(authority, /stage = "first_order"/);
  assert.match(authority, /stage = "operating"/);
});

test('Founding Seller is derived from successful Pilot-10 audit truth', () => {
  assert.match(authority, /grant_reason/);
  assert.match(authority, /PILOT10_GRANT_REASON = "pilot10"/);
  assert.match(authority, /founding_seller_numbers/);
  assert.match(authority, /outcome.*success/);
});

test('existing seller analytics carries onboarding without adding a FastAPI route', () => {
  assert.match(analytics, /"onboarding": onboarding/);
  assert.match(analytics, /build_seller_activation_summary/);
  assert.doesNotMatch(server, /seller-onboarding/);
  assert.match(server, /CANONICAL_ROUTE_TARGET = 55/);
  assert.match(server, /NATIVE_ROUTE_COUNT = 55/);
});

test('Telegram-native Seller Workspace renders activation progress and next action', () => {
  assert.match(native, /BUILD = 'PILOT3\.0'/);
  assert.match(native, /sn-activation-card/);
  assert.match(native, /hydrateActivationCard/);
  assert.match(native, /post\('\/seller-analytics'\)/);
  assert.match(native, /Founding #/);
  assert.match(nativeCss, /\.sn-activation-progress/);
  assert.match(nativeCss, /\.sn-activation-action/);
});

test('Control Plane exposes operational progress without owning it in browser', () => {
  assert.match(superadmin, /sellerActivationMarkup/);
  assert.match(superadmin, /seller\.onboarding/);
  assert.match(superadmin, /badge-founding/);
  assert.match(superadminCss, /seller-activation-summary/);
  assert.match(superadminCss, /seller-activation-progress/);
});

test('seller contact onboarding action is completable through trusted profile mutation', () => {
  assert.match(profile, /name: 'phone'/);
  assert.match(profile, /normalizeRussianPhone/);
  assert.match(profileService, /def _normalize_seller_phone/);
  assert.match(profileService, /"phone": phone/);
  assert.match(profileAdapter, /"phone"/);
});

test('PILOT-3 cache markers invalidate the native seller bundle', () => {
  assert.match(composition, /DZ_SELLER_TELEGRAM_BUILD = 'PILOT3\.0'/);
  assert.match(composition, /seller-workspace-profile\.js\?v=PILOT3\.0/);
  assert.match(index, /frontend-composition\.js\?v=PILOT3\.0/);
  assert.match(superadmin, /superadmin-control-center-v2\.css\?v=PILOT3\.1\.2/);
});
