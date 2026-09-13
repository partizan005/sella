'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);
const home = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/dz-home-v2.js'),
  'utf8'
);

test('Home V2 publishes its render marker only after the canonical first screen is composed', () => {
  const marker = home.indexOf('document.documentElement.dataset.dzHomeV2 = BUILD');
  const audience = home.indexOf('renderAudience(home, model)');
  const hero = home.indexOf('renderHero(home, model)');
  const trust = home.indexOf('renderTrust(home)');
  assert.ok(audience >= 0 && hero >= 0 && trust >= 0 && marker > trust,
    'Home V2 readiness marker must follow audience/hero/trust composition');
});

test('first launch waits for the actual Home V2 render marker before beginning splash exit', () => {
  assert.match(runtime, /function\s+waitForBuyerHomeReady\s*\(/,
    'launch runtime needs an explicit Home V2 readiness wait');
  assert.match(runtime, /dataset\.dzHomeV2/,
    'Home V2 dataset marker must be part of launch readiness');
  assert.match(runtime, /\.dz-home-audience/);
  assert.match(runtime, /\.dz-home-hero/);
  assert.match(runtime, /\.dz-home-trust/);
  assert.match(runtime, /await\s+waitForBuyerHomeReady\s*\(/,
    'first launch must await Home readiness after marketplace boot');
});

test('paint barrier uses two animation frames so splash fade cannot start before one Home frame is painted', () => {
  assert.match(runtime, /requestAnimationFrame\([^]*requestAnimationFrame/,
    'buyer paint barrier must cross two animation frames');
});
