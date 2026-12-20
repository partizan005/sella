const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2G_FAIL:', message);
    process.exitCode = 1;
  }
}

const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const runtime = read('webapp/js/stage16-2g-telegram-ui.js');
const css = read('webapp/css/stage16-2g-telegram-ui.css');

assert(
  composition.includes('stage16-2g-telegram-ui.css?v=16.2G.1') &&
  composition.includes('stage16-2g-telegram-ui.js?v=16.2I.1') &&
  composition.includes("'nevoStage16_2gUi',") &&
  composition.includes("'16.2G.1'") &&
  composition.includes("'16.2I.1'"),
  'config must load the Stage 16.2G presentation layer with a fresh cache version'
);

assert(
  !/\bnew\s+MutationObserver\s*\(/.test(runtime) &&
  !/\bsetInterval\s*\(/.test(runtime) &&
  !/requestAnimationFrame\s*\(\s*function\s+loop/.test(runtime) &&
  !/\bwhile\s*\(\s*true\s*\)/.test(runtime),
  'Stage 16.2G must not reintroduce global observers or recurring render loops'
);

assert(
  runtime.includes('https://t.me/') &&
  runtime.includes('https://t.me/share/url') &&
  runtime.includes('openTelegramLink') &&
  !runtime.includes('sella-chi.vercel.app') &&
  !runtime.includes('navigator.share'),
  'shop sharing must stay inside Telegram and must not expose browser storefront URLs'
);

assert(
  runtime.includes('s2g-fast-select') &&
  runtime.includes('SIZE_CHOICES') &&
  runtime.includes('COLOR_CHOICES') &&
  runtime.includes('Остатки по вариантам') &&
  runtime.includes('Меняйте количество сразу кнопками − и +'),
  'variant editor must expose fast size/color selection and explicit stock controls'
);

assert(
  css.includes('.seller-workspace-primary-action') &&
  css.includes('background-image: none !important') &&
  css.includes('color: #fff !important') &&
  css.includes('font-size: 31px !important') &&
  css.includes('.seller-workspace-primary-action::before') &&
  css.includes('content: none !important') &&
  !css.includes('linear-gradient(#fff,#fff) center / 16px 2px no-repeat') &&
  css.includes('.s2g-fast-choice.is-selected') &&
  css.includes('.swe-characteristics::after'),
  'seller add button must have one DOM plus glyph while variants and characteristics keep the Stage 16.2G UI contract'
);

assert(
  css.includes('#sellerWorkspacePage .sn-status-badge') &&
  css.includes('display: none !important') &&
  css.includes('#sellerWorkspacePage .sn-order-details::before') &&
  css.includes('#sellerWorkspacePage .sn-detail-row + .sn-detail-row::before') &&
  css.includes('content: none !important'),
  'seller order cards must keep one clear status location and avoid separator stacks'
);

assert(
  css.includes('#sellerWorkspacePage .sn-metrics-group') &&
  css.includes('display: block !important') &&
  css.includes('#sellerWorkspacePage .sn-metric-cell + .sn-metric-cell') &&
  css.includes('font-size: 20px !important'),
  'analytics must use readable Telegram grouped rows instead of tiny metric cards'
);

assert(
  css.includes('.nv-buyer-profile .nevo-ref-orders-overview') &&
  css.includes('.nv-buyer-profile .nevo-ref-order-state-grid') &&
  css.includes('.nv-orders-page') &&
  css.includes('.nv-order-progress') &&
  css.includes('display: none !important') &&
  css.includes('.nv-order-card') &&
  css.includes('border-radius: var(--g-radius) !important'),
  'buyer profile orders and order history must use the Telegram-native grouped design'
);

assert(
  !css.includes('backdrop-filter') &&
  !css.includes('-webkit-backdrop-filter') &&
  !/\bcreateClient\s*\(/.test(runtime) &&
  !/\bsupabase\s*\.\s*from\s*\(/i.test(runtime),
  'Stage 16.2G must remain opaque and presentation-only'
);

if (!process.exitCode) {
  console.log('STAGE_16_2G_TELEGRAM_UI_OK');
  console.log('seller_plus=single_dom_glyph');
  console.log('seller_variants=fast_select');
  console.log('seller_orders=single_divider');
  console.log('seller_analytics=grouped_rows');
  console.log('buyer_orders=telegram_native');
  console.log('shop_share=telegram_only');
  console.log('performance=no_observers_no_recurring_timers');
}
