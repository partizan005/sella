const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../..');
const typographyPath = path.join(root, 'webapp/css/dz-typography-polish.css');
const sellerProductsPath = path.join(root, 'webapp/css/seller-workspace-products.css');
const sellerProductsJsPath = path.join(root, 'webapp/js/seller-workspace-products.js');
const buyerProductPath = path.join(root, 'webapp/css/dz-buyer-product.css');
const compositionPath = path.join(root, 'webapp/js/frontend-composition.js');

function ruleBody(css, selector) {
  const normalizedCss = css.replace(/\/\*[\s\S]*?\*\//g, '');
  let found = null;
  for (const match of normalizedCss.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const selectors = match[1]
      .split(',')
      .map(value => value.trim())
      .filter(Boolean);
    if (selectors.includes(selector)) found = match[2];
  }
  if (found !== null) return found;
  assert.fail(`missing typography rule for ${selector}`);
}

function propertyFor(css, selector, property) {
  const body = ruleBody(css, selector);
  const escaped = property.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = body.match(new RegExp(`${escaped}:\\s*([^;!]+)`, 'm'));
  assert.ok(match, `missing ${property} for ${selector}`);
  return match[1].trim();
}

function weightFor(css, selector) {
  return Number(propertyFor(css, selector, 'font-weight'));
}

test('shared DZ hierarchy makes ordinary buyer copy calm and keeps commerce anchors strong', () => {
  const css = fs.readFileSync(typographyPath, 'utf8');

  assert.equal(weightFor(css, 'body.nevo-native-app .buyer-wordmark'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .hero-slide-title'), 700);
  assert.equal(propertyFor(css, 'body.nevo-native-app .home-section-title', 'font-size'), '18px');
  assert.equal(weightFor(css, 'body.nevo-native-app .home-section-title'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .home-category-copy strong'), 600);
  assert.equal(propertyFor(css, 'body.nevo-native-app .home-pick-name', 'font-size'), '12.5px');
  assert.equal(weightFor(css, 'body.nevo-native-app .home-pick-name'), 600);
  assert.equal(propertyFor(css, 'body.nevo-native-app .home-pick-price', 'font-size'), '14.5px');
  assert.equal(weightFor(css, 'body.nevo-native-app .home-pick-price'), 700);

  assert.equal(propertyFor(css, 'body.nevo-native-app .nv-catalog-card .product-name', 'font-size'), '15px');
  assert.equal(weightFor(css, 'body.nevo-native-app .nv-catalog-card .product-name'), 600);
  assert.equal(propertyFor(css, 'body.nevo-native-app .nv-catalog-card .product-price', 'font-size'), '17px');
  assert.equal(weightFor(css, 'body.nevo-native-app .nv-catalog-card .product-price'), 700);
});

test('cart checkout and success typography use one clear commercial hierarchy', () => {
  const css = fs.readFileSync(typographyPath, 'utf8');

  assert.equal(weightFor(css, 'body.nevo-native-app .nv-flow-kicker'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .nv-flow-header h1'), 650);
  assert.equal(weightFor(css, 'body.nevo-native-app .nv-flow-subtitle'), 450);
  assert.equal(weightFor(css, 'body.nevo-native-app .cart-shop-name'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .cart-item-name'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .cart-item-price'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .cart-total-price'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .nv-primary-action'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .order-label'), 500);
  assert.equal(weightFor(css, 'body.nevo-native-app .order-input'), 500);
  assert.equal(weightFor(css, 'body.nevo-native-app .checkout-summary-name'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .order-summary-total strong'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .os-title'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .os-total-value'), 700);
});

test('profile orders and seller shell preserve Telegram-native emphasis instead of blanket bold', () => {
  const css = fs.readFileSync(typographyPath, 'utf8');

  assert.equal(weightFor(css, 'body.nevo-native-app .nevo-ref-identity-copy > strong'), 650);
  assert.equal(propertyFor(css, 'body.nevo-native-app .nevo-ref-orders-header p', 'font-size'), '12.5px');
  assert.equal(weightFor(css, 'body.nevo-native-app .nevo-ref-orders-header p'), 400);
  assert.equal(weightFor(css, 'body.nevo-native-app .nevo-ref-order-tabs button'), 550);
  assert.equal(weightFor(css, 'body.nevo-native-app .nevo-ref-seller-metrics strong'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .nevo-ref-seller-card strong'), 550);
  assert.equal(weightFor(css, 'body.nevo-native-app .nevo-ref-seller-card small'), 400);
});

test('seller product editor owns its final typography directly', () => {
  const css = fs.readFileSync(sellerProductsPath, 'utf8');

  assert.equal(weightFor(css, '.swp-editor-sheet .swp-editor-header h2'), 650);
  assert.equal(propertyFor(css, '.swp-editor-sheet .swp-section-title', 'font-size'), '15px');
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-section-title'), 600);
  assert.equal(propertyFor(css, '.swp-editor-sheet .swp-field > span', 'font-size'), '12px');
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-field > span'), 500);
  assert.equal(propertyFor(css, '.swp-editor-sheet .swp-input', 'font-size'), '14px');
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-upload-button'), 600);
  assert.equal(propertyFor(css, '.swp-editor-sheet .swp-editor-footer button', 'font-size'), '15px');
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-editor-footer button'), 600);
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-media-scope'), 600);
});

test('shared typography does not compete with canonical PDP or seller editor owners', () => {
  const shared = fs.readFileSync(typographyPath, 'utf8');
  const buyerProduct = fs.readFileSync(buyerProductPath, 'utf8');

  assert.doesNotMatch(shared, /#productPage/);
  assert.doesNotMatch(shared, /\.swp-editor-sheet/);

  assert.equal(weightFor(buyerProduct, 'body.nevo-native-app #productPage .dz-product-name'), 650);
  assert.equal(weightFor(buyerProduct, 'body.nevo-native-app #productPage #productPrice'), 700);
  assert.equal(weightFor(buyerProduct, 'body.nevo-native-app #productActionBar .product-action-btn-buy'), 600);
});

test('frontend composition loads TP.2 and aligns the seller editor cache build', () => {
  const composition = fs.readFileSync(compositionPath, 'utf8');
  const sellerProducts = fs.readFileSync(sellerProductsJsPath, 'utf8');

  assert.match(composition, /DZ_TYPOGRAPHY_BUILD\s*=\s*'TP\.2'/);
  assert.match(composition, /\.\/css\/dz-typography-polish\.css\?v='\s*\+\s*encodeURIComponent\(DZ_TYPOGRAPHY_BUILD\)/);
  assert.match(composition, /DZ_SELLER_PRODUCTS_BUILD\s*=\s*'16\.2I\.7'/);
  assert.match(composition, /\.\/js\/seller-workspace-products\.js\?v='\s*\+\s*encodeURIComponent\(DZ_SELLER_PRODUCTS_BUILD\)/);
  assert.match(sellerProducts, /const BUILD\s*=\s*'16\.2I\.7'/);
});
