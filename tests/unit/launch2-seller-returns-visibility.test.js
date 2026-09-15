'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const telegramSeller = fs.readFileSync(path.join(ROOT, 'webapp/js/seller-workspace-telegram.js'), 'utf8');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');
const tabsPolish = fs.existsSync(path.join(ROOT, 'webapp/css/launch2-seller-tabs-polish.css'))
  ? fs.readFileSync(path.join(ROOT, 'webapp/css/launch2-seller-tabs-polish.css'), 'utf8')
  : '';

test('telegram-native seller orders keeps Returns reachable after final renderer takes ownership', () => {
  assert.match(telegramSeller, /['"]Возвраты['"]/);
  assert.match(telegramSeller, /DZ_SELLER_RETURNS/);
  assert.match(telegramSeller, /DZ_SELLER_RETURNS\.render/);
  assert.match(telegramSeller, /renderSellerReturns/);
});

test('switching to returns invalidates an in-flight orders render before loading return list', () => {
  const returnsStart = telegramSeller.indexOf('function renderSellerReturns');
  assert.notEqual(returnsStart, -1);
  const returnsEnd = telegramSeller.indexOf('\n    function ', returnsStart + 1);
  const body = telegramSeller.slice(returnsStart, returnsEnd === -1 ? undefined : returnsEnd);
  assert.match(body, /\+\+renderToken/);
  assert.match(body, /DZ_SELLER_RETURNS\.render/);
});

test('frontend composition cache-busts the repaired native seller orders owner', () => {
  assert.match(composition, /seller-workspace-telegram\.js\?v=16\.2F\.1/);
  assert.match(composition, /nevoSellerTelegramRuntime[\s\S]*16\.2F\.1/);
});

test('active seller order tab uses an outline shadow without accent background fill', () => {
  assert.match(tabsPolish, /button\[aria-pressed="true"\]/);
  assert.match(tabsPolish, /box-shadow\s*:/);
  assert.match(tabsPolish, /background\s*:\s*color-mix\(in srgb,\s*var\(--sw-bg\)/);
  assert.doesNotMatch(tabsPolish, /background\s*:\s*color-mix\(in srgb,\s*var\(--sw-accent\)/);
});

test('seller workspace waits for base and Telegram-native styles before mounting seller scripts', () => {
  assert.match(composition, /function ensureStyleReady/);
  assert.match(composition, /seller-workspace-v2\.css\?v=16\.2F\.2/);
  assert.match(composition, /seller-workspace-telegram\.css\?v=16\.2F\.2/);
  assert.match(composition, /launch2-seller-tabs-polish\.css\?v=LAUNCH2\.1/);
  assert.match(composition, /await Promise\.all\([\s\S]*ensureStyleReady[\s\S]*\)/);
  const styleGate = composition.indexOf('await Promise.all');
  const sellerRuntime = composition.indexOf('seller-workspace-runtime.js');
  assert.ok(styleGate !== -1 && sellerRuntime !== -1 && styleGate < sellerRuntime);
});
