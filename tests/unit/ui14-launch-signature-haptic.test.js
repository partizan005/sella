const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/runtime-stability.js'), 'utf8');

test('DZ launch signature is a one-way rising ramp that ends with medium impact', () => {
  assert.match(source, /const DZ_LAUNCH_RAMP_DURATION_MS = 1220;/);
  assert.match(source, /const DZ_LAUNCH_PULSE_STEPS = Object\.freeze\(\[/);
  assert.match(source, /\{ delay: 0, style: 'soft' \}/);
  assert.match(source, /\{ delay: 300, style: 'soft' \}/);
  assert.match(source, /\{ delay: 540, style: 'soft' \}/);
  assert.match(source, /\{ delay: 730, style: 'light' \}/);
  assert.match(source, /\{ delay: 880, style: 'light' \}/);
  assert.match(source, /\{ delay: 1000, style: 'light' \}/);
  assert.match(source, /\{ delay: 1100, style: 'medium' \}/);
  assert.doesNotMatch(source, /style: 'heavy'|style: 'rigid'/);
});

test('launch signature remains one marketplace-only event and is not replayed on focus/visibility', () => {
  assert.match(source, /let launchPulsePlayed = false;/);
  assert.match(source, /function isMarketplaceSurface\(\)/);
  assert.equal((source.match(/playLaunchPulse\(\);/g) || []).length, 1);
  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /playLaunchPulse\(\)/);
});
