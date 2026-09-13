'use strict';

const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp/js/runtime-stability.js');
const legacyCssPath = path.join(ROOT, 'webapp/css/dz-launch-loading.css');
const source = fs.readFileSync(runtimePath, 'utf8');

test('first marketplace launch waits for the existing marketplace boot under the bounded fail-open', () => {
  assert.match(source, /window\.NEVO_MARKETPLACE_BOOT/, 'launch must adopt the existing marketplace boot promise');
  assert.match(source, /BUYER_HARD_BOOT_LIMIT_MS\s*=\s*1600/, 'marketplace wait must stay bounded by the 1600ms fail-open');
  assert.match(source, /Promise\.race\([\s\S]*effectiveTask[\s\S]*sleep\(maxTaskWaitMs\)/, 'launch must race marketplace readiness with the bounded timeout');
  assert.doesNotMatch(source, /DZ_MARKETPLACE_BOOT_WAIT_MS\s*=\s*7000/, 'retired 7s launch wait must not return');
  assert.doesNotMatch(source, /DZ_MARKETPLACE_HARD_BOOT_TIMEOUT_MS\s*=\s*8500/, 'retired 8.5s launch timeout must not return');
});

test('legacy animated launch stylesheet stays retired', () => {
  assert.equal(fs.existsSync(legacyCssPath), false, 'legacy breathe/glow launch stylesheet must remain deleted');
  assert.doesNotMatch(source, /dz-launch-finalizing|DZ_LAUNCH_RAMP_DURATION_MS|ensureLaunchLoadingStyle/);
});

test('focus and visibility recovery never restart the full launch experience', () => {
  const resumeSection = source.slice(source.indexOf("document.addEventListener('visibilitychange'"));
  assert.doesNotMatch(resumeSection, /finishAfter\(|NEVO_MARKETPLACE_BOOT/);
});
