'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/nevo-control-plane.css'), 'utf8');
const marker = '/* SUPERADMIN-2D.1 — local neutral Home Control Plane ownership. */';
const scoped = css.slice(css.indexOf(marker));

test('Superadmin Home owns theme-aware neutral accents locally', () => {
  assert.notEqual(css.indexOf(marker), -1);
  assert.match(scoped, /--dz-home-control-accent:\s*var\(--sa-text/);
  assert.match(scoped, /--dz-home-control-secondary:\s*color-mix\(/);
  assert.match(scoped, /--dz-home-control-soft:\s*color-mix\(/);
  assert.doesNotMatch(scoped, /--(?:nv|sa)-accent/);
});

test('Hero and promo cards neutralize kickers, gift and edit controls', () => {
  assert.match(scoped, /\.nevo-control-banner-kicker/);
  assert.match(scoped, /\.nevo-control-promo-mark/);
  assert.match(scoped, /\.nevo-control-banner-edit/);
  assert.match(scoped, /color:\s*var\(--dz-home-control-accent\)/);
  assert.match(scoped, /background:\s*var\(--dz-home-control-soft\)/);
});

test('Home editors neutralize focus, primary, toggle and supporting copy states', () => {
  assert.match(scoped, /\.nevo-control-editor-eyebrow/);
  assert.match(scoped, /\.nevo-control-field input:focus/);
  assert.match(scoped, /\.nevo-control-primary-button/);
  assert.match(scoped, /accent-color:\s*var\(--dz-home-control-fill\)/);
  assert.match(scoped, /\.nevo-control-banner-edit:focus-visible/);
  assert.match(scoped, /\.nevo-control-primary-button:disabled/);
  assert.match(scoped, /\.nevo-control-banner-target/);
});

test('neutral override cannot style buyer Home or unrelated Superadmin sections', () => {
  assert.doesNotMatch(scoped, /(?:\.dz-home|#homePage|\.seller-|\.orders-|\.taxonomy-|\.category-|\.notification-)/i);
  assert.match(scoped, /body\.superadmin-app \.nevo-control-home-panel/);
  assert.match(scoped, /body\.superadmin-app > \.nevo-control-editor-overlay/);
});
