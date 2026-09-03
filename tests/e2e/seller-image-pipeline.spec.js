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
  await expect(productsRow).toBeVisible();
  await productsRow.click();

  const productCard = page.locator(
    '[data-seller-workspace-panel="products"] .swp-product-card',
  ).first();
  await expect(productCard).toBeVisible();
  await productCard.locator('.swp-product-open').click();

  const editor = page.locator('.swp-editor-overlay');
  await expect(editor).toBeVisible();
  return editor;
}

function svgImage(width, height, name = 'photo.svg') {
  return {
    name,
    mimeType: 'image/svg+xml',
    buffer: Buffer.from(
      `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`
      + `<rect width="${width}" height="${height}" fill="#d9d9df"/>`
      + `<rect x="${Math.round(width * 0.3)}" y="${Math.round(height * 0.15)}" width="${Math.round(width * 0.4)}" height="${Math.round(height * 0.7)}" rx="20" fill="#666"/>`
      + '</svg>',
    ),
  };
}

test.describe('DZ product image pipeline', () => {
  test('classifies crop loss before deciding whether a 3:4 image is safe to fill', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    await openSellerProductEditor(page);

    const result = await page.evaluate(() => {
      const pipeline = window.DZ_SELLER_IMAGE_PIPELINE;
      if (!pipeline || typeof pipeline.assessGeometry !== 'function') return null;
      return {
        portrait: pipeline.assessGeometry(900, 1200),
        nearPortrait: pipeline.assessGeometry(1200, 1500),
        landscape: pipeline.assessGeometry(1200, 900),
      };
    });

    expect(result).not.toBeNull();
    expect(result.portrait).toMatchObject({
      cropLossRatio: 0,
      risky: false,
      recommendedMode: 'fill',
    });
    expect(result.nearPortrait.cropLossRatio).toBeLessThanOrEqual(0.12);
    expect(result.nearPortrait.risky).toBe(false);
    expect(result.nearPortrait.recommendedMode).toBe('fill');
    expect(result.landscape.cropLossRatio).toBeGreaterThan(0.4);
    expect(result.landscape.risky).toBe(true);
    expect(result.landscape.recommendedMode).toBe('contain');
  });

  test('global cover can change without upload or reordering the General gallery', async ({ page }) => {
    const secondPhoto = SELLER_PRODUCT.photo.replace('e2e-product.jpg', 'e2e-product-2.jpg');
    const product = {
      ...SELLER_PRODUCT,
      photo: SELLER_PRODUCT.photo,
      photos: [SELLER_PRODUCT.photo, secondPhoto],
    };
    const network = await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    const editor = await openSellerProductEditor(page);

    const mediaItems = editor.locator('.swp-media-item');
    await expect(mediaItems).toHaveCount(2);
    await expect(mediaItems.first().locator('.swp-cover-badge')).toHaveText('Обложка');
    await expect(mediaItems.nth(1).getByRole('button', { name: 'Сделать обложкой' })).toBeVisible();

    const catalogPreview = editor.locator('.swp-cover-preview');
    await expect(catalogPreview).toBeVisible();
    await expect(catalogPreview).toContainText(SELLER_PRODUCT.name);
    await expect(catalogPreview).toContainText('9 900 ₽');
    await expect(catalogPreview.locator('img')).toHaveAttribute('src', SELLER_PRODUCT.photo);

    await mediaItems.nth(1).getByRole('button', { name: 'Сделать обложкой' }).click();

    await expect(mediaItems.first().locator('.swp-cover-badge')).toHaveCount(0);
    await expect(mediaItems.first().locator('img')).toHaveAttribute('src', SELLER_PRODUCT.photo);
    await expect(mediaItems.nth(1).locator('.swp-cover-badge')).toHaveText('Обложка');
    await expect(mediaItems.nth(1).locator('img')).toHaveAttribute('src', secondPhoto);
    await expect(catalogPreview.locator('img')).toHaveAttribute('src', secondPhoto);

    const updateRequestPromise = page.waitForRequest((request) => (
      request.method() === 'POST'
      && new URL(request.url()).pathname === '/update-product'
    ));
    await editor.locator('.swp-save-button').click();
    const updateRequest = await updateRequestPromise;
    const body = updateRequest.postDataJSON();

    expect(body.photo).toBe(secondPhoto);
    expect(body.photos).toEqual([SELLER_PRODUCT.photo, secondPhoto]);
    expect(apiRequests(network, '/media/upload')).toHaveLength(0);
  });

  test('existing product photo is reprocessed only after explicit correction and old media is removed after save', async ({ page }) => {
    const network = await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const editor = await openSellerProductEditor(page);
    const oldUrl = SELLER_PRODUCT.photo;
    const oldItem = editor.locator('.swp-media-item').first();

    await expect(apiRequests(network, '/media/upload')).toHaveLength(0);
    const editButton = oldItem.getByRole('button', { name: 'Скорректировать фото' });
    await expect(editButton).toBeVisible();
    await editButton.click();

    const cropEditor = page.locator('.swp-crop-overlay');
    await expect(cropEditor).toBeVisible();
    await cropEditor.getByRole('button', { name: 'Во весь кадр' }).click();
    await cropEditor.getByRole('button', { name: 'Готово' }).click();
    await expect(cropEditor).toBeHidden();

    expect(apiRequests(network, '/media/upload')).toHaveLength(0);

    const updateRequestPromise = page.waitForRequest((request) => (
      request.method() === 'POST'
      && new URL(request.url()).pathname === '/update-product'
    ));
    await editor.locator('.swp-save-button').click();
    const updateRequest = await updateRequestPromise;
    const body = updateRequest.postDataJSON();

    await expect.poll(() => apiRequests(network, '/media/upload').length).toBe(1);
    expect(body.photo).toMatch(/product-images\/e2e-upload-1\.jpg$/);
    expect(body.photo).not.toBe(oldUrl);
    expect(body.photos[0]).toBe(body.photo);

    await expect.poll(() => apiRequests(network, '/media/delete').length).toBe(1);
    expect(apiRequests(network, '/media/delete')[0].body.url).toBe(oldUrl);
  });

  test('photo guide is optional, short, and category-aware', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const editor = await openSellerProductEditor(page);

    await expect(editor).toContainText('Лучше всего смотрятся вертикальные фото');
    const guideButton = editor.getByRole('button', { name: 'Как сфотографировать товар' });
    await expect(guideButton).toBeVisible();
    await guideButton.click();

    const guide = page.locator('.swp-photo-guide-overlay');
    await expect(guide).toBeVisible();
    await expect(guide).toContainText('Как сфотографировать товар');
    await expect(guide).toContainText('товар целиком');
    await expect(guide).toContainText('спокойном фоне');
    await expect(guide).toContainText('мягком свете');
    await expect(guide).toContainText('Вид сзади');
    await expect(guide).toContainText('Деталь');
    await guide.getByRole('button', { name: 'Закрыть' }).click();
    await expect(guide).toBeHidden();
  });

  test('closing the product editor also closes nested photo sheets', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const editor = await openSellerProductEditor(page);
    await editor.getByRole('button', { name: 'Как сфотографировать товар' }).click();

    const guide = page.locator('.swp-photo-guide-overlay');
    await expect(guide).toBeVisible();
    await page.evaluate(() => document.querySelector('.swp-editor-close')?.click());

    await expect(editor).toBeHidden();
    await expect(guide).toBeHidden();
  });

  test('new risky photo is protected automatically and low resolution is a warning, not a blocker', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const editor = await openSellerProductEditor(page);
    const photoInput = editor.locator('input[type="file"][accept="image/*"]');

    await photoInput.setInputFiles(svgImage(1200, 900, 'landscape.svg'));
    const landscapeItem = editor.locator('.swp-media-item').last();
    await expect(landscapeItem.locator('.swp-media-warning')).toContainText('Проверьте кадр');
    await expect(landscapeItem).toHaveAttribute('data-crop-mode', 'contain');

    await photoInput.setInputFiles(svgImage(300, 400, 'small.svg'));
    const smallItem = editor.locator('.swp-media-item').last();
    await expect(smallItem.locator('.swp-media-warning')).toContainText('Фото низкого качества');
    await expect(editor.locator('.swp-save-button')).toBeEnabled();
  });

  test('manual correction exposes only the fixed DZ 3:4 controls', async ({ page }) => {
    await prepareDzSellerPage(page, { colorScheme: 'dark' });
    const editor = await openSellerProductEditor(page);
    const photoInput = editor.locator('input[type="file"][accept="image/*"]');

    await photoInput.setInputFiles(svgImage(1200, 900, 'landscape.svg'));
    const item = editor.locator('.swp-media-item').last();
    await item.getByRole('button', { name: 'Скорректировать фото' }).click();

    const cropEditor = page.locator('.swp-crop-overlay');
    await expect(cropEditor).toBeVisible();
    await expect(cropEditor.getByRole('button', { name: 'Во весь кадр' })).toBeVisible();
    await expect(cropEditor.getByRole('button', { name: 'Целиком' })).toHaveAttribute('aria-pressed', 'true');
    await expect(cropEditor.getByRole('button', { name: 'Вернуть' })).toBeVisible();
    await expect(cropEditor.getByRole('button', { name: 'Отмена' })).toBeVisible();
    await expect(cropEditor.getByRole('button', { name: 'Готово' })).toBeVisible();
    await expect(cropEditor.getByText(/яркост|фильтр|контраст/i)).toHaveCount(0);

    await cropEditor.getByRole('button', { name: 'Во весь кадр' }).click();
    await expect(cropEditor.getByRole('button', { name: 'Во весь кадр' })).toHaveAttribute('aria-pressed', 'true');
    await cropEditor.getByRole('button', { name: 'Готово' }).click();
    await expect(cropEditor).toBeHidden();
    await expect(item).toHaveAttribute('data-crop-mode', 'fill');
  });
});
