const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/runtime-stability.js'), 'utf8');

test('DZ launch pulse is three soft pulse waves across about 900ms', () => {
  assert.match(source, /const DZ_LAUNCH_PULSE_STEPS = Object\.freeze\(\[/);
  assert.match(source, /\{ delay: 0, style: 'soft' \}/);
  assert.match(source, /\{ delay: 110, style: 'light' \}/);
  assert.match(source, /\{ delay: 340, style: 'soft' \}/);
  assert.match(source, /\{ delay: 470, style: 'light' \}/);
  assert.match(source, /\{ delay: 720, style: 'soft' \}/);
  assert.match(source, /\{ delay: 880, style: 'light' \}/);
  assert.doesNotMatch(source, /style: 'medium'|style: 'heavy'/);
  assert.match(source, /DZ_LAUNCH_PULSE_STEPS\.forEach/);
  assert.equal((source.match(/playLaunchPulse\(\);/g) || []).length, 1);
});

test('launch pulse remains one marketplace-only launch event, not focus or visibility resume', () => {
  assert.match(source, /let launchPulsePlayed = false;/);
  assert.match(source, /function isMarketplaceSurface\(\)/);
  const readyIndex = source.indexOf("root.classList.add('nevo-runtime-ready');");
  const pulseIndex = source.indexOf('playLaunchPulse();');
  assert.ok(readyIndex >= 0 && pulseIndex > readyIndex, 'pulse must run after runtime becomes ready');

  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /playLaunchPulse\(\)/);
});
