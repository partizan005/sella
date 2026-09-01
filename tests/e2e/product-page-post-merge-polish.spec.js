const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
} = require('./telegram-fixture');

const CONTACTABLE_PRODUCT = Object.freeze({
  ...BUYER_PRODUCT,
  seller_telegram_id: '900000099',
});

async function openProduct(page, colorScheme = 'light') {
  await prepareDzPage(page, {
    colorScheme,
    catalog: [CONTACTABLE_PRODUCT],
    variants: BUYER_VARIANTS,
  });

  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#homePicks .home-pick-card')).toHaveCount(1);
  await page.locator('#homePicks .home-pick-card').first().click();
  await expect(page.locator('#productPage')).toBeVisible();
}

test('PDP has no standalone share control inside product media', async ({ page }) => {
  await openProduct(page);
  await expect(page.locator('#productShareBtn')).toHaveCount(0);
});

test('seller storefront and message actions are explicit and independent', async ({ page }) => {
  await openProduct(page);

  const storeButton = page.locator('#productSellerStoreBtn');
  const messageButton = page.locator('#productContactBtn');

  await expect(storeButton).toBeVisible();
  await expect(storeButton).toContainText('DZ Test Shop');
  await expect(storeButton).toContainText('Магазин на DZ');
  await expect(messageButton).toBeVisible();
  await expect(messageButton).toHaveText('Написать');

  await messageButton.click();
  const telegramCalls = await page.evaluate(() => window.__DZ_E2E__.calls.slice());
  expect(telegramCalls.some((call) => call.includes('openTelegramLink:') && call.includes('contact_900000099'))).toBe(true);

  await storeButton.click();
  await expect.poll(() => page.evaluate(() => window._shopSlug || '')).toBe('dz-test-shop');
  await expect(page.locator('#homePage')).toBeVisible();
});

test('marketplace remains the buyer shop navigation behavior authority', () => {
  const marketplaceSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/marketplace-app.js'), 'utf8');
  const presenterSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/dz-buyer-product.js'), 'utf8');

  expect(marketplaceSource).toContain('function openBuyerProductShop(');
  expect(marketplaceSource).toContain('window.DZ_BUYER_PRODUCT_ACTIONS');
  expect(presenterSource).toContain('window.DZ_BUYER_PRODUCT_ACTIONS');
  expect(presenterSource).not.toContain('window._shopSlug =');
  expect(presenterSource).not.toContain('loadCatalog(');
});

test('PDP semantic low-stock styling stays separate from primary Telegram blue', () => {
  const css = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/dz-buyer-product.css'), 'utf8');

  expect(css).toContain('--dz-telegram-blue');
  expect(css).toContain('.product-stock.low-stock');
  expect(css).not.toMatch(/\.product-stock\.low-stock[\s\S]{0,220}background:\s*var\(--dz-telegram-blue/);
});
