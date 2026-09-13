'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/runtime-stability.js'), 'utf8');

test('launch haptic is one soft first-session impact with repeat/reduced/hidden guards', () => {
  assert.match(runtime, /function\s+scheduleFirstLaunchHaptic\s*\(/, 'runtime must own one bounded launch haptic scheduler');
  assert.match(runtime, /hapticImpact\(['"]soft['"]\)/, 'launch must use one soft Telegram impact');
  assert.match(runtime, /document\.visibilityState\s*===\s*['"]hidden['"]/, 'hidden documents must suppress launch haptic');
  assert.match(runtime, /launchSeen|hasSeenLaunch/, 'repeat-session state must gate the launch haptic');
  assert.match(runtime, /reducedMotion|prefers-reduced-motion/, 'reduced-motion state must gate the launch haptic');
  assert.doesNotMatch(runtime, /DZ_LAUNCH_PULSE_STEPS|launchPulsePlayed|playLaunchPulse|forEach\s*\(\s*step\s*=>/, 'legacy multi-pulse ramp must be retired');
});
