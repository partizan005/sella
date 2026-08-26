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

async function installTelegramMock(page, options = {}) {
  const colorScheme = options.colorScheme || 'dark';

  await page.addInitScript(
    ({ initData, user, scheme }) => {
      const calls = [];
      const listeners = new Map();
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
          onClick() { record('BackButton.onClick'); },
          offClick() { record('BackButton.offClick'); },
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
      };
    },
    { initData: MOCK_INIT_DATA, user: MOCK_USER, scheme: colorScheme },
  );
}

async function stubDzNetwork(page) {
  await page.route('https://telegram.org/js/telegram-web-app.js', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/javascript; charset=utf-8',
      body: '/* Telegram SDK intentionally replaced by deterministic DZ E2E mock. */',
    });
  });

  await page.route('https://afuqlhopqxuxiyrmckwo.supabase.co/**', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify([]),
    });
  });

  await page.route('https://nevo-api.twc1.net/**', async (route) => {
    const request = route.request();
    const pathname = new URL(request.url()).pathname;

    let payload = { ok: true };
    if (pathname === '/public-catalog') {
      payload = { ok: true, products: [], catalog: [], sellers: [], categories: [] };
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
      payload = { ok: true, product_ids: [] };
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(payload),
    });
  });
}

async function prepareDzPage(page, options = {}) {
  await installTelegramMock(page, options);
  await stubDzNetwork(page);
}

module.exports = {
  MOCK_INIT_DATA,
  MOCK_USER,
  installTelegramMock,
  stubDzNetwork,
  prepareDzPage,
};
