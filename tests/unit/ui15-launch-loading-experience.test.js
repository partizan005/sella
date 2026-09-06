const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp/js/runtime-stability.js');
const cssPath = path.join(ROOT, 'webapp/css/dz-launch-loading.css');
const source = fs.readFileSync(runtimePath, 'utf8');

test('initial marketplace launch waits for the existing catalog boot with bounded fail-open timing', () => {
  assert.match(source, /const DZ_MARKETPLACE_BOOT_WAIT_MS = 7000;/);
  assert.match(source, /const DZ_MARKETPLACE_HARD_BOOT_TIMEOUT_MS = 8500;/);
  assert.match(source, /let marketplaceLaunchWaitConsumed = false;/);
  assert.match(source, /window\.NEVO_MARKETPLACE_BOOT/);
  assert.match(source, /marketplaceLaunchWaitConsumed = true;/);
  assert.match(source, /setStatus\('ЗАГРУЖАЕМ ТОВАРЫ'\)/);
  assert.match(source, /setStatus\('ГОТОВО'\)/);
  assert.match(source, /dz-launch-finalizing/);
  assert.match(source, /DZ_LAUNCH_RAMP_DURATION_MS/);
});

test('launch animation is a separate first-entry presentation layer with reduced-motion support', () => {
  assert.equal(fs.existsSync(cssPath), true, 'DZ launch animation stylesheet must exist');
  const css = fs.readFileSync(cssPath, 'utf8');
  assert.match(source, /data-dz-launch-loading/);
  assert.match(source, /\.\/css\/dz-launch-loading\.css\?v=UI15\.0/);
  assert.match(css, /@keyframes dzLaunchBreathe/);
  assert.match(css, /@keyframes dzLaunchGlow/);
  assert.match(css, /#nevoBootSplash\.dz-launch-finalizing/);
  assert.match(css, /@media \(prefers-reduced-motion: reduce\)/);
});

test('focus and visibility recovery never restart the full launch experience', () => {
  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /finishAfter\(|NEVO_MARKETPLACE_BOOT|ensureLaunchLoadingStyle\(/);
});
