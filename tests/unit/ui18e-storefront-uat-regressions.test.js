'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.join(__dirname, '../..');
const bridge = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-storefront-pdp-return.js'), 'utf8');
const css = fs.readFileSync(path.join(ROOT, 'webapp/css/dz-storefront-v2.css'), 'utf8');

test('UI18E direct product open uses the canonical PDP renderer instead of the stale legacy alias', () => {
  assert.match(bridge, /openProductDetail/);
  assert.match(bridge, /_catalog/);
});

test('UI18E replaces the unsupported overflow glyph with stable Telegram-native dots', () => {
  assert.match(bridge, /polishStorefrontChrome/);
  assert.match(bridge, /•••/);
});

test('UI18E localizes audience filter labels without changing canonical filter values', () => {
  assert.match(bridge, /men:\s*'Мужчинам'/);
  assert.match(bridge, /women:\s*'Женщинам'/);
  assert.match(bridge, /unisex:\s*'Унисекс'/);
});

test('UI18E share action is a compact row and never lets its SVG expand to sheet size', () => {
  assert.match(css, /\.dz-storefront-v2-sheet-option\[data-action="share-store"\][\s\S]*display:\s*flex/);
  assert.match(css, /\.dz-storefront-v2-sheet-option\[data-action="share-store"\]\s+svg[\s\S]*width:\s*18px[\s\S]*height:\s*18px/);
});

test('UI18E uses the canonical DZ buyer blue rather than Telegram theme button tint', () => {
  assert.match(css, /--dz-storefront-accent:\s*var\(--nv-accent,\s*#1685f8\)/i);
  assert.match(css, /\.dz-storefront-v2-category-chip\.is-active\s*\{[\s\S]*background:\s*var\(--dz-storefront-accent\)/);
  assert.match(css, /\.dz-storefront-v2-sheet-apply\s*\{[\s\S]*background:\s*var\(--dz-storefront-accent\)/);
});
