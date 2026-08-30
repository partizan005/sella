const { test, expect } = require('@playwright/test');
const {
  SELLER_PROFILE,
  prepareDzSellerPage,
} = require('./seller-fixture');

async function openSellerProductEditor(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');

  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_PRODUCTS
  ))).toBe(true);

  const sellerEntry = page.locator('#profileSellerEntry');
  await expect(sellerEntry).toBeVisible();
  await sellerEntry.locator('button').click();
  await expect(page.locator('#profileSellerName')).toHaveText(SELLER_PROFILE.shop_name);

  const productsRow = page.locator('#sellerWorkspacePage .sn-settings-row').filter({
    hasText: 'Товары',
  }).first();
  await expect(productsRow).toBeVisible();
  await productsRow.click();

  const productCard = page.locator(
    '[data-seller-workspace-panel="products"] .swp-product-card',
  ).first();
  await expect(productCard).toBeVisible();
  await productCard.locator('.swp-product-open').click();

  const editor = page.locator('.swp-editor-overlay');
  await expect(editor).toBeVisible();
  return editor;
}

test.describe('DZ product image pipeline', () => {
  test('classifies crop loss before deciding whether a 3:4 image is safe to fill', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    await openSellerProductEditor(page);

    const result = await page.evaluate(() => {
      const pipeline = window.DZ_SELLER_IMAGE_PIPELINE;
      if (!pipeline || typeof pipeline.assessGeometry !== 'function') return null;
      return {
        portrait: pipeline.assessGeometry(900, 1200),
        nearPortrait: pipeline.assessGeometry(1200, 1500),
        landscape: pipeline.assessGeometry(1200, 900),
      };
    });

    expect(result).not.toBeNull();
    expect(result.portrait).toMatchObject({
      cropLossRatio: 0,
      risky: false,
      recommendedMode: 'fill',
    });
    expect(result.nearPortrait.cropLossRatio).toBeLessThanOrEqual(0.12);
    expect(result.nearPortrait.risky).toBe(false);
    expect(result.nearPortrait.recommendedMode).toBe('fill');
    expect(result.landscape.cropLossRatio).toBeGreaterThan(0.4);
    expect(result.landscape.risky).toBe(true);
    expect(result.landscape.recommendedMode).toBe('contain');
  });
});
