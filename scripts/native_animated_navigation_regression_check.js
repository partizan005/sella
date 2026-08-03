'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');

const index = read('webapp', 'index.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const navCss = read('webapp', 'css', 'nevo-native-navigation.css');
const bot = read('bot', 'bot.py');
const legacyFiles = [
    'marketplace.css',
    'navigation-refinement.css',
    'buyer-ui-reset.css',
    'no-liquid-glass.css',
    'final-interface.css'
].map(name => ({ name, source: read('webapp', 'css', name) }));

const failures = [];
const requireIn = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidIn = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

requireIn(index, 'data-build="3C.28.0-native-catalog-product"', 'buyer build marker missing');
requireIn(index, './css/nevo-native-navigation.css?v=3C.28.0', 'native navigation stylesheet missing');
requireIn(index, '<nav class="bottom-nav nv-bottom-nav"', 'semantic native navigation container missing');
requireIn(index, 'aria-label="Основная навигация"', 'navigation landmark label missing');

for (const key of ['home', 'favorites', 'cart', 'profile']) {
    requireIn(index, `data-nav="${key}"`, `navigation item missing: ${key}`);
}
for (const iconClass of [
    'nv-nav-home',
    'nv-nav-heart',
    'nv-nav-bag',
    'nv-nav-profile',
    'nv-home-roof',
    'nv-heart-outline',
    'nv-bag-item',
    'nv-profile-shoulders'
]) {
    requireIn(index, iconClass, `animated SVG part missing: ${iconClass}`);
}

const navStart = index.indexOf('<nav class="bottom-nav nv-bottom-nav"');
const navEnd = index.indexOf('</nav>', navStart);
const navMarkup = navStart >= 0 && navEnd >= 0 ? index.slice(navStart, navEnd + 6) : '';
forbidIn(navMarkup, 'data-lucide=', 'bottom navigation still depends on Lucide replacement');

for (const token of [
    'function playBottomNavIconAnimation(navKey, options = {})',
    'function bindBottomNavAnimations()',
    'function animateBottomNavBadge(badge, nextCount)',
    "activeItem.setAttribute('aria-current', 'page')",
    "window.matchMedia('(prefers-reduced-motion: reduce)')",
    'hapticSelection();'
]) {
    requireIn(app, token, `navigation runtime missing: ${token}`);
}

for (const token of [
    '.bottom-nav.nv-bottom-nav',
    '--nv-bottom-nav-safe: env(safe-area-inset-bottom, 0px)',
    '.nav-item.is-animating[data-nav="home"]',
    '.nav-item.is-animating[data-nav="favorites"]',
    '.nav-item.is-animating[data-nav="cart"]',
    '.nav-item.is-animating[data-nav="profile"]',
    '@keyframes nvNavHomeRoof',
    '@keyframes nvNavHeartBeat',
    '@keyframes nvNavBagDrop',
    '@keyframes nvNavProfileShoulders',
    '@media (prefers-reduced-motion: reduce)'
]) {
    requireIn(navCss, token, `native navigation style missing: ${token}`);
}

forbidIn(navCss, '!important', 'native navigation must not add !important');
forbidIn(navCss, 'backdrop-filter: blur', 'native navigation must not reintroduce Liquid Glass');
forbidIn(navCss, 'border-radius: 40px', 'legacy floating capsule radius returned');
requireIn(navCss, 'border-top: 1px solid var(--nv-bottom-nav-border)', 'system-bar top divider missing');
requireIn(navCss, 'bottom: 0;', 'native navigation is not anchored to the viewport bottom');

for (const { name, source } of legacyFiles) {
    const strippedSearchHide = source.replace(/body\.search-mode \.bottom-nav\s*\{[^}]*\}/g, '');
    if (/\.bottom-nav|\.nav-item|\.nav-pill|\.nav-icon|\.nav-count-badge/.test(strippedSearchHide)) {
        failures.push(`legacy bottom-navigation ownership remains in ${name}`);
    }
}

requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.28.0"', 'bot marketplace runtime version missing');

// Basic structural guard for CSS files without pulling another parser into production deps.
let depth = 0;
for (const char of navCss.replace(/\/\*[\s\S]*?\*\//g, '')) {
    if (char === '{') depth += 1;
    if (char === '}') depth -= 1;
    if (depth < 0) failures.push('native navigation CSS has an unexpected closing brace');
}
if (depth !== 0) failures.push('native navigation CSS braces are unbalanced');

if (failures.length) {
    console.error('Native animated navigation regression: FAILED');
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log('Native animated navigation regression: PASSED');
