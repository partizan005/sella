'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');

const index = read('webapp', 'index.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const catalogCss = read('webapp', 'css', 'nevo-native-catalog-product.css');
const homeCss = read('webapp', 'css', 'nevo-native-home-search.css');
const bot = read('bot', 'bot.py');

const failures = [];
const requireIn = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidIn = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

requireIn(index, 'data-build="3C.34.0-release-security-gate"', 'Stage 13.3 build marker missing');
requireIn(index, './css/nevo-native-catalog-product.css?v=3C.34.0', 'native catalog/product stylesheet missing');
forbidIn(index, './css/catalog-product-refinement.css?', 'legacy catalog refinement is still loaded');
forbidIn(index, './css/catalog-card-consistency.css?', 'legacy catalog consistency layer is still loaded');

for (const token of [
    'class="category-page native-catalog-page"',
    'class="native-catalog-header"',
    'class="top-search-bar native-catalog-search"',
    'class="products-grid native-products-grid"',
    'class="product-detail nv-product-page"',
    'class="nv-product-media"',
    'class="nv-product-summary"',
    'class="nv-product-options"',
    'class="product-action-bar-inner product-action-bar-three"'
]) {
    requireIn(index, token, `native catalog/product structure missing: ${token}`);
}

for (const token of [
    'function renderCatalogProductCard(item, options = {})',
    'class="product-card nv-catalog-card',
    'class="product-img nv-catalog-media"',
    'class="nv-catalog-card-footer"',
    "meta.className = 'product-meta-badges'",
    'class="nv-product-current-price"',
    'class="nv-product-old-price"',
    'class="nv-product-discount"'
]) {
    requireIn(app, token, `native catalog/product runtime missing: ${token}`);
}

for (const token of [
    '.native-catalog-page',
    '.native-catalog-header',
    '.native-catalog-search.top-search-bar',
    '.native-products-grid',
    '.nv-catalog-card',
    '.nv-catalog-media',
    '.nv-catalog-card-footer',
    '.nv-product-page',
    '.nv-product-media',
    '.nv-product-summary',
    '.nv-product-options',
    '.product-info-tablist',
    '.product-action-bar-three',
    '@media (prefers-reduced-motion: reduce)'
]) {
    requireIn(catalogCss, token, `native catalog/product style missing: ${token}`);
}

forbidIn(catalogCss, '!important', 'native catalog/product stylesheet must not add !important');
forbidIn(catalogCss, 'backdrop-filter: blur', 'native catalog/product stylesheet must not add Liquid Glass');
forbidIn(catalogCss, '-webkit-backdrop-filter: blur', 'native catalog/product stylesheet must not add Liquid Glass');
requireIn(catalogCss, 'background: var(--nv-surface);', 'Telegram-native surface token is not used');
requireIn(catalogCss, 'background: var(--nv-accent);', 'NEVO accent token is not used');
requireIn(catalogCss, 'env(safe-area-inset-bottom', 'product action safe-area support missing');
forbidIn(app, 'class="product-btn nv-catalog-add"', 'catalog cards must not expose direct add-to-cart');
requireIn(app, 'function captureProductReturnState(', 'catalog return state capture missing');
requireIn(app, 'function restoreProductReturnPosition(', 'catalog scroll restoration missing');
requireIn(app, 'function renderCommercePhoto(', 'shared commerce photo renderer missing');

requireIn(homeCss, 'min-height: 98px;', 'home category rows were not enlarged');
requireIn(homeCss, 'font-size: 17px;', 'home category title was not enlarged');
requireIn(homeCss, 'width: 66px;', 'home category media was not enlarged');


requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot runtime version missing');

let depth = 0;
for (const char of catalogCss.replace(/\/\*[\s\S]*?\*\//g, '')) {
    if (char === '{') depth += 1;
    if (char === '}') depth -= 1;
    if (depth < 0) failures.push('native catalog/product CSS has an unexpected closing brace');
}
if (depth !== 0) failures.push('native catalog/product CSS braces are unbalanced');

if (failures.length) {
    console.error('Native catalog and product regression: FAILED');
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log('Native catalog and product regression: PASSED');
