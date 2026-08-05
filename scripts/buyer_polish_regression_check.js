'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');

const index = read('webapp', 'index.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const coreCss = read('webapp', 'css', 'nevo-native-core.css');
const homeCss = read('webapp', 'css', 'nevo-native-home-search.css');
const catalogCss = read('webapp', 'css', 'nevo-native-catalog-product.css');
const profileCss = read('webapp', 'css', 'nevo-native-profile-orders.css');
const designCss = read('webapp', 'css', 'design-refinement.css');
const marketplaceCss = read('webapp', 'css', 'marketplace.css');
const bot = read('bot', 'bot.py');

const failures = [];
const requireIn = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidIn = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

requireIn(index, 'data-build="3C.34.0-release-security-gate"', 'Stage 13.10 build marker missing');
requireIn(index, '<span>Версия 3C.34.0</span>', 'visible buyer version missing');
requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot runtime version missing');

requireIn(coreCss, 'body.nevo-native-app .page-content', 'native shell width owner missing');
requireIn(coreCss, 'max-width: none;', 'buyer shell remains artificially narrow');
requireIn(coreCss, '.nv-commerce-photo-image', 'shared commerce photo foreground missing');
requireIn(coreCss, '.nv-commerce-photo-image--preview', 'preview media mode missing');
requireIn(coreCss, '.nv-commerce-photo-image--detail', 'detail media mode missing');
requireIn(coreCss, 'object-fit: cover;', 'edge-to-edge preview photo missing');
requireIn(coreCss, 'object-fit: contain;', 'detail photo preservation missing');
forbidIn(designCss, 'max-width: var(--buyer-page-max);\n    margin-inline: auto;\n}\n\n.page-content', 'legacy buyer shell max-width remains active');

requireIn(homeCss, 'min-height: 98px;', 'category rows are not large enough');
requireIn(homeCss, 'width: 66px;', 'category media is not large enough');
requireIn(homeCss, 'font-size: 17px;', 'category title is not large enough');
requireIn(homeCss, 'aspect-ratio: 3 / 4;', 'new-arrival photo ratio missing');
forbidIn(homeCss, 'padding: 7px;', 'new-arrival image padding remains');

requireIn(catalogCss, 'aspect-ratio: 3 / 4;', 'catalog photo ratio missing');
requireIn(catalogCss, 'min-height: 0;', 'catalog information block remains artificially tall');
requireIn(catalogCss, 'background: transparent;', 'product detail price reset missing');
requireIn(catalogCss, 'padding: 0;', 'photo/price reset missing');
forbidIn(app, 'class="product-btn nv-catalog-add"', 'direct catalog add-to-cart remains');
forbidIn(app, 'addAction:', 'catalog add action remains');
requireIn(app, 'function renderCommercePhoto(item, options = {})', 'shared media renderer missing');
requireIn(app, '${renderCommercePhoto(item)}', 'catalog does not use shared media renderer');
requireIn(app, "${renderCommercePhoto(item, { placeholder: item.icon || '🛍' })}", 'home picks do not use shared media renderer');

requireIn(app, 'function captureProductReturnState(', 'product return-state capture missing');
requireIn(app, 'window.history.replaceState(', 'history.state persistence missing');
requireIn(app, "captureProductReturnState('searchPage', 'search')", 'search product return-state capture missing');
requireIn(app, 'function restoreProductReturnPosition(', 'scroll restoration missing');
requireIn(app, "restoreProductReturnPosition('perfumePage')", 'perfume return restoration missing');

requireIn(index, 'class="nv-ios-share-icon"', 'iOS-style share icon missing');
forbidIn(index, 'data-lucide="square-arrow-up"', 'old share icon remains');
forbidIn(marketplaceCss, 'background: #20253A;', 'legacy dark price block remains');
forbidIn(marketplaceCss, '.product-detail-price {', 'legacy marketplace price owner remains');

requireIn(index, '<strong>Авто</strong>', 'automatic theme copy missing');
requireIn(index, 'id="themeAppearanceValue">Авто</span>', 'automatic theme value missing');
requireIn(app, "const labels = { system: 'Авто'", 'automatic theme runtime label missing');
requireIn(app, "return 'system';", 'automatic theme is not the fallback');

for (const token of [
    '.nv-semantic-icon.nv-semantic-blue',
    '.nv-semantic-icon.nv-semantic-red',
    '.nv-semantic-icon.nv-semantic-orange',
    '.nv-semantic-icon.nv-semantic-purple',
    '.nv-semantic-icon.nv-semantic-green',
    '.nv-semantic-icon.nv-semantic-cyan',
    '.nv-semantic-icon.nv-semantic-graphite'
]) {
    requireIn(coreCss, token, `semantic profile icon color missing: ${token}`);
}
requireIn(index, 'profile-v2-quick-icon-orders nv-semantic-icon nv-semantic-blue', 'orders semantic icon class missing');
requireIn(index, 'profile-v2-quick-icon-favorites nv-semantic-icon nv-semantic-red', 'favorites semantic icon class missing');

for (const [name, source] of [
    ['core', coreCss],
    ['home', homeCss],
    ['catalog', catalogCss],
    ['profile', profileCss]
]) {
    if (source.includes('!important')) failures.push(`${name} native CSS contains !important`);
    const activeBackdrop = [...source.matchAll(/(?:-webkit-)?backdrop-filter\s*:\s*([^;]+);/gi)]
        .map(match => match[1].trim().toLowerCase())
        .filter(value => value !== 'none');
    if (activeBackdrop.length) failures.push(`${name} native CSS contains active backdrop-filter`);
}

if (failures.length) {
    console.error('Stage 13.10 buyer polish regression: FAILED');
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log('Stage 13.10 buyer polish regression: PASSED');
