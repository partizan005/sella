'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);
const css = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/dz-home-v2.css'),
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

test('premium Hero depth is bounded, transform-only and reduced-motion safe', () => {
  assert.match(runtime, /--dz-home-hero-shift/);
  assert.match(runtime, /--dz-home-hero-scale/);
  assert.match(runtime, /--dz-home-copy-shift/);
  assert.match(runtime, /Math\.min\([^\n;]*240/,
    'Hero motion must clamp to a short top-of-page range');
  assert.match(css, /\.dz-home-hero[\s\S]*translate3d\(/,
    'Hero depth must use compositor-friendly transform');
  assert.match(css, /\.dz-home-hero-copy[\s\S]*translate3d\(/,
    'Hero copy must have an independent subtle depth transform');
  assert.match(css, /prefers-reduced-motion:\s*reduce[\s\S]*--dz-home-hero-shift:\s*0px/,
    'reduced motion must fully neutralize Hero movement');
});

test('below-fold Home sections reveal once without scroll-jacking', () => {
  assert.match(runtime, /IntersectionObserver/,
    'section entrance should use IntersectionObserver rather than another scroll loop');
  assert.match(runtime, /dz-home-scroll-reveal/);
  assert.match(runtime, /is-scroll-visible/);
  assert.doesNotMatch(runtime, /scrollTo\([^\n]*behavior:\s*['"]smooth['"]/,
    'Premium Scroll must not take over native page scrolling');
  assert.match(css, /\.dz-home-scroll-reveal[\s\S]*opacity:\s*\.96/);
  assert.match(css, /\.dz-home-scroll-reveal\.is-scroll-visible[\s\S]*opacity:\s*1/);
});
