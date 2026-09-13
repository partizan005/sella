'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('premium Home scroll reuses the single adaptive scroll/rAF owner', () => {
  const scrollOwners = runtime.match(/addEventListener\(['"]scroll['"]/g) || [];
  assert.equal(scrollOwners.length, 1, 'Premium Scroll must not add a second scroll listener');
  assert.match(runtime, /function\s+syncPremiumHomeScroll\s*\(/,
    'shared runtime must expose one Home motion sync function');
  const scheduleStart = runtime.indexOf('function scheduleTopbar');
  const scheduleEnd = runtime.indexOf('function initTopbar', scheduleStart);
  const schedule = scheduleStart >= 0 && scheduleEnd > scheduleStart
    ? runtime.slice(scheduleStart, scheduleEnd)
    : '';
  assert.ok(schedule, 'adaptive scroll scheduler must exist');
  assert.match(schedule, /syncAdaptiveTopbar\(\)/);
  assert.match(schedule, /syncPremiumHomeScroll\(\)/,
    'Premium Scroll must run inside the existing coalesced rAF callback');
});

test('premium Hero depth is bounded and transform-only', () => {
  assert.match(runtime, /--dz-home-hero-shift/);
  assert.match(runtime, /--dz-home-hero-scale/);
  assert.match(runtime, /--dz-home-copy-shift/);
  assert.match(runtime, /Math\.min\([^\n;]*240/,
    'Hero motion must clamp to a short top-of-page range');
  assert.match(runtime, /translate3d\(0,var\(--dz-home-hero-shift\),0\)/,
    'Hero depth must stay compositor-friendly');
  assert.match(runtime, /translate3d\(0,var\(--dz-home-copy-shift\),0\)/,
    'Hero copy must move independently for subtle depth');
  assert.doesNotMatch(runtime, /filter:\s*blur|backdrop-filter/,
    'Premium Scroll must not add blur-heavy compositing');
});

test('below-fold Home sections reveal once without scroll-jacking', () => {
  assert.match(runtime, /IntersectionObserver/,
    'section entrance should use IntersectionObserver rather than another scroll loop');
  assert.match(runtime, /dz-home-scroll-reveal/);
  assert.match(runtime, /is-scroll-visible/);
  assert.doesNotMatch(runtime, /scrollTo\([^\n]*behavior:\s*['"]smooth['"]/,
    'Premium Scroll must not take over native page scrolling');
});

test('premium motion styles are idempotent and reduced-motion neutralizes every effect', () => {
  assert.match(runtime, /dzPremiumHomeScrollStyle/,
    'runtime must own one idempotent style node');
  assert.match(runtime, /prefers-reduced-motion:\s*reduce/);
  assert.match(runtime, /--dz-home-hero-shift:\s*0px/);
  assert.match(runtime, /--dz-home-copy-shift:\s*0px/);
  assert.match(runtime, /--dz-home-hero-scale:\s*1/);
  assert.match(runtime, /\.dz-home-scroll-reveal\.is-scroll-visible/);
});
