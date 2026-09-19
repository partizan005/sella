const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');
const {
  BUYER_PRODUCT,
  prepareDzPage,
  waitForDzBuyerReady,
  openBuyerProductDirect,
} = require('./telegram-fixture');

const PRODUCT_WITH_FOUR_COLORS = Object.freeze({
  ...BUYER_PRODUCT,
  colors: 'Чёрный,Белый,Коричневый,Синий',
});

const FOUR_COLOR_VARIANTS = Object.freeze([
  { id: 'tg-ui-m-black', product_id: BUYER_PRODUCT.id, size: 'M', color: 'Чёрный', stock: 3 },
  { id: 'tg-ui-m-white', product_id: BUYER_PRODUCT.id, size: 'M', color: 'Белый', stock: 2 },
  { id: 'tg-ui-m-brown', product_id: BUYER_PRODUCT.id, size: 'M', color: 'Коричневый', stock: 2 },
  { id: 'tg-ui-m-blue', product_id: BUYER_PRODUCT.id, size: 'M', color: 'Синий', stock: 2 },
]);

const MIXED_ASPECT_PRODUCT = Object.freeze({
  ...PRODUCT_WITH_FOUR_COLORS,
  photos: [
    'https://dz-e2e.invalid/landscape.svg',
    'https://dz-e2e.invalid/portrait.svg',
  ],
});

async function openProduct(page, colorScheme, product = PRODUCT_WITH_FOUR_COLORS) {
  await prepareDzPage(page, {
    colorScheme,
    catalog: [product],
    variants: FOUR_COLOR_VARIANTS,
  });

  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await waitForDzBuyerReady(page);
  const activeNavColor = await page.locator('#bottomNav .nevo-ref-tabbar-item.active').evaluate((element) => getComputedStyle(element).color);
  await openBuyerProductDirect(page, product.id);
  return { activeNavColor };
}

async function installMixedAspectMedia(page) {
  await page.route('https://dz-e2e.invalid/**', async (route) => {
    const portrait = route.request().url().includes('portrait');
    const width = portrait ? 900 : 1200;
    const height = portrait ? 1200 : 600;
    await route.fulfill({
      status: 200,
      contentType: 'image/svg+xml; charset=utf-8',
      body: `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="100%" height="100%" fill="#111"/></svg>`,
    });
  });
}

async function waitForProductImages(page) {
  await page.locator('#productImg img').evaluateAll((images) => Promise.all(images.map((image) => {
    if (image.complete && image.naturalWidth > 0) return Promise.resolve();
    return new Promise((resolve, reject) => {
      image.addEventListener('load', resolve, { once: true });
      image.addEventListener('error', reject, { once: true });
    });
  })));
}

test('marketplace source owns clean DZ PDP variant DOM', async () => {
  const source = fs.readFileSync(path.resolve(__dirname, '../../webapp/js/marketplace-app.js'), 'utf8');
  const start = source.indexOf('function openProductDetail(product)');
  const end = source.indexOf('\nlet _currentReviewProduct', start);
  expect(start).toBeGreaterThanOrEqual(0);
  expect(end).toBeGreaterThan(start);
  const renderSource = source.slice(start, end);

  expect(renderSource).not.toContain('size-stock-sup');
  expect(renderSource).not.toContain('productShopName');
  expect(renderSource).not.toContain("button.className = `size-btn");
  expect(renderSource).toContain("button.className = `dz-product-size-option${isOut ? ' sold-out' : ''}`");
  expect(renderSource).toContain("button.className = `dz-product-color-option${isOut ? ' sold-out' : ''}`");
  expect(renderSource).toContain("swatch.className = 'dz-product-color-swatch'");
  expect(renderSource).toContain("new CustomEvent('dz:buyer-product-opened'");
  expect(renderSource).not.toContain('Доступно:');
  expect(renderSource).not.toContain('В наличии');
  expect(renderSource).not.toContain('Осталось мало');
  expect(renderSource).not.toContain('Последний размер');
});

test('canonical PDP markup has no standalone stock badge', async () => {
  const source = fs.readFileSync(path.resolve(__dirname, '../../webapp/index.html'), 'utf8');
  expect(source).not.toContain('id="productStock"');
});

test('canonical markup owns commercial PDP order', async () => {
  const source = fs.readFileSync(path.resolve(__dirname, '../../webapp/index.html'), 'utf8');
  expect(source).not.toContain('id="productShopName"');
  const optionsAt = source.indexOf('id="productOptions"');
  const descriptionAt = source.indexOf('id="productDescription"');
  const infoAt = source.indexOf('id="productInfoTabs"');
  const contactAt = source.indexOf('id="productContactBtn"');
  expect(optionsAt).toBeGreaterThanOrEqual(0);
  expect(descriptionAt).toBeGreaterThan(optionsAt);
  expect(infoAt).toBeGreaterThan(descriptionAt);
  expect(contactAt).toBeGreaterThan(infoAt);
});

test('PDP hero follows the active mixed-aspect photo', async ({ page }) => {
  await installMixedAspectMedia(page);
  await openProduct(page, 'light', MIXED_ASPECT_PRODUCT);
  await waitForProductImages(page);

  const heroRatio = async () => page.locator('#productImg').evaluate((element) => {
    const rect = element.getBoundingClientRect();
    return rect.height / rect.width;
  });

  await expect.poll(heroRatio).toBeLessThan(0.65);
  await page.locator('.photo-dot').nth(1).click();
  await expect.poll(heroRatio).toBeGreaterThan(1.2);
  await expect.poll(heroRatio).toBeLessThan(1.4);
});

test('inactive PDP size control is compact and visibly distinct in light theme', async ({ page }) => {
  await openProduct(page, 'light');
  const sizeButton = page.locator('#productSizes .dz-product-size-option').first();
  const style = await sizeButton.evaluate((element) => {
    const buttonStyle = getComputedStyle(element);
    const pageStyle = getComputedStyle(document.getElementById('productPage'));
    return {
      height: element.getBoundingClientRect().height,
      background: buttonStyle.backgroundColor,
      pageBackground: pageStyle.backgroundColor,
    };
  });

  expect(style.height).toBeLessThanOrEqual(44);
  expect(style.background).not.toBe(style.pageBackground);
});

for (const colorScheme of ['dark', 'light']) {
  test(`canonical DZ product owner in ${colorScheme} theme`, async ({ page }) => {
    const { activeNavColor } = await openProduct(page, colorScheme);

    await expect(page.locator('#productPage')).toHaveAttribute('data-dz-product-owner', 'dz-buyer-product');
    await expect(page.locator('#productPage')).not.toHaveAttribute('data-dz-telegram-product-page', /.+/);
    await expect(page.locator('#productOptions .size-btn')).toHaveCount(0);

    const sizeButton = page.locator('#productSizes .dz-product-size-option').first();
    await expect(sizeButton).toBeVisible();
    await expect(sizeButton.locator('.size-stock-sup')).toHaveCount(0);
    await expect(sizeButton).not.toHaveAttribute('title', /.+/);
    const sizeStyle = await sizeButton.evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        radius: style.borderRadius,
        borderWidth: style.borderTopWidth,
        width: element.getBoundingClientRect().width,
        text: element.textContent.trim(),
      };
    });
    expect(sizeStyle.radius).toBe('999px');
    expect(sizeStyle.borderWidth).toBe('0px');
    expect(sizeStyle.width).toBeLessThanOrEqual(96);
    expect(sizeStyle.text).toBe('M');

    const colorButtons = page.locator('#productColors .dz-product-color-option');
    await expect(colorButtons).toHaveCount(4);
    await expect(page.locator('#productColors .dz-product-color-swatch')).toHaveCount(4);

    const layout = await page.locator('#productColors').evaluate((element) => {
      const style = getComputedStyle(element);
      return { flexWrap: style.flexWrap, overflowX: style.overflowX };
    });
    expect(layout.flexWrap).toBe('nowrap');
    expect(['auto', 'scroll']).toContain(layout.overflowX);

    const swatchStyle = await colorButtons.first().evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        width: element.getBoundingClientRect().width,
        height: element.getBoundingClientRect().height,
        radius: style.borderRadius,
        background: style.backgroundColor,
      };
    });
    expect(swatchStyle.width).toBeLessThanOrEqual(56);
    expect(swatchStyle.height).toBeLessThanOrEqual(56);
    expect(swatchStyle.radius).toBe('999px');
    expect(swatchStyle.background).toBe('rgba(0, 0, 0, 0)');

    await expect(page.locator('#productShopName')).toHaveCount(0);
    await expect(page.locator('#productSellerStoreBtn')).toBeVisible();
    await expect(page.locator('#productSellerStoreBtn')).toContainText('Магазин на DZ');
    await expect(page.locator('#productContactBtn')).toContainText('Вопрос продавцу');

    const optionsBox = await page.locator('#productOptions').boundingBox();
    const descriptionBox = await page.locator('#productDescription').boundingBox();
    const trustBox = await page.locator('#productTrustPreview').boundingBox();
    const infoBox = await page.locator('#productInfoTabs').boundingBox();
    const contactBox = await page.locator('#productContactBtn').boundingBox();
    expect(optionsBox).not.toBeNull();
    expect(descriptionBox).not.toBeNull();
    expect(trustBox).not.toBeNull();
    expect(infoBox).not.toBeNull();
    expect(contactBox).not.toBeNull();
    expect(optionsBox.y).toBeLessThan(descriptionBox.y);
    expect(descriptionBox.y).toBeLessThan(trustBox.y);
    expect(trustBox.y).toBeLessThan(infoBox.y);
    expect(infoBox.y).toBeLessThan(contactBox.y);

    const buyColor = await page.locator('#productBuyNowBtn').evaluate((element) => getComputedStyle(element).backgroundColor);
    expect(activeNavColor).not.toBe('');
    expect(buyColor).toBe(activeNavColor);

    const buyStyle = await page.locator('#productBuyNowBtn').evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        radius: style.borderRadius,
        borderWidth: style.borderTopWidth,
        fontSize: parseFloat(style.fontSize),
      };
    });
    expect(buyStyle.radius).toBe('999px');
    expect(buyStyle.borderWidth).toBe('0px');
    expect(buyStyle.fontSize).toBeGreaterThanOrEqual(14);

    await expect(page.locator('#productInfoTabs .dz-product-info-icon')).toHaveCount(3);
    await expect(page.locator('#productInfoTabDetails')).toContainText('О товаре');
    await expect(page.locator('#productInfoTabDelivery')).toContainText('Доставка');
    await expect(page.locator('#productInfoTabReturns')).toContainText('Возврат и обмен');
  });
}
