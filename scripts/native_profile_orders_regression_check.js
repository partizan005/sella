const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');
const index = read('webapp', 'index.html');
const js = read('webapp', 'js', 'marketplace-app.js');
const css = read('webapp', 'css', 'nevo-native-profile-orders.css');
const bot = read('bot', 'bot.py');

function requireIn(source, token, message) {
    if (!source.includes(token)) throw new Error(`${message}: ${token}`);
}
function rejectIn(source, token, message) {
    if (source.includes(token)) throw new Error(`${message}: ${token}`);
}

requireIn(index, 'data-build="3C.30.0-native-profile-orders"', 'Stage 13.5 build marker missing');
requireIn(index, './css/nevo-native-profile-orders.css?v=3C.30.0', 'native profile/orders stylesheet missing');
requireIn(index, 'class="order-history-page profile-page-v2 nv-buyer-profile" id="profilePage"', 'native buyer profile marker missing');
requireIn(index, 'class="order-history-page nv-orders-page" id="ordersPage"', 'native order page marker missing');
requireIn(index, 'class="nv-order-tabs"', 'native order tabs missing');
requireIn(index, 'id="activeOrdersCount"', 'active order counter missing');
requireIn(index, 'id="doneOrdersCount"', 'completed order counter missing');

requireIn(js, 'function getOrderStatusStep(status)', 'order progress resolver missing');
requireIn(js, 'async function refreshBuyerOrders()', 'server refresh action missing');
requireIn(js, 'function repeatOrderGroup(groupKey)', 'repeat purchase action missing');
requireIn(js, 'function closeReviewModal()', 'review sheet close action missing');
requireIn(js, "modal.className = 'nv-review-overlay'", 'native verified review sheet missing');
requireIn(js, "document.body.classList.add('nv-modal-open')", 'review modal scroll lock missing');
requireIn(js, "openOrderItemReview", 'verified order item review flow missing');
requireIn(js, "await loadOrdersFromSupabase();", 'buyer order refresh must await server data');

requireIn(css, '.nv-buyer-profile', 'buyer profile styling missing');
requireIn(css, '.nv-order-card', 'order card styling missing');
requireIn(css, '.nv-order-progress', 'order status progress styling missing');
requireIn(css, '.nv-order-review-action', 'verified review action styling missing');
requireIn(css, '.nv-review-overlay', 'review overlay styling missing');
requireIn(css, '@media (prefers-reduced-motion: reduce)', 'reduced motion support missing');
rejectIn(css, '!important', 'new Stage 13.5 CSS must not use !important');
rejectIn(css, 'backdrop-filter', 'Stage 13.5 must not use Liquid Glass');
rejectIn(css, '-webkit-backdrop-filter', 'Stage 13.5 must not use Liquid Glass');

requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.30.0"', 'bot runtime version missing');

console.log('Native profile and orders regression: PASSED');
