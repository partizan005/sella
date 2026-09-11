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

test('UI18E replaces overflow with a direct share action', () => {
  assert.match(bridge, /shareStoreDirect/);
  assert.match(bridge, /data-role|dataset\.role/);
  assert.match(bridge, /share-2/);
  assert.doesNotMatch(bridge, /dzStorefrontActionsOverlay/);
});

test('UI18E localizes audience filter labels without changing canonical filter values', () => {
  assert.match(bridge, /men:\s*'Мужчинам'/);
  assert.match(bridge, /women:\s*'Женщинам'/);
  assert.match(bridge, /unisex:\s*'Унисекс'/);
});

test('UI18E uses one canonical DZ PLP sheet for sort and filters', () => {
  assert.match(bridge, /dz-plp-sheet-overlay/);
  assert.match(bridge, /dz-plp-sheet-footer/);
  assert.match(bridge, /openSortSheet:\s*openUnifiedFilterSheet/);
  assert.match(bridge, /openFilterSheet:\s*openUnifiedFilterSheet/);
  assert.doesNotMatch(bridge, /dzStorefrontSortOverlay/);
});

test('UI18E subscription is a lightweight Telegram-blue text action', () => {
  assert.match(bridge, /\.dz-storefront-v2-subscribe[\s\S]*background:\s*transparent\s*!important/);
  assert.match(bridge, /font-size:\s*16px\s*!important/);
  assert.match(bridge, /content:\s*'\+'/);
});

test('UI18E preserves the canonical DZ buyer blue', () => {
  assert.match(css, /--dz-storefront-accent:\s*var\(--nv-accent,\s*#1685f8\)/i);
  assert.match(css, /\.dz-storefront-v2-category-chip\.is-active\s*\{[\s\S]*background:\s*var\(--dz-storefront-accent\)/);
});
