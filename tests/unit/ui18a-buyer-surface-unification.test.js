#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '../..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const theme = read('webapp/css/theme-appearance.css');
const runtime = read('webapp/js/runtime-stability.js');
const failures = [];

const requireText = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidText = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

requireText(theme, 'DZ UI18A — canonical buyer surface foundation', 'UI18A theme owner marker is missing');
requireText(theme, 'html[data-nevo-theme="light"] body.nevo-native-app', 'light buyer theme scope is missing');
requireText(theme, 'html[data-nevo-theme="dark"] body.nevo-native-app', 'dark buyer theme scope is missing');
requireText(theme, '--nv-bg: #f4f6f8;', 'light canonical page background is missing');
requireText(theme, '--nv-surface: #ffffff;', 'light canonical surface is missing');
requireText(theme, '--nv-surface-strong: #eef1f4;', 'light canonical strong surface is missing');
requireText(theme, '--nv-text: #111318;', 'light canonical text is missing');
requireText(theme, '--nv-bg: #11161c;', 'dark canonical page background is missing');
requireText(theme, '--nv-surface: #1b222a;', 'dark canonical surface is missing');
requireText(theme, '--nv-surface-strong: #242c35;', 'dark canonical strong surface is missing');
requireText(theme, '--nv-text: #f7f8fa;', 'dark canonical text is missing');
requireText(theme, '--nevo-ref-bg: var(--nv-bg);', 'reference page token is not aliased to canonical page');
requireText(theme, '--nevo-ref-card: var(--nv-surface);', 'reference card token is not aliased to canonical surface');
requireText(theme, '--nevo-ref-line: var(--nv-border);', 'reference border token is not aliased to canonical border');
requireText(theme, 'html[data-nevo-theme] body.nevo-native-app #bottomNav.nevo-ref-tabbar', 'bottom nav canonical surface override is missing');
requireText(theme, 'background: var(--nv-surface) !important;', 'bottom nav does not use canonical surface');
requireText(theme, 'html[data-nevo-theme] body.nevo-native-app #nevoBootSplash', 'boot splash canonical background guard is missing');
forbidText(theme, '--tg-theme-', 'canonical buyer theme owner must not read Telegram CSS variables directly');

requireText(runtime, 'function syncBuyerThemeChrome()', 'canonical Telegram chrome sync helper is missing');
requireText(runtime, "readBuyerThemeToken('--nv-bg'", 'Telegram chrome does not read canonical page token');
requireText(runtime, "readBuyerThemeToken('--nv-surface'", 'Telegram chrome does not read canonical surface token');
requireText(runtime, "telegram.setHeaderColor(palette.page)", 'Telegram header does not use canonical page token');
requireText(runtime, "telegram.setBackgroundColor(palette.page)", 'Telegram app background does not use canonical page token');
requireText(runtime, "telegram.setBottomBarColor(palette.bottom)", 'Telegram bottom bar does not use canonical surface token');
requireText(runtime, "metaThemeColor.setAttribute('content', palette.page)", 'browser theme-color does not use canonical page token');
requireText(runtime, "attributeFilter: ['data-nevo-theme']", 'theme chrome is not resynchronized after resolved theme changes');
requireText(runtime, 'syncBuyerThemeChrome\n    });', 'canonical theme chrome helper is not exposed through NEVO_RUNTIME');

if (failures.length) {
    console.error('UI18A buyer surface unification contract: FAILED');
    failures.forEach(message => console.error(`- ${message}`));
    process.exit(1);
}

console.log('UI18A buyer surface unification contract: PASSED');
