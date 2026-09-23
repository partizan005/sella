'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B.6 masks iPhone WebKit seams without changing the 100% slide step', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /\.photo-slider \{[\s\S]*display:flex;[\s\S]*gap:0;[\s\S]*touch-action:pan-y/);
  assert.match(css, /\.photo-slide \{[\s\S]*flex:0 0 calc\(100% \+ 1px\);[\s\S]*width:calc\(100% \+ 1px\);[\s\S]*margin-right:-1px/);
});

test('PILOT-3.1.6B.6 keeps one transform owner for drag and snap', () => {
  const app = source('webapp/js/marketplace-app.js');
  const start = app.indexOf('let currentPhotoIndex = 0;');
  const end = app.indexOf('async function trackEvent', start);
  assert.ok(start >= 0 && end > start);
  const swipe = app.slice(start, end);

  assert.match(swipe, /function setPhotoSliderOffset\(slider, index, offsetPx = 0\)/);
  assert.match(swipe, /translate3d\(calc\(-\$\{safeIndex \* 100\}% \+ \$\{safeOffset\}px\),0,0\)/);
  assert.match(swipe, /setPhotoSliderOffset\(slider, index\)/);
  assert.match(swipe, /setPhotoSliderOffset\(slider, currentPhotoIndex, offset\)/);
  assert.equal((swipe.match(/slider\.style\.transform/g) || []).length, 1);
});

test('PILOT-3.1.6B.6 adds a softer snap but keeps direct finger tracking and reduced motion', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /transition:transform 320ms cubic-bezier\(\.22,1,\.36,1\)/);
  assert.match(css, /\.photo-slider\.dragging \{[\s\S]*transition:none/);
  assert.match(css, /prefers-reduced-motion:reduce[\s\S]*\.photo-slider,[\s\S]*transition:none !important/);
});

test('PILOT-3.1.6B.6 refreshes only the active PDP runtime cache chain', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.6/);
  assert.match(index, /marketplace-app\.js\?v=PILOT3\.1\.6B\.6/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.6'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.6'/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.6'/);
});
