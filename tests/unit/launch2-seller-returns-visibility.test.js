'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const telegramSeller = fs.readFileSync(path.join(ROOT, 'webapp/js/seller-workspace-telegram.js'), 'utf8');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-core-composition.js'), 'utf8');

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
  assert.match(composition, /seller-workspace-telegram\.js\?v=LAUNCH3C\.0/);
  assert.match(composition, /nevoSellerTelegramRuntime[\s\S]*16\.2F\.1/);
});
