const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '../..');
function source(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

test('PILOT-3.1.5 has one canonical product card owner across buyer surfaces', () => {
  const shared = source('webapp/js/dz-product-card.js');
  const home = source('webapp/js/dz-home-v2.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');
  const marketplace = source('webapp/js/marketplace-app.js');
  const css = source('webapp/css/dz-product-card.css');

  assert.match(shared, /const BUILD = 'PILOT3\.1\.5'/);
  assert.match(shared, /function create\(product, options\)/);
  assert.match(shared, /function normalizeBrand\(product, shopName\)/);
  assert.match(home, /root\.DZ_PRODUCT_CARD\.create/);
  assert.match(storefront, /rootRef\.DZ_PRODUCT_CARD\.create/);
  assert.match(marketplace, /window\.DZ_PRODUCT_CARD/);
  assert.match(marketplace, /grid\.replaceChildren\(\.\.\.cards\)/);

  assert.match(css, /aspect-ratio:\s*3\s*\/\s*4/);
  assert.match(css, /font-size:\s*15\.5px/);
  assert.match(css, /font-size:\s*18\.5px/);
  assert.match(css, /font-size:\s*12\.5px/);
});

test('PILOT-3.1.5 shares Filter and Sort presentation between Category and Storefront', () => {
  const controls = source('webapp/js/dz-product-list-controls.js');
  const plp = source('webapp/js/dz-plp-filter-runtime.js');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(controls, /const BUILD = 'PILOT3\.1\.5'/);
  assert.match(controls, /function createActions\(options\)/);
  assert.match(controls, /function createChips\(options\)/);
  assert.match(controls, /Сортировка · /);
  assert.match(plp, /DZ_PRODUCT_LIST_CONTROLS/);
  assert.match(plp, /controlsApi\.createActions/);
  assert.match(storefront, /DZ_PRODUCT_LIST_CONTROLS/);
  assert.match(storefront, /controlsApi\.createActions/);
});

test('PILOT-3.1.5 subscription CTA cannot shrink below approved mobile size', () => {
  const css = source('webapp/css/dz-storefront-v2.css');
  const storefront = source('webapp/js/dz-storefront-v2.js');

  assert.match(storefront, /icon\('plus'\)/);
  assert.match(storefront, /icon\('check'\)/);
  assert.match(storefront, /'Подписаться'/);
  assert.match(storefront, /'Вы подписаны'/);
  assert.match(css, /min-height:\s*46px\s*!important/);
  assert.match(css, /font-size:\s*17px\s*!important/);
  assert.match(css, /width:\s*20px\s*!important/);
  assert.match(css, /height:\s*20px\s*!important/);
});

test('PILOT-3.1.5 cache chain is deterministic from index to buyer assets', () => {
  const index = source('webapp/index.html');
  const frontend = source('webapp/js/frontend-composition.js');
  const buyer = source('webapp/js/dz-buyer-experience-composition.js');

  assert.match(index, /frontend-composition\.js\?v=PILOT3\.1\.5/);
  assert.match(index, /marketplace-app\.js\?v=PILOT3\.1\.5/);
  assert.match(frontend, /const BUILD = 'PILOT3\.1\.5'/);
  assert.match(frontend, /dz-product-card\.js\?v=' \+ BUILD/);
  assert.match(frontend, /dz-product-list-controls\.js\?v=' \+ BUILD/);
  assert.match(buyer, /const BUILD = 'PILOT3\.1\.5'/);
  assert.match(buyer, /dz-product-card\.css\?v=PILOT3\.1\.5/);
  assert.match(buyer, /dz-storefront-v2\.js\?v=PILOT3\.1\.5/);
  assert.match(buyer, /dz-plp-filter-runtime\.js\?v=PILOT3\.1\.5/);
});
