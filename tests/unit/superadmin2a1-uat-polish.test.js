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

test('canonical refresh has one arrow and a clearly broken circular arc', () => {
  const expected = 'refresh: \'<path d="M20 4.5v5h-5"/><path d="M20 9.5A8 8 0 1 0 17.6 16"/>\'';
  assert.ok(icons.includes(expected));
  assert.ok(icons.includes("version: 'LAUNCH3C.3'"));
  assert.ok(html.includes('dz-icons.js?v=LAUNCH3C.3'));
});

test('Superadmin renders the larger canonical refresh action', () => {
  assert.ok(html.includes('data-dz-icon="refresh"'));
  assert.ok(css.includes('width: 23px;'));
  assert.ok(css.includes('height: 23px;'));
});

test('2A.2 shell cache-bust is explicit', () => {
  assert.ok(html.includes('superadmin-control-center-v2.css?v=SUPERADMIN2A.2'));
  assert.ok(html.includes('data-build="SUPERADMIN2A.2"'));
});
