const { test, expect } = require('@playwright/test');
const { prepareDzPage } = require('./telegram-fixture');
const { prepareDzSellerPage } = require('./seller-fixture');

async function openSellerWorkspace(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#profilePage')).toBeVisible();
  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_PROFILE
    && window.NEVO_SELLER_TELEGRAM
  ))).toBe(true);

  await page.locator('#profileSellerEntry button').click();
  await expect(page.locator('#sellerWorkspacePage')).toBeVisible();
}

async function openSellerProfile(page) {
  await openSellerWorkspace(page);
  const settings = page.locator('#sellerWorkspacePage .sn-settings-row').filter({
    hasText: 'Настройки',
  }).first();
  await expect(settings).toBeVisible();
  await settings.click();
  await expect(page.locator('[data-seller-workspace-panel="profile"]')).toHaveClass(/is-active/);
  await expect(page.locator('[data-swprofile-field="shop_name"]')).toBeVisible();
}

async function openSellerProducts(page) {
  await openSellerWorkspace(page);
  const products = page.locator('#sellerWorkspacePage .sn-settings-row').filter({
    hasText: 'Товары',
  }).first();
  await expect(products).toBeVisible();
  await products.click();
  const panel = page.locator('[data-seller-workspace-panel="products"]');
  await expect(panel).toHaveClass(/is-active/);
  await expect(panel.locator('.swp-product-card')).toHaveCount(1);
  return panel;
}

async function visibleBlockingDimmers(page) {
  return page.evaluate(() => {
    const selectors = [
      '#orderFilterOverlay.is-open',
      '#notificationOverlay.open',
      '#themeAppearanceOverlay.is-open',
      '#nevoActionMenuOverlay.is-open',
      '#allCategoriesOverlay.open',
      '#rateModal.is-open',
      '#photoFullscreen.active',
      '.sn-action-overlay.is-open',
      '.swp-editor-overlay.is-open',
      '.swp-discard-overlay.is-open',
      '.swp-delete-confirm-overlay.is-open',
      '.swp-color-media-prune-overlay.is-open',
      '.swp-photo-guide-overlay.is-open',
      '.swp-crop-overlay.is-open',
      '[data-dz-tariff-sheet]',
    ];

    return selectors.flatMap((selector) => (
      Array.from(document.querySelectorAll(selector)).filter((node) => {
        const style = getComputedStyle(node);
        return !node.hidden
          && style.display !== 'none'
          && style.visibility !== 'hidden'
          && Number(style.opacity || 1) > 0.01
          && style.pointerEvents !== 'none';
      }).map((node) => ({
        selector,
        id: node.id || '',
        className: node.className || '',
        ariaHidden: node.getAttribute('aria-hidden'),
        pointerEvents: getComputedStyle(node).pointerEvents,
      }))
    ));
  });
}

async function assertNoBlockingDimmers(page) {
  await expect.poll(async () => visibleBlockingDimmers(page)).toEqual([]);
}

async function stubPendingSellerOrder(page) {
  await page.route('**/seller-orders', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: true,
        orders: [{
          id: 'NV-E2E-STATUS-1',
          status: 'pending',
          created_at: '2026-09-03T12:00:00Z',
          total: 2500,
          buyer_name: 'DZ Buyer',
          buyer_phone: '+79990000000',
          delivery_method: 'pickup',
          pickup_city: 'Каспийск',
          pickup_address: 'Гагарина д. 19',
          payment_method: 'ask_seller',
          items: [{
            product_id: 'e2e-seller-product-1',
            name: 'DZ Test Product',
            quantity: 1,
            price: 2500,
            size: 'M',
            color: 'Чёрный',
          }],
        }],
        pagination: { has_more: false },
      }),
    });
  });
}

test.describe('DZ interaction dimming integrity', () => {
  test('seller shop-name focus and blur do not activate a full-screen dimmer', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    await openSellerProfile(page);

    const input = page.locator('[data-swprofile-field="shop_name"]');
    await input.focus();
    await page.waitForTimeout(80);
    expect(await visibleBlockingDimmers(page)).toEqual([]);

    await input.blur();
    await page.waitForTimeout(220);
    expect(await visibleBlockingDimmers(page)).toEqual([]);
  });

  test('canonical lifecycle primitive closes seller status sheet without navigation', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    await stubPendingSellerOrder(page);

    await openSellerWorkspace(page);
    await page.locator('#sellerWorkspacePage .sn-settings-row').filter({ hasText: 'Заказы' }).first().click();
    await expect(page.locator('#sellerWorkspacePage')).toHaveAttribute('data-seller-workspace-view', 'orders');

    const statusRow = page.locator('#sellerWorkspacePage .sn-detail-row').filter({ hasText: 'Статус' }).first();
    await statusRow.click();
    await expect(page.locator('.sn-action-overlay')).toHaveClass(/is-open/);

    const result = await page.evaluate(() => ({
      build: window.DZ_INTERACTION_LIFECYCLE && window.DZ_INTERACTION_LIFECYCLE.build,
      dismissed: Boolean(window.DZ_INTERACTION_LIFECYCLE && window.DZ_INTERACTION_LIFECYCLE.dismissTopForBack()),
    }));
    expect(result).toEqual({ build: 'UI1.1', dismissed: true });
    await expect(page.locator('#sellerWorkspacePage')).toHaveAttribute('data-seller-workspace-view', 'orders');
    await expect(page.locator('.sn-action-overlay')).not.toHaveClass(/is-open/);
    await assertNoBlockingDimmers(page);
  });

  test('seller view transition cannot leave the order status dimmer over the next view', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    await stubPendingSellerOrder(page);

    await openSellerWorkspace(page);
    await page.locator('#sellerWorkspacePage .sn-settings-row').filter({ hasText: 'Заказы' }).first().click();
    await expect(page.locator('#sellerWorkspacePage .sn-order-card')).toHaveCount(1);

    const statusRow = page.locator('#sellerWorkspacePage .sn-detail-row').filter({ hasText: 'Статус' }).first();
    await expect(statusRow).toBeVisible();
    await statusRow.click();
    await expect(page.locator('.sn-action-overlay')).toHaveClass(/is-open/);

    await page.evaluate(() => window.NEVO_SELLER_TELEGRAM.open('profile'));
    await expect(page.locator('[data-swprofile-field="shop_name"]')).toBeVisible();
    await assertNoBlockingDimmers(page);
  });

  test('Telegram Back closes seller status sheet before leaving Orders', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    await stubPendingSellerOrder(page);

    await openSellerWorkspace(page);
    await page.locator('#sellerWorkspacePage .sn-settings-row').filter({ hasText: 'Заказы' }).first().click();
    await expect(page.locator('#sellerWorkspacePage')).toHaveAttribute('data-seller-workspace-view', 'orders');

    const statusRow = page.locator('#sellerWorkspacePage .sn-detail-row').filter({ hasText: 'Статус' }).first();
    await statusRow.click();
    await expect(page.locator('.sn-action-overlay')).toHaveClass(/is-open/);

    await page.evaluate(() => window.__DZ_E2E__.pressBack());
    await expect(page.locator('#sellerWorkspacePage')).toHaveAttribute('data-seller-workspace-view', 'orders');
    await expect(page.locator('.sn-action-overlay')).not.toHaveClass(/is-open/);
    await assertNoBlockingDimmers(page);
  });

  test('Telegram Back closes seller delete confirmation before the product editor', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const products = await openSellerProducts(page);

    await products.locator('.swp-product-card .swp-product-open').first().click();
    const editor = page.locator('.swp-editor-overlay');
    await expect(editor).toHaveClass(/is-open/);
    await expect(editor).toHaveAttribute('aria-hidden', 'false');

    await editor.locator('.swp-delete-button').click();
    const confirm = page.locator('.swp-delete-confirm-overlay');
    await expect(confirm).toHaveClass(/is-open/);

    await page.evaluate(() => window.__DZ_E2E__.pressBack());
    await expect(page.locator('#sellerWorkspacePage')).toHaveAttribute('data-seller-workspace-view', 'products');
    await expect(editor).toHaveClass(/is-open/);
    await expect(confirm).not.toHaveClass(/is-open/);
  });

  test('buyer lifecycle owner is installed and its cleanup primitive closes notifications', async ({ page }) => {
    await prepareDzPage(page, { colorScheme: 'dark', orders: [] });
    await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('#homePage')).toBeVisible();

    await expect.poll(async () => page.evaluate(() => (
      window.updatePage && window.updatePage.__dzInteractionLifecycle
    ))).toBe('UI1.1');

    await page.evaluate(() => window.openNotifications());
    const overlay = page.locator('#notificationOverlay');
    await expect(overlay).toHaveClass(/open/);
    await expect(overlay).toHaveAttribute('aria-hidden', 'false');

    const dismissed = await page.evaluate(() => (
      window.DZ_INTERACTION_LIFECYCLE.dismissNavigationTransients()
    ));
    expect(dismissed).toBe(true);
    await expect(overlay).not.toHaveClass(/open/);
    await expect(overlay).toHaveAttribute('aria-hidden', 'true');
    await expect(page.locator('body')).not.toHaveClass(/notification-open/);
    await assertNoBlockingDimmers(page);
  });

  test('buyer page navigation clears an open filter dimmer and restores aria state', async ({ page }) => {
    await prepareDzPage(page, { colorScheme: 'dark', orders: [] });
    await page.goto('/index.html?page=orders', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('#ordersPage')).toBeVisible();

    await page.evaluate(() => window.toggleOrderFilterSheet());
    const overlay = page.locator('#orderFilterOverlay');
    await expect(overlay).toHaveClass(/is-open/);
    await expect(overlay).toHaveAttribute('aria-hidden', 'false');

    await page.evaluate(() => window.openProfile());
    await expect(page.locator('#profilePage')).toBeVisible();
    await assertNoBlockingDimmers(page);
    await expect(overlay).toHaveAttribute('aria-hidden', 'true');
  });

  const buyerOverlayScenarios = [
    {
      name: 'notifications',
      open: 'openNotifications',
      selector: '#notificationOverlay',
      activeClass: /open/,
      bodyClass: 'notification-open',
    },
    {
      name: 'theme appearance',
      open: 'openThemeAppearanceSheet',
      selector: '#themeAppearanceOverlay',
      activeClass: /is-open/,
      bodyClass: 'theme-appearance-open',
    },
    {
      name: 'action menu',
      open: 'openMenu',
      selector: '#nevoActionMenuOverlay',
      activeClass: /is-open/,
      bodyClass: 'nevo-action-menu-open',
    },
    {
      name: 'all categories',
      open: 'openAllCategoriesSheet',
      selector: '#allCategoriesOverlay',
      activeClass: /open/,
      bodyClass: 'all-categories-open',
    },
  ];

  for (const scenario of buyerOverlayScenarios) {
    test(`buyer page navigation clears ${scenario.name} dimmer and body state`, async ({ page }) => {
      await prepareDzPage(page, { colorScheme: 'dark', orders: [] });
      await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
      await expect(page.locator('#homePage')).toBeVisible();

      await page.evaluate((openName) => {
        const open = window[openName];
        if (typeof open !== 'function') throw new Error(`Missing overlay owner: ${openName}`);
        open();
      }, scenario.open);

      const overlay = page.locator(scenario.selector);
      await expect(overlay).toHaveClass(scenario.activeClass);
      await expect(overlay).toHaveAttribute('aria-hidden', 'false');
      await expect(page.locator('body')).toHaveClass(new RegExp(`(?:^|\\s)${scenario.bodyClass}(?:\\s|$)`));

      await page.evaluate(() => window.openProfile());
      await expect(page.locator('#profilePage')).toBeVisible();
      await assertNoBlockingDimmers(page);
      await expect(overlay).toHaveAttribute('aria-hidden', 'true');
      await expect(page.locator('body')).not.toHaveClass(new RegExp(`(?:^|\\s)${scenario.bodyClass}(?:\\s|$)`));
    });
  }
});
