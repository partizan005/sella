const { test, expect } = require('@playwright/test');
const {
  MOCK_INIT_DATA,
  prepareDzPage,
} = require('./telegram-fixture');

async function openDz(page) {
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.classList.contains('nevo-telegram-only-session')
  ))).toBe(true);
}

test.describe('DZ Telegram Mini App shell', () => {
  test.beforeEach(async ({ page }) => {
    await prepareDzPage(page, { colorScheme: 'dark' });
  });

  test('trusted Telegram session unlocks the real marketplace shell', async ({ page }) => {
    await openDz(page);

    await expect(page.locator('#nevoTelegramOnlyGate')).toHaveCount(0);
    await expect.poll(async () => page.evaluate(() => Boolean(window.NEVO_TELEGRAM_ONLY_BLOCKED))).toBe(false);

    const calls = await page.evaluate(() => window.__DZ_E2E__.calls.slice());
    expect(calls).toEqual(expect.arrayContaining([
      'ready',
      'expand',
      'disableVerticalSwipes',
    ]));
  });

  test('Telegram dark scheme is applied during boot', async ({ page }) => {
    await openDz(page);

    await expect(page.locator('html')).toHaveAttribute('data-nevo-theme', 'dark');
    await expect(page.locator('body')).toHaveAttribute('data-nevo-theme', 'dark');
  });

  test('API client attaches Telegram init data while production network stays mocked', async ({ page }) => {
    await openDz(page);

    const requestPromise = page.waitForRequest((request) => (
      request.url() === 'https://nevo-api.twc1.net/public-catalog'
      && request.headers()['x-dz-e2e-probe'] === '1'
    ));

    const status = await page.evaluate(async () => {
      const response = await window.apiFetch('/public-catalog', {
        headers: { 'X-DZ-E2E-Probe': '1' },
      });
      return response.status;
    });

    const request = await requestPromise;
    expect(status).toBe(200);
    expect(request.headers()['x-telegram-init-data']).toBe(MOCK_INIT_DATA);
  });
});
