'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B.8 uses one shared backdrop viewport instead of per-slide backgrounds', () => {
  const css = source('webapp/css/dz-buyer-product.css');
  const app = source('webapp/js/marketplace-app.js');

  assert.match(css, /\.dz-product-media-backdrop \{[\s\S]*position:absolute;[\s\S]*inset:0;[\s\S]*z-index:0/);
  assert.match(css, /\.dz-product-media-backdrop-layer \{[\s\S]*background-size:cover[\s\S]*filter:blur\(18px\)/);
  assert.match(css, /\.photo-slider \{[\s\S]*position:relative;[\s\S]*z-index:1/);
  assert.match(css, /\.photo-slide \{[\s\S]*background:transparent/);
  assert.doesNotMatch(css, /\.photo-slide\[data-dz-media-backdrop="1"\]::before/);
  assert.doesNotMatch(css, /--dz-media-backdrop/);

  assert.match(app, /id="productMediaBackdrop"/);
  assert.match(app, /data-dz-backdrop-current/);
  assert.match(app, /data-dz-backdrop-target/);
  assert.equal((app.match(/id="productMediaBackdrop"/g) || []).length, 1);
});

test('PILOT-3.1.6B.8 keeps contain and cover authority while storing only contain image backdrop sources', () => {
  const app = source('webapp/js/marketplace-app.js');

  assert.match(app, /function resolveProductMediaFit\(width, height\)/);
  assert.match(app, /const cropSafePortrait = ratio >= portraitCoverMinRatio && ratio < frameRatio/);
  assert.match(app, /const landscape = ratio >= 1\.1/);
  assert.match(app, /slide\.dataset\.dzMediaFit = fit/);
  assert.match(app, /slide\.removeAttribute\('data-dz-media-backdrop-source'\)/);
  assert.match(app, /fit === 'contain' && media\.tagName === 'IMG'/);
  assert.match(app, /slide\.dataset\.dzMediaBackdropSource = source/);
  assert.doesNotMatch(app, /slide\.style\.setProperty\('--dz-media-backdrop'/);
});

test('PILOT-3.1.6B.8 crossfades backdrop from real drag progress and keeps one slider transform owner', () => {
  const app = source('webapp/js/marketplace-app.js');
  const start = app.indexOf('let currentPhotoIndex = 0;');
  const end = app.indexOf('async function trackEvent', start);
  assert.ok(start >= 0 && end > start);
  const swipe = app.slice(start, end);

  assert.match(swipe, /function previewProductMediaBackdrop\(index, offsetPx, sliderWidth, total\)/);
  assert.match(swipe, /Math\.abs\(offset\) \/ width/);
  assert.match(swipe, /1 - progress/);
  assert.match(swipe, /targetSource, targetSource \? progress : 0/);
  assert.match(swipe, /beginProductMediaBackdropDrag\(currentPhotoIndex\)/);
  assert.match(swipe, /previewProductMediaBackdrop\(currentPhotoIndex, offset, sliderWidth, total\)/);
  assert.match(swipe, /settleProductMediaBackdrop\(previousIndex, index\)/);
  assert.match(swipe, /touchcancel/);
  assert.equal((swipe.match(/slider\.style\.transform/g) || []).length, 1);
});

test('PILOT-3.1.6B.8 cancels unfinished backdrop settle before a new drag and avoids source churn per frame', () => {
  const app = source('webapp/js/marketplace-app.js');

  assert.match(app, /let productMediaBackdropSettleTimer = null/);
  assert.match(app, /function cancelProductMediaBackdropSettle\(\)/);
  assert.match(app, /window\.clearTimeout\(productMediaBackdropSettleTimer\)/);
  assert.match(app, /function beginProductMediaBackdropDrag\(index\) \{[\s\S]*cancelProductMediaBackdropSettle\(\)[\s\S]*classList\.add\('is-dragging'\)/);
  assert.match(app, /layer\.dataset\.dzBackdropSource/);
});

test('PILOT-3.1.6B.8 preserves snap motion and reduced-motion behavior for the shared backdrop', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /\.dz-product-media-backdrop-layer \{[\s\S]*transition:opacity 320ms cubic-bezier\(\.22,1,\.36,1\)/);
  assert.match(css, /\.dz-product-media-backdrop\.is-dragging \.dz-product-media-backdrop-layer \{[\s\S]*transition:none/);
  assert.match(css, /\.photo-slider \{[\s\S]*transition:transform 320ms cubic-bezier\(\.22,1,\.36,1\)/);
  assert.match(css, /prefers-reduced-motion:reduce[\s\S]*\.dz-product-media-backdrop-layer,[\s\S]*transition:none !important/);
});

test('PILOT-3.1.6B.8 refreshes only active PDP runtime/cache owners', () => {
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
  assert.match(index, /navigation-refinement\.css\?v=PILOT3\.1\.6B\.7/);
});
