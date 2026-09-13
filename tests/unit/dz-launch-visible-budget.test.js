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
  assert.match(runtime, /LAUNCH_SESSION_KEY\s*=\s*['"]dz-launch-seen-v3['"]/, 'corrected launch policy must use a fresh session marker');
  assert.match(runtime, /function\s+claimBuyerLaunchRuntime\s*\(/, 'runtime must explicitly claim launch ownership');
  assert.match(runtime, /classList\.add\(['"]dz-launch-runtime-owned['"]\)/, 'runtime ownership must be observable on the root');
  assert.match(runtime, /launchState\.visibleAt\s*=\s*Date\.now\(\)/, 'runtime ownership must start the visible clock when it is claimed');
  assert.match(runtime, /style\.setProperty\(['"]animation['"],\s*['"]none['"]/, 'runtime must cancel the early CSS watchdog after taking ownership');
  assert.match(runtime, /async function begin[\s\S]*telegram[\s\S]*\.init[\s\S]*claimBuyerLaunchRuntime\(\)[\s\S]*armHardBootTimer\(options\)/, 'buyer visible clock must start only after Telegram ready/init has been requested');
  assert.match(runtime, /setTimeout\([\s\S]*BUYER_HARD_BOOT_LIMIT_MS\)/, 'runtime-owned fail-open must get a fresh bounded 1600ms budget');
  assert.doesNotMatch(runtime, /function armHardBootTimer[\s\S]{0,700}claimBuyerLaunchRuntime\(\)/, 'pre-ready watchdog setup must not consume the visible-time budget');
  assert.doesNotMatch(runtime, /BUYER_HARD_BOOT_LIMIT_MS\s*-\s*\(Date\.now\(\)\s*-\s*deadlineStartedAt\)/, 'runtime fail-open must not consume hidden navigation time');
  assert.match(runtimeCss, /dzLaunchCssFailOpen[\s\S]*1600ms|1600ms[\s\S]*dzLaunchCssFailOpen/, 'CSS watchdog must remain as the no-runtime fallback');
});
