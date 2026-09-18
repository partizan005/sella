'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const homeRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/control-plane-runtime.js'), 'utf8');
const storeRuntime = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-store-control-plane.js'), 'utf8');
const superadmin = fs.readFileSync(path.join(ROOT, 'webapp/superadmin.html'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/superadmin-visual-reconciliation.css'), 'utf8');
const coreComposition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-core-composition.js'), 'utf8');
const buyerComposition = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-buyer-experience-composition.js'), 'utf8');

test('Home Control Plane panel is mutually exclusive with every other Superadmin tab', () => {
  assert.match(homeRuntime, /panel\.hidden = true;/);
  assert.match(homeRuntime, /querySelectorAll\('#mainContent > \.superadmin-tab-panel'\)/);
  assert.match(homeRuntime, /item\.hidden = !selected;/);
  assert.match(homeRuntime, /panel\.classList\.remove\('active'\);/);
  assert.match(homeRuntime, /return originalSwitchTab\.apply\(this, arguments\);/);
});

test('seller logos always retain an initial fallback when assets are invalid or broken', () => {
  assert.match(superadmin, /function sellerAvatarMarkup\(seller\)/);
  assert.match(superadmin, /seller-avatar-resilient/);
  assert.match(superadmin, /data-seller-logo/);
  assert.match(superadmin, /img\.addEventListener\('error', removeBrokenLogo/);
  assert.match(css, /body\.superadmin-app \.seller-avatar-resilient > img/);
});

test('store merchandising logos keep the store initial behind remote images', () => {
  assert.match(storeRuntime, /avatar\.textContent = initial;/);
  assert.match(storeRuntime, /image\.addEventListener\('error', function \(\) \{ image\.remove\(\); \}/);
  assert.match(css, /body\.superadmin-app \.dz-store-control-avatar > img/);
});

test('compact Superadmin removes duplicate mobile status chrome and stray health glyph', () => {
  assert.match(css, /body\.superadmin-app \.superadmin-health-chevron\s*\{\s*display:\s*none;/);
  assert.match(css, /@media \(max-width: 520px\)[\s\S]*?\.superadmin-system-pill\s*\{\s*display:\s*none;/);
  assert.match(css, /grid-template-columns:\s*auto minmax\(0, 1fr\) auto;/);
});

test('UAT-corrected Superadmin assets are cache-busted', () => {
  assert.match(superadmin, /superadmin-visual-reconciliation\.css\?v=SUPERADMIN1\.1/);
  assert.match(superadmin, /data-build="SUPERADMIN2A\.2"/);
  assert.match(coreComposition, /control-plane-runtime\.js\?v=SUPERADMIN1\.1/);
  assert.match(buyerComposition, /dz-store-control-plane\.js\?v=SUPERADMIN2A\.0/);
});
