'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.6B.4 routes Home best-store avatars through seller identity authority', () => {
  const home = source('webapp/js/dz-home-v2.js');

  assert.match(home, /const BUILD = 'PILOT3\.1\.6B\.4'/);
  assert.match(home, /const identity = root && root\.DZ_SELLER_IDENTITY/);
  assert.match(home, /identity\.render\(avatar, \{/);
  assert.match(home, /shop_name: store\.name/);
  assert.match(home, /logo: store\.logo/);

  const start = home.indexOf('function renderStores');
  const end = home.indexOf('function renderSellerCta', start);
  assert.ok(start >= 0 && end > start);
  const renderStores = home.slice(start, end);
  assert.doesNotMatch(renderStores, /safeUrl\(store\.logo\)/);
  assert.doesNotMatch(renderStores, /const img = node\('img'\)/);
});

test('PILOT-3.1.6B.4 gives Home initials a neutral compact avatar surface', () => {
  const css = source('webapp/css/dz-home-v2.css');

  assert.match(css, /\.dz-home-store-avatar \{[\s\S]*width:\s*42px[\s\S]*height:\s*42px/);
  assert.match(css, /\.dz-home-store-avatar \{[\s\S]*border-radius:\s*12px/);
  assert.match(css, /\.dz-home-store-avatar \{[\s\S]*color:\s*var\(--dz-home-text\)/);
  assert.match(css, /\.dz-home-store-avatar \{[\s\S]*background:\s*var\(--dz-home-surface-strong\)/);
});

test('PILOT-3.1.6B.4 uses a stable 4:5 product media stage without cropping', () => {
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(css, /\.dz-product-media-frame \{[\s\S]*aspect-ratio:4 \/ 5;/);
  assert.match(css, /\.dz-product-media-frame \{[\s\S]*background:var\(--dz-pdp-surface\)/);
  assert.match(css, /\.dz-product-media-frame img,[\s\S]*\.dz-product-media-frame video \{[\s\S]*width:100%;[\s\S]*height:100%;[\s\S]*object-fit:contain !important;/);
  assert.match(css, /object-position:center;/);
});

test('PILOT-3.1.6B.4 adds smooth snap motion while keeping direct drag immediate', () => {
  const css = source('webapp/css/dz-buyer-product.css');
  const app = source('webapp/js/marketplace-app.js');

  assert.match(css, /\.photo-slider \{[\s\S]*transition:transform 280ms cubic-bezier\(\.22,1,\.36,1\)/);
  assert.match(css, /\.photo-slider\.dragging \{[\s\S]*transition:none/);
  assert.match(css, /will-change:transform/);
  assert.match(app, /slider\.classList\.add\('dragging'\)/);
  assert.match(app, /slider\.classList\.remove\('dragging'\)/);
  assert.match(css, /prefers-reduced-motion:reduce[\s\S]*\.photo-slider,[\s\S]*\.photo-dot[\s\S]*transition:none !important/);
});

test('PILOT-3.1.6B.4 refreshes Home and PDP media cache owners', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');

  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.6B\.4/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.6B\.4'/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.6B\.4'/);
  assert.match(buyer, /dz-home-v2\.css\?v=PILOT3\.1\.6B\.4/);
  assert.match(buyer, /dz-home-v2\.js\?v=PILOT3\.1\.6B\.4/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'PILOT3\.1\.6B\.4'/);
});
