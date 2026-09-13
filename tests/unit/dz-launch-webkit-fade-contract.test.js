'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('first launch reserves the full exit fade instead of shrinking it with remaining boot budget', () => {
  assert.match(runtime, /SESSION_KEY='dz-launch-seen-v6'/,
    'a fresh session marker must exercise the corrected first-launch path');
  assert.match(runtime, /FIRST_READY_LIMIT=2600/);
  assert.match(runtime, /FIRST_TOTAL_LIMIT=2900/);
  const revealStart = runtime.indexOf('function revealBuyer');
  const revealEnd = runtime.indexOf('function revealControl', revealStart);
  const reveal = revealStart >= 0 && revealEnd > revealStart
    ? runtime.slice(revealStart, revealEnd)
    : '';
  assert.ok(reveal, 'buyer reveal implementation must exist');
  assert.doesNotMatch(reveal, /Math\.min\(remaining,policy\.exitMs\)/,
    'exit fade must not be reduced by elapsed readiness time');
  assert.match(reveal, /Math\.min\(policy\.exitMs,/,
    'exit duration may still be clamped to the launch policy itself');
});

test('buyer splash fade forces an opaque WebKit layout state before opacity zero', () => {
  assert.match(runtime, /function\s+runBuyerSplashFade\s*\(/,
    'buyer runtime must own an explicit fade helper');
  assert.match(runtime,
    /setProperty\(['"]transition['"],\s*['"]none['"],\s*['"]important['"]\)/,
    'runtime must clear legacy transitions before establishing the start state');
  assert.match(runtime,
    /setProperty\(['"]opacity['"],\s*['"]1['"],\s*['"]important['"]\)/,
    'runtime must establish an opaque start state explicitly');
  assert.match(runtime, /void\s+s\.offsetWidth/,
    'runtime must force WebKit to commit the opaque layout state');
  assert.match(runtime,
    /setProperty\(['"]opacity['"],\s*['"]0['"],\s*['"]important['"]\)/,
    'runtime must then animate to transparent');
});

test('buyer runtime keeps splash composited through the explicit fade and avoids the legacy hide class', () => {
  assert.match(runtime,
    /setProperty\(['"]visibility['"],\s*['"]visible['"],\s*['"]important['"]\)/,
    'runtime must keep the layer visible while opacity animates');
  assert.match(runtime,
    /setProperty\(['"]pointer-events['"],\s*['"]none['"]\)/,
    'fading splash must stop intercepting input');
  const helperStart = runtime.indexOf('function runBuyerSplashFade');
  const helperEnd = runtime.indexOf('function revealControl', helperStart);
  const buyerSlice = helperStart >= 0 && helperEnd > helperStart
    ? runtime.slice(helperStart, helperEnd)
    : '';
  assert.ok(buyerSlice, 'buyer fade/reveal slice must exist');
  assert.doesNotMatch(buyerSlice, /classList\.add\(['"]nevo-splash-hide['"]\)/,
    'buyer fade must not rely on the legacy class transition path');
});

test('buyer fade uses perceptually even linear opacity on iOS', () => {
  const helperStart = runtime.indexOf('function runBuyerSplashFade');
  const helperEnd = runtime.indexOf('function revealBuyer', helperStart);
  const helper = helperStart >= 0 && helperEnd > helperStart
    ? runtime.slice(helperStart, helperEnd)
    : '';
  assert.ok(helper, 'buyer fade helper must exist');
  assert.match(helper, /opacity \$\{exit\}ms linear/,
    'iOS fade must use linear opacity instead of a front-loaded easing curve');
  assert.doesNotMatch(helper, /cubic-bezier\(0\.22,1,0\.36,1\)/,
    'front-loaded easing must not return to the buyer splash fade');
});

test('buyer splash is removed by opacity transitionend with a fallback timer', () => {
  const helperStart = runtime.indexOf('function runBuyerSplashFade');
  const helperEnd = runtime.indexOf('function revealBuyer', helperStart);
  const helper = helperStart >= 0 && helperEnd > helperStart
    ? runtime.slice(helperStart, helperEnd)
    : '';
  assert.ok(helper, 'buyer fade helper must exist');
  assert.match(helper, /addEventListener\(['"]transitionend['"]/,
    'normal removal must follow the completed opacity transition');
  assert.match(helper, /propertyName\s*!==\s*['"]opacity['"]/,
    'transitionend handler must ignore unrelated properties');
  assert.match(helper, /setTimeout\([^)]*finishRemoval[^)]*,\s*exit\s*\+\s*120\)/,
    'a bounded fallback timer must remain for broken or suppressed transition events');
});

test('temporary iOS launch diagnostics do not ship in the production runtime', () => {
  assert.doesNotMatch(runtime, /dz_launch_diag/);
  assert.doesNotMatch(runtime, /DIAG_ENABLED/);
  assert.doesNotMatch(runtime, /__DZ_LAUNCH_DIAG__/);
  assert.doesNotMatch(runtime, /DZ DIAG/);
  assert.doesNotMatch(runtime, /dz-launch-diag-last-v1/);
});
