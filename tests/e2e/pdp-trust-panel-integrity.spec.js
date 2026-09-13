const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
} = require('./telegram-fixture');

async function openProduct(page, product = BUYER_PRODUCT) {
  await prepareDzPage(page, {
    colorScheme: 'light',
    catalog: [product],
    variants: BUYER_VARIANTS,
  });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#dzHomeV2 .dz-home-newest .dz-home-product-card')).toHaveCount(1);
  await page.locator('#dzHomeV2 .dz-home-newest .dz-home-product-card').first().click();
  await expect(page.locator('#productPage')).toBeVisible();
}

test('PDP delivery and returns panels use the nested public seller contract', async ({ page }) => {
  await openProduct(page);

  const preview = page.locator('#productTrustPreview');
  await expect(preview).toContainText('Махачкала');
  await expect(preview).toContainText('Тестовый возврат без реальных операций.');

  await page.locator('#productInfoTabDelivery').click();
  const delivery = page.locator('#productInfoPanelDelivery');
  await expect(delivery).toBeVisible();
  await expect(delivery).toContainText('Самовывоз');
  await expect(delivery).toContainText('Махачкала');
  await expect(delivery).toContainText('ул. Тестовая, 1');
  await expect(delivery).toContainText('E2E fixture only.');

  await page.locator('#productInfoTabReturns').click();
  const returns = page.locator('#productInfoPanelReturns');
  await expect(returns).toBeVisible();
  await expect(returns).toContainText('Тестовый возврат без реальных операций.');
});
