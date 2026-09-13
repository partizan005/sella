'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/runtime-stability.js'), 'utf8');
const marketplace = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/marketplace-app.js'), 'utf8');

test('adaptive Home topbar has one scroll/rAF owner and retired search-scroll code stays absent', () => {
  const runtimeScrollOwners = runtime.match(/addEventListener\(['"]scroll['"]/g) || [];
  assert.equal(runtimeScrollOwners.length, 1, 'runtime must install exactly one adaptive topbar scroll listener');
  assert.match(runtime, /requestAnimationFrame/, 'adaptive topbar scroll work must be coalesced through rAF');
  assert.doesNotMatch(marketplace, /Скрытие строки поиска при скролле вниз, показ при скролле вверх/, 'legacy search-scroll owner must be removed');
  assert.doesNotMatch(marketplace, /bar\.classList\.add\(['"]search-hidden['"]\)[\s\S]*requestAnimationFrame\(onScroll\)/, 'marketplace must not keep the retired search-scroll rAF loop');
});

test('runtime resynchronizes compact state when Home visibility changes', () => {
  assert.match(runtime, /topbarObserver\s*=\s*new MutationObserver\(scheduleTopbar\)/, 'runtime must observe Home visibility changes');
  assert.match(runtime, /attributeFilter:\s*\[['"]hidden['"],\s*['"]aria-hidden['"],\s*['"]style['"]\]/, 'visibility observer must be narrowly scoped');
});
