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

    const colorEditor = editor.locator('[data-dzv-kind="color"]');
    await expect(colorEditor).toBeVisible();
    await colorEditor.getByRole('button', { name: 'Убрать Белый' }).click();
    await expect(colorEditor.getByRole('button', { name: 'Убрать Белый' })).toHaveCount(0);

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

const fsBuyerColorMedia = require('fs');
const pathBuyerColorMedia = require('path');
const {
  BUYER_PRODUCT: BUYER_COLOR_BASE,
  prepareDzPage: prepareDzBuyerColorPage,
} = require('./telegram-fixture');

const GENERAL_LANDSCAPE = 'https://dz-color-media.invalid/general-landscape.svg';
const GENERAL_PORTRAIT = 'https://dz-color-media.invalid/general-portrait.svg';
const BLACK_PORTRAIT = 'https://dz-color-media.invalid/black-portrait.svg';
const BLACK_DETAIL = 'https://dz-color-media.invalid/black-detail.svg';
const WHITE_SQUARE = 'https://dz-color-media.invalid/white-square.svg';
const OTHER_GENERAL = 'https://dz-color-media.invalid/other-general.svg';
const OTHER_WHITE = 'https://dz-color-media.invalid/other-white.svg';
const GLOBAL_VIDEO = 'https://dz-color-media.invalid/global.mp4';

const BUYER_COLOR_PRODUCT = Object.freeze({
  ...BUYER_COLOR_BASE,
  photo: GENERAL_LANDSCAPE,
  photos: [GENERAL_LANDSCAPE, GENERAL_PORTRAIT],
  video_url: null,
  colors: 'Чёрный,Белый,Коричневый',
});

const BUYER_COLOR_VARIANTS = Object.freeze([
  { id: 'color-media-m-black', product_id: BUYER_COLOR_PRODUCT.id, size: 'M', color: 'Чёрный', stock: 3 },
  { id: 'color-media-m-white', product_id: BUYER_COLOR_PRODUCT.id, size: 'M', color: 'Белый', stock: 2 },
  { id: 'color-media-m-brown', product_id: BUYER_COLOR_PRODUCT.id, size: 'M', color: 'Коричневый', stock: 1 },
]);

const BUYER_COLOR_MAPPING = Object.freeze({
  Чёрный: [BLACK_PORTRAIT, BLACK_DETAIL],
  Белый: [WHITE_SQUARE],
});

async function installBuyerColorAssets(page) {
  await page.route('https://dz-color-media.invalid/**', async (route) => {
    const url = route.request().url();
    if (url.endsWith('.mp4')) {
      await route.fulfill({ status: 204, contentType: 'video/mp4', body: '' });
      return;
    }
    let width = 900;
    let height = 1200;
    if (url.includes('landscape') || url.includes('other-general')) {
      width = 1200;
      height = 600;
    } else if (url.includes('square')) {
      width = 1000;
      height = 1000;
    }
    await route.fulfill({
      status: 200,
      contentType: 'image/svg+xml; charset=utf-8',
      body: `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="100%" height="100%" fill="#222"/></svg>`,
    });
  });
}

async function openBuyerColorProduct(page, options = {}) {
  const product = options.product || BUYER_COLOR_PRODUCT;
  const catalog = options.catalog || [product];
  const variants = options.variants || BUYER_COLOR_VARIANTS;
  const mediaByProduct = options.mediaByProduct || {
    [String(product.id)]: BUYER_COLOR_MAPPING,
  };
  const pendingIds = new Set((options.pendingIds || []).map(String));
  const gates = new Map();
  const calls = [];

  for (const id of pendingIds) {
    let release;
    const promise = new Promise((resolve) => { release = resolve; });
    gates.set(id, { promise, release });
  }

  await prepareDzBuyerColorPage(page, {
    colorScheme: options.colorScheme || 'light',
    catalog,
    variants,
  });
  await installBuyerColorAssets(page);
  await page.route('https://nevo-api.twc1.net/public/product-media**', async (route) => {
    const url = new URL(route.request().url());
    const id = String(url.searchParams.get('product_id') || '');
    calls.push(id);
    const gate = gates.get(id);
    if (gate) await gate.promise;
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        product_id: id,
        color_media: mediaByProduct[id] || {},
      }),
    });
  });

  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await page.locator('#dzHomeV2').waitFor({ state: 'visible' });
  const targetProduct = catalog[options.cardIndex || 0] || product;
  await page.evaluate((productId) => {
    if (typeof window.openProductDirect !== 'function') {
      throw new Error('canonical direct product opener unavailable');
    }
    window.openProductDirect(productId);
  }, targetProduct.id);
  await expect(page.locator('#productPage')).toBeVisible();

  return {
    calls,
    release(id = product.id) {
      gates.get(String(id))?.release();
    },
  };
}

async function firstBuyerHeroSource(page) {
  return page.locator('#productImg .photo-slide').first().locator('img, video').getAttribute('src');
}

async function waitForBuyerImages(page) {
  await page.locator('#productImg img').evaluateAll((images) => Promise.all(images.map((image) => {
    if (image.complete && image.naturalWidth > 0) return Promise.resolve();
    return new Promise((resolve, reject) => {
      image.addEventListener('load', resolve, { once: true });
      image.addEventListener('error', reject, { once: true });
    });
  })));
}

async function chooseBuyerVariant(page, color) {
  const size = page.locator('#productSizes [data-variant-size="M"]');
  if (!(await size.getAttribute('class') || '').includes('active')) await size.click();
  const colorButton = page.locator(`#productColors [data-variant-color="${color}"]`);
  await colorButton.click();
  await expect(size).toHaveClass(/active/);
  await expect(colorButton).toHaveClass(/active/);
}

test.describe('DZ buyer product color media', () => {
  test('renders general media immediately, lazy-loads once, switches mapped/fallback colors, and preserves SKU stock', async ({ page }) => {
    const controller = await openBuyerColorProduct(page, {
      pendingIds: [BUYER_COLOR_PRODUCT.id],
    });

    expect(await firstBuyerHeroSource(page)).toBe(GENERAL_LANDSCAPE);
    await expect.poll(() => controller.calls.length, { timeout: 2000 }).toBe(1);

    await chooseBuyerVariant(page, 'Чёрный');
    const stockBefore = await page.locator('#productStock').textContent();
    expect(await firstBuyerHeroSource(page)).toBe(GENERAL_LANDSCAPE);

    controller.release();
    await expect.poll(() => firstBuyerHeroSource(page)).toBe(BLACK_PORTRAIT);
    await expect(page.locator('#productStock')).toHaveText(stockBefore);

    await chooseBuyerVariant(page, 'Коричневый');
    await expect.poll(() => firstBuyerHeroSource(page)).toBe(GENERAL_LANDSCAPE);

    await page.evaluate(({ product, variants }) => {
      window.openProductDetail({ ...product, variants, _variantsLoaded: true });
    }, { product: BUYER_COLOR_PRODUCT, variants: BUYER_COLOR_VARIANTS });
    await page.waitForTimeout(120);
    expect(controller.calls).toEqual([String(BUYER_COLOR_PRODUCT.id)]);
  });

  test('a late lazy response follows the currently selected color, not a stale earlier selection', async ({ page }) => {
    const controller = await openBuyerColorProduct(page, {
      pendingIds: [BUYER_COLOR_PRODUCT.id],
    });

    await chooseBuyerVariant(page, 'Чёрный');
    await chooseBuyerVariant(page, 'Белый');
    controller.release();

    await expect.poll(() => firstBuyerHeroSource(page)).toBe(WHITE_SQUARE);
    await expect(page.locator('#productColors [data-variant-color="Белый"]')).toHaveClass(/active/);
  });

  test('a response from the previous product cannot repaint the newly opened PDP', async ({ page }) => {
    const secondProduct = {
      ...BUYER_COLOR_PRODUCT,
      id: 'e2e-product-2',
      name: 'DZ E2E Second Product',
      photo: OTHER_GENERAL,
      photos: [OTHER_GENERAL],
    };
    const secondVariants = [
      { id: 'color-media-2-m-black', product_id: secondProduct.id, size: 'M', color: 'Чёрный', stock: 4 },
      { id: 'color-media-2-m-white', product_id: secondProduct.id, size: 'M', color: 'Белый', stock: 5 },
      { id: 'color-media-2-m-brown', product_id: secondProduct.id, size: 'M', color: 'Коричневый', stock: 1 },
    ];
    const controller = await openBuyerColorProduct(page, {
      catalog: [BUYER_COLOR_PRODUCT, secondProduct],
      variants: [...BUYER_COLOR_VARIANTS, ...secondVariants],
      pendingIds: [BUYER_COLOR_PRODUCT.id],
      mediaByProduct: {
        [BUYER_COLOR_PRODUCT.id]: BUYER_COLOR_MAPPING,
        [secondProduct.id]: { Белый: [OTHER_WHITE] },
      },
    });

    await chooseBuyerVariant(page, 'Чёрный');
    await page.evaluate(({ product, variants }) => {
      window.openProductDetail({ ...product, variants, _variantsLoaded: true });
    }, { product: secondProduct, variants: secondVariants });
    await chooseBuyerVariant(page, 'Белый');
    await expect.poll(() => firstBuyerHeroSource(page)).toBe(OTHER_WHITE);

    controller.release(BUYER_COLOR_PRODUCT.id);
    await page.waitForTimeout(150);
    expect(await firstBuyerHeroSource(page)).toBe(OTHER_WHITE);
    await expect(page.locator('#productName')).toHaveText(secondProduct.name);
  });

  test('mapped color owns hero, dots, swipe and fullscreen while global video remains available', async ({ page }) => {
    const product = { ...BUYER_COLOR_PRODUCT, video_url: GLOBAL_VIDEO };
    await openBuyerColorProduct(page, { product });
    await chooseBuyerVariant(page, 'Чёрный');

    await expect.poll(() => firstBuyerHeroSource(page)).toBe(BLACK_PORTRAIT);
    await expect(page.locator('#productImg .photo-slide')).toHaveCount(3);
    await expect(page.locator('#productImg .photo-slide video')).toHaveCount(1);
    await expect(page.locator('#productImg .photo-dot')).toHaveCount(3);

    await page.locator('#productImg').evaluate((element) => {
      const touch = (type, x, y) => {
        const event = new Event(type, { bubbles: true, cancelable: true });
        Object.defineProperty(event, 'touches', {
          configurable: true,
          value: type === 'touchend' ? [] : [{ clientX: x, clientY: y }],
        });
        element.dispatchEvent(event);
      };
      const box = element.getBoundingClientRect();
      touch('touchstart', box.width * 0.85, 100);
      touch('touchmove', box.width * 0.15, 100);
      touch('touchend', box.width * 0.15, 100);
    });
    await expect(page.locator('#productImg .photo-dot').nth(1)).toHaveClass(/active/);

    await page.evaluate(() => window.openFullscreen(0));
    await expect(page.locator('#photoFullscreen')).toHaveClass(/active/);
    await expect(page.locator('#photoFullscreenImg')).toHaveAttribute('src', BLACK_PORTRAIT);
  });

  test('media-change event resyncs adaptive hero aspect after selecting a mapped color', async ({ page }) => {
    await openBuyerColorProduct(page);
    await waitForBuyerImages(page);

    const heroRatio = () => page.locator('#productImg').evaluate((element) => {
      const rect = element.getBoundingClientRect();
      return rect.height / rect.width;
    });
    await expect.poll(heroRatio).toBeLessThan(0.65);

    await page.evaluate(() => {
      window.__DZ_COLOR_MEDIA_EVENTS__ = 0;
      window.addEventListener('dz:buyer-product-media-changed', () => {
        window.__DZ_COLOR_MEDIA_EVENTS__ += 1;
      });
    });
    await chooseBuyerVariant(page, 'Чёрный');
    await waitForBuyerImages(page);

    await expect.poll(() => page.evaluate(() => window.__DZ_COLOR_MEDIA_EVENTS__)).toBeGreaterThan(0);
    await expect.poll(heroRatio).toBeGreaterThan(1.2);
    await expect.poll(heroRatio).toBeLessThan(1.4);
  });

  test('marketplace remains media behavior authority and presenter uses only the explicit media-change event', () => {
    const marketplaceSource = fsBuyerColorMedia.readFileSync(
      pathBuyerColorMedia.resolve(__dirname, '../../webapp/js/marketplace-app.js'),
      'utf8',
    );
    const presenterSource = fsBuyerColorMedia.readFileSync(
      pathBuyerColorMedia.resolve(__dirname, '../../webapp/js/dz-buyer-product.js'),
      'utf8',
    );

    expect(marketplaceSource).toContain('/public/product-media');
    expect(marketplaceSource).toContain("new CustomEvent('dz:buyer-product-media-changed'");
    expect((marketplaceSource.match(/new MutationObserver/g) || [])).toHaveLength(1);
    expect(presenterSource).toContain("'dz:buyer-product-media-changed'");
    expect(presenterSource).not.toContain('/public/product-media');
    expect(presenterSource).not.toContain('MutationObserver');
  });
});

async function readBuyerCartSnapshot(page) {
  return page.evaluate(() => {
    const raw = localStorage.getItem(window.NEVO_STORAGE.KEYS.cart);
    return raw ? JSON.parse(raw) : [];
  });
}

async function seedBuyerCartAndReload(page, item) {
  await page.evaluate((seed) => {
    localStorage.setItem(window.NEVO_STORAGE.KEYS.cart, JSON.stringify([seed]));
  }, item);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.locator('#dzHomeV2').waitFor({ state: 'visible' });
  await expect(page.locator('#cartBadge')).toHaveText('1');
  return readBuyerCartSnapshot(page);
}

test.describe('DZ buyer selected-color cart snapshot', () => {
  test('Add to Cart stores the first mapped Black photo', async ({ page }) => {
    await openBuyerColorProduct(page);
    await chooseBuyerVariant(page, 'Чёрный');
    await expect.poll(() => firstBuyerHeroSource(page)).toBe(BLACK_PORTRAIT);

    await page.locator('#productAddBtn').click();
    await expect(page.locator('#cartBadge')).toHaveText('1');

    const cart = await readBuyerCartSnapshot(page);
    expect(cart).toHaveLength(1);
    expect(cart[0].color).toBe('Чёрный');
    expect(cart[0].photo).toBe(BLACK_PORTRAIT);
  });

  test('Buy Now with White renders the first mapped White photo in checkout', async ({ page }) => {
    await openBuyerColorProduct(page);
    await chooseBuyerVariant(page, 'Белый');
    await expect.poll(() => firstBuyerHeroSource(page)).toBe(WHITE_SQUARE);

    await page.locator('#productBuyNowBtn').click();
    await expect(page.locator('#orderPage')).toBeVisible();
    await expect(page.locator('.checkout-summary-card')).toHaveCount(1);
    await expect(page.locator('.checkout-summary-photo img')).toHaveAttribute('src', WHITE_SQUARE);
  });

  test('unmapped color display image falls back photo -> photos[0] -> null', async ({ page }) => {
    await openBuyerColorProduct(page);

    const result = await page.evaluate(({ base, generalPortrait }) => {
      const options = { size: 'M', color: 'Коричневый' };
      const withPrimary = window.buildBuyNowItem({
        ...base,
        id: 'fallback-primary',
        photo: 'https://dz-color-media.invalid/primary.svg',
        photos: [generalPortrait],
      }, options);
      const photosOnly = window.buildBuyNowItem({
        ...base,
        id: 'fallback-photos',
        photo: null,
        photos: [generalPortrait],
      }, options);
      const noPhoto = window.buildBuyNowItem({
        ...base,
        id: 'fallback-none',
        photo: null,
        photos: [],
      }, options);
      return [withPrimary.photo, photosOnly.photo, noPhoto.photo];
    }, { base: BUYER_COLOR_PRODUCT, generalPortrait: GENERAL_PORTRAIT });

    expect(result).toEqual([
      'https://dz-color-media.invalid/primary.svg',
      GENERAL_PORTRAIT,
      null,
    ]);
  });

  test('catalog refresh never clobbers a stored selected-color snapshot with the general cover', async ({ page }) => {
    await openBuyerColorProduct(page);

    const cart = await seedBuyerCartAndReload(page, {
      product_id: BUYER_COLOR_PRODUCT.id,
      seller_id: BUYER_COLOR_PRODUCT.seller_id,
      name: BUYER_COLOR_PRODUCT.name,
      price: BUYER_COLOR_PRODUCT.price,
      qty: 1,
      size: 'M',
      color: 'Чёрный',
      photo: BLACK_PORTRAIT,
    });

    expect(cart).toHaveLength(1);
    expect(cart[0].color).toBe('Чёрный');
    expect(cart[0].photo).toBe(BLACK_PORTRAIT);
  });

  test('legacy cart row without a photo still receives the current general cover on catalog refresh', async ({ page }) => {
    await openBuyerColorProduct(page);

    const cart = await seedBuyerCartAndReload(page, {
      product_id: BUYER_COLOR_PRODUCT.id,
      seller_id: BUYER_COLOR_PRODUCT.seller_id,
      name: BUYER_COLOR_PRODUCT.name,
      price: BUYER_COLOR_PRODUCT.price,
      qty: 1,
      size: 'M',
      color: 'Чёрный',
      photo: null,
    });

    expect(cart).toHaveLength(1);
    expect(cart[0].photo).toBe(GENERAL_LANDSCAPE);
  });

  test('client checkout authority excludes the presentation photo from send-order items', () => {
    const marketplaceSource = fsBuyerColorMedia.readFileSync(
      pathBuyerColorMedia.resolve(__dirname, '../../webapp/js/marketplace-app.js'),
      'utf8',
    );
    const start = marketplaceSource.indexOf('const orderItems = cart.map(item => ({');
    const end = marketplaceSource.indexOf('const body = {', start);
    expect(start).toBeGreaterThanOrEqual(0);
    expect(end).toBeGreaterThan(start);
    const orderItemsSource = marketplaceSource.slice(start, end);
    expect(orderItemsSource).toContain('id: item.product_id || item.id');
    expect(orderItemsSource).toContain('qty: item.qty');
    expect(orderItemsSource).toContain('size: item.size || null');
    expect(orderItemsSource).toContain('color: item.color || null');
    expect(orderItemsSource).not.toContain('photo');
  });
});
