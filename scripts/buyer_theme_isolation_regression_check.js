#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const failures = [];
const requireText = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidText = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

const index = read('webapp/index.html');
const app = read('webapp/js/marketplace-app.js');
const theme = read('webapp/css/theme-appearance.css');
const runtimeCss = read('webapp/css/runtime-stability.css');
const runtimeJs = read('webapp/js/runtime-stability.js');
const profile = read('webapp/css/nevo-native-profile-orders.css');
const home = read('webapp/css/nevo-native-home-search.css');
const catalog = read('webapp/css/nevo-native-catalog-product.css');
const cart = read('webapp/css/nevo-native-cart-checkout.css');
const navigation = read('webapp/css/nevo-native-navigation.css');

requireText(index, 'id="nevoThemeColorMeta"', 'theme-color meta is missing');
requireText(index, "document.documentElement.setAttribute('data-nevo-theme', resolved);", 'early theme isolation attribute is missing');
requireText(index, "document.documentElement.setAttribute('data-nevo-theme-mode', mode);", 'early theme mode attribute is missing');
requireText(index, 'html[data-nevo-theme="dark"] #nevoBootSplash', 'inline splash does not follow the resolved NEVO theme');
forbidText(index, '@media(prefers-color-scheme:dark){#nevoBootSplash', 'inline splash still follows OS media independently');

const coreLoad = index.indexOf('./css/nevo-native-core.css');
const themeLoad = index.indexOf('./css/theme-appearance.css');
if (coreLoad < 0 || themeLoad < 0 || themeLoad <= coreLoad) {
    failures.push('canonical theme owner must load after the legacy native core');
}

requireText(theme, 'html[data-nevo-theme="light"] body.nevo-native-app', 'canonical light buyer token scope is missing');
requireText(theme, 'html[data-nevo-theme="dark"] body.nevo-native-app', 'canonical dark buyer token scope is missing');
requireText(theme, '--nv-bg: #f4f6f8;', 'canonical light page token is missing');
requireText(theme, '--nv-surface: #ffffff;', 'canonical light surface token is missing');
requireText(theme, '--nv-text: #111318;', 'canonical light text token is missing');
requireText(theme, '--nv-bg: #11161c;', 'canonical dark page token is missing');
requireText(theme, '--nv-surface: #1b222a;', 'canonical dark surface token is missing');
requireText(theme, '--nv-text: #f7f8fa;', 'canonical dark text token is missing');
requireText(theme, '--nevo-ref-bg: var(--nv-bg);', 'reference page token is not linked to canonical buyer tokens');
requireText(theme, '--nevo-ref-card: var(--nv-surface);', 'reference card token is not linked to canonical buyer tokens');
forbidText(theme, '--tg-theme-', 'canonical buyer theme owner reads Telegram CSS variables directly');

requireText(app, "document.documentElement.setAttribute('data-nevo-theme', resolvedMode);", 'runtime HTML theme attribute is missing');
requireText(app, "document.body.setAttribute('data-nevo-theme', resolvedMode);", 'runtime body theme attribute is missing');
requireText(app, "document.documentElement.style.colorScheme = resolvedMode;", 'native form color scheme is not synchronized');

requireText(runtimeJs, 'function syncBuyerThemeChrome()', 'canonical Telegram chrome sync helper is missing');
requireText(runtimeJs, "readBuyerThemeToken('--nv-bg'", 'Telegram chrome is not linked to canonical page token');
requireText(runtimeJs, "readBuyerThemeToken('--nv-surface'", 'Telegram chrome is not linked to canonical surface token');
requireText(runtimeJs, 'telegram.setHeaderColor(palette.page)', 'Telegram header is not synchronized to canonical page token');
requireText(runtimeJs, 'telegram.setBackgroundColor(palette.page)', 'Telegram background is not synchronized to canonical page token');
requireText(runtimeJs, 'telegram.setBottomBarColor(palette.bottom)', 'Telegram bottom bar is not synchronized to canonical surface token');
requireText(runtimeJs, "metaThemeColor.setAttribute('content', palette.page)", 'browser theme-color is not synchronized to canonical page token');
requireText(runtimeJs, "attributeFilter: ['data-nevo-theme']", 'resolved theme changes are not resynchronized to Telegram chrome');

forbidText(runtimeCss, '@media (prefers-color-scheme: dark)', 'runtime splash still ignores explicit user theme');
requireText(runtimeCss, 'html[data-nevo-theme="dark"] #nevoBootSplash', 'runtime splash dark selector is missing');

for (const [name, source] of [
    ['profile', profile],
    ['home', home],
    ['catalog', catalog],
    ['cart', cart],
    ['navigation', navigation],
]) {
    requireText(source, 'var(--nv-', `${name} UI is not connected to native theme tokens`);
}

if (failures.length) {
    console.error('Stage 13.11.3 theme isolation regression: FAILED');
    for (const message of failures) console.error(`- ${message}`);
    process.exit(1);
}

console.log('Stage 13.11.3 theme isolation regression: PASSED');
