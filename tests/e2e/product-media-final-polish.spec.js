const { test, expect } = require('@playwright/test');
const {
  SELLER_PRODUCT,
  SELLER_PROFILE,
  SELLER_VARIANTS,
  prepareDzSellerPage,
} = require('./seller-fixture');
const {
  BUYER_PRODUCT,
  prepareDzPage,
} = require('./telegram-fixture');

function ownedPhoto(name) {
  return SELLER_PRODUCT.photo.replace('e2e-product.jpg', name);
}

async function openSellerEditor(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_PRODUCTS
  ))).toBe(true);

  const sellerEntry = page.locator('#profileSellerEntry');
  await expect(sellerEntry).toBeVisible();
  await sellerEntry.locator('button').click();
  await expect(page.locator('#profileSellerName')).toHaveText(SELLER_PROFILE.shop_name);

  await page.locator('#sellerWorkspacePage .sn-settings-row').filter({ hasText: 'Товары' }).first().click();
  const card = page.locator('[data-seller-workspace-panel="products"] .swp-product-card').first();
  await expect(card).toBeVisible();
  await card.locator('.swp-product-open').click();
  const editor = page.locator('.swp-editor-overlay');
  await expect(editor).toBeVisible();
  return editor;
}

async function selectScope(editor, name) {
  const button = editor.locator('[data-swp-media-scope]').filter({ hasText: name }).first();
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'true');
}

async function updateRequest(page, editor) {
  const requestPromise = page.waitForRequest((request) => (
    request.method() === 'POST'
    && new URL(request.url()).pathname === '/update-product'
  ));
  await editor.locator('.swp-save-button').click();
  return requestPromise;
}

test.describe('DZ Product Media Final Polish seller contract', () => {
  test('Общие is optional and exactly one global cover can live in a color gallery', async ({ page }) => {
    const black1 = ownedPhoto('black-global.jpg');
    const black2 = ownedPhoto('black-detail.jpg');
    const white1 = ownedPhoto('white-global.jpg');
    const product = {
      ...SELLER_PRODUCT,
      photo: black1,
      photos: [],
      color_media: {
        Чёрный: [black1, black2],
        Белый: [white1],
      },
    };
    await prepareDzSellerPage(page, { colorScheme: 'dark', product, variants: SELLER_VARIANTS });
    const editor = await openSellerEditor(page);

    // A color-owned global cover must not be duplicated into Общие.
    await expect(editor.locator('[data-swp-media-scope]').filter({ hasText: 'Общие' })).toHaveAttribute('aria-pressed', 'true');
    await expect(editor.locator('.swp-media-item')).toHaveCount(0);

    await selectScope(editor, 'Чёрный');
    await expect(editor.locator('.swp-cover-badge')).toHaveCount(1);
    await expect(editor.locator('.swp-media-item').first().locator('img')).toHaveAttribute('src', black1);

    // The first photo of another scope is not another product cover.
    await selectScope(editor, 'Белый');
    await expect(editor.locator('.swp-cover-badge')).toHaveCount(0);
    const white = editor.locator('.swp-media-item').first();
    await expect(white.getByRole('button', { name: 'Сделать обложкой' })).toBeVisible();
    await white.getByRole('button', { name: 'Сделать обложкой' }).click();
    await expect(white.locator('.swp-cover-badge')).toHaveCount(1);

    await selectScope(editor, 'Чёрный');
    await expect(editor.locator('.swp-cover-badge')).toHaveCount(0);

    const request = await updateRequest(page, editor);
    const body = request.postDataJSON();
    expect(body.photo).toBe(white1);
    expect(body.photos).toEqual([]);
    expect(body.color_media).toEqual({
      Чёрный: [black1, black2],
      Белый: [white1],
    });
  });

  test('deleting the global cover requires an explicit replacement before save', async ({ page }) => {
    const black1 = ownedPhoto('black-cover-delete.jpg');
    const black2 = ownedPhoto('black-cover-replacement.jpg');
    const white1 = ownedPhoto('white-cover-delete.jpg');
    const product = {
      ...SELLER_PRODUCT,
      photo: black1,
      photos: [],
      color_media: {
        Чёрный: [black1, black2],
        Белый: [white1],
      },
    };
    await prepareDzSellerPage(page, { colorScheme: 'dark', product, variants: SELLER_VARIANTS });
    const editor = await openSellerEditor(page);
    await selectScope(editor, 'Чёрный');

    const coverCard = editor.locator('.swp-media-item').filter({ hasText: 'Обложка' }).first();
    await expect(coverCard).toBeVisible();
    await coverCard.getByRole('button', { name: 'Удалить фото' }).click();
    await expect(editor.locator('.swp-cover-badge')).toHaveCount(0);

    let updateCount = 0;
    page.on('request', (request) => {
      if (request.method() === 'POST' && new URL(request.url()).pathname === '/update-product') updateCount += 1;
    });
    await editor.locator('.swp-save-button').click();
    await expect(editor).toContainText('Выберите обложку');
    await page.waitForTimeout(150);
    expect(updateCount).toBe(0);

    const replacement = editor.locator('.swp-media-item').first();
    await replacement.getByRole('button', { name: 'Сделать обложкой' }).click();
    await expect(replacement.locator('.swp-cover-badge')).toHaveCount(1);

    const request = await updateRequest(page, editor);
    expect(request.postDataJSON().photo).toBe(black2);
  });

  test('seller V1 is photo-only and exposes no new product video chooser', async ({ page }) => {
    const black = ownedPhoto('black.jpg');
    const product = {
      ...SELLER_PRODUCT,
      color_media: { Чёрный: [black], Белый: [ownedPhoto('white.jpg')] },
    };
    await prepareDzSellerPage(page, { colorScheme: 'dark', product });
    const editor = await openSellerEditor(page);

    await expect(editor.getByText('Фото и видео', { exact: true })).toHaveCount(0);
    await expect(editor.getByRole('button', { name: 'Выбрать MP4-видео' })).toHaveCount(0);
    await expect(editor.locator('input[type="file"][accept="video/mp4"]')).toHaveCount(0);
    await expect(editor).toContainText('До 5 фото');
    await expect(editor).not.toContainText('видео MP4');
  });
});

test.describe('DZ Product Media Final Polish buyer contract', () => {
  test('initial PDP media is global cover first, then optional General photos without duplicates', async ({ page }) => {
    await prepareDzPage(page, { colorScheme: 'light' });
    await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
    await expect.poll(() => page.evaluate(() => typeof window.getGeneralProductPhotos)).toBe('function');

    const cover = 'https://dz-media-final.invalid/color-cover.jpg';
    const generalA = 'https://dz-media-final.invalid/general-a.jpg';
    const generalB = 'https://dz-media-final.invalid/general-b.jpg';
    const result = await page.evaluate(({ cover, generalA, generalB }) => window.getGeneralProductPhotos({
      ...window.products?.[0],
      photo: cover,
      photos: [generalA, cover, generalB, generalA],
    }), { cover, generalA, generalB });

    expect(result).toEqual([cover, generalA, generalB]);
  });

  test('legacy buyer fallback still returns a lone product.photo when General is empty', async ({ page }) => {
    await prepareDzPage(page, { colorScheme: 'light' });
    await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
    await expect.poll(() => page.evaluate(() => typeof window.getGeneralProductPhotos)).toBe('function');

    const result = await page.evaluate(() => window.getGeneralProductPhotos({
      ...window.products?.[0],
      photo: 'https://dz-media-final.invalid/legacy-cover.jpg',
      photos: [],
    }));
    expect(result).toEqual(['https://dz-media-final.invalid/legacy-cover.jpg']);
  });
});
