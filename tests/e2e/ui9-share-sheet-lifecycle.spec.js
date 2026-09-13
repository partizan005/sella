const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
} = require('./telegram-fixture');

async function openBuyerProductWithShare(page) {
  await prepareDzPage(page, {
    colorScheme: 'dark',
    catalog: [BUYER_PRODUCT],
    variants: BUYER_VARIANTS,
  });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#dzHomeV2 .dz-home-newest .dz-home-product-card')).toHaveCount(1);
  await page.locator('#dzHomeV2 .dz-home-newest .dz-home-product-card').first().click();
  await expect(page.locator('#productPage')).toBeVisible();
  await expect.poll(() => page.evaluate(() => Boolean(
    window.DZ_INTERACTION_LIFECYCLE
    && typeof window.DZ_INTERACTION_LIFECYCLE.dismissTopForBack === 'function'
  ))).toBe(true);

  await page.evaluate(() => window.shareProduct());
  await expect(page.locator('#shareSheet')).toHaveClass(/visible/);
}

test.describe('DZ UI-9 share sheet lifecycle', () => {
  test('Telegram Back closes visible share sheet before leaving product', async ({ page }) => {
    await openBuyerProductWithShare(page);

    await page.evaluate(() => window.__DZ_E2E__.pressBack());

    await expect(page.locator('#shareSheet')).not.toHaveClass(/visible/);
    await expect(page.locator('#productPage')).toBeVisible();
  });

  test('buyer page navigation clears visible share sheet', async ({ page }) => {
    await openBuyerProductWithShare(page);

    await page.evaluate(() => window.openProfile());

    await expect(page.locator('#shareSheet')).not.toHaveClass(/visible/);
    await expect(page.locator('#profilePage')).toBeVisible();
  });
});
