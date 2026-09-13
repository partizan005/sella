'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);
const css = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/runtime-stability.css'),
  'utf8'
);

test('first launch owns a longer bounded readiness window while repeat remains short', () => {
  assert.match(runtime, /BUYER_FIRST_LAUNCH_HARD_BOOT_LIMIT_MS\s*=\s*2600/);
  assert.match(runtime, /BUYER_REPEAT_HARD_BOOT_LIMIT_MS\s*=\s*1600/);
  assert.match(runtime, /function\s+buyerHardBootLimitMs\s*\(/);
  assert.match(runtime, /waitForBuyerHomeReady\s*\(/);
  assert.match(runtime, /waitForBuyerPaint\s*\(/);
});

test('buyer reveal starts the subtle Home entrance before the splash fades', () => {
  assert.match(runtime, /function\s+startBuyerHomeEntrance\s*\(/);
  const entranceIndex = runtime.indexOf('startBuyerHomeEntrance(');
  const hideIndex = runtime.indexOf("splash.classList.add('nevo-splash-hide')");
  assert.ok(entranceIndex >= 0, 'Home entrance helper must exist');
  assert.ok(hideIndex >= 0, 'splash hide must exist');
  assert.ok(entranceIndex < hideIndex, 'Home entrance must start before splash fade');
});

test('Home entrance is subtle, 300ms, and disabled for reduced motion', () => {
  assert.match(runtime, /translateY\(5px\)/);
  assert.match(runtime, /HOME_ENTRANCE_MS\s*=\s*300/);
  assert.match(runtime, /startBuyerHomeEntrance[\s\S]*prefersReducedMotion\(\)/);
});

test('no-runtime CSS fail-open remains a strict 1600ms emergency fallback', () => {
  assert.match(css, /dzLaunchCssFailOpen[\s\S]*1600ms|1600ms[\s\S]*dzLaunchCssFailOpen/);
});
