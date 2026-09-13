'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('first launch keeps a separate visible-time budget from the absolute fail-open deadline', () => {
  assert.match(runtime, /LAUNCH_SESSION_KEY\s*=\s*['"]dz-launch-seen-v2['"]/, 'launch session marker must be versioned for the corrected policy');
  assert.match(runtime, /visibleAt:\s*Date\.now\(\)/, 'runtime must capture when the launch can actually become visible');
  assert.match(runtime, /const\s+deadlineStartedAt\s*=/, 'absolute fail-open deadline must keep its own navigation clock');
  assert.match(runtime, /const\s+visibleStartedAt\s*=/, 'visual dwell must keep its own visible clock');
  assert.match(runtime, /elapsedHardMs\s*=\s*Math\.max\(0,\s*Date\.now\(\)\s*-\s*deadlineStartedAt\)/, 'hard limit must be measured from navigation');
  assert.match(runtime, /elapsedVisibleMs\s*=\s*Math\.max\(0,\s*Date\.now\(\)\s*-\s*visibleStartedAt\)/, 'first-launch dwell must be measured from visible runtime start');
  assert.match(runtime, /remainingMs\s*=\s*Math\.max\(0,\s*BUYER_HARD_BOOT_LIMIT_MS\s*-\s*elapsedHardMs\)/, 'visible dwell must still clamp to the 1600ms fail-open budget');
});
