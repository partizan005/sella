#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');
const failures = [];
const requireIn = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};
const forbidIn = (source, token, message) => {
    if (source.includes(token)) failures.push(message);
};

const index = read('webapp', 'index.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const coreCss = read('webapp', 'css', 'nevo-native-core.css');
const catalogCss = read('webapp', 'css', 'nevo-native-catalog-product.css');
const cartCss = read('webapp', 'css', 'nevo-native-cart-checkout.css');
const profileCss = read('webapp', 'css', 'nevo-native-profile-orders.css');
const profileBaseCss = read('webapp', 'css', 'profile-v2.css');
const bot = read('bot', 'bot.py');

requireIn(index, 'data-build="3C.34.0-release-security-gate"', 'Stage 13.11 build marker missing');
requireIn(index, '<span>Версия 3C.34.0</span>', 'visible buyer version missing');
requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot runtime version missing');

requireIn(app, "const mode = ['preview', 'cart', 'detail'].includes(options.mode)", 'commerce media modes missing');
requireIn(app, 'nv-commerce-photo-image--${mode}', 'mode-specific commerce photo class missing');
requireIn(app, "mode: 'cart'", 'cart does not use shared commerce photo renderer');
forbidIn(app, 'nv-commerce-photo-fill', 'legacy layered commerce image remains');
requireIn(coreCss, '.nv-commerce-photo-image--preview', 'preview photo mode CSS missing');
requireIn(coreCss, '.nv-commerce-photo-image--cart', 'cart photo mode CSS missing');
requireIn(coreCss, 'object-fit: cover;', 'preview photos are not edge-to-edge');
requireIn(coreCss, '.nv-commerce-photo-image--detail', 'detail photo mode CSS missing');
requireIn(cartCss, '.cart-photo .nv-commerce-photo-image', 'cart shared image selector missing');
requireIn(cartCss, 'object-fit: cover;', 'cart photo is not edge-to-edge');

requireIn(profileBaseCss, '.theme-appearance-overlay.is-open', 'theme sheet open class mismatch remains');
forbidIn(profileBaseCss, '.theme-appearance-overlay.open', 'legacy theme sheet open class remains');
requireIn(profileBaseCss, 'body.theme-appearance-open', 'theme sheet body lock missing');
requireIn(app, "overlay.classList.add('is-open')", 'theme runtime does not open sheet');
requireIn(app, "setThemeAppearance(mode)", 'theme selection runtime missing');

forbidIn(index, 'id="profileNotificationHeaderButton"', 'duplicate profile notification bell remains');
forbidIn(index, 'id="profileNotificationHeaderDot"', 'profile header notification dot remains');
requireIn(profileCss, 'background: transparent;', 'profile identity background is not transparent');
requireIn(profileCss, 'text-align: center;', 'profile identity is not centered');
requireIn(profileCss, 'border-radius: 50%;', 'profile avatar is not circular');

requireIn(index, 'id="ordersRefreshButton"', 'stable orders refresh button missing');
requireIn(index, 'class="nv-orders-refresh-icon"', 'inline orders refresh SVG missing');
forbidIn(index, 'class="nv-orders-refresh" type="button" onclick="refreshBuyerOrders()" aria-label="Обновить заказы">\n            <i data-lucide="refresh-cw"', 'Lucide refresh placeholder remains');
requireIn(app, "refreshButton.classList.add('is-loading')", 'orders refresh loading state missing');
requireIn(profileCss, '@keyframes nvOrdersRefreshSpin', 'orders refresh animation missing');

requireIn(catalogCss, 'inset: 0;', 'out-of-stock overlay does not cover media');
requireIn(catalogCss, 'pointer-events: none;', 'out-of-stock overlay blocks card interaction');
requireIn(catalogCss, 'min-height: 0;', 'catalog body remains artificially tall');
requireIn(catalogCss, 'max-height: 37px;', 'catalog title does not use compact two-line clamp');
requireIn(catalogCss, 'margin-top: 7px;', 'catalog price spacing is not compact');
forbidIn(catalogCss, 'margin-top: auto;', 'catalog price is still pushed to the bottom');
requireIn(catalogCss, 'flex-wrap: wrap;', 'catalog price row does not wrap safely');

for (const token of [
    '.nv-semantic-icon.nv-semantic-blue',
    '.nv-semantic-icon.nv-semantic-red',
    '.nv-semantic-icon.nv-semantic-orange',
    '.nv-semantic-icon.nv-semantic-purple',
    '.nv-semantic-icon.nv-semantic-green',
    '.nv-semantic-icon.nv-semantic-cyan',
    '.nv-semantic-icon.nv-semantic-graphite'
]) {
    requireIn(coreCss, token, `semantic icon color missing: ${token}`);
}
requireIn(index, 'product-seller-contact-icon nv-semantic-icon nv-semantic-blue', 'seller contact semantic icon missing');
requireIn(index, 'nv-delivery-icon nv-semantic-icon nv-semantic-purple', 'pickup semantic icon missing');
requireIn(index, 'nv-delivery-icon nv-semantic-icon nv-semantic-green', 'delivery semantic icon missing');

for (const [name, css] of [
    ['core', coreCss],
    ['catalog', catalogCss],
    ['cart', cartCss],
    ['profile', profileCss],
    ['profile-base', profileBaseCss]
]) {
    if (css.includes('!important')) failures.push(`${name} CSS contains !important`);
    const activeBackdrop = [...css.matchAll(/(?:-webkit-)?backdrop-filter\s*:\s*([^;]+);/gi)]
        .map(match => match[1].trim().toLowerCase())
        .filter(value => value !== 'none');
    if (activeBackdrop.length) failures.push(`${name} CSS contains active backdrop-filter`);
}

if (failures.length) {
    console.error('Stage 13.11 buyer UI consistency regression: FAILED');
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log('Stage 13.11 buyer UI consistency regression: PASSED');
