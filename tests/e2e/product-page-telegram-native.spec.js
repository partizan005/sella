const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  prepareDzPage,
} = require('./telegram-fixture');

const DZ_TELEGRAM_BLUE_RGB = 'rgb(42, 171, 238)';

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

    await expect(page.locator('#productPage')).toHaveAttribute('data-dz-telegram-product-page', 'PDP.2');

    const colorButtons = page.locator('#productColors [data-variant-color]');
    await expect(colorButtons).toHaveCount(4);
    await expect(page.locator('#productColors .dz-product-color-swatch')).toHaveCount(4);

    const layout = await page.locator('#productColors').evaluate((element) => {
      const style = getComputedStyle(element);
      return { flexWrap: style.flexWrap, overflowX: style.overflowX };
    });
    expect(layout.flexWrap).toBe('nowrap');
    expect(['auto', 'scroll']).toContain(layout.overflowX);

    const sizeButton = page.locator('#productSizes .size-btn').first();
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

    const shopMeta = page.locator('#productShopName');
    await expect(shopMeta).toBeHidden();
    await expect(page.locator('#productContactBtn')).toContainText('Написать продавцу');

    const optionsBox = await page.locator('#productOptions').boundingBox();
    const descriptionBox = await page.locator('#productDescription').boundingBox();
    expect(optionsBox).not.toBeNull();
    expect(descriptionBox).not.toBeNull();
    expect(optionsBox.y).toBeLessThan(descriptionBox.y);

    const hero = page.locator('#productImg');
    const heroStyle = await hero.evaluate((element) => {
      const style = getComputedStyle(element);
      return {
        height: element.getBoundingClientRect().height,
        minHeight: style.minHeight,
      };
    });
    expect(heroStyle.height).toBeLessThanOrEqual(520);
    expect(heroStyle.minHeight).toBe('0px');

    const activeInfoBackground = await page.locator('#productInfoTabDetails').evaluate(
      (element) => getComputedStyle(element).backgroundColor,
    );
    expect(activeInfoBackground).toBe('rgba(0, 0, 0, 0)');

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
    expect(buyStyle.background).toBe(DZ_TELEGRAM_BLUE_RGB);
    expect(buyStyle.borderWidth).toBe('0px');
    expect(buyStyle.fontSize).toBeGreaterThanOrEqual(14);

    await expect(page.locator('#productInfoTabs .dz-product-info-icon')).toHaveCount(3);
  });
}