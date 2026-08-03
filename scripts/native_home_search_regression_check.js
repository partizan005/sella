'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');

const index = read('webapp', 'index.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const nativeCss = read('webapp', 'css', 'nevo-native-home-search.css');
const buyerReset = read('webapp', 'css', 'buyer-ui-reset.css');
const buyerFinal = read('webapp', 'css', 'buyer-final-pass.css');
const bot = read('bot', 'bot.py');

const failures = [];
const requireIn = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidIn = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

requireIn(index, 'data-build="3C.28.0-native-catalog-product"', 'Stage 13.2 build marker missing');
requireIn(index, './css/nevo-native-home-search.css?v=3C.28.0', 'native home/search stylesheet missing');
forbidIn(index, './css/home-refinement.css?', 'legacy home refinement is still loaded');
forbidIn(index, './css/home-categories-accordion.css?', 'legacy home category stylesheet is still loaded');

for (const token of [
    'class="buyer-topbar"',
    'id="topSearchBar"',
    'id="homeCategories"',
    'id="homePicks"',
    'class="native-search-header"',
    'id="nativeSearchClear"',
    'aria-live="polite"'
]) {
    requireIn(index, token, `native home/search structure missing: ${token}`);
}

for (const token of [
    'function renderSearchResults(items, query)',
    'function syncFullSearchClearButton()',
    'function clearFullSearch()',
    'function runSearchSuggestion(query)',
    'function openSearchWithQuery(query)',
    "openSearchWithQuery(input.value)",
    'hapticSelection();',
    'safeHttpsUrl(item.photo',
    'escHtml(item.name'
]) {
    requireIn(app, token, `native search runtime missing: ${token}`);
}

for (const token of [
    '.buyer-topbar',
    '.top-search-bar',
    '.hero-slider',
    '.home-category-list',
    '.home-subcategory-grid',
    '.home-pick-card',
    '.native-search-header',
    '.search-results-grid',
    '.search-result-card',
    '.all-categories-sheet',
    '@media (prefers-reduced-motion: reduce)'
]) {
    requireIn(nativeCss, token, `native home/search style missing: ${token}`);
}

forbidIn(nativeCss, '!important', 'native home/search stylesheet must not add !important');
forbidIn(nativeCss, 'backdrop-filter: blur', 'native home/search stylesheet must not add Liquid Glass');
forbidIn(nativeCss, '-webkit-backdrop-filter: blur', 'native home/search stylesheet must not add Liquid Glass');
requireIn(nativeCss, 'background: var(--nv-surface);', 'Telegram-native surface token is not used');
requireIn(nativeCss, 'background: var(--nv-accent-soft);', 'NEVO accent token is not used');
requireIn(nativeCss, 'env(safe-area-inset-bottom', 'safe-area support missing');

forbidIn(buyerFinal, '.home-pick-card {\n    display: flex !important', 'legacy priority home-card ownership remains');
forbidIn(buyerReset, 'body.theme-neutral .top-search-bar,', 'legacy reset still owns native search surface');
forbidIn(buyerReset, 'body.theme-neutral .inline-search-results,', 'legacy reset still owns inline search surface');
forbidIn(buyerReset, 'body.theme-neutral .home-pick-card,', 'legacy reset still owns home product cards');

requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.28.0"', 'bot runtime version missing');

let depth = 0;
const strippedCss = nativeCss.replace(/\/\*[\s\S]*?\*\//g, '');
for (const char of strippedCss) {
    if (char === '{') depth += 1;
    if (char === '}') depth -= 1;
    if (depth < 0) failures.push('native home/search CSS has an unexpected closing brace');
}
if (depth !== 0) failures.push('native home/search CSS braces are unbalanced');

if (failures.length) {
    console.error('Native home and search regression: FAILED');
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log('Native home and search regression: PASSED');
