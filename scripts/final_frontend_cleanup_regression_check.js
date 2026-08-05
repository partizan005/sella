const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const assert = (condition, message) => {
    if (!condition) throw new Error(message);
};

const index = read('webapp/index.html');
const admin = read('webapp/admin.html');
const superadmin = read('webapp/superadmin.html');
const bot = read('bot/bot.py');

assert(index.includes('data-build="3C.34.0-release-security-gate"'), 'buyer cleanup build marker missing');
assert(admin.includes('data-admin-ui="3C.18.0-native-cleanup"'), 'admin cleanup build marker missing');
assert(superadmin.includes('data-build="3C.22.0-native-cleanup"'), 'superadmin cleanup build marker missing');
assert(bot.includes('WEBAPP_RUNTIME_VERSION = "3C.34.0"'), 'bot runtime version missing');

const obsoleteFiles = [
    'webapp/css/buyer-final-pass.css',
    'webapp/css/buyer-ui-reset.css',
    'webapp/css/checkout-profile-refinement.css',
    'webapp/css/final-interface.css',
    'webapp/css/home-categories-accordion.css',
    'webapp/css/home-refinement.css',
    'webapp/css/no-liquid-glass.css',
];
for (const relative of obsoleteFiles) {
    assert(!fs.existsSync(path.join(root, relative)), `obsolete stylesheet still exists: ${relative}`);
    assert(!index.includes(path.basename(relative)), `obsolete stylesheet still linked: ${relative}`);
}

const nativeCssFiles = [
    'webapp/css/nevo-native-core.css',
    'webapp/css/nevo-native-home-search.css',
    'webapp/css/nevo-native-catalog-product.css',
    'webapp/css/nevo-native-cart-checkout.css',
    'webapp/css/nevo-native-navigation.css',
    'webapp/css/nevo-native-profile-orders.css',
    'webapp/css/nevo-native-admin.css',
    'webapp/css/nevo-native-superadmin.css',
];
for (const relative of nativeCssFiles) {
    const css = read(relative);
    assert(!css.includes('!important'), `${relative} contains !important`);
}

assert(index.includes('class="nv-shop-banner"'), 'shop banner inline cleanup missing');
assert(index.includes('class="order-history-page nv-returns-page"'), 'returns cleanup missing');
assert(index.includes('class="nv-fullscreen-control nv-fullscreen-close"'), 'fullscreen cleanup missing');
assert(admin.includes('class="admin-subscription-consent"'), 'admin subscription inline cleanup missing');
assert(admin.includes('class="admin-color-create-row"'), 'admin form inline cleanup missing');

const staticStyleCount = source => (source.match(/\sstyle="/g) || []).length;
assert(staticStyleCount(index) <= 70, `buyer static inline-style budget exceeded: ${staticStyleCount(index)}`);
assert(staticStyleCount(admin) <= 22, `admin static inline-style budget exceeded: ${staticStyleCount(admin)}`);
assert(staticStyleCount(superadmin) === 0, 'superadmin must remain free of static inline styles');

console.log('Final frontend cleanup regression: PASSED');
