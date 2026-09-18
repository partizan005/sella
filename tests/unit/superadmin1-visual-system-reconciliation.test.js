'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/superadmin-visual-reconciliation.css'), 'utf8');
const html = fs.readFileSync(path.join(ROOT, 'webapp/superadmin.html'), 'utf8');

test('Superadmin visual reconciliation is scoped to the Superadmin app', () => {
  const scopedRules = css.match(/body\.superadmin-app/g) || [];
  assert.ok(scopedRules.length >= 20, 'visual overrides must remain scoped to Superadmin');
  assert.doesNotMatch(css, /(^|\n)\s*\.dz-category-control-card\s*\{/);
});

test('Home, Store and Category Control Plane surfaces use canonical Superadmin tokens', () => {
  for (const selector of [
    '.nevo-control-banner-card',
    '.dz-store-control-card',
    '.dz-category-control-card'
  ]) {
    assert.ok(css.includes(selector), `${selector} must be reconciled`);
  }
  for (const token of ['--sa-surface', '--sa-surface-soft', '--sa-text', '--sa-text-secondary', '--sa-border', '--sa-accent']) {
    assert.ok(css.includes(token), `${token} must be used by reconciliation`);
  }
});

test('Category dark-mode regression is explicitly covered without legacy theme ownership', () => {
  assert.match(css, /body\.superadmin-app \.dz-category-control-card/);
  assert.match(css, /background:\s*var\(--sa-surface\)/);
  assert.match(css, /body\.superadmin-app \.dz-category-input/);
  assert.match(css, /background:\s*var\(--sa-surface-soft\)/);
  assert.doesNotMatch(css, /\[data-nevo-theme="dark"\]/);
});

test('refresh visibility and mobile dock polish preserve canonical icon ownership', () => {
  assert.match(css, /body\.superadmin-app \.superadmin-refresh-button svg/);
  assert.match(css, /stroke-width:\s*2\.2/);
  assert.match(css, /scroll-padding-inline:\s*28vw/);
  assert.match(html, /centerSuperadminDockButton/);
  assert.match(html, /scrollIntoView\(\{/);
  assert.doesNotMatch(html, /<svg[^>]*refresh/i);
});

test('Superadmin shell cache-busts only the dedicated visual reconciliation layer', () => {
  assert.match(html, /superadmin-visual-reconciliation\.css\?v=SUPERADMIN1\.0/);
  assert.match(html, /data-build="SUPERADMIN1\.0"/);
});
