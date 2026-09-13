'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('iOS launch diagnostics are explicitly query-gated and force a fresh first-session probe', () => {
  assert.match(runtime, /dz_launch_diag/);
  assert.match(runtime, /DIAG_ENABLED/);
  assert.match(runtime, /sessionStorage\.removeItem\(SESSION_KEY\)/);
});

test('diagnostic probe records real transition events, sampled computed opacity and rAF gaps', () => {
  for (const marker of [
    'transitionrun',
    'transitionstart',
    'transitionend',
    'transitioncancel',
    'getComputedStyle',
    'requestAnimationFrame',
    'rafGaps',
    'samples',
  ]) {
    assert.match(runtime, new RegExp(marker));
  }
});

test('diagnostic probe persists a compact report and renders it only after the launch transition', () => {
  assert.match(runtime, /dz-launch-diag-last-v1/);
  assert.match(runtime, /DZ DIAG/);
  assert.match(runtime, /diagFinalize/);
  assert.match(runtime, /diagRenderPanel/);
});
