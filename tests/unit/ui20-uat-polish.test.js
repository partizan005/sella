'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const interactions = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/dz-home-v2-interactions.css'),
  'utf8'
);
const referenceCss = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/nevo-reference-final.css'),
  'utf8'
);

test('UI20 UAT polish removes the Home caption from the visible topbar', () => {
  assert.match(
    interactions,
    /\.buyer-brand-caption[^\{]*\{[\s\S]*?display:\s*none\s*!important/,
    'the approved DZ topbar must not render the former marketing caption'
  );
});

test('UI20 UAT polish keeps search navigation Telegram-native without a second visible back control', () => {
  assert.match(
    interactions,
    /\.native-search-back[^\{]*\{[\s\S]*?display:\s*none\s*!important/,
    'the internal search back control must not compete with Telegram BackButton'
  );
  assert.match(
    interactions,
    /\.native-search-header[^\{]*\{[\s\S]*?grid-template-columns:\s*minmax\(0,\s*1fr\)\s+34px/,
    'search header geometry must close the removed back-button column'
  );
});

test('UI20 compact search merges into the topbar and hides filters only while compact', () => {
  assert.match(
    interactions,
    /\.is-search-compact\s+#topSearchBar[^\{]*\{[\s\S]*?background:\s*transparent[\s\S]*?box-shadow:\s*none/,
    'compact search must not look like a second white card'
  );
  assert.match(
    interactions,
    /\.is-search-compact\s+#topSearchBar\s+\.dz-home-search-filter[^\{]*\{[\s\S]*?display:\s*none\s*!important/,
    'filter stays available in expanded Home but disappears from compact topbar'
  );
});

test('buyer bottom navigation has one late geometry across Home, catalog, orders and profile', () => {
  assert.doesNotMatch(
    interactions,
    /:has\(#homePage\.dz-home-v2-ready/,
    'bottom navigation must not have a Home-only geometry owner'
  );
  assert.match(
    interactions,
    /#bottomNav\.nevo-ref-tabbar\s+\.nevo-ref-tabbar-icon\s*>\s*svg[^\{]*\{[\s\S]*?width:\s*24px\s*!important[\s\S]*?height:\s*24px\s*!important/,
    'all buyer pages must use the approved Home icon size'
  );
  assert.match(
    interactions,
    /#bottomNav\.nevo-ref-tabbar\s+\.nevo-ref-tabbar-item\s*>\s*span:last-child[^\{]*\{[\s\S]*?font-size:\s*10\.5px\s*!important/,
    'all buyer pages must use the same tab label size'
  );
});

test('buyer typography remains the approved native system stack', () => {
  assert.match(referenceCss, /-apple-system/);
  assert.match(referenceCss, /SF Pro Text/);
  assert.match(referenceCss, /SF Pro Display/);
});
