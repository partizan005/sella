const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
} = require('./telegram-fixture');

const PRODUCT_WITH_PHOTO = Object.freeze({
  ...BUYER_PRODUCT,
  photo: 'https://dz-e2e.invalid/ui10-product.svg',
  photos: ['https://dz-e2e.invalid/ui10-product.svg'],
});

async function openBuyerProduct(page, product = BUYER_PRODUCT) {
  if (String(product.photo || '').includes('dz-e2e.invalid')) {
    await page.route('https://dz-e2e.invalid/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'image/svg+xml; charset=utf-8',
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200"><rect width="900" height="1200" fill="#111"/></svg>',
      });
    });
  }

  await prepareDzPage(page, {
    colorScheme: 'dark',
    catalog: [product],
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
}

test.describe('DZ UI-10 buyer modal lifecycle authority', () => {
  test('review modal registry uses the canonical closeReviewModal owner', () => {
    const source = fs.readFileSync(
      path.resolve(__dirname, '../../webapp/js/dz-interaction-lifecycle.js'),
      'utf8',
    );
    const start = source.indexOf("selector: '#rateModal.is-open'");
    expect(start).toBeGreaterThanOrEqual(0);
    const reviewLayer = source.slice(start, start + 220);
    expect(reviewLayer).toContain("owners: ['closeReviewModal']");
    expect(reviewLayer).not.toContain('closeRateModal');
  });

  test('Telegram Back closes review modal before leaving the product page', async ({ page }) => {
    await openBuyerProduct(page);

    await page.evaluate(() => {
      window.openSingleReviewModal({
        product: window._openProduct,
        orderId: 'DZ-UI10-REVIEW-1',
      });
    });
    const modal = page.locator('#rateModal');
    await expect(modal).toHaveClass(/is-open/);

    await page.evaluate(() => window.__DZ_E2E__.pressBack());

    await expect(modal).toHaveCount(0);
    await expect(page.locator('#productPage')).toBeVisible();
  });

  test('Telegram Back closes size guide before leaving the product page', async ({ page }) => {
    await openBuyerProduct(page);

    await page.evaluate(() => window.openSizeGuide());
    const modal = page.locator('#sizeGuideModal');
    await expect(modal).toHaveClass(/open/);

    await page.evaluate(() => window.__DZ_E2E__.pressBack());

    await expect(modal).not.toHaveClass(/open/);
    await expect(page.locator('#productPage')).toBeVisible();
  });

  test('Telegram Back closes fullscreen photo before leaving the product page', async ({ page }) => {
    await openBuyerProduct(page, PRODUCT_WITH_PHOTO);

    await page.evaluate(() => window.openFullscreen(0));
    const modal = page.locator('#photoFullscreen');
    await expect(modal).toHaveClass(/active/);

    await page.evaluate(() => window.__DZ_E2E__.pressBack());

    await expect(modal).not.toHaveClass(/active/);
    await expect(page.locator('#productPage')).toBeVisible();
  });
});
