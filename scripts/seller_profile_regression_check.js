'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const index = fs.readFileSync(path.join(root, 'webapp', 'index.html'), 'utf8');
const app = fs.readFileSync(path.join(root, 'webapp', 'js', 'marketplace-app.js'), 'utf8');
const css = fs.readFileSync(path.join(root, 'webapp', 'css', 'profile-v2.css'), 'utf8');
const admin = fs.readFileSync(path.join(root, 'webapp', 'admin.html'), 'utf8');
const bot = fs.readFileSync(path.join(root, 'bot', 'bot.py'), 'utf8');

const violations = [];

const requireIn = (source, needle, message) => {
    if (!source.includes(needle)) violations.push(message);
};

for (const id of [
    'profileSellerHero',
    'profileSellerLogo',
    'profileSellerName',
    'profileSellerPlanBadge',
    'profileSellerProducts',
    'profileSellerOrders',
    'profileSellerRevenue',
    'profileSellerViews'
]) {
    requireIn(index, `id="${id}"`, `seller profile element missing: ${id}`);
}

for (const action of [
    "openSellerLink('add')",
    "openSellerLink('orders')",
    "openSellerLink('products')",
    "openSellerLink('stats')",
    "openSellerLink('profile')",
    "openSellerLink('subscription')",
    "openSellerLink('shop')",
    'shareCurrentSellerShop()'
]) {
    requireIn(index, action, `seller profile action missing: ${action}`);
}

for (const runtime of [
    'function renderSellerWorkspace(seller)',
    'function renderSellerProfileLogo(seller)',
    'async function loadSellerProfileMetrics(seller)',
    "apiJson('/seller-analytics'",
    'safeHttpsUrl(String',
    'target.replaceChildren()',
    'function shareCurrentSellerShop()'
]) {
    requireIn(app, runtime, `seller profile runtime missing: ${runtime}`);
}

if (index.includes('>Управление магазином<')) {
    violations.push('duplicated seller management list returned');
}
requireIn(index, 'seller-profile-settings', 'seller hero settings control missing');
requireIn(index, 'seller-profile-hero-actions', 'seller hero storefront/share controls missing');

if (app.includes("document.getElementById('profileSellerCard').innerHTML")) {
    violations.push('seller profile returned to dynamic innerHTML rendering');
}
if (app.includes("db.from('products')") || app.includes('window.supabase')) {
    violations.push('seller profile introduced direct browser Supabase access');
}

for (const route of [
    '&tab=dashboard',
    '&tab=products',
    '&tab=orders',
    '&tab=stats',
    '&tab=profile',
    '&sheet=subscription',
    '&action=add-product'
]) {
    requireIn(app, route, `seller deep link missing: ${route}`);
}

for (const style of [
    '.seller-profile-hero',
    '.seller-profile-metrics',
    '.seller-profile-primary-grid',
    'body.theme-dark-premium .seller-profile-metric',
    '@media (max-width: 390px)'
]) {
    requireIn(css, style, `seller profile style missing: ${style}`);
}

for (const intent of [
    'function applyAdminLaunchIntent()',
    "action === 'add-product'",
    "sheet === 'subscription'",
    'applyAdminLaunchIntent();'
]) {
    requireIn(admin, intent, `admin launch intent missing: ${intent}`);
}

requireIn(index, 'data-build="3C.28.0-native-catalog-product"', 'seller profile build marker missing');
requireIn(index, './css/profile-v2.css?v=3C.28.0', 'seller profile CSS cache version missing');
requireIn(index, './js/marketplace-app.js?v=3C.28.0', 'seller profile JS cache version missing');
requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.28.0"', 'bot marketplace runtime version missing');

if (violations.length) {
    console.error('Seller profile regression: FAILED');
    for (const violation of violations) console.error(`- ${violation}`);
    process.exit(1);
}

console.log('Seller profile regression: PASSED');
