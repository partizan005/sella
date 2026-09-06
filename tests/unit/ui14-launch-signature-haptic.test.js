const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/runtime-stability.js'), 'utf8');

test('DZ launch signature rises from soft to heavy across about 1.7 seconds', () => {
  assert.match(source, /const DZ_LAUNCH_RAMP_DURATION_MS = 1700;/);
  assert.match(source, /\{ delay: 0, style: 'soft' \}/);
  assert.match(source, /\{ delay: 420, style: 'soft' \}/);
  assert.match(source, /\{ delay: 760, style: 'light' \}/);
  assert.match(source, /\{ delay: 1040, style: 'light' \}/);
  assert.match(source, /\{ delay: 1270, style: 'medium' \}/);
  assert.match(source, /\{ delay: 1460, style: 'medium' \}/);
  assert.match(source, /\{ delay: 1620, style: 'heavy' \}/);
  assert.doesNotMatch(source, /style: 'rigid'/);
  assert.match(source, /const DZ_LAUNCH_FINALIZE_MS = 1220;/);
});

test('launch signature starts during begin as soon as DZ is shown, not after ready', () => {
  const beginIndex = source.indexOf('async function begin');
  const pulseIndex = source.indexOf('playLaunchPulse();', beginIndex);
  const sessionIndex = source.indexOf('waitForSession', beginIndex);
  assert.ok(beginIndex >= 0 && pulseIndex > beginIndex && pulseIndex < sessionIndex,
    'launch pulse must start in begin before waiting for session/catalog');

  const closeStart = source.indexOf('function closeSplash');
  const closeEnd = source.indexOf('function applySuperadminTheme', closeStart);
  const closeSection = source.slice(closeStart, closeEnd > closeStart ? closeEnd : source.length);
  assert.doesNotMatch(closeSection, /playLaunchPulse\(\)/,
    'ready/finalize path must not start a second haptic ramp');
});

test('launch signature remains one marketplace-only event and is not replayed on focus/visibility', () => {
  assert.match(source, /let launchPulsePlayed = false;/);
  assert.match(source, /function isMarketplaceSurface\(\)/);
  assert.equal((source.match(/playLaunchPulse\(\);/g) || []).length, 1);
  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /playLaunchPulse\(\)/);
});
