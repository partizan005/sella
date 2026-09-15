'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const telegramSeller = fs.readFileSync(path.join(ROOT, 'webapp/js/seller-workspace-telegram.js'), 'utf8');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');
const sellerCss = fs.readFileSync(path.join(ROOT, 'webapp/css/seller-workspace-v2.css'), 'utf8');
const indexHtml = fs.readFileSync(path.join(ROOT, 'webapp/index.html'), 'utf8');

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
  const selector = '#sellerWorkspacePage .sn-page-head + .seller-order-actions button[aria-pressed="true"]';
  const start = sellerCss.indexOf(selector);
  assert.notEqual(start, -1);
  const end = sellerCss.indexOf('}', start);
  const rule = sellerCss.slice(start, end);
  assert.match(rule, /box-shadow\s*:/);
  assert.doesNotMatch(rule, /background\s*:\s*color-mix\(in srgb,\s*var\(--sw-accent\)/);
});

test('seller workspace visual styles are preloaded before frontend composition to avoid first-paint resizing', () => {
  const baseCss = indexHtml.indexOf('data-nevo-seller-workspace-v2');
  const nativeCss = indexHtml.indexOf('data-nevo-seller-telegram-native');
  const compositionScript = indexHtml.indexOf('js/frontend-composition.js');
  assert.notEqual(baseCss, -1);
  assert.notEqual(nativeCss, -1);
  assert.notEqual(compositionScript, -1);
  assert.ok(baseCss < compositionScript);
  assert.ok(nativeCss < compositionScript);
});
