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

test('first launch owns a bounded readiness window plus a preserved fade budget', () => {
  assert.match(runtime, /FIRST_READY_LIMIT\s*=\s*2600/);
  assert.match(runtime, /FIRST_TOTAL_LIMIT\s*=\s*2900/);
  assert.match(runtime, /REPEAT_LIMIT\s*=\s*1600/);
  assert.match(runtime, /function\s+buyerReadinessLimitMs\s*\(/);
  assert.match(runtime, /function\s+buyerHardBootLimitMs\s*\(/);
  assert.match(runtime, /waitForBuyerHomeReady\s*\(/);
  assert.match(runtime, /waitForBuyerPaint\s*\(/);
});

test('buyer reveal starts the subtle Home entrance before the splash fades', () => {
  assert.match(runtime, /function\s+startBuyerHomeEntrance\s*\(/);
  const entranceIndex = runtime.indexOf('startBuyerHomeEntrance(');
  const hideIndex = runtime.indexOf("s.classList.add('nevo-splash-hide')");
  assert.ok(entranceIndex >= 0, 'Home entrance helper must exist');
  assert.ok(hideIndex >= 0, 'splash hide must exist');
  assert.ok(entranceIndex < hideIndex, 'Home entrance must start before splash fade');
});

test('Home entrance is restrained, perceptible, and disabled for reduced motion', () => {
  assert.match(runtime, /translateY\(6px\)/);
  assert.match(runtime, /opacity='0\.92'/);
  assert.match(runtime, /HOME_ENTRANCE_MS\s*=\s*360/);
  assert.match(runtime, /startBuyerHomeEntrance[\s\S]*reduced\(\)/);
});

test('no-runtime CSS fail-open remains a strict 1600ms emergency fallback', () => {
  assert.match(css, /dzLaunchCssFailOpen[\s\S]*1600ms|1600ms[\s\S]*dzLaunchCssFailOpen/);
});
