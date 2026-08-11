const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2I_FAIL:', message);
    process.exitCode = 1;
  }
}

const runtime = read('webapp/js/stage16-2i-seller-ux.js');
const css = read('webapp/css/stage16-2i-seller-ux.css');
const loader = read('webapp/js/stage16-2g-telegram-ui.js');
const profile = read('webapp/js/seller-workspace-profile.js');
const products = read('webapp/js/seller-workspace-products.js');

assert(
  !/\bnew\s+MutationObserver\s*\(/.test(runtime) &&
  !/\bsetInterval\s*\(/.test(runtime) &&
  !/requestAnimationFrame\s*\(\s*function\s+loop/.test(runtime),
  'Stage 16.2I must keep the no-observer/no-recurring-loop performance contract'
);

assert(
  css.includes('#sellerWorkspacePage .sn-metric-cell strong') &&
  css.includes('color: var(--s2i-blue) !important'),
  '2x2 analytics values must use the canonical blue accent'
);

assert(
  css.includes('.swp-editor-sheet .swp-editor-close::before') &&
  css.includes('.swp-editor-sheet .swp-editor-close::after') &&
  css.includes('translate(-50%, -50%) rotate(45deg)') &&
  css.includes('translate(-50%, -50%) rotate(-45deg)'),
  'editor close icon must be geometric instead of font-baseline dependent'
);

assert(
  runtime.includes('Есть несохранённые изменения') &&
  runtime.includes('Продолжить редактирование') &&
  runtime.includes('Закрыть без сохранения') &&
  runtime.includes('editorFingerprint') &&
  runtime.includes('isEditorDirty()'),
  'product editor must protect unsaved changes before user-driven closing'
);

assert(
  runtime.includes('validationError(sheet)') &&
  runtime.includes("scrollIntoView({ behavior: 'smooth', block: 'center' })") &&
  runtime.includes("failure.focus.focus({ preventScroll: true })") &&
  css.includes('.s2i-invalid'),
  'save validation must move the seller to the exact invalid field'
);

assert(
  runtime.includes('installDeleteZone(sheet)') &&
  runtime.includes("deleteButton.textContent = 'Удалить товар'") &&
  css.includes('.s2i-danger-zone') &&
  css.includes('.swp-editor-footer') &&
  css.includes('grid-template-columns: 1fr !important'),
  'delete must be separated from the primary Save action'
);

assert(
  runtime.includes("post('/seller-products'") &&
  runtime.includes("post('/seller-product-variants'") &&
  runtime.includes('window.apiJson') &&
  runtime.includes('seller_id: sellerId() || null') &&
  runtime.includes('Нет в наличии') &&
  runtime.includes('Осталось ${total}') &&
  runtime.includes('Остаток ${total}') &&
  !/\bcreateClient\s*\(/.test(runtime) &&
  !/\bsupabase\s*\.\s*from\s*\(/i.test(runtime),
  'list stock must use existing trusted seller APIs and never browser Supabase authority'
);

assert(
  runtime.includes('s2i-plan-manager') &&
  runtime.includes("['monthly', 'Месяц']") &&
  runtime.includes("['yearly', 'Год']") &&
  runtime.includes("'Продолжить'") &&
  runtime.includes('sourceButton.click()') &&
  css.includes('.s2i-payment-source') &&
  css.includes('display: none !important') &&
  css.includes('.s2i-plan-option.is-selected'),
  'subscription must use choose-period/choose-plan/confirm flow over the existing trusted invoice action'
);

assert(
  profile.includes("button.textContent = 'Создаём счёт…'") &&
  runtime.includes('s2i-payment-source'),
  'legacy invoice action may remain internal, but its DOM mutation must be hidden behind the new manager'
);

assert(
  loader.includes("const BOT_USERNAME = 'dz_app_bot'") &&
  loader.includes("const base = `https://t.me/${BOT_USERNAME}`") &&
  !loader.includes('MINI_APP_SHORT_NAME') &&
  loader.includes("script.src = './js/stage16-2i-seller-ux.js?v=16.2I.0'") &&
  loader.includes("dataset.nevoStage16_2iLoader = '16.2I.0'"),
  'seller UI must load Stage 16.2I and share directly through the DZ Main Mini App'
);

assert(
  products.includes('variantsByProduct = variantMap') &&
  products.includes("await post('/seller-product-variants')"),
  'core Seller Workspace exact-SKU loading contract must remain intact'
);

if (!process.exitCode) {
  console.log('STAGE_16_2I_SELLER_UX_OK');
  console.log('analytics=blue_values');
  console.log('editor_close=geometric');
  console.log('editor_unsaved=protected');
  console.log('editor_validation=field_targeted');
  console.log('editor_delete=safe_location');
  console.log('product_stock=list_visible');
  console.log('subscription=choose_then_confirm');
  console.log('share=dz_main_mini_app');
  console.log('performance=no_observers_no_recurring_timers');
}
