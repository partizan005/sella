'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('first-launch readiness timeout preserves the visible fade budget', () => {
  assert.match(runtime, /FIRST_READY_LIMIT\s*=\s*2600/);
  assert.match(runtime, /FIRST_TOTAL_LIMIT\s*=\s*2900/);
  assert.match(runtime, /function\s+buyerReadinessLimitMs\s*\(/);
  assert.match(runtime, /function\s+buyerHardBootLimitMs\s*\(/);
  assert.match(runtime, /closeSplash\(\{\s*minVisibleMs:\s*0,\s*exitMs:\s*policy\.exitMs\s*\}\)/);
});

test('first-launch Home entrance remains perceptible but restrained', () => {
  assert.match(runtime, /HOME_ENTRANCE_MS\s*=\s*360/);
  assert.match(runtime, /opacity='0\.92'/);
  assert.match(runtime, /translateY\(6px\)/);
});
