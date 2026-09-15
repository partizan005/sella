const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const modulePath = path.join(__dirname, '../../webapp/js/dz-empty-error-offline.js');
const ui16 = require(modulePath);

test('renders a canonical recoverable error with one primary retry action', () => {
  const html = ui16.renderStateHtml({
    kind: 'error',
    title: 'Не удалось загрузить товары',
    body: 'Попробуйте ещё раз.',
    actionLabel: 'Повторить',
  });
  assert.match(html, /dz-state-surface/);
  assert.match(html, /data-dz-state=\"error\"/);
  assert.match(html, />Повторить</);
  assert.equal((html.match(/<button/g) || []).length, 1);
});

test('offline state uses explicit connection copy and never claims data is empty', () => {
  const html = ui16.renderStateHtml({ kind: 'offline' });
  assert.match(html, /Нет соединения/);
  assert.match(html, /Проверьте интернет/);
  assert.doesNotMatch(html, /ничего не найдено|пока пуст/i);
});

test('catalog retry state delegates recovery to the existing retry owner', () => {
  let retries = 0;
  const root = ui16.createCatalogStateController({
    isOnline: () => true,
    retry: () => { retries += 1; },
  });
  const state = root.describeCatalogFailure();
  assert.equal(state.kind, 'error');
  state.onAction();
  assert.equal(retries, 1);
});

test('offline catalog failure recovers through the same existing retry owner on reconnect', () => {
  let online = false;
  let retries = 0;
  const root = ui16.createCatalogStateController({
    isOnline: () => online,
    retry: () => { retries += 1; },
  });
  assert.equal(root.describeCatalogFailure().kind, 'offline');
  online = true;
  root.onReconnect({ stateKind: 'offline' });
  assert.equal(retries, 1);
});

test('legacy text-only category empty is normalized, while existing canonical states are left alone', () => {
  assert.equal(ui16.shouldNormalizeCategoryEmpty({
    text: 'Товары не найдены',
    childCount: 1,
    hasCanonical: false,
    hasCards: false,
  }), true);
  assert.equal(ui16.shouldNormalizeCategoryEmpty({
    text: 'Ничего не найдено',
    childCount: 1,
    hasCanonical: true,
    hasCards: false,
  }), false);

  const html = ui16.renderCategoryEmptyHtml();
  assert.match(html, /data-dz-state=\"empty\"/);
  assert.match(html, /package-search/);
  assert.match(html, /Товаров пока нет/);
  assert.match(html, /Перейти в каталог/);
  assert.equal((html.match(/<button/g) || []).length, 1);
});

test('normal domain empty states stay owned by their existing renderers', () => {
  const source = fs.readFileSync(modulePath, 'utf8');
  assert.doesNotMatch(source, /renderFavoritesPage\s*=|renderCartPage\s*=|renderOrders\s*=/);
});

test('UI-16 does not modify the accepted launch owner', () => {
  const source = fs.readFileSync(modulePath, 'utf8');
  assert.doesNotMatch(source, /NEVO_MARKETPLACE_BOOT|dz-launch|nevo-runtime-booting|HapticFeedback|hapticImpact/);
});

test('UI-16 compact stylesheet overrides legacy tall empty-state owners', () => {
  const cssPath = path.join(__dirname, '../../webapp/css/dz-empty-error-offline.css');
  const source = fs.readFileSync(cssPath, 'utf8');
  assert.match(source, /body\.nevo-native-app \.nv-catalog-empty[\s\S]*?min-height:\s*220px/);
  assert.match(source, /body\.nevo-native-app \.cart-empty\.nv-empty-state[\s\S]*?min-height:\s*240px/);
  assert.match(source, /native-products-grid\s*>\s*\.dz-state-surface[\s\S]*?grid-column:\s*1\s*\/\s*-1/);
});

test('category search icon stays in the category search grid instead of using the global absolute search icon position', () => {
  const cssPath = path.join(__dirname, '../../webapp/css/dz-empty-error-offline.css');
  const source = fs.readFileSync(cssPath, 'utf8');
  assert.match(source, /native-catalog-search \.ts-icon[\s\S]*?position:\s*static/);
  assert.match(source, /native-catalog-search \.ts-icon[\s\S]*?transform:\s*none/);
  assert.match(source, /native-catalog-search \.ts-icon[\s\S]*?left:\s*auto/);
  assert.match(source, /native-catalog-search \.ts-icon[\s\S]*?top:\s*auto/);
});

test('UI-16 state icons are clean glyphs without tile backgrounds or borders', () => {
  const cssPath = path.join(__dirname, '../../webapp/css/dz-empty-error-offline.css');
  const source = fs.readFileSync(cssPath, 'utf8');
  const iconRule = source.match(/\.dz-state-icon,[\s\S]*?body\.nevo-native-app \.order-history-error__icon\s*\{([\s\S]*?)\}/);
  assert.ok(iconRule, 'canonical state icon rule is present');
  assert.match(iconRule[1], /background:\s*transparent/);
  assert.match(iconRule[1], /border:\s*0/);
  assert.match(iconRule[1], /border-radius:\s*0/);
  assert.match(source, /\.dz-state-icon svg,[\s\S]*?width:\s*34px;\s*height:\s*34px/);
});

test('favorites empty state removes its redundant second heart', () => {
  const cssPath = path.join(__dirname, '../../webapp/css/dz-empty-error-offline.css');
  const source = fs.readFileSync(cssPath, 'utf8');
  assert.match(source, /\.native-favorites-page\s+\.nv-catalog-empty-icon\s*\{[\s\S]*?display:\s*none/);
});

test('native catalog empty CTA uses the same primary treatment as the cart CTA', () => {
  const cssPath = path.join(__dirname, '../../webapp/css/dz-empty-error-offline.css');
  const source = fs.readFileSync(cssPath, 'utf8');
  const ctaRule = source.match(/body\.nevo-native-app \.nv-catalog-empty button\s*\{([\s\S]*?)\}/);
  assert.ok(ctaRule, 'native catalog CTA override is present');
  assert.match(ctaRule[1], /min-height:\s*48px/);
  assert.match(ctaRule[1], /margin-top:\s*5px/);
  assert.match(ctaRule[1], /padding:\s*0\s+17px/);
  assert.match(ctaRule[1], /border-radius:\s*13px/);
  assert.match(ctaRule[1], /color:\s*#fff/);
  assert.match(ctaRule[1], /background:\s*var\(--accent\)/);
  assert.match(ctaRule[1], /font-size:\s*12px/);
  assert.match(ctaRule[1], /font-weight:\s*800/);
});

test('cart, orders, search and notifications share the same clean icon language', () => {
  const cssPath = path.join(__dirname, '../../webapp/css/dz-empty-error-offline.css');
  const source = fs.readFileSync(cssPath, 'utf8');
  assert.match(source, /\.cart-empty\.nv-empty-state\s+\.cart-empty-icon/);
  assert.match(source, /\.nv-orders-empty-icon/);
  assert.match(source, /\.search-result-empty-icon/);
  assert.match(source, /\.notification-empty\s*>\s*(?:svg|\[data-lucide\])/);
});

test('frontend composition loads UI-16 only for marketplace surfaces', () => {
  const compositionPath = path.join(__dirname, '../../webapp/js/frontend-composition.js');
  const source = fs.readFileSync(compositionPath, 'utf8');
  assert.match(source, /DZ_EMPTY_ERROR_OFFLINE_BUILD\s*=\s*'UI16\.0'/);
  assert.match(source, /function loadDzEmptyErrorOffline\(\)\s*\{[\s\S]*?if \(!isMarketplace\) return;/);
  assert.match(source, /\.\/css\/dz-empty-error-offline\.css\?v=/);
  assert.match(source, /\.\/js\/dz-empty-error-offline\.js\?v=/);
  assert.match(source, /loadDzEmptyErrorOffline\(\);/);
});
