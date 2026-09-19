const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  MOCK_INIT_DATA,
  prepareDzPage,
} = require('./telegram-fixture');

async function openDzBuyerJourney(page, options = {}) {
  const expectHomeProduct = options.expectHomeProduct !== false;
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.classList.contains('nevo-telegram-only-session')
  ))).toBe(true);
  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.classList.contains('nevo-runtime-ready')
  ))).toBe(true);
  await expect(page.locator('#nevoBootSplash')).toHaveCount(0);
  await expect(page.locator('#dzHomeV2')).toBeVisible();
  if (expectHomeProduct) {
    await expect(page.locator('#dzHomeV2 .dz-home-primary .dz-home-product-card')).toHaveCount(1);
  }
}

async function openBuyerProduct(page) {
  await openDzBuyerJourney(page);

  const homeCard = page.locator('#dzHomeV2 .dz-home-primary .dz-home-product-card').first();
  await expect(homeCard).toContainText(BUYER_PRODUCT.name);
  await expect(homeCard).toContainText('9 900');
  await homeCard.click();

  await expect(page.locator('#productPage')).toBeVisible();
  await expect(page.locator('#productName')).toHaveText(BUYER_PRODUCT.name);
}

async function openOutOfStockBuyerProduct(page) {
  await openDzBuyerJourney(page, { expectHomeProduct: false });
  await expect(page.locator('#dzHomeV2 .dz-home-primary .dz-home-product-card')).toHaveCount(0);
  await page.evaluate((productId) => {
    if (typeof window.openProductDirect !== 'function') {
      throw new Error('canonical direct product opener unavailable');
    }
    window.openProductDirect(productId);
  }, BUYER_PRODUCT.id);

  await expect(page.locator('#productPage')).toBeVisible();
  await expect(page.locator('#productName')).toHaveText(BUYER_PRODUCT.name);
}

async function selectBuyerVariant(
  page,
  size = 'M',
  color = '\u0427\u0451\u0440\u043d\u044b\u0439',
) {
  const sizeButton = page.locator(
    `#productSizes [data-variant-size="${size}"]`,
  );
  const colorButton = page.locator(
    `#productColors [data-variant-color="${color}"]`,
  );

  await expect(sizeButton).toBeEnabled();
  await sizeButton.click();
  await expect(colorButton).toBeEnabled();
  await colorButton.click();

  await expect(sizeButton).toHaveClass(/active/);
  await expect(colorButton).toHaveClass(/active/);
}

async function addBuyerVariantToCart(page) {
  await openBuyerProduct(page);
  await selectBuyerVariant(page);

  await expect(page.locator('#productAddBtn')).toHaveText(
    '\u0412 \u043a\u043e\u0440\u0437\u0438\u043d\u0443',
  );
  await page.locator('#productAddBtn').click();

  await expect(page.locator('#cartBadge')).toHaveText('1');
  await expect(page.locator('#cart-toast')).toBeVisible();
}

async function openBuyerCheckout(page) {
  await addBuyerVariantToCart(page);
  await page.locator('#cart-toast-btn').click();

  await expect(page.locator('#cartPage')).toBeVisible();
  await expect(page.locator('#cartItems .cart-item')).toHaveCount(1);
  await expect(page.locator('.cart-item-name')).toHaveText(BUYER_PRODUCT.name);
  await expect(page.locator('.cart-variant-row')).toContainText('M');
  await expect(page.locator('.cart-variant-row')).toContainText(
    '\u0427\u0451\u0440\u043d\u044b\u0439',
  );
  await expect(page.locator('#cartTotalPrice')).toContainText('9 900');

  await page.locator('#openOrderBtn').click();

  await expect(page.locator('#orderPage')).toBeVisible();
  await expect(page.locator('#pickupShopsList')).toContainText('DZ Test Shop');
  await expect(page.locator('#pickupShopsList')).toContainText(
    '\u0443\u043b. \u0422\u0435\u0441\u0442\u043e\u0432\u0430\u044f, 1',
  );
  await expect(page.locator('.order-submit')).toBeEnabled();
}

async function fillValidCheckout(page) {
  await page.locator('#orderName').fill('DZ E2E Buyer');
  await page.locator('#orderPhone').fill('89991234567');
  await page.locator('#orderPayment').selectOption('ask_seller');
}

function sendOrderRequests(network) {
  return network.requests.filter((request) => (
    request.origin === 'api'
    && request.pathname === '/send-order'
    && request.method === 'POST'
  ));
}

test.describe('DZ buyer journey', () => {
  test('catalog -> exact variant -> cart -> checkout -> successful mocked order', async ({ page }) => {
    const network = await prepareDzPage(page, {
      colorScheme: 'dark',
      catalog: [BUYER_PRODUCT],
      variants: BUYER_VARIANTS,
    });

    await openBuyerCheckout(page);
    await fillValidCheckout(page);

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
        color: '\u0427\u0451\u0440\u043d\u044b\u0439',
      },
    ]);

    const successPage = page.locator('#orderSuccessPage');
    await expect(successPage).toBeVisible();
    await expect(successPage).toHaveAttribute('aria-hidden', 'false');
    expect(await successPage.getAttribute('hidden')).toBeNull();
    await expect(page.locator('#orderSuccessPage .os-title')).toHaveText(
      '\u0417\u0430\u043a\u0430\u0437 \u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d',
    );
    await expect(page.locator('#osShopsList')).toContainText('DZ Test Shop');
    await expect(page.locator('#osTotal')).toContainText('9 900');
    await expect(page.locator('#cartBadge')).toBeHidden();

    expect(sendOrderRequests(network)).toHaveLength(1);
  });

  test('Telegram Back returns PDP to the canonical Home owner', async ({ page }) => {
    await prepareDzPage(page, {
      catalog: [BUYER_PRODUCT],
      variants: BUYER_VARIANTS,
    });

    await openBuyerProduct(page);
    await page.evaluate(() => window.__DZ_E2E__.pressBack());

    await expect(page.locator('#productPage')).toBeHidden();
    await expect(page.locator('#dzHomeV2')).toBeVisible();
    await expect(page.locator('#dzHomeV2 .dz-home-primary .dz-home-product-card')).toHaveCount(1);
  });

  test('requires size and color before cart mutation', async ({ page }) => {
    const network = await prepareDzPage(page, {
      catalog: [BUYER_PRODUCT],
      variants: BUYER_VARIANTS,
    });

    await openBuyerProduct(page);

    await page.locator('#productAddBtn').click();
    await expect(page.locator('#toast')).toContainText(
      '\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0440\u0430\u0437\u043c\u0435\u0440',
    );
    await expect(page.locator('#cartBadge')).toBeHidden();

    const sizeM = page.locator('#productSizes [data-variant-size="M"]');
    const black = page.locator(
      '#productColors [data-variant-color="\u0427\u0451\u0440\u043d\u044b\u0439"]',
    );
    const white = page.locator(
      '#productColors [data-variant-color="\u0411\u0435\u043b\u044b\u0439"]',
    );

    await sizeM.click();
    await expect(white).toBeDisabled();

    await page.locator('#productAddBtn').click();
    await expect(page.locator('#toast')).toContainText(
      '\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0446\u0432\u0435\u0442',
    );
    await expect(page.locator('#cartBadge')).toBeHidden();

    await black.click();
    await page.locator('#productAddBtn').click();
    await expect(page.locator('#cartBadge')).toHaveText('1');

    expect(sendOrderRequests(network)).toHaveLength(0);
  });

  test('blocks a fully out-of-stock product before checkout', async ({ page }) => {
    const zeroStockVariants = BUYER_VARIANTS.map((variant) => ({
      ...variant,
      stock: 0,
    }));

    const network = await prepareDzPage(page, {
      catalog: [BUYER_PRODUCT],
      variants: zeroStockVariants,
    });

    await openOutOfStockBuyerProduct(page);

    await expect(page.locator('#productAddBtn')).toBeDisabled();
    await expect(page.locator('#productAddBtn')).toHaveText(
      '\u041d\u0435\u0442 \u0432 \u043d\u0430\u043b\u0438\u0447\u0438\u0438',
    );
    await expect(page.locator('#productBuyNowBtn')).toBeDisabled();
    await expect(page.locator('#cartBadge')).toBeHidden();

    expect(sendOrderRequests(network)).toHaveLength(0);
  });

  test('rejects invalid Russian phone without sending order', async ({ page }) => {
    const network = await prepareDzPage(page, {
      catalog: [BUYER_PRODUCT],
      variants: BUYER_VARIANTS,
    });

    await openBuyerCheckout(page);

    await page.locator('#orderName').fill('DZ E2E Buyer');
    await page.locator('#orderPhone').fill('81234567890');
    await page.locator('#orderPayment').selectOption('ask_seller');
    await page.locator('.order-submit').click();

    await expect(page.locator('#orderPhoneError')).toHaveText(
      '\u0412\u0432\u0435\u0434\u0438\u0442\u0435 \u043a\u043e\u0440\u0440\u0435\u043a\u0442\u043d\u044b\u0439 \u0440\u043e\u0441\u0441\u0438\u0439\u0441\u043a\u0438\u0439 \u043d\u043e\u043c\u0435\u0440',
    );
    await expect(page.locator('#orderSuccessPage')).toBeHidden();
    await expect(page.locator('#cartBadge')).toHaveText('1');

    expect(sendOrderRequests(network)).toHaveLength(0);
  });

  test('keeps checkout/cart intact when /send-order is rejected', async ({ page }) => {
    const network = await prepareDzPage(page, {
      catalog: [BUYER_PRODUCT],
      variants: BUYER_VARIANTS,
      sendOrderStatus: 409,
      orderResponse: {
        ok: false,
        error: 'ORDER_REJECTED',
      },
    });

    await openBuyerCheckout(page);
    await fillValidCheckout(page);

    await page.locator('.order-submit').click();

    await expect.poll(() => sendOrderRequests(network).length).toBe(1);
    await expect(page.locator('#orderPage')).toBeVisible();
    await expect(page.locator('#orderSuccessPage')).toBeHidden();
    await expect(page.locator('#cartBadge')).toHaveText('1');
    await expect(page.locator('#toast')).toContainText(
      '\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u043e\u0444\u043e\u0440\u043c\u0438\u0442\u044c',
    );
    await expect(page.locator('.order-submit')).toBeEnabled();
  });
});