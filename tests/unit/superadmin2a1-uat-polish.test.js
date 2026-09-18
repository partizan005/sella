'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const html = fs.readFileSync(path.join(ROOT, 'webapp/superadmin.html'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/superadmin-control-center-v2.css'), 'utf8');
const icons = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-icons.js'), 'utf8');

test('online count lives in the sticky Superadmin header, not in Overview', () => {
  assert.ok(html.includes('class="superadmin-online-counter"'));
  assert.ok(html.includes('id="statOnline">0</strong>'));
  assert.ok(!html.includes('class="superadmin-health-row"'));
});

test('online counter is neutral and compact rather than a green health card', () => {
  assert.ok(css.includes('.superadmin-online-counter'));
  assert.ok(css.includes('background: var(--sa-surface-soft);'));
  assert.ok(css.includes('font-size: 17px;'));
  assert.ok(css.includes('font-size: 8px;'));
});

test('canonical action-refresh has obvious breaks and arrow corners', () => {
  const expected = '\'action-refresh\': \'<path d="M20.5 7.5v5h-5"/><path d="M19.1 12.5a7.8 7.8 0 0 1-13.6 4.7"/><path d="M3.5 16.5v-5h5"/><path d="M4.9 11.5a7.8 7.8 0 0 1 13.6-4.7"/>\'';
  assert.ok(icons.includes(expected));
  assert.ok(icons.includes("version: 'LAUNCH3C.2'"));
  assert.ok(html.includes('dz-icons.js?v=LAUNCH3C.2'));
});

test('Superadmin renders the larger semantic refresh action', () => {
  assert.ok(html.includes('data-dz-icon="action-refresh"'));
  assert.ok(css.includes('width: 23px;'));
  assert.ok(css.includes('height: 23px;'));
});

test('2A.1 shell cache-bust is explicit', () => {
  assert.ok(html.includes('superadmin-control-center-v2.css?v=SUPERADMIN2A.1'));
  assert.ok(html.includes('data-build="SUPERADMIN2A.1"'));
});
