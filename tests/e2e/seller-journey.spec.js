const { test, expect } = require('@playwright/test');
const { MOCK_INIT_DATA } = require('./telegram-fixture');
const {
  SELLER_PRODUCT,
  SELLER_PROFILE,
  prepareDzSellerPage,
} = require('./seller-fixture');

function apiRequests(network, pathname) {
  return network.requests.filter((request) => (
    request.origin === 'api'
    && request.pathname === pathname
  ));
}

async function openVerifiedSellerProducts(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');

  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.classList.contains('nevo-telegram-only-session')
  ))).toBe(true);

  await expect(page.locator('#profilePage')).toBeVisible();
  const sellerEntry = page.locator('#profileSellerEntry');
  await expect(sellerEntry).toBeVisible();

  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_PRODUCTS
    && window.NEVO_SELLER_TELEGRAM
    && window.DZ_PROFILE_SELLER_HUB
    && document.documentElement.dataset.dzProfileSellerHub === 'UI16B.6'
  ))).toBe(true);

  await expect(sellerEntry).toContainText('Центр продавца');

  await sellerEntry.locator('button').click();
  await expect(page.locator('#sellerWorkspacePage')).toBeVisible();
  await expect(page.locator('#profileSellerName')).toHaveText(SELLER_PROFILE.shop_name);

  // The old chip dock is intentionally hidden by the canonical Telegram-native
  // seller UI. Navigate through the visible Settings-style management row.
  const productsRow = page.locator('#sellerWorkspacePage .sn-settings-row').filter({
    hasText: 'Товары',
  }).first();
  await expect(productsRow).toBeVisible();
  await productsRow.click();

  const workspace = page.locator('#sellerWorkspacePage');
  await expect(workspace).toHaveAttribute('data-seller-workspace-view', 'products');

  const list = page.locator('[data-seller-workspace-panel="products"] [data-swp-products-list]');
  await expect(list.locator('.swp-product-card')).toHaveCount(1);
  return list;
}

test.describe('DZ seller journey', () => {
  test('verified seller -> products -> exact SKU stock -> save -> refreshed inventory', async ({ page }) => {
    const network = await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const list = await openVerifiedSellerProducts(page);

    const verifyRequests = apiRequests(network, '/verify-seller');
    expect(verifyRequests.length).toBeGreaterThan(0);
    expect(verifyRequests[0].body.init_data).toBe(MOCK_INIT_DATA);

    const productCard = list.locator('.swp-product-card').first();
    await expect(productCard).toContainText(SELLER_PRODUCT.name);
    await expect(productCard).toContainText('9 900');
    await expect(productCard.locator('.swp-product-stock')).toHaveText('Остаток 6');

    await productCard.locator('.swp-product-open').click();

    const editor = page.locator('.swp-editor-overlay');
    await expect(editor).toBeVisible();
    await expect(editor).toHaveAttribute('aria-hidden', 'false');
    await expect(editor.locator('[data-swp-editor-title]')).toHaveText('Редактировать товар');

    // Stage 16.5 attaches after the canonical editor-open event. Waiting for it
    // proves that the E2E exercises the composed seller editor, not a bare core shell.
    await expect(editor.locator('[data-dz-size-fit-editor]')).toBeVisible();

    const exactSku = editor.locator(
      '.swp-variant-row[data-size="M"][data-color="Чёрный"]',
    );
    await expect(exactSku).toHaveCount(1);

    const stockInput = exactSku.locator('input.swe-stock-input');
    await expect(stockInput).toHaveValue('3');

    await exactSku.getByRole('button', { name: 'Увеличить остаток' }).click();
    await expect(stockInput).toHaveValue('4');

    const updateRequestPromise = page.waitForRequest((request) => (
      request.method() === 'POST'
      && new URL(request.url()).pathname === '/update-product'
    ));

    await editor.locator('.swp-save-button').click();
    const updateRequest = await updateRequestPromise;
    const body = updateRequest.postDataJSON();

    expect(body.init_data).toBe(MOCK_INIT_DATA);
    expect(body.seller_id).toBe(SELLER_PROFILE.id);
    expect(body.id).toBe(SELLER_PRODUCT.id);
    expect(body.name).toBe(SELLER_PRODUCT.name);
    expect(body.price).toBe(SELLER_PRODUCT.price);
    expect(body.category).toBe('clothes');
    expect(body.sizes).toBe('M,L');
    expect(body.colors).toBe('Чёрный,Белый');
    expect(body.photo).toBe(SELLER_PRODUCT.photo);
    expect(body.photos).toEqual([SELLER_PRODUCT.photo]);
    expect(body.extra_fields).toMatchObject({
      audience: 'men',
      is_published: true,
      size_behavior: 'true_to_size',
      size_scheme: 'clothes_intl',
    });

    expect(body.variants).toHaveLength(4);
    const savedSku = body.variants.find((variant) => (
      variant.size === 'M' && variant.color === 'Чёрный'
    ));
    expect(savedSku).toEqual({ size: 'M', color: 'Чёрный', stock: 4 });

    await expect(editor).toBeHidden();

    const refreshedCard = page.locator(
      '[data-seller-workspace-panel="products"] .swp-product-card',
    ).first();
    await expect(refreshedCard).toContainText(SELLER_PRODUCT.name);
    await expect(refreshedCard.locator('.swp-product-stock')).toHaveText('Остаток 7');

    const updates = apiRequests(network, '/update-product');
    expect(updates).toHaveLength(1);
    expect(network.product.id).toBe(SELLER_PRODUCT.id);

    const targetState = network.variants.find((variant) => (
      variant.size === 'M' && variant.color === 'Чёрный'
    ));
    expect(targetState.stock).toBe(4);
  });
});
