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
const core = read('webapp/css/nevo-native-core.css');
const runtime = read('webapp/css/runtime-stability.css');
const profile = read('webapp/css/nevo-native-profile-orders.css');
const home = read('webapp/css/nevo-native-home-search.css');
const catalog = read('webapp/css/nevo-native-catalog-product.css');
const cart = read('webapp/css/nevo-native-cart-checkout.css');
const navigation = read('webapp/css/nevo-native-navigation.css');
const bot = read('bot/bot.py');

requireText(index, 'data-build="3C.34.0-release-security-gate"', 'buyer build marker is stale');
requireText(index, 'id="nevoThemeColorMeta"', 'theme-color meta is missing');
requireText(index, "document.documentElement.setAttribute('data-nevo-theme', resolved);", 'early theme isolation attribute is missing');
requireText(index, "document.documentElement.setAttribute('data-nevo-theme-mode', mode);", 'early theme mode attribute is missing');
requireText(index, 'html[data-nevo-theme="dark"] #nevoBootSplash', 'inline splash does not follow the resolved NEVO theme');
forbidText(index, '@media(prefers-color-scheme:dark){#nevoBootSplash', 'inline splash still follows OS media independently');

requireText(core, 'html[data-nevo-theme="light"]', 'light theme token scope is missing');
requireText(core, 'html[data-nevo-theme="dark"]', 'dark theme token scope is missing');
requireText(core, 'body.theme-neutral {', 'explicit light body token scope is missing');
requireText(core, '--nv-bg: #f4f6fb;', 'light page token is missing');
requireText(core, '--nv-surface: #ffffff;', 'light surface token is missing');
requireText(core, '--nv-text: #121725;', 'light text token is missing');
requireText(core, '--nv-bg: #0d131d;', 'dark page token is missing');
requireText(core, '--nv-surface: #151d29;', 'dark surface token is missing');
requireText(core, '--nv-text: #f4f7fb;', 'dark text token is missing');
forbidText(core, '--tg-theme-', 'buyer native tokens still read Telegram CSS variables directly');

requireText(app, 'function syncTelegramThemeChrome(resolvedMode)', 'Telegram chrome sync helper is missing');
requireText(app, "document.documentElement.setAttribute('data-nevo-theme', resolvedMode);", 'runtime HTML theme attribute is missing');
requireText(app, "document.body.setAttribute('data-nevo-theme', resolvedMode);", 'runtime body theme attribute is missing');
requireText(app, "document.documentElement.style.colorScheme = resolvedMode;", 'native form color scheme is not synchronized');
requireText(app, 'webApp.setHeaderColor(palette.header)', 'Telegram header color is not synchronized');
requireText(app, 'webApp.setBackgroundColor(palette.background)', 'Telegram background color is not synchronized');
requireText(app, 'webApp.setBottomBarColor(palette.bottom)', 'Telegram bottom bar color is not synchronized');
requireText(app, "metaThemeColor.setAttribute('content', resolvedMode === 'dark' ? '#0d131d' : '#f4f6fb');", 'browser theme-color is not synchronized');

forbidText(runtime, '@media (prefers-color-scheme: dark)', 'runtime splash still ignores explicit user theme');
requireText(runtime, 'html[data-nevo-theme="dark"] #nevoBootSplash', 'runtime splash dark selector is missing');

for (const [name, source] of [
    ['profile', profile],
    ['home', home],
    ['catalog', catalog],
    ['cart', cart],
    ['navigation', navigation],
]) {
    requireText(source, 'var(--nv-', `${name} UI is not connected to native theme tokens`);
}

requireText(index, './css/nevo-native-core.css?v=3C.34.0', 'native core cache version is stale');
requireText(index, './js/marketplace-app.js?v=3C.34.0', 'buyer runtime cache version is stale');
requireText(index, '<span>Версия 3C.34.0</span>', 'visible profile version is stale');
requireText(bot, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot WebApp cache version is stale');

if (failures.length) {
    console.error('Stage 13.11.3 theme isolation regression: FAILED');
    for (const message of failures) console.error(`- ${message}`);
    process.exit(1);
}

console.log('Stage 13.11.3 theme isolation regression: PASSED');
