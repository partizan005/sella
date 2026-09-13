'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('first-launch readiness timeout preserves a separately reserved visible fade budget', () => {
  assert.match(runtime, /SESSION_KEY='dz-launch-seen-v6'/);
  assert.match(runtime, /FIRST_READY_LIMIT=2600/);
  assert.match(runtime, /FIRST_TOTAL_LIMIT=2900/);
  assert.match(runtime, /function\s+buyerReadinessLimitMs\s*\(/);
  assert.match(runtime, /function\s+buyerHardBootLimitMs\s*\(/);
  assert.match(runtime, /closeSplash\(\{minVisibleMs:0,exitMs:policy\.exitMs\}\)/);
  assert.doesNotMatch(runtime, /Math\.min\(remaining,policy\.exitMs\)/,
    'the hard readiness deadline must never collapse the reserved exit fade');
});

test('first-launch Home entrance remains perceptible but restrained', () => {
  assert.match(runtime, /HOME_ENTRANCE_MS=360/);
  assert.match(runtime, /opacity='0\.92'/);
  assert.match(runtime, /translateY\(6px\)/);
});
