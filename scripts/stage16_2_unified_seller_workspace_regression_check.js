const fs = require('fs');

function read(path) {
    return fs.readFileSync(path, 'utf8');
}

function assert(condition, message) {
    if (!condition) {
        console.error('STAGE_16_2_FAIL:', message);
        process.exitCode = 1;
    }
}

const apiServer = read('bot/api_server.py');
const backend = read('bot/seller_workspace.py');
const apiClient = read('webapp/js/api-client.js');
const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const runtime = read('webapp/js/seller-workspace-runtime.js');
const products = read('webapp/js/seller-workspace-products.js');
const profile = read('webapp/js/seller-workspace-profile.js');
const css = read('webapp/css/seller-workspace-v2.css');
const productsCss = read('webapp/css/seller-workspace-products.css');
const profileCss = read('webapp/css/seller-workspace-profile.css');
const marketplace = read('webapp/index.html');
const admin = read('webapp/admin.html');
const sellerBrowserCode = runtime + '\n' + products + '\n' + profile;
const sellerCss = css + '\n' + productsCss + '\n' + profileCss;

assert(
    apiServer.includes('register_seller_workspace(app)'),
    'api_server must register Seller Workspace routes before AppRunner.setup()'
);
assert(
    backend.includes('parse_and_verify_init_data') &&
    backend.includes('resolve_seller_for_user'),
    'seller-products must verify Telegram initData and resolve owned seller server-side'
);
assert(
    backend.includes('.eq("seller_id", seller["id"])'),
    'seller-products query must be scoped to the server-resolved seller id'
);
assert(
    backend.includes('app.router.add_post("/seller-products"'),
    'trusted seller-products route is missing'
);
assert(
    !/\bcreateClient\s*\(/.test(sellerBrowserCode) &&
    !/\bsupabase\s*\.\s*from\s*\(/.test(sellerBrowserCode) &&
    !/\bdb\s*\.\s*from\s*\(/.test(sellerBrowserCode) &&
    !/\bdb\s*\.\s*storage\b/.test(sellerBrowserCode),
    'in-app Seller Workspace must not create or use a direct Supabase browser client'
);
assert(
    runtime.includes("post('/seller-products'") &&
    runtime.includes("post('/seller-orders'") &&
    runtime.includes("post('/seller-analytics'") &&
    runtime.includes("post('/verify-seller'"),
    'workspace foundation must use trusted seller API endpoints'
);
assert(
    products.includes("post('/seller-products'") &&
    products.includes("post('/seller-product-variants'") &&
    products.includes("const endpoint = editorState.product ? '/update-product' : '/add-product'") &&
    products.includes('await post(endpoint, payload') &&
    products.includes("post('/delete-product'"),
    'in-app product editor must use the existing trusted product contracts'
);
assert(
    products.includes("'/media/upload'") &&
    products.includes("post('/media/delete'") &&
    products.includes("post('/generate-description'"),
    'in-app product editor must preserve media and AI backend flows'
);
assert(
    products.includes('targetW = 900') &&
    products.includes('targetH = 1200') &&
    products.includes("canvas.toBlob(resolve, 'image/jpeg'"),
    'product image upload must preserve the verified JPEG 900x1200 contract'
);
assert(
    products.includes('currentVariantRows()') &&
    products.includes('variants,') &&
    products.includes('size_stock: inventory.size_stock'),
    'product saves must include exact variants and legacy inventory mirrors'
);
assert(
    profile.includes("post('/update-shop'") &&
    profile.includes("post('/update-logo'") &&
    profile.includes("'/media/upload'") &&
    profile.includes('function openCanonicalTariffs()') &&
    profile.includes('window.DZ_EARLY_LAUNCH_TARIFFS') &&
    profile.includes('tariffs.open()') &&
    !profile.includes("post('/subscription-status'") &&
    !profile.includes("post('/subscription-invoice'") &&
    !profile.includes("post('/subscription-renewal'"),
    'shop settings must stay trusted and subscription entry must delegate to canonical DZ tariffs'
);
assert(
    profile.includes("'X-Media-Kind': 'shop_logo'") &&
    profile.includes("canvas.toBlob(resolve, 'image/png'"),
    'shop logo upload must preserve trusted media normalization'
);
assert(
    runtime.includes("window.openSellerLink = internalOpenSellerLink") &&
    runtime.includes("legacyOpenSellerLink = window.openSellerLink") &&
    products.includes('previousOpenSellerLink = window.openSellerLink') &&
    profile.includes('previousOpenSellerLink = window.openSellerLink'),
    'workspace must intercept seller navigation while preserving compatibility fallback'
);
assert(
    apiClient.includes("path.endsWith('/admin.html')") &&
    apiClient.includes("target.searchParams.set('workspace', 'seller')") &&
    apiClient.includes("target.searchParams.set('tab', tab)") &&
    apiClient.includes('window.location.replace(target.href)'),
    'legacy admin links must redirect into the canonical in-app Seller Workspace'
);
assert(
    composition.includes('./js/seller-workspace-runtime.js?v=') &&
    composition.includes('./js/seller-workspace-products.js?v=') &&
    composition.includes('./js/seller-workspace-profile.js?v='),
    'marketplace composition must load all unified Seller Workspace modules'
);
assert(
    marketplace.includes('id="sellerWorkspacePage"'),
    'canonical in-app sellerWorkspacePage owner is missing'
);
assert(
    admin.includes('data-admin-ui=') && admin.includes('id="adminControlDock"'),
    'standalone admin compatibility document must remain intact while old links redirect'
);
assert(
    css.includes('#sellerWorkspacePage') &&
    productsCss.includes('#sellerWorkspacePage') &&
    profileCss.includes('#sellerWorkspacePage') &&
    !/^\s*body\s*\{/m.test(sellerCss) &&
    !/^\s*\.header\s*\{/m.test(sellerCss) &&
    !/^\s*\.container\s*\{/m.test(sellerCss),
    'Seller Workspace CSS must stay scoped and must not redefine buyer globals'
);

if (!process.exitCode) {
    console.log('STAGE_16_2_UNIFIED_WORKSPACE_OK');
}
