'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');

const index = read('webapp', 'index.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const css = read('webapp', 'css', 'nevo-native-cart-checkout.css');
const marketplaceCss = read('webapp', 'css', 'marketplace.css');
const bot = read('bot', 'bot.py');

function requireIn(haystack, needle, message) {
    if (!haystack.includes(needle)) {
        throw new Error(message + `: ${needle}`);
    }
}

function forbidIn(haystack, needle, message) {
    if (haystack.includes(needle)) {
        throw new Error(message + `: ${needle}`);
    }
}

requireIn(index, 'data-build="3C.34.0-release-security-gate"', 'Stage 13.4 build marker missing');
requireIn(index, './css/nevo-native-cart-checkout.css?v=3C.34.0', 'native cart/checkout stylesheet missing');
requireIn(index, 'class="cart-page nv-cart-page"', 'native cart page missing');
requireIn(index, 'class="order-page nv-checkout-page"', 'native checkout page missing');
requireIn(index, 'class="order-success nv-order-success"', 'native success page missing');
requireIn(index, 'id="cartSummaryItems"', 'cart item summary missing');
requireIn(index, 'id="cartSummaryShops"', 'cart shop summary missing');
requireIn(index, 'role="tablist" aria-label="Способ получения"', 'delivery tab accessibility missing');
requireIn(index, 'autocomplete="name"', 'checkout name autocomplete missing');
requireIn(index, 'autocomplete="tel"', 'checkout phone autocomplete missing');

requireIn(app, 'function getRussianItemWord(count)', 'cart pluralization helper missing');
requireIn(app, 'function renderCart()', 'cart renderer missing');
requireIn(app, 'function renderCheckoutSummary()', 'checkout summary renderer missing');
requireIn(app, 'function populatePickupShops()', 'pickup renderer missing');
requireIn(app, "window.hapticSelection()", 'checkout/cart haptic selection missing');
requireIn(app, "window.hapticNotification('success')", 'success haptic missing');
requireIn(app, "screen.classList.add('is-visible')", 'success replay animation missing');
requireIn(app, "tab.setAttribute('aria-selected', active ? 'true' : 'false')", 'delivery aria state missing');
requireIn(app, "openOrderButton.disabled = overstockItems.length > 0", 'cart stock guard missing');
requireIn(app, "waitForTelegramSession({ timeoutMs: 5000 })", 'Telegram checkout verification missing');
requireIn(app, "apiFetch('/send-order'", 'server checkout endpoint missing');
requireIn(app, 'getStableCheckoutId(checkoutSignature)', 'idempotent checkout id missing');

forbidIn(css, '!important', 'native cart/checkout CSS must not use !important');
forbidIn(css, 'backdrop-filter', 'native cart/checkout CSS must not use blur');
forbidIn(css, '-webkit-backdrop-filter', 'native cart/checkout CSS must not use blur');
requireIn(css, '.nv-cart-page', 'native cart ownership missing');
requireIn(css, 'display: none;', 'native flow screens must be hidden before routing');
requireIn(css, '.nv-checkout-page', 'native checkout ownership missing');
requireIn(css, '.nv-order-success', 'native success ownership missing');
requireIn(css, 'env(safe-area-inset-bottom)', 'safe-area support missing');
requireIn(css, '@media (prefers-reduced-motion: reduce)', 'reduced-motion support missing');
requireIn(css, '@keyframes nvSuccessPop', 'success icon animation missing');

forbidIn(marketplaceCss, '.cart-page {', 'marketplace.css still owns cart page');
forbidIn(marketplaceCss, '.order-page {', 'marketplace.css still owns checkout page');
forbidIn(marketplaceCss, '.order-success {', 'marketplace.css still owns success page');

requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.34.0"', 'bot runtime version missing');

console.log('Native cart and checkout regression: PASSED');
