const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
} = require('./telegram-fixture');

async function openProduct(page, product = BUYER_PRODUCT) {
  await prepareDzPage(page, {
    colorScheme: 'light',
    catalog: [product],
    variants: BUYER_VARIANTS,
  });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#homePicks .home-pick-card')).toHaveCount(1);
  await page.locator('#homePicks .home-pick-card').first().click();
  await expect(page.locator('#productPage')).toBeVisible();
}

async function selectVariantAndOpenCart(page) {
  await openProduct(page);
  await page.locator('#productSizes [data-variant-size="M"]').click();
  await page.locator('#productColors [data-variant-color="Чёрный"]').click();
  await page.locator('#productAddBtn').click();
  await expect(page.locator('#cartBadge')).toHaveText('1');
  await page.locator('#cart-toast-btn').click();
  await expect(page.locator('#cartPage')).toBeVisible();
}

async function openCheckout(page) {
  await selectVariantAndOpenCart(page);
  await page.locator('#openOrderBtn').click();
  await expect(page.locator('#orderPage')).toBeVisible();
}

test.describe('DZ buyer trust and conversion', () => {
  test('shows the selected color name without changing variant authority', async ({ page }) => {
    await openProduct(page);

    const title = page.locator('#colorsTitle');
    await expect(title).toHaveText('Цвет');

    await page.locator('#productSizes [data-variant-size="M"]').click();
    await page.locator('#productColors [data-variant-color="Чёрный"]').click();
    await expect(title).toHaveText('Цвет · Чёрный');
  });

  test('surfaces seller-supported pickup and return trust before description', async ({ page }) => {
    await openProduct(page);

    const preview = page.locator('#productTrustPreview');
    await expect(preview).toBeVisible();
    await expect(preview).toContainText('Получение');
    await expect(preview).toContainText('Махачкала');
    await expect(preview).toContainText('Возврат и обмен');
    await expect(preview).toContainText('Тестовый возврат без реальных операций.');

    const order = await page.evaluate(() => {
      const options = document.getElementById('productOptions');
      const previewNode = document.getElementById('productTrustPreview');
      const description = document.getElementById('productDescription');
      return {
        optionsBeforePreview: Boolean(options && previewNode && (options.compareDocumentPosition(previewNode) & Node.DOCUMENT_POSITION_FOLLOWING)),
        previewBeforeDescription: Boolean(previewNode && description && (previewNode.compareDocumentPosition(description) & Node.DOCUMENT_POSITION_FOLLOWING)),
      };
    });
    expect(order.optionsBeforePreview).toBe(true);
    expect(order.previewBeforeDescription).toBe(true);
  });

  test('uses seller delivery info when pickup is unavailable instead of inventing fulfillment facts', async ({ page }) => {
    const product = {
      ...BUYER_PRODUCT,
      sellers: {
        ...BUYER_PRODUCT.sellers,
        pickup_city: '',
        pickup_address: '',
        delivery_info: 'Доставка по городу после подтверждения продавцом.',
      },
    };
    await openProduct(page, product);

    const delivery = page.locator('[data-dz-trust-target="delivery"]');
    await expect(delivery).toBeVisible();
    await expect(delivery).toContainText('Получение');
    await expect(delivery).toContainText('Доставка · Доставка по городу после подтверждения продавцом.');
  });

  test('trust preview opens the existing authoritative delivery and return panels', async ({ page }) => {
    await openProduct(page);

    await page.locator('[data-dz-trust-target="delivery"]').click();
    await expect(page.locator('#productInfoTabDelivery')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('#productInfoPanelDelivery')).toBeVisible();

    await page.locator('[data-dz-trust-target="returns"]').click();
    await expect(page.locator('#productInfoTabReturns')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('#productInfoPanelReturns')).toBeVisible();
  });

  test('removes the duplicate per-shop savings strip but keeps overall savings', async ({ page }) => {
    await selectVariantAndOpenCart(page);

    await expect(page.locator('.cart-shop-saving')).toBeHidden();
    await expect(page.locator('#cartTotalSavingRow')).toBeVisible();
    await expect(page.locator('#cartTotalSaving')).toContainText('2 000');
  });

  test('explains ask-seller payment next to the selector and gives checkout fields a visible focus state', async ({ page }) => {
    await openCheckout(page);

    const paymentRow = page.locator('#orderPayment').locator('..');
    const hint = page.locator('#checkoutPaymentHint');
    await expect(hint).toBeVisible();
    await expect(hint).toContainText('продавец сообщит после оформления');
    await expect(paymentRow.locator('xpath=following-sibling::*[1]')).toHaveAttribute('id', 'checkoutPaymentHint');

    await page.locator('#orderPayment').selectOption('on_delivery');
    await expect(hint).toBeHidden();
    await page.locator('#orderPayment').selectOption('ask_seller');
    await expect(hint).toBeVisible();

    const row = page.locator('#orderName').locator('..');
    const before = await row.evaluate((node) => getComputedStyle(node).boxShadow);
    await page.locator('#orderName').focus();
    const after = await row.evaluate((node) => getComputedStyle(node).boxShadow);
    expect(after).not.toBe(before);
    expect(after).not.toBe('none');
  });
});
