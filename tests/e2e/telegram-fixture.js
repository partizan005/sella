const MOCK_USER = Object.freeze({
  id: 900000001,
  first_name: 'DZ',
  last_name: 'E2E',
  username: 'dz_e2e_user',
  language_code: 'ru',
  allows_write_to_pm: true,
});

const MOCK_INIT_DATA = [
  'query_id=dz-e2e-query',
  `user=${encodeURIComponent(JSON.stringify(MOCK_USER))}`,
  'auth_date=1787788800',
  'hash=dz-e2e-not-a-real-signature',
].join('&');

const BUYER_PRODUCT = Object.freeze({
  id: 'e2e-product-1',
  seller_id: 'e2e-seller-1',
  seller_username: 'dz_e2e_shop',
  name: 'DZ E2E Hoodie',
  brand: 'DZ Test',
  category: 'clothes',
  subcategory: 'hoodies',
  price: 9900,
  previous_price: 11900,
  description: 'Deterministic Playwright buyer-journey product.',
  sizes: 'M,L',
  colors: 'Чёрный,Белый',
  stock_status: 'in_stock',
  created_at: '2026-08-27T00:00:00Z',
  sellers: {
    id: 'e2e-seller-1',
    shop_name: 'DZ Test Shop',
    slug: 'dz-test-shop',
    active: true,
    plan_expires_at: '2099-01-01T00:00:00Z',
    pickup_city: 'Махачкала',
    pickup_address: 'ул. Тестовая, 1',
    return_policy: 'Тестовый возврат без реальных операций.',
    delivery_info: 'E2E fixture only.',
  },
});

const BUYER_VARIANTS = Object.freeze([
  {
    id: 'e2e-variant-m-black',
    product_id: BUYER_PRODUCT.id,
    size: 'M',
    color: 'Чёрный',
    stock: 3,
  },
  {
    id: 'e2e-variant-l-white',
    product_id: BUYER_PRODUCT.id,
    size: 'L',
    color: 'Белый',
    stock: 2,
  },
]);

const MOCK_ORDER_RESPONSE = Object.freeze({
  ok: true,
  order_id: 'DZ-E2E-ORDER-1',
  total: 9900,
  orders: [
    {
      order_id: 'DZ-E2E-ORDER-1',
      shop_name: 'DZ Test Shop',
      telegram_id: '900000099',
      total: 9900,
    },
  ],
});

async function installTelegramMock(page, options = {}) {
  const colorScheme = options.colorScheme || 'dark';

  await page.addInitScript(
    ({ initData, user, scheme }) => {
      const calls = [];
      const listeners = new Map();
      let backButtonHandler = null;
      const record = (name, value) => {
        calls.push(value === undefined ? name : `${name}:${String(value)}`);
      };
      const onEvent = (name, handler) => {
        record('onEvent', name);
        if (!listeners.has(name)) listeners.set(name, new Set());
        listeners.get(name).add(handler);
      };
      const offEvent = (name, handler) => {
        record('offEvent', name);
        listeners.get(name)?.delete(handler);
      };

      const webApp = {
        initData,
        initDataUnsafe: { user },
        version: '9.1',
        platform: scheme === 'dark' ? 'ios' : 'android',
        colorScheme: scheme,
        themeParams: scheme === 'dark'
          ? {
              bg_color: '#000000',
              secondary_bg_color: '#1c1c1e',
              text_color: '#ffffff',
              hint_color: '#8e8e93',
              button_color: '#2aabee',
              button_text_color: '#ffffff',
            }
          : {
              bg_color: '#ffffff',
              secondary_bg_color: '#f2f2f7',
              text_color: '#111111',
              hint_color: '#8e8e93',
              button_color: '#2aabee',
              button_text_color: '#ffffff',
            },
        viewportHeight: 844,
        viewportStableHeight: 844,
        isExpanded: true,
        safeAreaInset: { top: 47, bottom: 34, left: 0, right: 0 },
        contentSafeAreaInset: { top: 0, bottom: 0, left: 0, right: 0 },
        ready() { record('ready'); },
        expand() { record('expand'); this.isExpanded = true; },
        disableVerticalSwipes() { record('disableVerticalSwipes'); },
        enableVerticalSwipes() { record('enableVerticalSwipes'); },
        setHeaderColor(value) { record('setHeaderColor', value); },
        setBackgroundColor(value) { record('setBackgroundColor', value); },
        setBottomBarColor(value) { record('setBottomBarColor', value); },
        onEvent,
        offEvent,
        requestWriteAccess(callback) {
          record('requestWriteAccess');
          if (typeof callback === 'function') callback(true);
        },
        openLink(value) { record('openLink', value); },
        openTelegramLink(value) { record('openTelegramLink', value); },
        close() { record('close'); },
        BackButton: {
          show() { record('BackButton.show'); },
          hide() { record('BackButton.hide'); },
          onClick(handler) {
            record('BackButton.onClick');
            backButtonHandler = typeof handler === 'function' ? handler : null;
          },
          offClick(handler) {
            record('BackButton.offClick');
            if (!handler || backButtonHandler === handler) backButtonHandler = null;
          },
        },
        MainButton: {
          show() { record('MainButton.show'); },
          hide() { record('MainButton.hide'); },
          setText(value) { record('MainButton.setText', value); },
          onClick() { record('MainButton.onClick'); },
          offClick() { record('MainButton.offClick'); },
        },
        HapticFeedback: {
          impactOccurred(value) { record('haptic.impact', value); },
          notificationOccurred(value) { record('haptic.notification', value); },
          selectionChanged() { record('haptic.selection'); },
        },
      };

      window.Telegram = { WebApp: webApp };
      window.__DZ_E2E__ = {
        calls,
        initData,
        user,
        emit(name, payload) {
          for (const handler of listeners.get(name) || []) handler(payload);
        },
        pressBack() {
          record('BackButton.press');
          if (typeof backButtonHandler === 'function') backButtonHandler();
        },
      };
    },
    { initData: MOCK_INIT_DATA, user: MOCK_USER, scheme: colorScheme },
  );
}

async function stubDzNetwork(page, options = {}) {
  const catalog = Array.isArray(options.catalog) ? options.catalog : [];
  const variants = Array.isArray(options.variants) ? options.variants : [];
  const orders = Array.isArray(options.orders) ? options.orders : [];
  const orderResponse = options.orderResponse || MOCK_ORDER_RESPONSE;
  const sendOrderStatus = Number(options.sendOrderStatus || 200);
  const state = { requests: [] };

  await page.route('https://telegram.org/js/telegram-web-app.js', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/javascript; charset=utf-8',
      body: '/* Telegram SDK intentionally replaced by deterministic DZ E2E mock. */',
    });
  });

  await page.route('https://afuqlhopqxuxiyrmckwo.supabase.co/**', async (route) => {
    state.requests.push({
      origin: 'supabase',
      method: route.request().method(),
      url: route.request().url(),
    });
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify([]),
    });
  });

  await page.route('https://nevo-api.twc1.net/**', async (route) => {
    const request = route.request();
    const pathname = new URL(request.url()).pathname;
    state.requests.push({
      origin: 'api',
      pathname,
      method: request.method(),
      headers: request.headers(),
      body: request.postData(),
    });

    let payload = { ok: true };
    let responseStatus = 200;
    if (pathname === '/public-catalog') {
      payload = { ok: true, products: catalog, variants, shop: null };
    } else if (pathname === '/public/home') {
      payload = { ok: true, banners: [], sections: [] };
    } else if (pathname === '/session-context') {
      payload = {
        ok: true,
        telegram_id: String(MOCK_USER.id),
        is_superadmin: false,
        buyer_profile: {
          telegram_id: String(MOCK_USER.id),
          first_name: MOCK_USER.first_name,
          last_name: MOCK_USER.last_name,
        },
        seller: null,
      };
    } else if (pathname === '/favorites/list') {
      payload = { ok: true, product_ids: [], pagination: { has_more: false } };
    } else if (pathname === '/reviews/public') {
      payload = { ok: true, summaries: {}, seller_summary: null, reviews: [] };
    } else if (pathname === '/notification-preferences') {
      payload = { ok: true, order_updates_enabled: true };
    } else if (pathname === '/my-orders') {
      payload = { ok: true, orders, pagination: { limit: 100, offset: 0, has_more: false } };
    } else if (pathname === '/send-order') {
      payload = orderResponse;
      responseStatus = sendOrderStatus;
    }

    await route.fulfill({
      status: responseStatus,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(payload),
    });
  });

  return state;
}

async function prepareDzPage(page, options = {}) {
  await installTelegramMock(page, options);
  return stubDzNetwork(page, options);
}

async function waitForDzBuyerReady(page) {
  await page.locator('#dzHomeV2').waitFor({ state: 'visible' });
  await page.waitForFunction(() => (
    document.documentElement.classList.contains('nevo-runtime-ready')
    && typeof window.openProductDirect === 'function'
  ));
}

async function openBuyerProductDirect(page, productId = BUYER_PRODUCT.id) {
  await waitForDzBuyerReady(page);
  await page.evaluate((id) => {
    if (typeof window.openProductDirect !== 'function') {
      throw new Error('canonical direct product opener unavailable');
    }
    window.openProductDirect(id);
  }, productId);
  await page.locator('#productPage').waitFor({ state: 'visible' });
}

module.exports = {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  MOCK_INIT_DATA,
  MOCK_ORDER_RESPONSE,
  MOCK_USER,
  installTelegramMock,
  stubDzNetwork,
  prepareDzPage,
  waitForDzBuyerReady,
  openBuyerProductDirect,
};
