const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2E3_FAIL:', message);
    process.exitCode = 1;
  }
}

const apiClient = read('webapp/js/api-client.js');
const composition = read('webapp/js/frontend-composition.js');
const apiServer = read('bot/api_server.py');
const api = read('bot/api.py');
const navigation = read('webapp/js/seller-navigation-stability.js');
const native = read('webapp/js/seller-workspace-telegram.js');

assert(
  apiClient.includes('TELEGRAM_ONLY_API_PATHS = new Set([') &&
  apiClient.includes("'/public-catalog'") &&
  apiClient.includes("'/public/home'") &&
  apiClient.includes("'/public/product-media'") &&
  apiClient.includes("headers.set('X-Telegram-Init-Data', initData)") &&
  apiClient.includes("code: 'TELEGRAM_ONLY_REQUIRED'") &&
  apiClient.includes('nevo-telegram-only-pending') &&
  apiClient.includes('DZ доступен только внутри Telegram'),
  'buyer shell and protected public requests must fail closed without Telegram initData'
);

assert(
  apiServer.includes('TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({') &&
  apiServer.includes('"/public-catalog"') &&
  apiServer.includes('"/public/home"') &&
  apiServer.includes('X-Telegram-Init-Data') &&
  apiServer.includes('parse_and_verify_init_data(init_data)') &&
  apiServer.includes('"code": "TELEGRAM_ONLY"') &&
  apiServer.includes('app.middlewares.append(telegram_only_public_middleware)'),
  'backend must verify signed Telegram initData before returning marketplace public data'
);

assert(
  api.includes('# ===== INIT_DATA ОБЯЗАТЕЛЬНЫЙ =====') &&
  api.includes('buyer_telegram_id, auth_error = parse_and_verify_init_data(init_data)') &&
  api.includes('status=403'),
  'checkout must retain its existing signed Telegram authorization boundary'
);

assert(
  navigation.includes("target === 'dashboard' && sellerHomeReady()") &&
  navigation.includes('now - lastAt < 220') &&
  navigation.includes('__nevoSellerNavigationStability') &&
  navigation.includes('NEVO_SELLER_BACK_OWNER') &&
  composition.includes('seller-navigation-stability.js?v=16.2F.0') &&
  composition.includes('loadSellerNavigationStability') &&
  composition.includes('loadSellerPolish'),
  'seller navigation must suppress re-entry and own Seller BackButton under the Stage 16.2F runtime'
);

assert(
  navigation.includes("title !== 'Открыть витрину'") &&
  navigation.includes("window.openSellerLink('shop')") &&
  navigation.includes('event.stopImmediatePropagation()') &&
  navigation.includes("document.addEventListener('click'") &&
  navigation.includes('}, true);'),
  'seller storefront action must stay inside the current Mini App'
);

assert(
  native.includes('function telegramShopUrl') &&
  native.includes("const base = 'https://t.me/dz_app_bot';") &&
  native.includes("settingsRow({ title: 'Поделиться магазином'") &&
  native.includes('openTelegramLink'),
  'native Seller share must emit only DZ Main Mini App links'
);

assert(
  !/\bapiJson\s*\(/.test(navigation) &&
  !/\bapiFetch\s*\(/.test(navigation) &&
  !/\bsupabase\s*\./i.test(navigation),
  'navigation stability layer must remain presentation/routing-only'
);

if (!process.exitCode) console.log('STAGE_16_2E3_TELEGRAM_ONLY_STABILITY_OK');
