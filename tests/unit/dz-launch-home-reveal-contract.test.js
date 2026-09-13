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

test('buyer reveal fades only the splash while the painted Home stays static', () => {
  assert.match(runtime, /function\s+runBuyerSplashFade\s*\(/);
  assert.doesNotMatch(runtime, /function\s+startBuyerHomeEntrance\s*\(/,
    'the full Home surface must not be promoted/rasterized during splash fade');
  const revealStart = runtime.indexOf('function revealBuyer');
  const revealEnd = runtime.indexOf('function revealControl', revealStart);
  const revealSlice = revealStart >= 0 && revealEnd > revealStart
    ? runtime.slice(revealStart, revealEnd)
    : '';
  assert.ok(revealSlice, 'buyer reveal implementation must exist');
  assert.match(revealSlice, /runBuyerSplashFade\(s,exit\)/,
    'buyer reveal must keep splash fade as the single compositor animation');
  assert.doesNotMatch(revealSlice, /startBuyerHomeEntrance/,
    'buyer reveal must not animate the whole Home surface');
});

test('no-runtime CSS fail-open remains a strict 1600ms emergency fallback', () => {
  assert.match(css, /dzLaunchCssFailOpen[\s\S]*1600ms|1600ms[\s\S]*dzLaunchCssFailOpen/);
});
