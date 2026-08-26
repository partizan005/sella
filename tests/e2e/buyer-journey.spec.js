const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  MOCK_INIT_DATA,
  prepareDzPage,
} = require('./telegram-fixture');

async function openDzBuyerJourney(page) {
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.classList.contains('nevo-telegram-only-session')
  ))).toBe(true);
  await expect(page.locator('#homePicks .home-pick-card')).toHaveCount(1);
}

test.describe('DZ buyer journey', () => {
  test('catalog -> exact variant -> cart -> checkout -> successful mocked order', async ({ page }) => {
    const network = await prepareDzPage(page, {
      colorScheme: 'dark',
      catalog: [BUYER_PRODUCT],
      variants: BUYER_VARIANTS,
    });

    await openDzBuyerJourney(page);

    const homeCard = page.locator('#homePicks .home-pick-card').first();
    await expect(homeCard).toContainText(BUYER_PRODUCT.name);
    await expect(homeCard).toContainText('9 900');
    await homeCard.click();

    await expect(page.locator('#productPage')).toBeVisible();
    await expect(page.locator('#productName')).toHaveText(BUYER_PRODUCT.name);
    await expect(page.locator('#productAddBtn')).toHaveText('В корзину');

    const sizeM = page.locator('#productSizes [data-variant-size="M"]');
    const black = page.locator('#productColors [data-variant-color="Чёрный"]');
    await expect(sizeM).toBeEnabled();
    await sizeM.click();
    await expect(black).toBeEnabled();
    await black.click();

    await expect(sizeM).toHaveClass(/active/);
    await expect(black).toHaveClass(/active/);
    await page.locator('#productAddBtn').click();

    await expect(page.locator('#cartBadge')).toHaveText('1');
    await expect(page.locator('#cart-toast')).toBeVisible();
    await page.locator('#cart-toast-btn').click();

    await expect(page.locator('#cartPage')).toBeVisible();
    await expect(page.locator('#cartItems .cart-item')).toHaveCount(1);
    await expect(page.locator('.cart-item-name')).toHaveText(BUYER_PRODUCT.name);
    await expect(page.locator('.cart-variant-row')).toContainText('M');
    await expect(page.locator('.cart-variant-row')).toContainText('Чёрный');
    await expect(page.locator('#cartTotalPrice')).toContainText('9 900');

    await page.locator('#openOrderBtn').click();

    await expect(page.locator('#orderPage')).toBeVisible();
    await expect(page.locator('#pickupShopsList')).toContainText('DZ Test Shop');
    await expect(page.locator('#pickupShopsList')).toContainText('ул. Тестовая, 1');
    await expect(page.locator('.order-submit')).toBeEnabled();

    await page.locator('#orderName').fill('DZ E2E Buyer');
    await page.locator('#orderPhone').fill('89991234567');
    await page.locator('#orderPayment').selectOption('ask_seller');

    const orderRequestPromise = page.waitForRequest((request) => (
      request.method() === 'POST'
      && new URL(request.url()).pathname === '/send-order'
    ));

    await page.locator('.order-submit').click();
    const orderRequest = await orderRequestPromise;
    const body = orderRequest.postDataJSON();

    expect(body.init_data).toBe(MOCK_INIT_DATA);
    expect(body.checkout_id).toMatch(/^[0-9a-f-]{36}$/i);
    expect(body.buyer_name).toBe('DZ E2E Buyer');
    expect(body.buyer_phone).toBe('+79991234567');
    expect(body.delivery_method).toBe('pickup');
    expect(body.payment_method).toBe('ask_seller');
    expect(body.items).toEqual([
      {
        id: BUYER_PRODUCT.id,
        qty: 1,
        size: 'M',
        color: 'Чёрный',
      },
    ]);

    const successPage = page.locator('#orderSuccessPage');
    await expect(successPage).toBeVisible();
    await expect(successPage).toHaveAttribute('aria-hidden', 'false');
    expect(await successPage.getAttribute('hidden')).toBeNull();
    await expect(page.locator('#orderSuccessPage .os-title')).toHaveText('Заказ оформлен');
    await expect(page.locator('#osShopsList')).toContainText('DZ Test Shop');
    await expect(page.locator('#osTotal')).toContainText('9 900');
    await expect(page.locator('#cartBadge')).toBeHidden();

    const interceptedSendOrder = network.requests.find((request) => (
      request.origin === 'api' && request.pathname === '/send-order'
    ));
    expect(interceptedSendOrder).toBeTruthy();
    expect(interceptedSendOrder.method).toBe('POST');
  });
});
