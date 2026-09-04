const { test, expect } = require('@playwright/test');
const {
  SELLER_PROFILE,
  prepareDzSellerPage,
} = require('./seller-fixture');

async function installVisualViewportMock(page) {
  await page.addInitScript(() => {
    class DZVisualViewport extends EventTarget {
      constructor() {
        super();
        this.width = window.innerWidth || 390;
        this.height = window.innerHeight || 844;
        this.offsetTop = 0;
        this.offsetLeft = 0;
        this.pageTop = 0;
        this.pageLeft = 0;
        this.scale = 1;
      }
    }
    const viewport = new DZVisualViewport();
    Object.defineProperty(window, 'visualViewport', {
      configurable: true,
      get: () => viewport,
    });
    window.__DZ_TEST_VISUAL_VIEWPORT__ = viewport;
  });
}

async function openSellerProductEditor(page) {
  await page.goto('/index.html?page=profile', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect(page.locator('#profilePage')).toBeVisible();

  await expect.poll(async () => page.evaluate(() => Boolean(
    window._currentSellerProfile
    && window.NEVO_SELLER_WORKSPACE
    && window.NEVO_SELLER_PRODUCTS
  ))).toBe(true);

  const sellerEntry = page.locator('#profileSellerEntry');
  await sellerEntry.locator('button').click();
  await expect(page.locator('#profileSellerName')).toHaveText(SELLER_PROFILE.shop_name);

  const productsRow = page.locator('#sellerWorkspacePage .sn-settings-row').filter({
    hasText: 'Товары',
  }).first();
  await productsRow.click();

  const productCard = page.locator('[data-seller-workspace-panel="products"] .swp-product-card').first();
  await productCard.locator('.swp-product-open').click();

  const editor = page.locator('.swp-editor-overlay');
  await expect(editor).toBeVisible();
  await expect(editor).toHaveAttribute('aria-hidden', 'false');
  return editor;
}

test('seller editor keeps save reachable above keyboard and releases focus before save', async ({ page }) => {
  await installVisualViewportMock(page);
  await prepareDzSellerPage(page, { colorScheme: 'dark' });
  const editor = await openSellerProductEditor(page);

  await expect.poll(async () => page.evaluate(() => (
    document.documentElement.dataset.dzSellerKeyboardSafety || ''
  ))).toBe('UI6.0');

  const description = editor.locator('.swp-textarea').first();
  await description.focus();
  await expect(description).toBeFocused();

  const expectedOffset = await page.evaluate(() => {
    const viewport = window.__DZ_TEST_VISUAL_VIEWPORT__;
    const layoutHeight = document.documentElement.clientHeight || window.innerHeight;
    viewport.height = Math.max(320, layoutHeight - 280);
    viewport.offsetTop = 0;
    viewport.dispatchEvent(new Event('resize'));
    return Math.max(0, layoutHeight - viewport.height);
  });
  expect(expectedOffset).toBeGreaterThan(0);

  await expect(editor).toHaveAttribute('data-dz-keyboard-open', 'true');
  await expect.poll(async () => editor.evaluate((node) => (
    parseFloat(getComputedStyle(node).getPropertyValue('--dz-seller-keyboard-offset')) || 0
  ))).toBeGreaterThan(0);

  const footer = editor.locator('.swp-editor-footer');
  await expect.poll(async () => footer.evaluate((node) => (
    parseFloat(getComputedStyle(node).bottom) || 0
  ))).toBeGreaterThan(0);

  const scroll = editor.locator('.swp-editor-scroll');
  await expect.poll(async () => scroll.evaluate((node) => (
    parseFloat(getComputedStyle(node).paddingBottom) || 0
  ))).toBeGreaterThan(120);

  await editor.locator('.swp-save-button').dispatchEvent('pointerdown');
  await expect.poll(async () => page.evaluate(() => {
    const active = document.activeElement;
    return !(active && active.closest && active.closest('.swp-editor-sheet'));
  })).toBe(true);

  await page.evaluate(() => {
    const viewport = window.__DZ_TEST_VISUAL_VIEWPORT__;
    viewport.height = document.documentElement.clientHeight || window.innerHeight;
    viewport.offsetTop = 0;
    viewport.dispatchEvent(new Event('resize'));
  });

  await expect(editor).toHaveAttribute('data-dz-keyboard-open', 'false');
  await expect.poll(async () => footer.evaluate((node) => (
    parseFloat(getComputedStyle(node).bottom) || 0
  ))).toBe(0);
});
