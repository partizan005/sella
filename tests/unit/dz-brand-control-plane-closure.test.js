'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const controlPlane = fs.readFileSync(path.join(ROOT, 'webapp/js/control-plane-runtime.js'), 'utf8');
const superadmin = fs.readFileSync(path.join(ROOT, 'webapp/superadmin.html'), 'utf8');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-core-composition.js'), 'utf8');

test('buyer-facing banner fallback uses DZ branding', () => {
  assert.match(controlPlane, /banner\.kicker \|\| 'DZ'/);
  assert.doesNotMatch(controlPlane, /banner\.kicker \|\| 'NEVO'/);
});

test('superadmin seller contact fallback routes through canonical DZ bot', () => {
  assert.match(superadmin, /https:\/\/t\.me\/dz_app_bot\?start=contact_\$\{escUrlPart\(s\.telegram_id\)\}/);
  assert.doesNotMatch(superadmin, /https:\/\/t\.me\/nevo_app_bot\?start=contact_/);
});

test('Control Plane runtime cache key advances with the current control authority', () => {
  assert.match(composition, /control-plane-runtime\.js\?v=SUPERADMIN2C\.0/);
});
