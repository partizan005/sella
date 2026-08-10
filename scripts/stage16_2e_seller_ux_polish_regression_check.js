const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2E_FAIL:', message);
    process.exitCode = 1;
  }
}

const apiClient = read('webapp/js/api-client.js');
const polish = read('webapp/js/seller-workspace-polish.js');
const css = read('webapp/css/seller-workspace-polish.css');

assert(
  apiClient.includes('seller-workspace-polish.js?v=16.2E.1') &&
  apiClient.includes('data-nevo-seller-polish-runtime'),
  'api-client must load the Stage 16.2E polish runtime'
);

assert(
  apiClient.includes('function loadSellerPolish()') &&
  apiClient.includes('nativeRuntime.async = false') &&
  apiClient.includes("nativeRuntime.addEventListener('load', () => {") &&
  apiClient.includes('restoreObserver();\n            loadSellerPolish();') &&
  !apiClient.includes('window.setTimeout(restoreObserver, 15000)'),
  'native runtime must install under the observer guard before Stage 16.2E polish starts'
);

assert(
  !/\bapiJson\s*\(/.test(polish) &&
  !/\bapiFetch\s*\(/.test(polish) &&
  !/\bsupabase\s*\./i.test(polish) &&
  !/\bcreateClient\s*\(/.test(polish),
  'Stage 16.2E must stay presentation-only and backend-contract neutral'
);

assert(
  polish.includes("attributeFilter: ['data-seller-workspace-view']") &&
  polish.includes("window.openSellerLink('dashboard')") &&
  !polish.includes("dataset.sellerWorkspaceView = 'dashboard'"),
  'Back repair must observe the legacy dashboard transition without writing the watched attribute'
);

assert(
  polish.includes('sheet.dataset.sweMounted === BUILD') &&
  polish.includes("variantObserver.observe(host, { childList: true })") &&
  polish.includes("attributeFilter: ['hidden', 'aria-hidden']"),
  'editor enhancement must be idempotent and split child/attribute observers to prevent render loops'
);

assert(
  polish.includes('swe-selected-chips') &&
  polish.includes("['36–44'") &&
  polish.includes("['XS–XXL'") &&
  polish.includes('swe-stock-step'),
  'sizes/colors must use chips, quick presets and fast stock steppers'
);

assert(
  polish.includes('swe-characteristics') &&
  polish.includes("make('material', 'Материал'") &&
  polish.includes("make('country', 'Страна'") &&
  polish.includes("textarea.value = lines.join('\\n')"),
  'characteristics must be structured while preserving the existing specs payload'
);

assert(
  css.includes('.seller-workspace-primary-action') &&
  css.includes('place-items: center !important') &&
  css.includes('padding: 0 !important'),
  'add-product plus button must be optically centered'
);

assert(
  css.includes('.sn-order-item + .sn-order-item::before') &&
  css.includes('.sn-detail-row + .sn-detail-row::before') &&
  css.includes('display: none !important') &&
  css.includes('.sn-order-details::before'),
  'order cards must collapse redundant dividers to one section divider'
);

assert(
  css.includes('--swe-body: 17px') &&
  css.includes('.sn-row-copy strong') &&
  css.includes('font-size: 17px !important') &&
  css.includes('.sn-top-product-copy strong'),
  'seller typography must use readable Telegram-scale body text'
);

if (!process.exitCode) console.log('STAGE_16_2E_SELLER_UX_POLISH_OK');
