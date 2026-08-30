const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  prepareDzPage,
} = require('./telegram-fixture');

const TELEGRAM_BLUE_RGB = 'rgb(42, 171, 238)';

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

async function openProduct(page, colorScheme) {
  await prepareDzPage(page, {
    colorScheme,
    catalog: [PRODUCT_WITH_FOUR_COLORS],
    variants: FOUR_COLOR_VARIANTS,
  });

  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#homePicks .home-pick-card')).toHaveCount(1);
  await page.locator('#homePicks .home-pick-card').first().click();
  await expect(page.locator('#productPage')).toBeVisible();
}

for (const colorScheme of ['dark', 'light']) {
  test(`Telegram-native product page contract in ${colorScheme} theme`, async ({ page }) => {
    await openProduct(page, colorScheme);

    const colorButtons = page.locator('#productColors [data-variant-color]');
    await expect(colorButtons).toHaveCount(4);
    await expect(page.locator('#productColors .dz-product-color-swatch')).toHaveCount(4);

    const layout = await page.locator('#productColors').evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        flexWrap: style.flexWrap,
        overflowX: style.overflowX,
      };
    });
    expect(layout.flexWrap).toBe('nowrap');
    expect(['auto', 'scroll']).toContain(layout.overflowX);

    const sizeStyle = await page.locator('#productSizes .size-btn').first().evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        radius: style.borderRadius,
        borderWidth: style.borderTopWidth,
      };
    });
    expect(sizeStyle.radius).toBe('999px');
    expect(sizeStyle.borderWidth).toBe('0px');

    const buyStyle = await page.locator('#productBuyNowBtn').evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        radius: style.borderRadius,
        background: style.backgroundColor,
        borderWidth: style.borderTopWidth,
        fontSize: parseFloat(style.fontSize),
      };
    });
    expect(buyStyle.radius).toBe('999px');
    expect(buyStyle.background).toBe(TELEGRAM_BLUE_RGB);
    expect(buyStyle.borderWidth).toBe('0px');
    expect(buyStyle.fontSize).toBeGreaterThanOrEqual(14);

    const cartStyle = await page.locator('#productAddBtn').evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        radius: style.borderRadius,
        borderWidth: style.borderTopWidth,
      };
    });
    expect(cartStyle.radius).toBe('999px');
    expect(cartStyle.borderWidth).toBe('0px');

    await expect(page.locator('#productInfoTabs .dz-product-info-icon')).toHaveCount(3);
    await expect(page.locator('#productInfoTabDetails')).toContainText('О товаре');
    await expect(page.locator('#productInfoTabDelivery')).toContainText('Доставка');
    await expect(page.locator('#productInfoTabReturns')).toContainText('Возврат и обмен');
  });
}