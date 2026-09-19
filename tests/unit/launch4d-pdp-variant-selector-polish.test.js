'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

test('PDP markup retires the standalone stock badge', () => {
  const html = source('webapp/index.html');
  assert.doesNotMatch(html, /id="productStock"/);
});

test('PDP variant rendering exposes availability without stock quantity copy', () => {
  const body = source('webapp/js/marketplace-app.js');
  const start = body.indexOf('function openProductDetail(product)');
  const end = body.indexOf('\nlet _currentReviewProduct', start);
  assert.ok(start >= 0 && end > start);
  const render = body.slice(start, end);

  for (const forbidden of ['В наличии', 'Осталось мало', 'Последний размер', 'Последний экземпляр', 'Доступно:']) {
    assert.equal(render.includes(forbidden), false, forbidden);
  }
  assert.match(render, /Размер \$\{size\}, недоступен/);
  assert.match(render, /Цвет \$\{color\}, недоступен/);
  assert.match(render, /outOfStock \? 'Нет в наличии' : 'В корзину'/);
});

test('variant refresh never leaks numeric inventory through title attributes', () => {
  const body = source('webapp/js/marketplace-app.js');
  const start = body.indexOf('function refreshProductVariantButtons()');
  const end = body.indexOf('function selectSize', start);
  assert.ok(start >= 0 && end > start);
  const refresh = body.slice(start, end);

  assert.doesNotMatch(refresh, /Доступно:/);
  assert.doesNotMatch(refresh, /Осталось/);
  assert.match(refresh, /removeAttribute\('title'\)/);
  assert.match(refresh, /aria-label/);
});

test('selector card keeps size guide and Telegram-native visible buttons', () => {
  const html = source('webapp/index.html');
  const css = source('webapp/css/dz-buyer-product.css');

  assert.match(html, /id="sizesTitle">Размер</);
  assert.match(html, /id="sizeGuideLink"/);
  assert.match(html, /Таблица размеров/);
  assert.match(css, /#productPage \.dz-product-options \{/);
  assert.match(css, /border-radius:22px/);
  assert.match(css, /#productSizes \.dz-product-size-option/);
  assert.match(css, /height:42px/);
  assert.match(css, /product-stock \{\s*display:none !important;/);
});

test('LAUNCH-4D cache chain advances buyer product owner and marketplace runtime', () => {
  const html = source('webapp/index.html');
  const composition = source('webapp/js/frontend-composition.js');
  const core = source('webapp/js/frontend-core-composition.js');
  const buyer = source('webapp/js/dz-buyer-product.js');

  assert.match(html, /frontend-composition\.js\?v=LAUNCH4D\.0/);
  assert.match(html, /marketplace-app\.js\?v=LAUNCH4D\.0/);
  assert.match(composition, /RECON\.8-LAUNCH4D/);
  assert.match(core, /DZ_BUYER_PRODUCT_BUILD = 'LAUNCH4D\.0'/);
  assert.match(buyer, /const BUILD = 'LAUNCH4D\.0'/);
});
