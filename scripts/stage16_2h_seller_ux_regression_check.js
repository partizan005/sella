'use strict';

const fs = require('fs');
const path = require('path');

function read(rel) {
  return fs.readFileSync(path.join(process.cwd(), rel), 'utf8');
}

function must(text, needle, label) {
  if (!text.includes(needle)) throw new Error(`Missing ${label || needle}`);
}

function mustNot(text, needle, label) {
  if (text.includes(needle)) throw new Error(`Forbidden ${label || needle}`);
}

const loader = read('webapp/js/stage16-2g-telegram-ui.js');
const js = read('webapp/js/stage16-2h-seller-ux.js');
const css = read('webapp/css/stage16-2h-seller-ux.css');
const profile = read('webapp/js/seller-workspace-profile.js');
const profileCss = read('webapp/css/seller-workspace-profile.css');

must(loader, './js/stage16-2h-seller-ux.js?v=16.2I.1', '16.2H runtime loader');
must(js, './css/stage16-2h-seller-ux.css?v=', '16.2H CSS loader');
must(js, "const BUILD = '16.2I.1'", '16.2H build marker');

// Keep the corrective runtime bounded and observer-free.
mustNot(js, 'MutationObserver', 'MutationObserver in 16.2H runtime');
mustNot(js, 'setInterval', 'recurring timer in 16.2H runtime');

// Product editor contract: source fields remain in place and only presentation is replaced.
must(css, '.swe-source-field', 'hidden source controls');
must(css, '.s2g-fast-select-row', 'fast size/color selector');
must(css, '.s2h-custom-entry', 'custom size/color control');
must(css, '.swp-variant-row', 'exact SKU stock rows');
must(css, '.s2h-description-section', 'roomy description section');
must(css, '.s2h-characteristics-section', 'roomy characteristics section');

// Analytics must be compact 2x2.
must(css, 'grid-template-columns: repeat(2, minmax(0, 1fr)) !important;', '2x2 analytics grid');

// Profile corrections. Subscription order is now owned directly by seller-workspace-profile.js.
mustNot(js, 'function moveSubscription(', 'duplicate subscription DOM mover');
const subscriptionIndex = profile.indexOf('panel.appendChild(subscriptionCard());');
const settingsIndex = profile.indexOf('panel.appendChild(settingsCard());');
if (subscriptionIndex < 0 || settingsIndex < 0 || subscriptionIndex > settingsIndex) {
  throw new Error('Subscription must render before settings');
}
must(css, '.swprofile-identity .seller-workspace-secondary-action', 'larger share action');
must(css, '.swprofile-logo-row .seller-workspace-secondary-action', 'flat logo action');
must(profileCss, '.swprofile-plan-manager', 'single-owner subscription styling');

// Pickup regions and current city coverage.
[
  'Дагестан',
  'Чеченская Республика',
  'Ингушетия',
  'Кабардино-Балкария',
  'Махачкала',
  'Южно-Сухокумск',
  'Грозный',
  'Аргун',
  'Гудермес',
  'Ачхой-Мартан',
  'Курчалой',
  'Наурская',
  'Ойсхара',
  'Серноводское',
  'Урус-Мартан',
  'Шали',
  'Шелковская',
  'Магас',
  'Сунжа',
  'Нальчик',
  'Нарткала',
  'Майский',
  'Терек',
  'Тырныауз',
  'Чегем'
].forEach(value => must(js, `'${value}'`, `pickup value ${value}`));

// Trusted save contract remains the original hidden source field.
must(js, '[data-swprofile-field="pickup_city"]', 'pickup source field');
must(js, "source.value = select.value", 'pickup select sync');

console.log('Stage 16.2H seller UX regression: SUCCESS');
