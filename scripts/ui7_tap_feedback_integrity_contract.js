const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (relativePath) => fs.readFileSync(path.join(root, relativePath), 'utf8');

const core = read('webapp/css/nevo-native-core.css');
const home = read('webapp/css/nevo-native-home-search.css');
const catalog = read('webapp/css/nevo-native-catalog-product.css');
const pdp = read('webapp/css/dz-buyer-product.css');
const cart = read('webapp/css/nevo-native-cart-checkout.css');

function cssBlock(source, selector) {
  const start = source.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`Missing CSS selector: ${selector}`);
  const braceStart = source.indexOf('{', start);
  let depth = 0;
  for (let index = braceStart; index < source.length; index += 1) {
    if (source[index] === '{') depth += 1;
    if (source[index] === '}') {
      depth -= 1;
      if (depth === 0) return source.slice(braceStart + 1, index);
    }
  }
  throw new Error(`Unclosed CSS selector: ${selector}`);
}

function optionalCssBlock(source, selector) {
  const start = source.indexOf(`${selector} {`);
  if (start < 0) return null;
  return cssBlock(source, selector);
}

function requireMatch(condition, message) {
  if (!condition) throw new Error(message);
}

function requireNoPressBackground(selector, idleSelector, message) {
  cssBlock(home, idleSelector);
  const block = optionalCssBlock(home, selector);
  requireMatch(
    block === null || !/(^|;)\s*background(?:-color)?\s*:/.test(block),
    message,
  );
  return block;
}

const buyerRoot = cssBlock(
  core,
  'body.nevo-native-app,\nbody.nevo-native-admin,\nbody.nevo-native-superadmin',
);
requireMatch(
  /-webkit-tap-highlight-color\s*:\s*transparent\s*;/.test(buyerRoot),
  'Buyer root must suppress the WebKit tap highlight',
);

const topActionActive = requireNoPressBackground(
  'body.nevo-native-app .buyer-icon-btn:active',
  'body.nevo-native-app .buyer-icon-btn',
  'Top buyer actions must not add a grey active background',
);
requireMatch(
  topActionActive && /transform\s*:\s*scale\(/.test(topActionActive),
  'Top buyer actions must retain lightweight press feedback',
);

requireNoPressBackground(
  'body.nevo-native-app .inline-search-result-item:active',
  'body.nevo-native-app .inline-search-result-item',
  'Inline search results must not add a grey active background',
);
requireNoPressBackground(
  'body.nevo-native-app .home-category-row:active',
  'body.nevo-native-app .home-category-row',
  'Home category rows must not add a grey active background',
);
const fullSearchActive = requireNoPressBackground(
  'body.nevo-native-app .search-result-card:active',
  'body.nevo-native-app .search-result-card',
  'Full search result cards must not add a grey active background',
);
requireMatch(
  fullSearchActive && /transform\s*:\s*none\s*;/.test(fullSearchActive),
  'Full search result cards must keep their stable transform contract',
);

const catalogActive = cssBlock(catalog, 'body.nevo-native-app .nv-catalog-card:active');
requireMatch(
  /transform\s*:\s*scale\(/.test(catalogActive),
  'Catalog cards must retain lightweight scale feedback',
);

const sellerStore = cssBlock(pdp, 'body.nevo-native-app #productPage .dz-product-seller-store');
const trustRow = cssBlock(pdp, 'body.nevo-native-app #productPage .dz-product-trust-row');
requireMatch(
  /-webkit-tap-highlight-color\s*:\s*transparent\s*;/.test(sellerStore)
    && /-webkit-tap-highlight-color\s*:\s*transparent\s*;/.test(trustRow),
  'PDP navigation rows must keep explicit transparent tap highlight ownership',
);
requireMatch(
  /\.dz-product-size-option\.active\s*\{/.test(pdp)
    && /\.dz-product-color-option\.active\s+\.dz-product-color-swatch\s*\{/.test(pdp),
  'PDP selected size/color states must remain intact',
);

const cartPrimary = cssBlock(cart, '.nv-primary-action,\n.cart-empty-btn,\n.checkout-btn,\n.os-btn-primary');
const cartPrimaryActive = cssBlock(cart, '.nv-primary-action:active,\n.cart-empty-btn:active,\n.checkout-btn:active,\n.os-btn-primary:active');
requireMatch(
  /-webkit-tap-highlight-color\s*:\s*transparent\s*;/.test(cartPrimary),
  'Cart and checkout primary actions must retain transparent tap highlight',
);
requireMatch(
  /transform\s*:\s*scale\(/.test(cartPrimaryActive),
  'Cart and checkout primary actions must retain press feedback',
);

console.log('DZ_UI7_TAP_FEEDBACK_CONTRACT_OK');
