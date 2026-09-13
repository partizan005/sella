const fs = require('fs');
const path = require('path');
const { test, expect } = require('@playwright/test');
const { BUYER_PRODUCT, BUYER_VARIANTS, prepareDzPage } = require('./telegram-fixture');

const ROOT = path.resolve(__dirname, '..', '..');

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

async function openBuyerProduct(page) {
  await prepareDzPage(page, {
    colorScheme: 'dark',
    catalog: [BUYER_PRODUCT],
    variants: BUYER_VARIANTS,
  });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#dzHomeV2 .dz-home-newest .dz-home-product-card')).toHaveCount(1);
  await page.locator('#dzHomeV2 .dz-home-newest .dz-home-product-card').first().click();
  await expect(page.locator('#productPage')).toBeVisible();
}

async function resetHapticCalls(page) {
  await page.evaluate(() => {
    window.__DZ_E2E__.calls.splice(0, window.__DZ_E2E__.calls.length);
  });
}

async function hapticCalls(page) {
  return page.evaluate(() => window.__DZ_E2E__.calls.filter(call => call.startsWith('haptic.')));
}

test.describe('DZ UI-12 haptic interaction contract', () => {
  test('buyer size selection emits one selection haptic only when the value changes', async ({ page }) => {
    await openBuyerProduct(page);
    const size = page.locator('#productSizes [data-variant-size="M"]');
    await expect(size).toBeEnabled();

    await resetHapticCalls(page);
    await size.click();
    expect(await hapticCalls(page)).toEqual(['haptic.selection']);

    await resetHapticCalls(page);
    await size.click();
    expect(await hapticCalls(page)).toEqual([]);
  });

  test('buyer color selection emits one selection haptic only when the value changes', async ({ page }) => {
    await openBuyerProduct(page);
    const size = page.locator('#productSizes [data-variant-size="M"]');
    const color = page.locator('#productColors [data-variant-color="Чёрный"]');
    await size.click();
    await expect(color).toBeEnabled();

    await resetHapticCalls(page);
    await color.click();
    expect(await hapticCalls(page)).toEqual(['haptic.selection']);

    await resetHapticCalls(page);
    await color.click();
    expect(await hapticCalls(page)).toEqual([]);
  });

  test('successful local add-to-cart emits a light impact instead of a notification', async ({ page }) => {
    await openBuyerProduct(page);
    await page.locator('#productSizes [data-variant-size="M"]').click();
    await page.locator('#productColors [data-variant-color="Чёрный"]').click();

    await resetHapticCalls(page);
    await page.locator('#productAddBtn').click();
    await expect(page.locator('#cartBadge')).toHaveText('1');
    expect(await hapticCalls(page)).toEqual(['haptic.impact:light']);
  });

  test('seller interaction modules delegate haptics to the centralized Telegram owner', () => {
    const files = [
      'webapp/js/seller-workspace-profile.js',
      'webapp/js/seller-workspace-telegram.js',
      'webapp/js/seller-workspace-products.js',
      'webapp/js/seller-workspace-polish.js',
      'webapp/js/stage16-2g-telegram-ui.js',
      'webapp/js/stage16-2h-seller-ux.js',
      'webapp/js/dz-early-launch-tariffs.js',
    ];

    for (const file of files) {
      const text = source(file);
      expect(text, `${file} must not own Telegram HapticFeedback directly`).not.toContain('HapticFeedback');
      expect(text, `${file} must use the centralized haptic helpers`).toMatch(/hapticSelection|hapticNotification|hapticImpact/);
    }
  });
});
