const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/runtime-stability.js'), 'utf8');

test('DZ launch pulse is a soft four-step rising wave across about 400ms', () => {
  assert.match(source, /const DZ_LAUNCH_PULSE_STEPS = Object\.freeze\(\[/);
  assert.match(source, /\{ delay: 0, style: 'soft' \}/);
  assert.match(source, /\{ delay: 90, style: 'soft' \}/);
  assert.match(source, /\{ delay: 220, style: 'light' \}/);
  assert.match(source, /\{ delay: 390, style: 'light' \}/);
  assert.doesNotMatch(source, /hapticImpact\('medium'\)|hapticImpact\('heavy'\)/);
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
