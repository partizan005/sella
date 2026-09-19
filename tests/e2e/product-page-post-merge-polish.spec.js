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

test('seller storefront and secondary question action are explicit and independent', async ({ page }) => {
  await openProduct(page);

  const storeButton = page.locator('#productSellerStoreBtn');
  const messageButton = page.locator('#productContactBtn');

  await expect(storeButton).toBeVisible();
  await expect(storeButton).toContainText('DZ Test Shop');
  await expect(storeButton).toContainText('Магазин на DZ');
  await expect(messageButton).toBeVisible();
  await expect(messageButton).toContainText('Вопрос продавцу');
  await expect(messageButton).toContainText('Уточнить детали товара');

  await messageButton.click();
  const telegramCalls = await page.evaluate(() => window.__DZ_E2E__.calls.slice());
  expect(telegramCalls.some((call) => call.includes('openTelegramLink:') && call.includes('contact_900000099'))).toBe(true);

  await page.locator('#productSizes [data-variant-size="M"]').click();
  await page.locator('#productColors [data-variant-color="Чёрный"]').click();

  await page.waitForFunction(() => (
    window.DZ_STORES_ROUTING
    && typeof window.DZ_STORES_ROUTING.openStorefront === 'function'
  ));
  await page.evaluate(() => {
    window.__DZ_STOREFRONT_REFRESH_TEST__ = 0;
    window.loadStoreCatalogSnapshot = () => {
      window.__DZ_STOREFRONT_REFRESH_TEST__ += 1;
      return new Promise(() => {});
    };
  });
  await storeButton.click();
  await expect(page.locator('#storefrontPage')).toBeVisible({ timeout: 700 });
  await expect.poll(() => page.evaluate(() => window.__DZ_STOREFRONT_REFRESH_TEST__)).toBe(1);
  await expect.poll(() => page.evaluate(() => window._shopSlug || '')).toBe('dz-test-shop');
  await expect.poll(() => page.evaluate(() => window.DZ_STORES_ROUTING.state().storefrontOrigin)).toBe('pdp');
  await expect(page.locator('#storefrontPage')).toBeVisible();
  await expect(page.locator('#storefrontPage')).toContainText('DZ Test Shop');

  await page.evaluate(() => window.__DZ_E2E__.pressBack());
  await expect(page.locator('#productPage')).toBeVisible();
  await expect(page.locator('#productName')).toHaveText(CONTACTABLE_PRODUCT.name);
  await expect(page.locator('#productSizes [data-variant-size="M"]')).toHaveClass(/active/);
  await expect(page.locator('#productColors [data-variant-color="Чёрный"]')).toHaveClass(/active/);
  await expect.poll(() => page.evaluate(() => window.DZ_STORES_ROUTING.state().storefrontOrigin)).toBe('');
  await expect.poll(() => page.evaluate(() => window.DZ_STORES_ROUTING.state().hasPdpReturnProduct)).toBe(false);
});

test('storefront owns the primary full-width seller row and contact sits below product info', async ({ page }) => {
  await openProduct(page);

  const storeButton = page.locator('#productSellerStoreBtn');
  const messageButton = page.locator('#productContactBtn');
  const info = page.locator('#productInfoTabs');
  const storeBox = await storeButton.boundingBox();
  const messageBox = await messageButton.boundingBox();
  const infoBox = await info.boundingBox();

  expect(storeBox).not.toBeNull();
  expect(messageBox).not.toBeNull();
  expect(infoBox).not.toBeNull();
  expect(storeBox.height).toBeGreaterThanOrEqual(62);
  expect(messageBox.height).toBeGreaterThanOrEqual(62);
  expect(Math.abs(storeBox.width - messageBox.width)).toBeLessThanOrEqual(2);
  expect(messageBox.y).toBeGreaterThan(infoBox.y + infoBox.height - 1);
  await expect(messageButton).toHaveCSS('border-radius', '20px');
});

test('seller question row keeps Telegram-native secondary hierarchy', async ({ page }) => {
  await openProduct(page);

  const messageButton = page.locator('#productContactBtn');
  await expect(messageButton).toHaveCSS('display', 'flex');
  await expect(messageButton).toHaveCSS('align-items', 'center');
  await expect(messageButton).toHaveCSS('text-align', 'left');
  await expect(messageButton.locator('.dz-product-seller-question-copy strong')).toHaveText('Вопрос продавцу');
  await expect(messageButton.locator('.dz-product-seller-question-copy small')).toHaveText('Уточнить детали товара');
});

test('seller presentation never leaks the previous shop into a sellerless product', async ({ page }) => {
  await openProduct(page);
  await expect(page.locator('#productSellerStoreBtn')).toContainText('DZ Test Shop');

  await page.evaluate((product) => window.openProductDetail(product), PRODUCT_WITHOUT_SELLER);

  await expect(page.locator('#productSellerActions')).toBeHidden();
  await expect(page.locator('#productSellerStoreBtn')).not.toContainText('DZ Test Shop');
});

test('canonical stores routing owns PDP storefront navigation', () => {
  const presenterSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/dz-buyer-product.js'), 'utf8');
  const routingSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/dz-stores-routing.js'), 'utf8');

  expect(presenterSource).toContain('window.DZ_STORES_ROUTING');
  expect(presenterSource).toContain("origin: 'pdp'");
  expect(presenterSource).toContain('returnProduct: product');
  expect(presenterSource).not.toContain("window.openSellerLink('shop')");
  expect(presenterSource).not.toContain('window._shopSlug =');
  expect(presenterSource).not.toContain('loadCatalog(');

  expect(routingSource).toContain("requestedOrigin === 'pdp'");
  expect(routingSource).toContain('restorePdpOrigin');
  expect(routingSource).toContain('storefrontReturnProduct');
});

test('storefront instant-open path uses cached catalog plus side-effect-free refresh', () => {
  const appSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/marketplace-app.js'), 'utf8');
  const routingSource = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/dz-stores-routing.js'), 'utf8');
  const openStart = routingSource.indexOf('async function openStorefront');
  const openEnd = routingSource.indexOf('async function returnFromStorefront', openStart);
  const openSource = routingSource.slice(openStart, openEnd);

  expect(appSource).toContain('async function loadStoreCatalogSnapshot(shopSlug)');
  expect(appSource).toContain('normalizePublicCatalogPayload');
  expect(routingSource).toContain('cachedStorefrontProducts');
  expect(routingSource).toContain('refreshStorefrontSnapshot');
  expect(openSource).toContain('storefront.open(store, cachedProducts');
  expect(openSource).not.toContain('await Promise.resolve(rootRef.loadCatalog');
});

test('storefront grid reserves equal commercial slots and promo stays sale-tinted', () => {
  const runtime = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/dz-storefront-v2.js'), 'utf8');
  const css = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/dz-storefront-v2.css'), 'utf8');

  expect(runtime).toContain("dz-storefront-v2-price-meta' + (model.discount ? '' : ' is-empty')");
  expect(runtime).toContain("dz-storefront-v2-product-rating' + (model.showRating ? '' : ' is-empty')");
  expect(css).toMatch(/\.dz-storefront-v2-product-flow\s*\{[\s\S]{0,220}align-items:\s*stretch/);
  expect(css).toMatch(/\.dz-storefront-v2-product-card\s*\{[\s\S]{0,260}height:\s*100%[\s\S]{0,260}display:\s*flex/);
  expect(css).toContain('--dz-storefront-sale-soft');
  expect(css).toMatch(/\.dz-storefront-v2-promo\s*\{[\s\S]{0,520}background:\s*var\(--dz-storefront-sale-soft\)/);
});

test('storefront product media matches canonical PLP height and stays full-bleed', () => {
  const storefrontCss = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/dz-storefront-v2.css'), 'utf8');
  const catalogCss = fs.readFileSync(path.resolve(__dirname, '../../webapp/css/nevo-native-catalog-product.css'), 'utf8');

  expect(catalogCss).toMatch(/\.nv-catalog-media\s*\{[\s\S]{0,320}aspect-ratio:\s*3\s*\/\s*4/);
  expect(storefrontCss).toMatch(/\.dz-storefront-v2-product-media\s*\{[\s\S]{0,420}position:\s*relative[\s\S]{0,420}aspect-ratio:\s*3\s*\/\s*4/);
  expect(storefrontCss).toMatch(/\.dz-storefront-v2-product-media\s*>\s*img\s*\{[\s\S]{0,420}position:\s*absolute[\s\S]{0,420}inset:\s*0[\s\S]{0,420}width:\s*100%[\s\S]{0,420}height:\s*100%[\s\S]{0,420}object-fit:\s*cover/);
  expect(storefrontCss).toMatch(/\.dz-storefront-v2-product-media \.dz-storefront-v2-favorite\s*\{[\s\S]{0,220}position:\s*absolute[\s\S]{0,220}top:\s*6px[\s\S]{0,220}right:\s*6px/);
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
