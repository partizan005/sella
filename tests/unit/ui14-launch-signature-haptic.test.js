const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/runtime-stability.js'), 'utf8');

test('DZ launch pulse is one marketplace-only soft-to-light signature', () => {
  assert.match(source, /const DZ_LAUNCH_PULSE_DELAY_MS = 105;/);
  assert.match(source, /let launchPulsePlayed = false;/);
  assert.match(source, /function isMarketplaceSurface\(\)/);
  assert.match(source, /window\.hapticImpact\('soft'\)/);
  assert.match(source, /window\.hapticImpact\('light'\)/);
  assert.match(source, /window\.setTimeout\([\s\S]*DZ_LAUNCH_PULSE_DELAY_MS/);
  assert.equal((source.match(/playLaunchPulse\(\);/g) || []).length, 1);
});

test('launch pulse is tied to runtime ready, not focus or visibility resume', () => {
  const readyIndex = source.indexOf("root.classList.add('nevo-runtime-ready');");
  const pulseIndex = source.indexOf('playLaunchPulse();');
  assert.ok(readyIndex >= 0 && pulseIndex > readyIndex, 'pulse must run after runtime becomes ready');

  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /playLaunchPulse\(\)/);
});
