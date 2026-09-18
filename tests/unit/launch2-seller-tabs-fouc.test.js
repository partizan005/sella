'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-core-composition.js'), 'utf8');
const tabsPolish = fs.readFileSync(path.join(ROOT, 'webapp/css/launch2-seller-tabs-polish.css'), 'utf8');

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
  assert.match(composition, /launch2-seller-tabs-polish\.css\?v=LAUNCH2\.2/);
  assert.match(composition, /await Promise\.all\([\s\S]*ensureStyleReady[\s\S]*\)/);
  const styleGate = composition.indexOf('await Promise.all');
  const sellerRuntime = composition.indexOf('seller-workspace-runtime.js');
  assert.ok(styleGate !== -1 && sellerRuntime !== -1 && styleGate < sellerRuntime);
});
