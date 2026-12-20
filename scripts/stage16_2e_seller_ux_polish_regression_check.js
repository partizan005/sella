const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2E_FAIL:', message);
    process.exitCode = 1;
  }
}

const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const polish = read('webapp/js/seller-workspace-polish.js');
const products = read('webapp/js/seller-workspace-products.js');
const css = read('webapp/css/seller-workspace-polish.css');

assert(
  composition.includes('seller-workspace-polish.js?v=16.2I.1') &&
  composition.includes("'nevoSellerPolishRuntime',") &&
  composition.includes("'16.2I.1'"),
  'frontend composition must load the hardened seller UX polish runtime with a fresh cache version'
);

assert(
  composition.includes('function loadSellerPolish()') &&
  composition.includes("const DZ_SELLER_TELEGRAM_BUILD = 'PILOT5.0'") &&
  composition.includes("'./js/seller-workspace-telegram.js?v=' + encodeURIComponent(DZ_SELLER_TELEGRAM_BUILD)") &&
  composition.includes('{ async: false, load: loadSellerPolish, error: loadSellerNavigationStability }') &&
  !composition.includes('NevoGuardedMutationObserver'),
  'native runtime must load deterministically without MutationObserver monkey-patching'
);

assert(
  !/\bapiJson\s*\(/.test(polish) &&
  !/\bapiFetch\s*\(/.test(polish) &&
  !/\bsupabase\s*\./i.test(polish) &&
  !/\bcreateClient\s*\(/.test(polish),
  'seller polish must stay presentation-only and backend-contract neutral'
);

assert(
  !polish.includes('rootObserver') &&
  !polish.includes('data-seller-workspace-view') &&
  !polish.includes("openSellerLink('dashboard')"),
  'seller polish must never own Back navigation or observe seller workspace view state'
);

assert(
  !polish.includes('MutationObserver') &&
  !polish.includes('setInterval') &&
  !polish.includes('editorWaitTimer') &&
  polish.includes("document.addEventListener('nevo:seller-product-editor-open'") &&
  polish.includes('window.requestAnimationFrame(mountEditor)'),
  'seller polish must be event-driven without observers or recurring timers'
);

assert(
  polish.includes('swe-selected-chips') &&
  polish.includes("['36–44'") &&
  polish.includes("['XS–XXL'") &&
  products.includes("const minus = node('button', 'swe-stock-step', '−')") &&
  products.includes("const plus = node('button', 'swe-stock-step', '+')"),
  'sizes/colors keep chips and presets while exact stock steppers belong to the product owner'
);

assert(
  polish.includes('swe-characteristics') &&
  polish.includes("make('material', 'Материал'") &&
  polish.includes("make('country', 'Страна'") &&
  polish.includes("textarea.value = lines.join('\\n')"),
  'characteristics must stay structured while preserving the existing specs payload'
);

assert(
  css.includes('.seller-workspace-primary-action') &&
  css.includes('place-items: center !important') &&
  css.includes('padding: 0 !important'),
  'add-product plus button must remain optically centered by CSS contract'
);

assert(
  css.includes('.sn-order-item + .sn-order-item::before') &&
  css.includes('.sn-detail-row + .sn-detail-row::before') &&
  css.includes('display: none !important') &&
  css.includes('.sn-order-details::before'),
  'order cards must keep redundant dividers collapsed'
);

assert(
  css.includes('--swe-body: 17px') &&
  css.includes('.sn-row-copy strong') &&
  css.includes('font-size: 17px !important') &&
  css.includes('.sn-top-product-copy strong'),
  'seller typography must keep readable Telegram-scale body text'
);

if (!process.exitCode) console.log('STAGE_16_2E_SELLER_UX_POLISH_OK');
