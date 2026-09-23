'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B.5 makes Home the single visual owner for best-store cards', () => {
  const home = source('webapp/js/dz-home-v2.js');
  const routing = source('webapp/js/dz-stores-routing.js');

  assert.match(home, /const BUILD = 'PILOT3\.1\.6B\.7'/);
  assert.match(home, /function createStoreCard\(store, onOpen\)/);
  assert.match(home, /createStoreCard,/);

  const start = routing.indexOf('function homeStoreButton');
  const end = routing.indexOf('function install()', start);
  assert.ok(start >= 0 && end > start);
  const patch = routing.slice(start, end);

  assert.match(routing, /const BUILD = 'PILOT3\.1\.6B\.5'/);
  assert.match(patch, /rootRef\.DZ_HOME_V2/);
  assert.match(patch, /homeApi\.createStoreCard\(store/);
  assert.doesNotMatch(patch, /modelApi\.safeUrl\(rootRef, store\.logo\)/);
  assert.doesNotMatch(patch, /node\('img'\)/);
  assert.doesNotMatch(patch, /avatar\.appendChild\(image\)/);
});

test('PILOT-3.1.6B.5 classifies PDP media from intrinsic dimensions through the canonical fit resolver', () => {
  const app = source('webapp/js/marketplace-app.js');

  assert.match(app, /function resolveProductMediaFit\(width, height\)/);
  assert.match(app, /media\.naturalWidth \|\| media\.videoWidth/);
  assert.match(app, /media\.naturalHeight \|\| media\.videoHeight/);
  assert.match(app, /const frameRatio = 4 \/ 5/);
  assert.match(app, /const portraitCoverMinRatio = 2 \/ 3/);
  assert.match(app, /const landscape = ratio >= 1\.1/);
  assert.match(app, /slide\.dataset\.dzMediaFit = fit/);
  assert.match(app, /bindProductMediaFit\(productImgEl\)/);
});

test('PILOT-3.1.6B.5 keeps a stable 4:5 stage while covering landscape media only', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /\.dz-product-media-frame \{[\s\S]*aspect-ratio:4 \/ 5;/);
  assert.match(css, /object-fit:contain !important;/);
  assert.match(css, /\.photo-slide\[data-dz-media-fit="cover"\] img,[\s\S]*object-fit:cover !important;/);
  assert.match(css, /\.photo-slide\.is-media-ready img,[\s\S]*opacity:1;/);
  assert.match(css, /transition:opacity 180ms ease;/);
});

test('PILOT-3.1.6B.5 preserves reduced-motion and full-size tap access', () => {
  const css = source('webapp/css/dz-buyer-product.css');
  const app = source('webapp/js/marketplace-app.js');

  assert.match(css, /prefers-reduced-motion:reduce[\s\S]*\.dz-product-media-frame img,[\s\S]*transition:none !important;/);
  assert.match(app, /onclick="openFullscreen\(\$\{photoIdx\}\)"/);
});

test('PILOT-3.1.6B.5 refreshes every changed runtime owner', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.9/);
  assert.match(index, /marketplace-app\.js\?v=PILOT3\.1\.6B\.9/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.9'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.9'/);
  assert.match(buyer, /dz-home-v2\.js\?v=PILOT3\.1\.6B\.7/);
  assert.match(buyer, /dz-stores-routing\.js\?v=PILOT3\.1\.6B\.5/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.9'/);
});
