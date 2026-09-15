const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/runtime-stability.js'), 'utf8');

function readPulseSteps() {
  const match = source.match(/const DZ_LAUNCH_PULSE_STEPS = Object\.freeze\(\[([\s\S]*?)\]\);/);
  assert.ok(match, 'launch pulse steps must exist');
  return [...match[1].matchAll(/\{ delay: (\d+), style: '(soft|light|medium|heavy)' \}/g)]
    .map(([, delay, style]) => ({ delay: Number(delay), style }));
}

test('DZ launch signature is a dense continuous-feeling ramp from soft to heavy', () => {
  assert.match(source, /const DZ_LAUNCH_RAMP_DURATION_MS = 1800;/);
  const steps = readPulseSteps();
  assert.ok(steps.length >= 22, `expected at least 22 haptic steps, got ${steps.length}`);
  assert.deepEqual(steps[0], { delay: 0, style: 'soft' });
  assert.equal(steps.at(-1).style, 'heavy');
  assert.ok(steps.at(-1).delay >= 1650 && steps.at(-1).delay <= 1780,
    `expected final heavy near the end of the ramp, got ${steps.at(-1).delay}ms`);

  const ranks = { soft: 0, light: 1, medium: 2, heavy: 3 };
  for (let index = 1; index < steps.length; index += 1) {
    const gap = steps[index].delay - steps[index - 1].delay;
    assert.ok(gap > 0 && gap <= 120, `gap ${gap}ms must remain dense and forward-only`);
    assert.ok(ranks[steps[index].style] >= ranks[steps[index - 1].style],
      'haptic strength must never step backwards');
  }
  assert.ok(steps.some(step => step.style === 'light'));
  assert.ok(steps.some(step => step.style === 'medium'));
  assert.ok(steps.filter(step => step.style === 'heavy').length >= 2);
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

test('dense ramp stops emitting if the launch surface is no longer visible', () => {
  const pulseStart = source.indexOf('function playLaunchPulse');
  const pulseEnd = source.indexOf("root.classList.add('nevo-runtime-booting')", pulseStart);
  const pulseSection = source.slice(pulseStart, pulseEnd > pulseStart ? pulseEnd : source.length);
  assert.match(pulseSection, /root\.classList\.contains\('nevo-runtime-booting'\)/);
});

test('launch signature remains one marketplace-only event and is not replayed on focus/visibility', () => {
  assert.match(source, /let launchPulsePlayed = false;/);
  assert.match(source, /function isMarketplaceSurface\(\)/);
  assert.equal((source.match(/playLaunchPulse\(\);/g) || []).length, 1);
  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /playLaunchPulse\(\)/);
});
