'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('buyer splash fade is staged across separate WebKit paint frames', () => {
  assert.match(runtime, /function\s+runBuyerSplashFade\s*\(/,
    'buyer runtime must own an explicit staged fade helper');
  assert.match(runtime,
    /setProperty\(['"]opacity['"],\s*['"]1['"],\s*['"]important['"]\)/,
    'runtime must establish an opaque start state explicitly');
  assert.match(runtime,
    /setProperty\(['"]transition['"],\s*['"]none['"],\s*['"]important['"]\)/,
    'runtime must clear legacy transitions before staging the initial frame');
  assert.match(runtime,
    /requestAnimationFrame\([\s\S]*requestAnimationFrame\([\s\S]*setProperty\(['"]opacity['"],\s*['"]0['"],\s*['"]important['"]\)/,
    'opacity 0 must be applied only after two paint opportunities');
});

test('buyer runtime keeps splash composited until the explicit fade ends', () => {
  assert.match(runtime,
    /setProperty\(['"]visibility['"],\s*['"]visible['"],\s*['"]important['"]\)/,
    'runtime must keep the layer visible while opacity animates');
  assert.match(runtime,
    /setProperty\(['"]pointer-events['"],\s*['"]none['"]\)/,
    'fading splash must stop intercepting input');
  assert.match(runtime,
    /setTimeout\(\(\)=>s\.remove\(\),\s*Math\.max\(0,exit\)\+34\)/,
    'splash must stay mounted through the configured fade plus one paint margin');
});

test('buyer reveal no longer depends on nevo-splash-hide to animate opacity', () => {
  const helperStart = runtime.indexOf('function runBuyerSplashFade');
  const helperEnd = runtime.indexOf('function revealControl', helperStart);
  const buyerSlice = helperStart >= 0 && helperEnd > helperStart
    ? runtime.slice(helperStart, helperEnd)
    : '';
  assert.ok(buyerSlice, 'buyer fade/reveal slice must exist');
  assert.doesNotMatch(buyerSlice, /classList\.add\(['"]nevo-splash-hide['"]\)/,
    'buyer fade must not rely on the legacy class transition path');
});
