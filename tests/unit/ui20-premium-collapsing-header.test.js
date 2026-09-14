'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);
const runtimeCss = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/runtime-stability.css'),
  'utf8'
);
const indexHtml = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/index.html'),
  'utf8'
);

test('collapsing header keeps one scroll owner and derives search state from adaptive topbar', () => {
  const scrollOwners = runtime.match(/addEventListener\(['"]scroll['"]/g) || [];
  assert.equal(scrollOwners.length, 1, 'UI20 must not add another scroll listener');

  const syncStart = runtime.indexOf('function syncAdaptiveTopbar');
  const syncEnd = runtime.indexOf('function installPremiumHomeScrollStyles', syncStart);
  const sync = syncStart >= 0 && syncEnd > syncStart
    ? runtime.slice(syncStart, syncEnd)
    : '';

  assert.ok(sync, 'adaptive topbar owner must exist');
  assert.match(sync, /homePage\.classList\.toggle\(['"]is-search-compact['"],\s*topbarCompact\)/,
    'search compact state must be owned by existing adaptive topbar state');
});

test('compact search reuses the single live input instead of duplicating search UI', () => {
  const ids = indexHtml.match(/id=["']topSearchInput["']/g) || [];
  assert.equal(ids.length, 1, 'Home must keep exactly one live search input');
  assert.doesNotMatch(runtime, /createElement\(['"]input['"]\)/,
    'runtime must not manufacture a second search input');
  assert.match(runtimeCss, /\.home-page\.dz-home-v2-ready\.is-search-compact\s+#topSearchBar/,
    'compact mode must style the existing #topSearchBar');
});

test('compact search stays sticky without changing Home geometry or taking over scrolling', () => {
  assert.match(runtimeCss, /#topSearchBar\s*\{[\s\S]*position:\s*sticky/,
    'the existing search must preserve flow space with sticky positioning');
  assert.match(runtimeCss, /\.is-search-compact\s+#topSearchBar\s*\{[\s\S]*translate3d\(/,
    'compact transition must be transform based');
  assert.doesNotMatch(runtime, /scrollTo\(|scrollIntoView\(/,
    'UI20 must not scroll-jack users back to search');
});

test('compact inline results remain usable and reduced motion disables the transition', () => {
  assert.match(runtimeCss, /\.is-search-compact\s+#inlineSearchResults\.open\s*\{[\s\S]*position:\s*fixed/,
    'live results must remain visible below the compact search');
  assert.match(runtimeCss, /prefers-reduced-motion:\s*reduce[\s\S]*#topSearchBar[\s\S]*transition-duration:\s*0s/,
    'reduced motion must remove the collapsing transition');
});
