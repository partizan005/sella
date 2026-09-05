const { test, expect } = require('@playwright/test');
const { MOCK_INIT_DATA, prepareDzPage } = require('./telegram-fixture');

async function bootBuyer(page, options = {}) {
  const network = await prepareDzPage(page, {
    colorScheme: 'light',
    ...options,
  });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.classList.contains('nevo-telegram-only-session')
  ))).toBe(true);
  await expect.poll(async () => page.evaluate(() => (
    Boolean(window.DZ_BUYER_NOTIFICATION_PREFERENCE)
    && typeof window.openProfile === 'function'
  ))).toBe(true);
  return network;
}

async function openBuyerProfile(page) {
  await page.evaluate(() => window.openProfile());
  await expect(page.locator('#profilePage')).toBeVisible();
  await expect(page.locator('#profileWriteAccessCard')).toBeVisible();
}

function notificationRequests(network) {
  return network.requests.filter((request) => (
    request.origin === 'api'
    && request.pathname === '/notification-preferences'
    && request.method === 'POST'
  ));
}

test.describe('DZ UI-8 buyer notification preference', () => {
  test('shows the canonical enabled order-notification switch', async ({ page }) => {
    const network = await bootBuyer(page);
    await openBuyerProfile(page);

    const card = page.locator('#profileWriteAccessCard');
    const toggle = page.locator('#profileNotificationToggle');
    const track = page.locator('.nevo-ref-notification-switch-track');

    await expect(card).toHaveClass(/nevo-ref-notification-card/);
    await expect(card).not.toHaveClass(/nevo-ref-runtime-only/);
    await expect(page.locator('#profileNotificationTitle')).toHaveText('Уведомления о заказах');
    await expect(page.locator('#profileNotificationMeta')).toHaveText('Статусы и изменения заказов');

    await expect(toggle).toHaveAttribute('role', 'switch');
    await expect(toggle).toHaveAttribute('aria-describedby', 'profileNotificationMeta');
    await expect(toggle).toBeChecked();
    await expect(toggle).toBeEnabled();
    await expect(track).toHaveCSS('width', '51px');
    await expect(track).toHaveCSS('height', '31px');

    const requests = notificationRequests(network);
    expect(requests.length).toBeGreaterThanOrEqual(1);
    const requestBody = JSON.parse(requests[0].body || '{}');
    expect(requestBody.init_data).toBe(MOCK_INIT_DATA);
  });

  test('keeps the preference visible but disabled when Telegram write access is unsupported', async ({ page }) => {
    await bootBuyer(page);
    await page.evaluate(() => {
      delete window.Telegram.WebApp.requestWriteAccess;
    });
    await openBuyerProfile(page);

    const card = page.locator('#profileWriteAccessCard');
    const toggle = page.locator('#profileNotificationToggle');

    await expect(card).toHaveClass(/is-unsupported/);
    await expect(page.locator('#profileNotificationTitle')).toHaveText('Уведомления о заказах');
    await expect(page.locator('#profileNotificationMeta')).toHaveText(
      'Обновите Telegram, чтобы управлять уведомлениями',
    );
    await expect(toggle).toBeDisabled();
    await expect(card).toBeVisible();
  });
});
