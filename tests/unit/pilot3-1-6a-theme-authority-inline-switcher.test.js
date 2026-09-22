'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6A makes DZ appearance the buyer presentation authority', () => {
  const theme = source('webapp/css/theme-appearance.css');
  const card = source('webapp/css/dz-product-card.css');
  const storefront = source('webapp/css/dz-storefront-v2.css');

  assert.match(theme, /html\[data-nevo-theme="light"\][\s\S]*--nv-bg:\s*#f4f6f8/);
  assert.match(theme, /html\[data-nevo-theme="dark"\][\s\S]*--nv-bg:\s*#11161c/);
  assert.doesNotMatch(card, /--tg-theme-/);
  assert.doesNotMatch(storefront, /--tg-theme-/);
  assert.match(card, /background:\s*var\(--nv-surface\)/);
  assert.match(card, /color:\s*var\(--nv-text\)/);
  assert.match(storefront, /background:\s*var\(--nv-bg\)/);
  assert.match(storefront, /color:\s*var\(--nv-text\)/);
});

test('PILOT-3.1.6A renders theme selection inline with three exclusive modes', () => {
  const index = source('webapp/index.html');
  const theme = source('webapp/css/theme-appearance.css');

  assert.match(index, /id="themeInlineControl"/);
  assert.match(index, /data-theme-mode="light"/);
  assert.match(index, /data-theme-mode="dark"/);
  assert.match(index, /data-theme-mode="system"/);
  assert.match(index, />Светлая</);
  assert.match(index, />Тёмная</);
  assert.match(index, />Авто</);
  assert.doesNotMatch(index, /id="themeAppearanceOverlay"/);
  assert.doesNotMatch(index, /onclick="openThemeAppearanceSheet\(\)"/);

  assert.match(theme, /\.theme-inline-segment/);
  assert.match(theme, /grid-template-columns:\s*repeat\(3, minmax\(0, 1fr\)\)/);
  assert.match(theme, /\.theme-inline-option\.is-active/);
  assert.doesNotMatch(theme, /\.theme-appearance-overlay/);
});

test('PILOT-3.1.6A keeps manual light/dark independent from Telegram and system mode adaptive', () => {
  const app = source('webapp/js/marketplace-app.js');

  assert.match(app, /if \(mode === 'system'\) \{[\s\S]*Telegram\.WebApp\.colorScheme/);
  assert.match(app, /return mode === 'dark' \? 'theme-dark-premium' : 'theme-neutral'/);
  assert.match(app, /document\.documentElement\.setAttribute\('data-nevo-theme', resolvedMode\)/);
  assert.match(app, /localStorage\.setItem\('nevo_theme_mode', mode\)/);
  assert.match(app, /function setThemeAppearance\(mode\) \{[\s\S]*applyTheme\(mode\)/);
  assert.doesNotMatch(app, /window\.setTimeout\(closeThemeAppearanceSheet, 120\)/);
});

test('PILOT-3.1.6A cache chain refreshes theme authority assets', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');

  assert.match(index, /theme-appearance\.css\?v=PILOT3\.1\.6A/);
  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6A/);
  assert.match(index, /marketplace-app\.js\?v=PILOT3\.1\.6A/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6A'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6A'/);
  assert.match(buyer, /dz-product-card\.css\?v=PILOT3\.1\.6A/);
  assert.match(buyer, /dz-storefront-v2\.css\?v=PILOT3\.1\.6A/);
});
