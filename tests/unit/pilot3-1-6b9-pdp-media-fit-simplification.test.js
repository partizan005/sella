'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

function loadFitResolver() {
  const app = source('webapp/js/marketplace-app.js');
  const start = app.indexOf('function resolveProductMediaFit');
  const end = app.indexOf('function classifyProductMediaFit', start);
  assert.ok(start >= 0 && end > start);
  const resolverSource = app.slice(start, end);
  return new Function(resolverSource + '; return resolveProductMediaFit;')();
}

test('PILOT-3.1.6B.9 fills common portrait photos that create horizontal swipe gutters', () => {
  const resolveProductMediaFit = loadFitResolver();

  assert.equal(resolveProductMediaFit(750, 1000), 'cover'); // 3:4
  assert.equal(resolveProductMediaFit(800, 1200), 'cover'); // 2:3
  assert.equal(resolveProductMediaFit(800, 1000), 'contain'); // exact 4:5 already fills the frame
});

test('PILOT-3.1.6B.9 keeps destructive portrait crops contained and preserves established landscape behavior', () => {
  const resolveProductMediaFit = loadFitResolver();

  assert.equal(resolveProductMediaFit(900, 1600), 'contain'); // 9:16
  assert.equal(resolveProductMediaFit(1000, 1000), 'contain'); // square fills width without side gutters
  assert.equal(resolveProductMediaFit(1600, 1000), 'cover');
  assert.equal(resolveProductMediaFit(0, 1000), 'contain');
});

test('PILOT-3.1.6B.9 keeps the shared backdrop only as fallback for contain media', () => {
  const app = source('webapp/js/marketplace-app.js');

  assert.match(app, /const fit = resolveProductMediaFit\(width, height\)/);
  assert.match(app, /slide\.dataset\.dzMediaFit = fit/);
  assert.match(app, /if \(fit === 'contain' && media\.tagName === 'IMG'\)/);
  assert.match(app, /slide\.dataset\.dzMediaBackdropSource = source/);
  assert.doesNotMatch(app, /if \(!landscape && media\.tagName === 'IMG'\)/);
});

test('PILOT-3.1.6B.9 leaves the B.8 swipe and shared-backdrop owner intact', () => {
  const app = source('webapp/js/marketplace-app.js');
  const start = app.indexOf('let currentPhotoIndex = 0;');
  const end = app.indexOf('async function trackEvent', start);
  assert.ok(start >= 0 && end > start);
  const swipe = app.slice(start, end);

  assert.match(swipe, /function previewProductMediaBackdrop\(index, offsetPx, sliderWidth, total\)/);
  assert.match(swipe, /previewProductMediaBackdrop\(currentPhotoIndex, offset, sliderWidth, total\)/);
  assert.equal((swipe.match(/slider\.style\.transform/g) || []).length, 1);
});

test('PILOT-3.1.6B.9 refreshes PDP runtime/cache owners while Home stays on B.7', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');
  const home = source('webapp/js/dz-home-v2.js');

  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.9/);
  assert.match(index, /marketplace-app\.js\?v=PILOT3\.1\.6B\.9/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.9'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.9'/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.9'/);
  assert.match(home, /const BUILD = 'PILOT3\.1\.6B\.7'/);
});
