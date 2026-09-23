'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B.7 removes the false 1px seam workaround and restores exact slide geometry', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /\.photo-slide \{[\s\S]*flex:0 0 100%;[\s\S]*width:100%;[\s\S]*min-width:100%;[\s\S]*max-width:100%/);
  assert.doesNotMatch(css, /calc\(100% \+ 1px\)/);
  assert.doesNotMatch(css, /margin-right:-1px/);
});

test('PILOT-3.1.6B.7 fills contain letterbox from the same photo without cropping foreground media', () => {
  const css = source('webapp/css/dz-buyer-product.css');
  const app = source('webapp/js/marketplace-app.js');

  assert.match(css, /\.photo-slide\[data-dz-media-backdrop="1"\]::before \{[\s\S]*background-image:var\(--dz-media-backdrop\)[\s\S]*background-size:cover[\s\S]*filter:blur\(18px\)/);
  assert.match(css, /object-fit:contain !important;[\s\S]*background:transparent !important;/);
  assert.match(app, /slide\.removeAttribute\('data-dz-media-backdrop'\)/);
  assert.match(app, /!landscape && media\.tagName === 'IMG'/);
  assert.match(app, /slide\.dataset\.dzMediaBackdrop = '1'/);
  assert.match(app, /slide\.style\.setProperty\('--dz-media-backdrop', 'url\(' \+ JSON\.stringify\(source\) \+ '\)'\)/);
});

test('PILOT-3.1.6B.7 prevents legacy Home flash until canonical Home CSS and root are ready', () => {
  const index = source('webapp/index.html');
  const navigation = source('webapp/css/navigation-refinement.css');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const home = source('webapp/js/dz-home-v2.js');

  assert.match(index, /dz-home-v2-pending/);
  assert.match(navigation, /dz-home-v2-pending #homePage[\s\S]*display:\s*none\s*!important/);
  assert.match(buyer, /const homeStyle = addStyle/);
  assert.match(buyer, /homeStyle\.sheet/);
  assert.match(buyer, /homeStyle\.addEventListener\('load', loadHomeRuntime/);
  assert.match(buyer, /error: revealLegacyHomeFallback/);
  assert.match(home, /const BUILD = 'PILOT3\.1\.6B\.7'/);
  assert.match(home, /page\.classList\.add\('dz-home-v2-ready'\)[\s\S]*body\.classList\.remove\('dz-home-v2-pending'\)/);
});

test('PILOT-3.1.6B.7 refreshes first-paint and PDP cache owners', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(index, /navigation-refinement\.css\?v=PILOT3\.1\.6B\.7/);
  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.7/);
  assert.match(index, /marketplace-app\.js\?v=PILOT3\.1\.6B\.7/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.7'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.7'/);
  assert.match(buyer, /dz-home-v2\.js\?v=PILOT3\.1\.6B\.7/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.7'/);
});
