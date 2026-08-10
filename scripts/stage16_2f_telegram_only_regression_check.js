const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2F_FAIL:', message);
    process.exitCode = 1;
  }
}

const apiClient = read('webapp/js/api-client.js');
const telegramOnly = read('webapp/js/telegram-only-runtime.js');
const safePolish = read('webapp/js/seller-workspace-polish-safe.js');
const backendGate = read('bot/telegram_only.py');
const apiServer = read('bot/api_server.py');
const migration = read('sql/20260810_stage16_2f_telegram_only_catalog_access.sql');

assert(
  apiClient.includes("new Set(['/public-catalog', '/public/home'])") &&
  apiClient.includes("headers.set('X-Telegram-Init-Data', verifiedInitData)") &&
  apiClient.includes("code: 'TELEGRAM_SESSION_REQUIRED'") &&
  apiClient.includes('telegram-only-runtime.js?v=16.2F.0'),
  'buyer data requests must fail closed without Telegram initData and load the browser gate'
);

assert(
  backendGate.includes('TELEGRAM_ONLY_DATA_PATHS = frozenset({"/public-catalog", "/public/home"})') &&
  backendGate.includes('api.parse_and_verify_init_data(init_data)') &&
  backendGate.includes('status=403') &&
  backendGate.includes('"code": "TELEGRAM_SESSION_REQUIRED"') &&
  apiServer.includes('register_telegram_only(app)'),
  'trusted backend must cryptographically gate catalog and Home data'
);

assert(
  backendGate.includes('raise web.HTTPFound(location=_telegram_launch_url(start_param))') &&
  backendGate.includes('f"product_{value}"') &&
  backendGate.includes('f"shop_{value}"') &&
  backendGate.includes('https://t.me/'),
  'legacy share pages must redirect into Telegram instead of serializing marketplace data'
);

assert(
  telegramOnly.includes("showGate('checking')") &&
  telegramOnly.includes('NEVO работает только в Telegram') &&
  telegramOnly.includes('Каталог и оформление заказов во внешнем браузере недоступны') &&
  telegramOnly.includes("showGate('blocked')"),
  'external browsers must be covered immediately while Telegram session is verified'
);

assert(
  telegramOnly.includes("label === 'Открыть витрину'") &&
  telegramOnly.includes("openTelegram(`shop_${slug}`)") &&
  telegramOnly.includes("label === 'Поделиться магазином'") &&
  telegramOnly.includes('event.stopImmediatePropagation()'),
  'seller shop actions must stay inside Telegram deep links'
);

assert(
  telegramOnly.includes('NEVO_SELLER_BACK_OWNER') &&
  telegramOnly.includes("owner: 'marketplace-goBack'") &&
  telegramOnly.includes('withoutSellerBackBindings') &&
  telegramOnly.includes("window.openSellerLink('dashboard')") &&
  safePolish.includes('installEditorObserver()') &&
  !safePolish.includes('rootObserver') &&
  !safePolish.includes('data-seller-workspace-view') &&
  !safePolish.includes("openSellerLink('dashboard')"),
  'Seller BackButton must have one navigation owner and polish must never observe navigation state'
);

assert(
  safePolish.includes('swe-selected-chips') &&
  safePolish.includes('swe-stock-step') &&
  safePolish.includes('swe-characteristics') &&
  apiClient.includes('seller-workspace-polish-safe.js?v=16.2F.0') &&
  !apiClient.includes('seller-workspace-polish.js?v=16.2E.1'),
  'safe polish must preserve size/color/stock/characteristic UX without the looping back repair'
);

assert(
  migration.includes('drop policy if exists public_read_products on public.products') &&
  migration.includes('drop policy if exists public_read_sellers on public.sellers') &&
  migration.includes('revoke all privileges on table public.products from anon, authenticated') &&
  migration.includes('revoke all privileges on table public.sellers from anon, authenticated') &&
  migration.includes('revoke all privileges on table public.product_variant_catalog from anon, authenticated'),
  'direct Supabase buyer catalog access must stay revoked'
);

if (!process.exitCode) console.log('STAGE_16_2F_TELEGRAM_ONLY_OK');
