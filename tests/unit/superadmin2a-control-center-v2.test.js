'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/superadmin-control-center-v2.css'), 'utf8');
const html = fs.readFileSync(path.join(ROOT, 'webapp/superadmin.html'), 'utf8');
const storeRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-store-control-plane.js'), 'utf8');
const buyerComposition = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-buyer-experience-composition.js'), 'utf8');

test('Control Center V2 shell is scoped and cache-busted', () => {
  assert.match(css, /body\.superadmin-app\[data-build\^="SUPERADMIN2A"\]/);
  assert.match(html, /superadmin-control-center-v2\.css\?v=SUPERADMIN2A\.1/);
  assert.match(html, /data-build="SUPERADMIN2A\.1"/);
});

test('overview KPI cards are grouped into one business snapshot surface', () => {
  assert.match(css, /\.superadmin-metrics-grid\s*\{[\s\S]*?border:\s*1px solid var\(--sa-border\)/);
  assert.match(css, /\.superadmin-metric-card\s*\{[\s\S]*?border:\s*0;[\s\S]*?box-shadow:\s*none;/);
  assert.match(css, /\.superadmin-metric-card:nth-child\(odd\)/);
  assert.match(css, /\.superadmin-metric-card:nth-child\(-n \+ 2\)/);
});

test('refresh uses semantic DZ icon authority instead of the generic legacy name', () => {
  assert.match(html, /class="superadmin-refresh-button"[\s\S]*?data-dz-icon="action-refresh"/);
  assert.doesNotMatch(html, /class="superadmin-refresh-button"[\s\S]{0,300}?data-dz-icon="refresh-cw"/);
});

test('store initials support two-word and camelCase shop names', () => {
  assert.match(html, /function storeInitials\(value\)/);
  assert.match(html, /replace\(\/\(\[a-zа-яё\]\)\(\[A-ZА-ЯЁ\]\)\/g, '\$1 \$2'\)/);
  assert.match(html, /return \(first \+ second\)\.toUpperCase\(\)\.slice\(0, 2\)/);
  assert.match(html, /rank-avatar">\$\{escHtml\(storeInitials\(s\.shop_name\)\)\}/);
  assert.match(html, /const initial = escHtml\(storeInitials\(seller && seller\.shop_name\)\)/);
});

test('Store Control reuses the shared initials helper and is cache-busted', () => {
  assert.match(storeRuntime, /typeof window\.DZ_STORE_INITIALS === 'function'/);
  assert.match(storeRuntime, /window\.DZ_STORE_INITIALS\(store\.name\)/);
  assert.match(buyerComposition, /dz-store-control-plane\.js\?v=SUPERADMIN2A\.0/);
});
