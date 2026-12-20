const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2F_FAIL:', message);
    process.exitCode = 1;
  }
}

const apiClient = read('webapp/js/api-client.js');
const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const apiServer = read('bot/api_server.py');
const api = read('bot/api.py');
const navigation = read('webapp/js/seller-navigation-stability.js');
const native = read('webapp/js/seller-workspace-telegram.js');
const polish = read('webapp/js/seller-workspace-polish.js');
const products = read('webapp/js/seller-workspace-products.js');
const migration = read('sql/20260810_stage16_2f_telegram_only_catalog_access.sql');

assert(
  apiClient.includes("new Set(['/public-catalog', '/public/home', '/public/product-media'])") &&
  apiClient.includes("headers.set('X-Telegram-Init-Data', initData)") &&
  apiClient.includes("code: 'TELEGRAM_ONLY_REQUIRED'") &&
  apiClient.includes('nevo-telegram-only-pending') &&
  apiClient.includes('Маркетплейс работает только внутри Telegram Mini App.'),
  'Vercel buyer shell and marketplace public data must fail closed outside Telegram'
);

assert(
  apiServer.includes('TELEGRAM_ONLY_PUBLIC_PATHS = frozenset({') &&
  apiServer.includes('parse_and_verify_init_data(init_data)') &&
  apiServer.includes('"code": "TELEGRAM_ONLY"') &&
  apiServer.includes('app.middlewares.append(telegram_only_public_middleware)'),
  'Timeweb must cryptographically verify Telegram initData for buyer marketplace data'
);

assert(
  apiServer.includes('raise web.HTTPFound(location=_telegram_mini_app_url(share_start_param))') &&
  apiServer.includes('return f"product_{value}"') &&
  apiServer.includes('return f"shop_{value}"') &&
  (apiServer.includes('https://t.me/') || apiServer.includes('return dz_mini_app_url(start_param)')),
  'legacy product/shop share endpoints must redirect into Telegram without exposing marketplace data'
);

assert(
  api.includes('# ===== INIT_DATA ОБЯЗАТЕЛЬНЫЙ =====') &&
  api.includes('buyer_telegram_id, auth_error = parse_and_verify_init_data(init_data)') &&
  api.includes('status=403'),
  'checkout must keep mandatory signed Telegram authorization'
);

assert(
  navigation.includes('NEVO_SELLER_BACK_OWNER') &&
  navigation.includes("owner: 'seller-navigation-stability'") &&
  navigation.includes('withoutSellerBackBindings') &&
  navigation.includes('ownedBackHandler') &&
  navigation.includes("window.openSellerLink('dashboard')") &&
  navigation.includes('marketplaceGoBack()'),
  'Seller Workspace must have one explicit BackButton owner with subview -> seller home -> profile routing'
);

assert(
  navigation.includes("title !== 'Открыть витрину'") &&
  navigation.includes("window.openSellerLink('shop')") &&
  navigation.includes("title !== 'Поделиться магазином'") &&
  navigation.includes('telegramLaunch(`shop_${slug}`)') &&
  navigation.includes('event.stopImmediatePropagation()'),
  'seller storefront must stay inside Mini App and shared shop links must target Telegram only'
);

assert(
  native.includes('function telegramShopUrl') &&
  native.includes("const base = 'https://t.me/dz_app_bot';") &&
  !native.includes("const origin = 'https://sella-chi.vercel.app'") &&
  native.includes("attributeFilter: ['style', 'class']") &&
  !native.includes("data-seller-workspace-view']") &&
  !native.includes('new MutationObserver(sortVariantRows).observe(document.body'),
  'native seller runtime must not expose Vercel storefront URLs or keep global/view feedback observers'
);

assert(
  composition.includes("const DZ_SELLER_TELEGRAM_BUILD = 'PILOT5.0'") &&
  composition.includes("'./js/seller-workspace-telegram.js?v=' + encodeURIComponent(DZ_SELLER_TELEGRAM_BUILD)") &&
  composition.includes('seller-workspace-polish.js?v=16.2I.1') &&
  composition.includes('seller-navigation-stability.js?v=16.2F.0') &&
  !composition.includes('NevoGuardedMutationObserver'),
  'Telegram WebView must receive fresh Stage 16.2F seller scripts without observer monkey-patching'
);

assert(
  navigation.includes("target === 'dashboard' && sellerHomeReady()") &&
  navigation.includes('now - lastAt < 220') &&
  !/\bapiJson\s*\(/.test(navigation) &&
  !/\bapiFetch\s*\(/.test(navigation) &&
  !/\bsupabase\s*\./i.test(navigation),
  'navigation stability must suppress feedback without owning data or backend logic'
);

assert(
  !polish.includes('rootObserver') &&
  !polish.includes('MutationObserver') &&
  !polish.includes('setInterval') &&
  !polish.includes('data-seller-workspace-view') &&
  !polish.includes("openSellerLink('dashboard')") &&
  polish.includes('swe-selected-chips') &&
  products.includes('swe-stock-step') &&
  polish.includes('swe-characteristics'),
  'seller polish retains editor presentation without navigation, observers or stock ownership'
);

assert(
  migration.includes('drop policy if exists public_read_products on public.products') &&
  migration.includes('drop policy if exists public_read_sellers on public.sellers') &&
  migration.includes('revoke all privileges on table public.products from anon, authenticated') &&
  migration.includes('revoke all privileges on table public.sellers from anon, authenticated') &&
  migration.includes('revoke all privileges on table public.product_variant_catalog from anon, authenticated'),
  'direct Supabase marketplace reads must remain revoked for anon/authenticated roles'
);

if (!process.exitCode) console.log('STAGE_16_2F_TELEGRAM_ONLY_HARDENING_OK');
