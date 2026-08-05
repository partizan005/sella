const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = rel => fs.readFileSync(path.join(root, rel), 'utf8');
const assert = (condition, message) => { if (!condition) throw new Error(message); };

const index = read('webapp/index.html');
const app = read('webapp/js/marketplace-app.js');
const core = read('webapp/css/nevo-native-core.css');
const catalog = read('webapp/css/nevo-native-catalog-product.css');
const home = read('webapp/css/nevo-native-home-search.css');
const cart = read('webapp/css/nevo-native-cart-checkout.css');
const profile = read('webapp/css/nevo-native-profile-orders.css');
const profileBase = read('webapp/css/profile-v2.css');
const bot = read('bot/bot.py');

assert(index.includes('data-build="3C.34.0-release-security-gate"'), 'hotfix build marker missing');
assert(index.includes('<span>Версия 3C.34.0</span>'), 'visible version missing');
assert(bot.includes('WEBAPP_RUNTIME_VERSION = "3C.34.0"'), 'bot runtime version missing');
assert(core.includes('overflow-x: clip;'), 'root horizontal viewport lock missing');
assert(core.includes('overscroll-behavior-x: none;'), 'root horizontal overscroll lock missing');
assert(catalog.includes('contain: inline-size;'), 'catalog inline containment missing');
assert(catalog.includes('touch-action: pan-y;'), 'catalog vertical touch ownership missing');
assert(app.includes('function installCatalogHorizontalGuard()'), 'catalog touch guard missing');
assert(app.includes("window.scrollTo({ left: 0, top: Number(saved.scrollY || 0), behavior: 'auto' });"), 'return position must reset horizontal scroll');
assert(app.includes('function resetBuyerHorizontalViewport()'), 'horizontal viewport reset missing');
assert(catalog.includes('fill: var(--nv-favorite);'), 'catalog favorite fill is not semantic red');
assert(home.includes('fill: var(--nv-favorite);'), 'home favorite fill is not semantic red');
assert(cart.includes('stroke: var(--nv-favorite);'), 'cart favorite stroke is not semantic red');
assert(index.includes('<strong>Заказы</strong>'), 'compact orders title missing');
assert(!index.includes('<strong>Мои заказы</strong>'), 'truncated quick-card title remains');
assert(index.includes('seller-profile-primary-icon nv-semantic-icon nv-semantic-purple'), 'seller add icon color missing');
assert(index.includes('seller-profile-primary-icon nv-semantic-icon nv-semantic-blue'), 'seller orders icon color missing');
assert(index.includes('seller-profile-primary-icon nv-semantic-icon nv-semantic-orange'), 'seller products icon color missing');
assert(index.includes('seller-profile-primary-icon nv-semantic-icon nv-semantic-green'), 'seller stats icon color missing');
assert(profile.includes('margin-inline: auto;'), 'profile identity centering missing');
assert(profileBase.includes('.seller-profile-edit-icon'), 'deterministic seller edit icon missing');
assert(app.includes('const profileRoleScrollPositions = { personal: 0, shop: 0 };'), 'separate profile tab scroll positions missing');
assert(app.includes('function formatRubles(value)'), 'shared ruble formatter missing');
assert(app.includes('out-of-stock-label'), 'lighter unavailable label markup missing');

for (const [name, css] of Object.entries({ core, catalog, home, cart, profile, profileBase })) {
  assert(!css.includes('!important'), `${name} CSS contains !important`);
}

console.log('Buyer viewport and profile hotfix regression: PASSED');
