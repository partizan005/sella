const { test, expect } = require('@playwright/test');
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

function ownedPhoto(name) {
  return SELLER_PRODUCT.photo.replace('e2e-product.jpg', name);
}

function svgImage(width, height, name = 'photo.svg') {
  return {
    name,
    mimeType: 'image/svg+xml',
    buffer: Buffer.from(
      `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`
      + `<rect width="${width}" height="${height}" fill="#ddd"/>`
      + `<rect x="${Math.round(width * 0.3)}" y="${Math.round(height * 0.15)}" width="${Math.round(width * 0.4)}" height="${Math.round(height * 0.7)}" fill="#666"/>`
      + '</svg>',
    ),
  };
}

async function openSellerProductEditor(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_PRODUCTS
  ))).toBe(true);

  const sellerEntry = page.locator('#profileSellerEntry');
  await expect(sellerEntry).toBeVisible();
  await sellerEntry.locator('button').click();
  await expect(page.locator('#profileSellerName')).toHaveText(SELLER_PROFILE.shop_name);

  const productsRow = page.locator('#sellerWorkspacePage .sn-settings-row').filter({
    hasText: 'Товары',
  }).first();
  await productsRow.click();

  const productCard = page.locator(
    '[data-seller-workspace-panel="products"] .swp-product-card',
  ).first();
  await expect(productCard).toBeVisible();
  await productCard.locator('.swp-product-open').click();

  const editor = page.locator('.swp-editor-overlay');
  await expect(editor).toBeVisible();
  await expect(editor.locator('[data-dz-size-fit-editor]')).toBeVisible();
  return editor;
}

async function scopeButtons(editor) {
  return editor.locator('[data-swp-media-scope]');
}

async function selectScope(editor, name) {
  const button = editor.locator('[data-swp-media-scope]').filter({ hasText: name }).first();
  await expect(button).toBeVisible();
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'true');
}

async function saveRequest(page, editor) {
  const requestPromise = page.waitForRequest((request) => (
    request.method() === 'POST'
    && new URL(request.url()).pathname === '/update-product'
  ));
  await editor.locator('.swp-save-button').click();
  return requestPromise;
}

test.describe('DZ seller product color media', () => {
  test('renders Общие plus canonical colors and keeps active galleries independent', async ({ page }) => {
    const black1 = ownedPhoto('black-1.jpg');
    const black2 = ownedPhoto('black-2.jpg');
    const white1 = ownedPhoto('white-1.jpg');
    const product = {
      ...SELLER_PRODUCT,
      color_media: {
        Чёрный: [black1, black2],
        Белый: [white1],
      },
    };
    await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    const editor = await openSellerProductEditor(page);

    const scopes = await scopeButtons(editor);
    await expect(scopes).toHaveCount(3);
    await expect(scopes.nth(0)).toHaveText(/Общие/);
    await expect(scopes.nth(1)).toHaveText(/Чёрный/);
    await expect(scopes.nth(2)).toHaveText(/Белый/);
    await expect(scopes.nth(0)).toHaveAttribute('aria-pressed', 'true');

    await expect(editor.locator('.swp-media-item')).toHaveCount(1);
    await expect(editor.locator('.swp-media-item').first().locator('img')).toHaveAttribute('src', SELLER_PRODUCT.photo);
    await expect(editor.locator('.swp-cover-preview img')).toHaveAttribute('src', SELLER_PRODUCT.photo);

    await selectScope(editor, 'Чёрный');
    await expect(editor.locator('.swp-media-item')).toHaveCount(2);
    await expect(editor.locator('.swp-media-item').first().locator('img')).toHaveAttribute('src', black1);
    await editor.locator('.swp-media-item').nth(1).getByRole('button', { name: 'Удалить фото' }).click();
    await expect(editor.locator('.swp-media-item')).toHaveCount(1);

    await selectScope(editor, 'Белый');
    await expect(editor.locator('.swp-media-item')).toHaveCount(1);
    await expect(editor.locator('.swp-media-item').first().locator('img')).toHaveAttribute('src', white1);

    await selectScope(editor, 'Общие');
    await expect(editor.locator('.swp-media-item')).toHaveCount(1);
    await expect(editor.locator('.swp-media-item').first().locator('img')).toHaveAttribute('src', SELLER_PRODUCT.photo);

    // A color-only change must participate in the normal dirty-editor guard.
    await editor.getByRole('button', { name: 'Закрыть' }).click();
    await expect(page.locator('.swp-discard-overlay')).toBeVisible();
  });

  test('applies five-photo limit per scope and reuses the image preparation pipeline', async ({ page }) => {
    const product = { ...SELLER_PRODUCT, color_media: {} };
    await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    const editor = await openSellerProductEditor(page);

    await selectScope(editor, 'Чёрный');
    const photoInput = editor.locator('input[type="file"][accept="image/*"]');
    await photoInput.setInputFiles([
      svgImage(1200, 900, 'black-landscape.svg'),
      svgImage(900, 1200, 'black-2.svg'),
      svgImage(900, 1200, 'black-3.svg'),
      svgImage(900, 1200, 'black-4.svg'),
      svgImage(900, 1200, 'black-5.svg'),
      svgImage(900, 1200, 'black-6.svg'),
    ]);

    await expect(editor.locator('.swp-media-item')).toHaveCount(5);
    await expect(editor.locator('.swp-upload-button')).toBeDisabled();
    await expect(editor.locator('.swp-media-item').first()).toHaveAttribute('data-crop-mode', 'contain');
    await expect(editor.locator('.swp-media-item').first().locator('.swp-media-warning')).toContainText('Проверьте кадр');

    await selectScope(editor, 'Белый');
    await expect(editor.locator('.swp-media-item')).toHaveCount(0);
    await expect(editor.locator('.swp-upload-button')).toBeEnabled();

    await selectScope(editor, 'Общие');
    await expect(editor.locator('.swp-media-item')).toHaveCount(1);
    await expect(editor.locator('.swp-upload-button')).toBeEnabled();
  });

  test('saves canonical color_media while AI continues to use the general cover', async ({ page }) => {
    const black = ownedPhoto('black-cover.jpg');
    const white = ownedPhoto('white-cover.jpg');
    const product = {
      ...SELLER_PRODUCT,
      color_media: {
        чЁрНЫй: [black],
        БЕЛЫЙ: [white],
      },
    };
    const network = await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    const editor = await openSellerProductEditor(page);

    await selectScope(editor, 'Чёрный');
    const aiRequestPromise = page.waitForRequest((request) => (
      request.method() === 'POST'
      && new URL(request.url()).pathname === '/generate-description'
    ));
    await editor.locator('.swp-ai-button').click();
    const aiRequest = await aiRequestPromise;
    expect(aiRequest.postDataJSON().photo_url).toBe(SELLER_PRODUCT.photo);

    const updateRequest = await saveRequest(page, editor);
    const body = updateRequest.postDataJSON();
    expect(body.photo).toBe(SELLER_PRODUCT.photo);
    expect(body.photos).toEqual([SELLER_PRODUCT.photo]);
    expect(body.color_media).toEqual({
      Чёрный: [black],
      Белый: [white],
    });
    expect(apiRequests(network, '/media/upload')).toHaveLength(0);
  });

  test('cleans a newly uploaded color photo when product save fails', async ({ page }) => {
    const product = { ...SELLER_PRODUCT, color_media: {} };
    const network = await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    await page.route('https://nevo-api.twc1.net/update-product', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({ ok: false, error: 'forced save failure' }),
      });
    });
    const editor = await openSellerProductEditor(page);

    await selectScope(editor, 'Чёрный');
    const photoInput = editor.locator('input[type="file"][accept="image/*"]');
    await photoInput.setInputFiles(svgImage(900, 1200, 'black-new.svg'));
    await expect(editor.locator('.swp-media-item')).toHaveCount(1);

    await editor.locator('.swp-save-button').click();
    await expect(editor.locator('.swp-editor-status')).toContainText('forced save failure');
    await expect.poll(() => apiRequests(network, '/media/upload').length).toBe(1);
    await expect.poll(() => apiRequests(network, '/media/delete').length).toBe(1);
    expect(apiRequests(network, '/media/delete')[0].body.url).toMatch(/product-images\/e2e-upload-1\.jpg$/);
  });

  test('requires confirmation before pruning mapped photos for a removed color', async ({ page }) => {
    const black = ownedPhoto('black-existing.jpg');
    const white = ownedPhoto('white-existing.jpg');
    const product = {
      ...SELLER_PRODUCT,
      color_media: {
        Чёрный: [black],
        Белый: [white],
      },
    };
    const network = await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    const editor = await openSellerProductEditor(page);

    const colors = editor.locator('.swp-input').filter({ has: page.locator('nothing') });
    const colorsInput = editor.locator('label.swp-field').filter({ hasText: 'Цвета через запятую' }).locator('input');
    await colorsInput.fill('Чёрный');
    await colorsInput.dispatchEvent('change');

    await editor.locator('.swp-save-button').click();
    const confirm = page.locator('.swp-color-media-prune-overlay');
    await expect(confirm).toBeVisible();
    await expect(confirm).toContainText('Белый');
    await confirm.getByRole('button', { name: 'Отмена' }).click();
    await expect(confirm).toBeHidden();
    expect(apiRequests(network, '/update-product')).toHaveLength(0);

    const updatePromise = page.waitForRequest((request) => (
      request.method() === 'POST'
      && new URL(request.url()).pathname === '/update-product'
    ));
    await editor.locator('.swp-save-button').click();
    await expect(confirm).toBeVisible();
    await confirm.getByRole('button', { name: 'Продолжить' }).click();
    const updateRequest = await updatePromise;
    const body = updateRequest.postDataJSON();
    expect(body.colors).toBe('Чёрный');
    expect(body.color_media).toEqual({ Чёрный: [black] });

    await expect.poll(() => apiRequests(network, '/media/delete').some((request) => request.body.url === white)).toBe(true);
  });

  test('legacy/no-color product exposes only Общие and saves with an empty mapping', async ({ page }) => {
    const product = {
      ...SELLER_PRODUCT,
      colors: null,
    };
    delete product.color_media;
    await prepareDzSellerPage(page, { colorScheme: 'dark', product, variants: [{
      id: 'legacy-sku',
      product_id: SELLER_PRODUCT.id,
      size: 'M',
      color: null,
      stock: 3,
      is_unassigned: false,
      stock_pool_id: null,
    }, {
      id: 'legacy-sku-l',
      product_id: SELLER_PRODUCT.id,
      size: 'L',
      color: null,
      stock: 2,
      is_unassigned: false,
      stock_pool_id: null,
    }] });
    const editor = await openSellerProductEditor(page);

    const scopes = await scopeButtons(editor);
    await expect(scopes).toHaveCount(1);
    await expect(scopes.first()).toHaveText(/Общие/);
    await expect(editor.locator('.swp-media-item')).toHaveCount(1);

    const updateRequest = await saveRequest(page, editor);
    const body = updateRequest.postDataJSON();
    expect(body.colors).toBeNull();
    expect(body.color_media).toEqual({});
    expect(body.photo).toBe(SELLER_PRODUCT.photo);
  });
});
