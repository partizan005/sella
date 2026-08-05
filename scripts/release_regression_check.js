#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const root = path.resolve(__dirname, '..');
const strictRelease = process.argv.includes('--strict-release');
const skipComponents = process.argv.includes('--skip-components');
const failures = [];
const warnings = [];
const blockers = [];

const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const exists = relative => fs.existsSync(path.join(root, relative));
const fail = message => failures.push(message);
const warn = message => warnings.push(message);
const block = message => blockers.push(message);
const requireText = (source, token, message) => {
    if (!source.includes(token)) fail(message);
};
const forbidText = (source, token, message) => {
    if (source.includes(token)) fail(message);
};

const requiredFiles = [
    'webapp/index.html',
    'webapp/admin.html',
    'webapp/superadmin.html',
    'webapp/js/marketplace-app.js',
    'webapp/js/config.js',
    'webapp/js/api-client.js',
    'webapp/js/telegram-auth.js',
    'bot/api.py',
    'bot/bot.py',
    'requirements.txt',
    'requirements.lock.sha256',
    'vercel.json',
];
for (const relative of requiredFiles) {
    if (!exists(relative)) fail(`required release file is missing: ${relative}`);
}

if (failures.length === 0) {
    const index = read('webapp/index.html');
    const admin = read('webapp/admin.html');
    const superadmin = read('webapp/superadmin.html');
    const app = read('webapp/js/marketplace-app.js');
    const config = read('webapp/js/config.js');
    const api = read('bot/api.py');
    const bot = read('bot/bot.py');

    requireText(index, 'data-build="3C.34.0-release-security-gate"', 'buyer release build marker is missing');
    requireText(admin, 'data-admin-ui="3C.18.0-native-cleanup"', 'seller-admin release build marker is missing');
    requireText(superadmin, 'data-build="3C.22.0-native-cleanup"', 'superadmin release build marker is missing');
    requireText(bot, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot WebApp runtime version is missing');
    requireText(index, '<span>Версия 3C.34.0</span>', 'visible buyer version is stale');

    requireText(
        app,
        "const base = 'https://sella-chi.vercel.app/admin.html?v=3C.18.0';",
        'buyer profile opens a stale seller-admin asset version',
    );
    requireText(
        app,
        "url = 'https://sella-chi.vercel.app/superadmin.html?v=3C.22.0';",
        'buyer profile opens a stale superadmin asset version',
    );
    forbidText(app, '3C.24.0', 'obsolete 3C.24.0 navigation cache marker remains');
    requireText(
        index,
        'id="shopBannerInstagramLink" class="nv-shop-banner-instagram" href="#" target="_blank" rel="noopener noreferrer"',
        'external shop link is missing noopener/noreferrer protection',
    );

    const productionOrigin = 'https://partizan005-sella-40a6.twc1.net';
    requireText(index, `var API_ORIGIN = '${productionOrigin}';`, 'index API origin is not the production Timeweb origin');
    requireText(config, `API_URL: '${productionOrigin}'`, 'config API origin is not the production Timeweb origin');

    const productionSources = [
        ['webapp/index.html', index],
        ['webapp/admin.html', admin],
        ['webapp/superadmin.html', superadmin],
        ['webapp/js/marketplace-app.js', app],
        ['webapp/js/config.js', config],
        ['bot/api.py', api],
        ['bot/bot.py', bot],
    ];
    const forbiddenHosts = [
        'railway.app',
        'up.railway.app',
        'amvera.io',
        'localhost:',
        '127.0.0.1:',
    ];
    for (const [relative, source] of productionSources) {
        for (const token of forbiddenHosts) {
            if (source.toLowerCase().includes(token)) {
                fail(`legacy or local host remains in ${relative}: ${token}`);
            }
        }
    }

    const pageFiles = [
        'webapp/index.html',
        'webapp/admin.html',
        'webapp/superadmin.html',
    ];
    const assetPattern = /<(?:link|script)\b[^>]*(?:href|src)="([^"]+)"/gi;
    for (const relative of pageFiles) {
        const source = read(relative);
        const seen = new Set();
        let match;
        while ((match = assetPattern.exec(source)) !== null) {
            const reference = match[1].trim();
            if (
                !reference ||
                reference.startsWith('http://') ||
                reference.startsWith('https://') ||
                reference.startsWith('//') ||
                reference.startsWith('data:') ||
                reference.startsWith('#')
            ) {
                continue;
            }
            const clean = reference.split(/[?#]/, 1)[0];
            const absolute = path.resolve(root, path.dirname(relative), clean);
            if (!absolute.startsWith(root + path.sep)) {
                fail(`asset escapes project root in ${relative}: ${reference}`);
                continue;
            }
            if (!fs.existsSync(absolute)) {
                fail(`linked local asset does not exist in ${relative}: ${reference}`);
            }
            const key = path.normalize(clean).toLowerCase();
            if (seen.has(key)) fail(`duplicate local asset link in ${relative}: ${clean}`);
            seen.add(key);
        }
    }

    for (const relative of pageFiles) {
        const source = read(relative);
        const ids = [...source.matchAll(/\bid="([^"$]+)"/g)].map(match => match[1]);
        const counts = new Map();
        for (const id of ids) counts.set(id, (counts.get(id) || 0) + 1);
        const duplicates = [...counts.entries()]
            .filter(([, count]) => count > 1)
            .map(([id]) => id);
        if (duplicates.length) fail(`duplicate static HTML IDs in ${relative}: ${duplicates.join(', ')}`);
    }

    const obsoleteStyles = [
        'buyer-final-pass.css',
        'buyer-ui-reset.css',
        'checkout-profile-refinement.css',
        'final-interface.css',
        'home-categories-accordion.css',
        'home-refinement.css',
        'no-liquid-glass.css',
        'admin.css',
        'admin-shell.css',
        'superadmin.css',
        'catalog-card-consistency.css',
        'catalog-product-refinement.css',
    ];
    for (const fileName of obsoleteStyles) {
        const relative = `webapp/css/${fileName}`;
        if (exists(relative)) fail(`obsolete stylesheet still exists: ${relative}`);
        for (const pageRelative of pageFiles) {
            const source = read(pageRelative);
            const linkedAssets = [...source.matchAll(assetPattern)]
                .map(match => match[1].split(/[?#]/, 1)[0])
                .map(reference => path.basename(reference));
            if (linkedAssets.includes(fileName)) {
                fail(`obsolete stylesheet is still linked in ${pageRelative}: ${fileName}`);
            }
        }
    }

    const nativeCssFiles = fs.readdirSync(path.join(root, 'webapp', 'css'))
        .filter(name => /^nevo-native-.*\.css$/i.test(name))
        .map(name => `webapp/css/${name}`)
        .sort();
    let totalImportant = 0;
    for (const name of fs.readdirSync(path.join(root, 'webapp', 'css')).filter(name => name.endsWith('.css'))) {
        const css = read(`webapp/css/${name}`);
        totalImportant += (css.match(/!important\b/g) || []).length;
    }
    for (const relative of nativeCssFiles) {
        const css = read(relative);
        if (css.includes('!important')) fail(`${relative} contains !important`);
        const activeBackdrop = [...css.matchAll(/(?:-webkit-)?backdrop-filter\s*:\s*([^;]+);/gi)]
            .map(match => match[1].trim().toLowerCase())
            .filter(value => value !== 'none');
        if (activeBackdrop.length) fail(`${relative} contains active backdrop-filter`);
        if (/(?:^|[;{\s])filter\s*:\s*blur\(/i.test(css)) fail(`${relative} contains blur filter`);
    }
    if (totalImportant > 60) fail(`global !important budget exceeded: ${totalImportant} > 60`);

    const staticStyleCount = source => (source.match(/\sstyle="/g) || []).length;
    const buyerInline = staticStyleCount(index);
    const adminInline = staticStyleCount(admin);
    const superadminInline = staticStyleCount(superadmin);
    if (buyerInline > 70) fail(`buyer static inline-style budget exceeded: ${buyerInline} > 70`);
    if (adminInline > 22) fail(`admin static inline-style budget exceeded: ${adminInline} > 22`);
    if (superadminInline !== 0) fail(`superadmin static inline-style budget exceeded: ${superadminInline} > 0`);

    for (const token of ['confirm(', 'prompt(']) {
        if (admin.includes(token)) warn(`legacy browser dialog remains in seller admin: ${token}`);
        if (superadmin.includes(token)) fail(`browser dialog remains in superadmin: ${token}`);
    }

    const requiredApiRoutes = [
        '/health',
        '/public-catalog',
        '/session-context',
        '/send-order',
        '/my-orders',
        '/seller-orders',
        '/update-order-status',
        '/reviews/eligibility',
        '/submit-review',
        '/seller-analytics',
        '/superadmin-data',
        '/seller-action',
    ];
    for (const route of requiredApiRoutes) {
        if (!api.includes(`"${route}"`)) fail(`required API route is not registered: ${route}`);
    }
    for (const token of [
        '"mode": "atomic-postgres-exact-sku"',
        '"browser_critical_writes": "denied"',
        '"mode": "verified-order-item-review"',
        '"viewer": "superadmin-only"',
    ]) {
        requireText(api, token, `health contract token is missing: ${token}`);
    }

    const requiredBuyerFlowTokens = [
        'async function loadCatalog(options = {})',
        'function openProductDetail(product)',
        'function renderCart()',
        'async function confirmOrder()',
        'function loadOrderHistory()',
        'function repeatOrderGroup(groupKey)',
        'function captureProductReturnState(',
        'function restoreProductReturnPosition(',
        'function renderCommercePhoto(',
        "modal.className = 'nv-review-overlay'",
    ];
    for (const token of requiredBuyerFlowTokens) {
        requireText(app, token, `buyer release flow token is missing: ${token}`);
    }

    const requiredAdminFlowTokens = [
        'function switchTab(tab, options = {})',
        'function openProductForm()',
        'async function loadOrders(page = 0)',
        'async function updateOrderStatus(',
        'async function fetchSellerAnalytics(force = false)',
    ];
    for (const token of requiredAdminFlowTokens) {
        requireText(admin, token, `seller-admin release flow token is missing: ${token}`);
    }

    const requiredSuperadminFlowTokens = [
        'function switchTab(',
        'function filterOrders()',
        'function filterAuditEvents()',
        'function requestSuperadminConfirmation({',
    ];
    for (const token of requiredSuperadminFlowTokens) {
        requireText(superadmin, token, `superadmin release flow token is missing: ${token}`);
    }

    if (
        bot.includes('def _bot_restore_order_stock(order):') &&
        bot.includes('supabase.table("products").update')
    ) {
        block('Bot cancellation still restores product stock manually instead of using the shared atomic order-transition RPC.');
    }
    if (!/rpc\(\s*["']nevo_apply_subscription_payment["']/m.test(bot)) {
        block('Subscription payment persistence and seller-plan activation are still separate writes, not one atomic database RPC.');
    }

    if (!skipComponents) {
        const componentScripts = [
            'scripts/write_access_regression_check.js',
            'scripts/storage_migration_regression_check.js',
            'scripts/seller_profile_regression_check.js',
            'scripts/profile_compact_regression_check.js',
            'scripts/profile_native_settings_regression_check.js',
            'scripts/native_design_foundation_regression_check.js',
            'scripts/native_animated_navigation_regression_check.js',
            'scripts/native_home_search_regression_check.js',
            'scripts/native_catalog_product_regression_check.js',
            'scripts/native_cart_checkout_regression_check.js',
            'scripts/native_profile_orders_regression_check.js',
            'scripts/native_seller_admin_regression_check.js',
            'scripts/native_superadmin_regression_check.js',
            'scripts/final_frontend_cleanup_regression_check.js',
            'scripts/buyer_polish_regression_check.js',
            'scripts/buyer_ui_consistency_regression_check.js',
            'scripts/buyer_viewport_profile_hotfix_regression_check.js',
            'scripts/buyer_profile_center_color_regression_check.js',
            'scripts/buyer_theme_isolation_regression_check.js',
            'scripts/release_security_gate_frontend_check.js',
        ];
        for (const relative of componentScripts) {
            const result = spawnSync(process.execPath, [path.join(root, relative)], {
                cwd: root,
                encoding: 'utf8',
            });
            if (result.status !== 0) {
                const detail = [result.stdout, result.stderr].filter(Boolean).join('\n').trim();
                fail(`component regression failed: ${relative}${detail ? `\n${detail}` : ''}`);
            }
        }
    }
}

for (const message of warnings) console.warn(`WARNING: ${message}`);
for (const message of blockers) console.warn(`RELEASE BLOCKER: ${message}`);

if (failures.length) {
    console.error('Stage 13.12 release regression: FAILED');
    for (const message of failures) console.error(`- ${message}`);
    process.exit(1);
}

if (strictRelease && blockers.length) {
    console.error('Stage 13.12 strict public-release gate: BLOCKED');
    for (const message of blockers) console.error(`- ${message}`);
    process.exit(2);
}

console.log(
    `Stage 13.12 source regression: PASSED (${blockers.length} known public-release blocker${blockers.length === 1 ? '' : 's'})`,
);
