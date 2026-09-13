'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);
const runtimeCss = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/runtime-stability.css'),
  'utf8'
);

test('first launch transfers fail-open ownership from CSS to the user-visible runtime clock', () => {
  assert.match(runtime, /SESSION_KEY='dz-launch-seen-v6'/,
    'corrected launch policy must use a fresh session marker');
  assert.match(runtime, /function\s+claim\s*\(/,
    'runtime must explicitly claim buyer launch ownership');
  assert.match(runtime, /classList\.add\('dz-launch-runtime-owned'\)/,
    'runtime ownership must be observable on the root');
  assert.match(runtime, /state\.visibleAt=Date\.now\(\)/,
    'runtime ownership must start the visible clock when it is claimed');
  assert.match(runtime, /style\.setProperty\('animation','none'\)/,
    'runtime must cancel the early CSS watchdog after taking ownership');
  assert.match(runtime, /async function begin[\s\S]*\.init\([\s\S]*claim\(\)[\s\S]*armHard\(options\)/,
    'buyer visible clock must start only after Telegram ready/init has been requested');
  assert.match(runtime, /FIRST_READY_LIMIT=2600/,
    'first-launch readiness must remain bounded');
  assert.match(runtime, /FIRST_TOTAL_LIMIT=2900/,
    'the full first-launch envelope must reserve the 300ms exit');
  assert.match(runtimeCss, /dzLaunchCssFailOpen[\s\S]*1600ms|1600ms[\s\S]*dzLaunchCssFailOpen/,
    'CSS watchdog must remain as the no-runtime fallback');
});
