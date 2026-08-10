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
const runtime = read('webapp/js/seller-workspace-runtime.js');
const products = read('webapp/js/seller-workspace-products.js');
const css = read('webapp/css/seller-workspace-v2.css');
const productsCss = read('webapp/css/seller-workspace-products.css');
const marketplace = read('webapp/index.html');
const admin = read('webapp/admin.html');
const sellerBrowserCode = runtime + '\n' + products;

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
    runtime.includes("window.openSellerLink = internalOpenSellerLink") &&
    runtime.includes("legacyOpenSellerLink = window.openSellerLink") &&
    products.includes('previousOpenSellerLink = window.openSellerLink'),
    'workspace must intercept seller navigation while preserving compatibility fallback'
);
assert(
    apiClient.includes('seller-workspace-runtime.js?v=16.2.0') &&
    apiClient.includes('seller-workspace-products.js?v=16.2.0'),
    'marketplace bootstrap must load Seller Workspace and product parity modules'
);
assert(
    marketplace.includes('id="sellerWorkspacePage"'),
    'canonical in-app sellerWorkspacePage owner is missing'
);
assert(
    admin.includes('data-admin-ui=') && admin.includes('id="adminControlDock"'),
    'standalone admin fallback must remain intact until parity is verified'
);
assert(
    css.includes('#sellerWorkspacePage') &&
    productsCss.includes('#sellerWorkspacePage') &&
    !/^\s*body\s*\{/m.test(css + '\n' + productsCss) &&
    !/^\s*\.header\s*\{/m.test(css + '\n' + productsCss) &&
    !/^\s*\.container\s*\{/m.test(css + '\n' + productsCss),
    'Seller Workspace CSS must stay scoped and must not redefine buyer globals'
);

if (!process.exitCode) {
    console.log('STAGE_16_2_PRODUCTS_PARITY_OK');
}
