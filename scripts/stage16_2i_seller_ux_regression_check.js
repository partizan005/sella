'use strict';

const fs = require('fs');
function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2I2_FAIL:', message);
    process.exitCode = 1;
  }
}
const products = read('webapp/js/seller-workspace-products.js');
const productsCss = read('webapp/css/seller-workspace-products.css');
const profile = read('webapp/js/seller-workspace-profile.js');
const profileCss = read('webapp/css/seller-workspace-profile.css');
const polish = read('webapp/js/seller-workspace-polish.js');
const hRuntime = read('webapp/js/stage16-2h-seller-ux.js');
const hCss = read('webapp/css/stage16-2h-seller-ux.css');
const referenceCss = read('webapp/css/nevo-reference-final.css');
const loader = read('webapp/js/stage16-2g-telegram-ui.js');
const composition = read('webapp/js/frontend-composition.js') + '\n' + read('webapp/js/frontend-core-composition.js');
const marketplace = read('webapp/index.html');

assert(!fs.existsSync('webapp/js/stage16-2i-seller-ux.js') && !fs.existsSync('webapp/css/stage16-2i-seller-ux.css') && !loader.includes('stage16-2i-seller-ux'), 'Stage 16.2I sidecar must be retired');
assert(products.includes('function productStockTotal(product)') && products.includes('variantsByProduct.get(productId)') && products.includes('Нет в наличии') && products.includes('Осталось ${total}') && products.includes('Остаток ${total}'), 'stock must render from existing owner data');
assert(products.includes("const minus = node('button', 'swe-stock-step', '−')") && products.includes("const plus = node('button', 'swe-stock-step', '+')") && !polish.includes('variantObserver') && !polish.includes('enhanceStockRows'), 'stock steppers must belong to product owner');
assert(products.includes('function editorFingerprint()') && products.includes('function isEditorDirty()') && products.includes('Есть несохранённые изменения') && products.includes('Продолжить редактирование') && products.includes('Закрыть без сохранения'), 'unsaved changes must belong to product editor');
assert(products.includes('function showValidationError(error)') && products.includes("scrollIntoView({ behavior: 'smooth', block: 'center' })") && productsCss.includes('.swp-invalid'), 'validation must target the exact field');
assert(products.includes("dangerZone.classList.add('swp-danger-zone')") && products.includes("deleteButton = node('button', 'swp-delete-button', 'Удалить товар')") && products.includes('footer.appendChild(saveButton)'), 'delete must be separated from Save');
assert(productsCss.includes('.swp-editor-close::before') && productsCss.includes('width: 32px !important') && productsCss.includes('right: 14px !important'), 'close X must be small, geometric and right-aligned');
assert(
  profile.includes('function subscriptionCard()') &&
  profile.includes("card.dataset.swprofileSubscription = '1'") &&
  profile.includes("tariffs.dataset.dzComplianceLink = 'seller-tariffs'") &&
  profile.includes('panel.appendChild(subscriptionCard());') &&
  !hRuntime.includes('function moveSubscription('),
  'subscription must remain one source-owned canonical tariff entry'
);
const subscriptionIndex = profile.indexOf('panel.appendChild(subscriptionCard());');
const settingsIndex = profile.indexOf('panel.appendChild(settingsCard());');
assert(subscriptionIndex >= 0 && settingsIndex >= 0 && subscriptionIndex < settingsIndex && !hRuntime.includes('function moveSubscription('), 'subscription order must be source-owned');
assert(profileCss.includes('--sw-radius-group: 20px') && profileCss.includes('--sw-radius-card: 24px') && productsCss.includes('--sw-radius-control: 16px') && hCss.includes('var(--sw-radius-card, 24px)'), 'radius hierarchy must be consolidated');
assert(hCss.includes('color: var(--s2h-blue) !important'), 'analytics values must remain blue');
assert(!polish.includes('MutationObserver') && !polish.includes('setInterval') && polish.includes("document.addEventListener('nevo:seller-product-editor-open'"), 'polish runtime must be event-driven');
assert(
  composition.includes("const DZ_SELLER_PRODUCTS_BUILD = 'PILOT4.2'") &&
  composition.includes("'./js/seller-workspace-products.js?v=' + encodeURIComponent(DZ_SELLER_PRODUCTS_BUILD)") &&
  composition.includes('seller-workspace-profile.js?v=PILOT3.0') &&
  composition.includes('seller-workspace-polish.js?v=16.2I.1') &&
  composition.includes('stage16-2g-telegram-ui.js?v=16.2I.1') &&
  marketplace.includes('config.js?v=16.2I.1') &&
  marketplace.includes('api-client.js?v=16.2I.1'),
  'cache boundary must preserve the canonical consolidated seller owners'
);
assert(!/\bcreateClient\s*\(/.test(products) && !/\bsupabase\s*\.\s*from\s*\(/i.test(products) && !/\bcreateClient\s*\(/.test(profile), 'no browser Supabase authority');

// Stage 16.2I.2 — one canonical soft-graphite dark hierarchy across buyer/seller surfaces.
assert(referenceCss.includes('--nevo-ref-bg:#242426;--nevo-ref-card:#303034;') && referenceCss.includes('--nevo-ref-line:rgba(118,118,128,.48)'), 'reference dark tokens must use soft graphite hierarchy');
assert(referenceCss.includes('--nevo-system-bg: #242426;') && referenceCss.includes('--nevo-system-surface: #303034;') && referenceCss.includes('--nevo-system-surface-2: #3a3a3e;') && referenceCss.includes('--nevo-system-surface-3: #48484c;'), 'canonical dark system must stay visibly above near-black');
assert(referenceCss.includes('--nevo-system-text-2: #b0b0b6;') && referenceCss.includes('--nevo-system-tabbar: rgba(48,48,52,.985);'), 'dark secondary text and tabbar must follow the new hierarchy');
assert(!referenceCss.includes('--nevo-system-bg: #18181a;') && !referenceCss.includes('background: #1c1c1e !important;'), 'near-black canonical page backgrounds must not return');
assert(referenceCss.includes('html[data-nevo-theme="dark"] #bottomNav.nevo-ref-tabbar{background:rgba(48,48,52,.985)!important}'), 'dark tabbar must not keep the old near-black surface');
assert(
  referenceCss.includes('body.nevo-native-app.theme-dark-premium #themeAppearanceOverlay .theme-appearance-sheet') &&
  referenceCss.includes('background: #303034 !important;') &&
  referenceCss.includes('color: #f5f5f7 !important;') &&
  referenceCss.includes('border-color: rgba(118,118,128,.48) !important;'),
  'appearance sheet must use the canonical graphite surface'
);

// Seller profile logo row stays one flat Telegram settings row inside the existing Stage 16.2H owner.
assert(hCss.includes('/* Logo is one flat Telegram settings row, not a nested rounded card. */'), 'logo row ownership marker missing');
assert(hCss.includes('border-top: 0 !important;') && hCss.includes('border-bottom: .5px solid var(--s2h-separator) !important;') && hCss.includes('border-radius: 0 !important;') && hCss.includes('background: transparent !important;'), 'logo row must remain flat with one separator');
assert(!hCss.includes('#sellerWorkspacePage .swprofile-identity,\n#sellerWorkspacePage .swprofile-logo-row,'), 'logo row must not inherit grouped-card radius');

if (!process.exitCode) {
  console.log('STAGE_16_2I_2_GLOBAL_DARK_PROFILE_OK');
  console.log('global_dark=soft_graphite');
  console.log('dark_bg=#242426');
  console.log('dark_surface=#303034');
  console.log('seller_profile_logo_row=flat_grouped');
  console.log('stock=owner_rendered');
  console.log('stock_steppers=owner_rendered');
  console.log('editor=owner_safe');
  console.log('subscription=single_owner_dom');
  console.log('radius=20_24_16');
  console.log('sidecar=retired');
  console.log('polish=event_driven');
}
