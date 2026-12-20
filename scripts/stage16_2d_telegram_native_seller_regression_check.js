const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
    if (!condition) {
        console.error('STAGE_16_2D_FAIL:', message);
        process.exitCode = 1;
    }
}

const apiClient = read('webapp/js/api-client.js');
const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const native = read('webapp/js/seller-workspace-telegram.js');
const css = read('webapp/css/seller-workspace-telegram.css');
const baseRuntime = read('webapp/js/seller-workspace-runtime.js');
const products = read('webapp/js/seller-workspace-products.js');
const profile = read('webapp/js/seller-workspace-profile.js');
const browserSeller = native + '\n' + baseRuntime + '\n' + products + '\n' + profile;

assert(
    composition.includes("const DZ_SELLER_TELEGRAM_BUILD = 'PILOT5.0'") &&
    composition.includes("'./js/seller-workspace-telegram.js?v=' + encodeURIComponent(DZ_SELLER_TELEGRAM_BUILD)") &&
    composition.includes("'nevoSellerTelegramRuntime',") &&
    composition.includes("'PILOT5.0'"),
    'frontend composition must load the hardened Telegram-native seller runtime with a fresh cache version'
);
assert(
    !apiClient.includes('NevoGuardedMutationObserver') &&
    !apiClient.includes('restoreObserver') &&
    native.includes("attributeFilter: ['style', 'class']") &&
    !native.includes("attributeFilter: ['style', 'class', 'data-seller-workspace-view']") &&
    !native.includes("new MutationObserver(sortVariantRows).observe(document.body"),
    'Seller runtime must not depend on MutationObserver monkey-patching or global body observers'
);
assert(
    !apiClient.includes('const enableTelegramNativeSeller = false'),
    'Telegram-native Seller Workspace must not remain behind the emergency kill switch'
);
assert(
    !/\bcreateClient\s*\(/.test(browserSeller) &&
    !/\bsupabase\s*\.\s*from\s*\(/.test(browserSeller) &&
    !/\bdb\s*\.\s*from\s*\(/.test(browserSeller) &&
    !/\bdb\s*\.\s*storage\b/.test(browserSeller),
    'Seller Workspace must remain backend-only in the browser'
);
assert(
    native.includes("post('/seller-orders'") &&
    native.includes("post('/seller-analytics'") &&
    native.includes("post('/seller-products'") &&
    native.includes("post('/update-order-status'"),
    'native seller runtime must preserve trusted API contracts'
);
assert(
    native.includes('item && item.photo') && native.includes('sn-order-item-media'),
    'seller orders must render the immutable order item photo snapshot'
);
assert(
    native.includes('Object.entries(data.product_stats)') &&
    native.includes('stat.view') &&
    !native.includes('Object.values(data.product_stats)'),
    'analytics must preserve product ids and use backend singular stat keys'
);
assert(
    native.includes('terminalStatus(order && order.status)') &&
    native.includes('sn-action-sheet'),
    'terminal orders must not expose status mutations and active orders use an action sheet'
);
assert(
    css.includes('body.nevo-seller-native-active #bottomNav') &&
    css.includes('display: none !important'),
    'buyer bottom navigation must be hidden only inside Seller Workspace'
);
assert(
    css.includes('#sellerWorkspacePage .seller-workspace-dock') &&
    css.includes('--sn-radius: var(--sw-radius-group)') &&
    css.includes('--sn-inline: var(--nv-page-inline, 12px)'),
    'seller layout must inherit canonical Telegram-native spacing and grouped radius tokens'
);
assert(
    css.includes('.sn-settings-group') &&
    css.includes('.sn-settings-row') &&
    css.includes('.sn-metrics-group') &&
    css.includes('.sn-order-item'),
    'Telegram grouped settings, analytics and order primitives are missing'
);
assert(
    css.includes('-webkit-backdrop-filter: none !important') &&
    css.includes('backdrop-filter: none !important'),
    'product editor footer must remain opaque and non-glass'
);
assert(
    native.includes("window.NEVO_SELLER_WORKSPACE.open('products')") &&
    native.includes("window.NEVO_SELLER_WORKSPACE.open('profile')"),
    'visual convergence must reuse existing functional workspace modules instead of duplicating business logic'
);

if (!process.exitCode) console.log('STAGE_16_2D_TELEGRAM_NATIVE_OK');
