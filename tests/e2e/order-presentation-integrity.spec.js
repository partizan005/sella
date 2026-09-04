const { test, expect } = require('@playwright/test');
const { prepareDzSellerPage } = require('./seller-fixture');

async function stubSellerOrder(page) {
  await page.route('**/seller-orders', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: true,
        orders: [{
          id: 'NV-E2E-ORDER-42',
          status: '📦 В сборке',
          created_at: '2026-09-04T08:00:00Z',
          total: 9900,
          buyer_name: 'DZ Buyer',
          delivery_method: 'pickup',
          items: [{
            product_id: 'e2e-seller-product-1',
            name: 'DZ Seller E2E Hoodie',
            qty: 1,
            price: 9900,
            size: 'M',
            color: 'Чёрный',
          }],
        }],
        pagination: { has_more: false },
      }),
    });
  });
}

async function openSellerOrders(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#profilePage')).toBeVisible();
  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_TELEGRAM
  ))).toBe(true);

  await page.locator('#profileSellerEntry button').click();
  await expect(page.locator('#sellerWorkspacePage')).toBeVisible();
  await page.locator('#sellerWorkspacePage .sn-settings-row').filter({ hasText: 'Заказы' }).first().click();
  await expect(page.locator('#sellerWorkspacePage')).toHaveAttribute('data-seller-workspace-view', 'orders');
  await expect(page.locator('#sellerWorkspacePage .sn-order-card')).toHaveCount(1);
}

test('seller order UI hides legacy NV prefix and status emoji', async ({ page }) => {
  await prepareDzSellerPage(page, { colorScheme: 'dark' });
  await stubSellerOrder(page);
  await openSellerOrders(page);

  const card = page.locator('#sellerWorkspacePage .sn-order-card').first();
  const cardHead = card.locator('.sn-order-card-head');
  await expect(cardHead).toContainText('#E2E-ORDER-42');
  await expect(cardHead).not.toContainText('NV-');
  await expect(cardHead.locator('.sn-status-badge')).toHaveText('В сборке');
  await expect(cardHead.locator('.sn-status-badge')).not.toContainText('📦');

  await card.locator('.sn-detail-row').filter({ hasText: 'Статус' }).first().click();
  const sheetTitle = page.locator('.sn-action-overlay.is-open .sn-action-title');
  await expect(sheetTitle).toContainText('#E2E-ORDER-42');
  await expect(sheetTitle).not.toContainText('NV-');
});
