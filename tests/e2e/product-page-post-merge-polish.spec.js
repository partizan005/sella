const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
  openBuyerProductDirect,
} = require('./telegram-fixture');

const CONTACTABLE_PRODUCT = Object.freeze({
  ...BUYER_PRODUCT,
  seller_telegram_id: '900000099',
});

const PRODUCT_WITHOUT_SELLER = Object.freeze({
  ...BUYER_PRODUCT,
  id: 'e2e-product-without-seller',
  seller_id: null,
  seller_username: null,
  seller_telegram_id: null,
  seller_name: '',
  shop_name: '',
  shop_slug: '',
  sellers: null,
});

async function openProduct(page, colorScheme = 'light') {
  await prepareDzPage(page, {
    colorScheme,
    catalog: [CONTACTABLE_PRODUCT],
    variants: BUYER_VARIANTS,
  });

  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await openBuyerProductDirect(page, CONTACTABLE_PRODUCT.id);
}

test('PDP owns exactly one canonical share trigger inside product media', async ({ page }) => {
  await openProduct(page);

  const share = page.locator('#productShareBtn');
  await expect(share).toHaveCount(1);
  await expect(share).toBeVisible();
  await expect(page.locator('#productPage .product-media-actions #productShareBtn')).toHaveCount(1);
  await expect(page.locator('script[data-dz-pdp-share-accessibility]')).toHaveCount(0);
  await expect(page.locator('link[data-dz-pdp-share-accessibility]')).toHaveCount(0);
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

test('seller message action stays a compact centered pill beside the storefront', async ({ page }) => {
  await openProduct(page);

  const storeButton = page.locator('#productSellerStoreBtn');
  const messageButton = page.locator('#productContactBtn');
  const storeBox = await storeButton.boundingBox();
  const messageBox = await messageButton.boundingBox();

  expect(storeBox).not.toBeNull();
  expect(messageBox).not.toBeNull();
  expect(storeBox.height).toBeGreaterThanOrEqual(62);
  expect(messageBox.height).toBeGreaterThanOrEqual(40);
  expect(messageBox.height).toBeLessThan(storeBox.height);
  await expect(messageButton).toHaveCSS('align-self', 'center');
  await expect(messageButton).toHaveCSS('border-radius', '999px');
});

test('seller message label is centered inside its pill', async ({ page }) => {
  await openProduct(page);

  const messageButton = page.locator('#productContactBtn');
  await expect(messageButton).toHaveCSS('display', 'flex');
  await expect(messageButton).toHaveCSS('align-items', 'center');
  await expect(messageButton).toHaveCSS('justify-content', 'center');
  await expect(messageButton).toHaveCSS('text-align', 'center');
});

test('seller presentation never leaks the previous shop into a sellerless product', async ({ page }) => {
  await openProduct(page);
  await expect(page.locator('#productSellerStoreBtn')).toContainText('DZ Test Shop');

  await page.evaluate((product) => window.openProductDetail(product), PRODUCT_WITHOUT_SELLER);

  await expect(page.locator('#productSellerActions')).toBeHidden();
  await expect(page.locator('#productSellerStoreBtn')).not.toContainText('DZ Test Shop');
});

test('marketplace remains the buyer shop navigation behavior authority', () => {
  const marketplaceSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/marketplace-app.js'), 'utf8');
  const presenterSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/dz-buyer-product.js'), 'utf8');

  expect(marketplaceSource).toContain('function openSellerLink(type)');
  expect(marketplaceSource).toContain("type === 'shop'");
  expect(presenterSource).toContain("window.openSellerLink('shop')");
  expect(presenterSource).not.toContain('window._shopSlug =');
  expect(presenterSource).not.toContain('loadCatalog(');
});

test('PDP semantic low-stock styling stays separate from primary Telegram blue', () => {
  const css = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/dz-buyer-product.css'), 'utf8');

  expect(css).toContain('--dz-telegram-blue');
  expect(css).toContain('.product-stock.low-stock');
  expect(css).not.toMatch(/\.product-stock\.low-stock[\s\S]{0,220}background:\s*var\(--dz-telegram-blue/);
});

test('selected color uses one clean thin Telegram-blue ring on the swatch', async ({ page }) => {
  const css = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/dz-buyer-product.css'), 'utf8');

  expect(css).toMatch(/\.dz-product-color-option\.active\s*\{[\s\S]{0,180}box-shadow:\s*none/);
  expect(css).toMatch(/\.dz-product-color-option\.active\s+\.dz-product-color-swatch\s*\{[\s\S]{0,180}box-shadow:\s*0 0 0 2px var\(--dz-telegram-blue\)/);

  await openProduct(page);
  await page.locator('#productSizes [data-variant-size="M"]').click();
  const color = page.locator('#productColors [data-variant-color="Чёрный"]');
  await color.click();
  await expect(color).toHaveClass(/active/);
  await expect(color.locator('.dz-product-color-swatch')).toHaveCSS(
    'box-shadow',
    'rgb(0, 122, 255) 0px 0px 0px 2px'
  );
});

test('PDP info rows suppress the native iOS tap highlight', () => {
  const css = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/dz-buyer-product.css'), 'utf8');

  expect(css).toMatch(/\.dz-product-info-row\s*\{[\s\S]{0,520}-webkit-tap-highlight-color:\s*transparent/);
});
