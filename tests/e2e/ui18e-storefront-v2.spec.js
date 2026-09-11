const { test, expect } = require('@playwright/test');
const { prepareDzPage } = require('./telegram-fixture');

const SELLER = Object.freeze({
  id: 'ui18e-seller',
  shop_name: 'DZ Storefront Lab',
  slug: 'dz-storefront-lab',
  active: true,
  rating_avg: 4.8,
  reviews_count: 18,
  description: 'Одежда и обувь для UI18E E2E',
  merchandising: { visible: true, featured: true, position: 1 },
});

function item(id, name, category, price, previousPrice, day) {
  return {
    id,
    seller_id: SELLER.id,
    name,
    brand: 'DZ Lab',
    category,
    subcategory: category === 'clothes' ? 'Куртки' : 'Кеды',
    price,
    previous_price: previousPrice || null,
    description: `${name} storefront test product`,
    stock: 4,
    stock_status: 'in_stock',
    created_at: `2026-09-${String(day).padStart(2, '0')}T10:00:00Z`,
    extra_fields: { is_published: true, audience: 'unisex' },
    sellers: { ...SELLER },
  };
}

const STORE_PRODUCTS = Object.freeze([
  item('sf-c1', 'Базовая куртка', 'clothes', 3900, 4900, 1),
  item('sf-c2', 'Городская куртка', 'clothes', 5900, null, 2),
  item('sf-c3', 'Премиум куртка', 'clothes', 8900, 10900, 3),
  item('sf-c4', 'Лёгкая куртка', 'clothes', 4500, null, 4),
  item('sf-c5', 'Тёплая куртка', 'clothes', 7200, 8500, 5),
  item('sf-c6', 'Куртка Weekend', 'clothes', 6400, null, 6),
  item('sf-s1', 'Белые кеды', 'shoes', 5200, 6500, 7),
  item('sf-s2', 'Чёрные кеды', 'shoes', 6100, null, 8),
]);

async function openHome(page, colorScheme = 'light') {
  await prepareDzPage(page, { colorScheme, catalog: STORE_PRODUCTS, variants: [] });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle('DZ');
  await expect(page.locator('#dzHomeV2 .dz-home-store-rail')).toBeVisible();
  await expect(page.locator('#dzHomeV2 .dz-home-store-card')).toHaveCount(1);
}

async function openStoreFromHome(page) {
  await page.locator('#dzHomeV2 .dz-home-store-card').first().click();
  await expect(page.locator('#storefrontPage')).toBeVisible();
  await expect(page.locator('.dz-storefront-v2-title')).toHaveText('DZ Storefront Lab');
  await expect(page.locator('#homePage')).toBeHidden();
}

async function pressTelegramBack(page) {
  await page.evaluate(() => window.__DZ_E2E__.pressBack());
}

test.describe('UI18E Storefront V2', () => {
  test('product-first browse state survives PDP Telegram Back', async ({ page }) => {
    await openHome(page, 'light');
    await openStoreFromHome(page);

    const storefront = page.locator('#storefrontPage');
    await expect(storefront.locator('.dz-storefront-v2-product-card')).toHaveCount(8);
    await expect(storefront.locator('.dz-home-product-store')).toHaveCount(0);
    await expect(page.locator('#dzHomeV2')).toBeHidden();

    await storefront.locator('[data-category="clothes"]').click();
    await expect(storefront.locator('[data-category="clothes"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(storefront.locator('.dz-storefront-v2-product-card')).toHaveCount(6);

    const search = storefront.locator('.dz-storefront-v2-search-input');
    await search.fill('куртка');
    await expect(storefront.locator('.dz-storefront-v2-product-card')).toHaveCount(6);

    await storefront.locator('.dz-storefront-v2-filter').click();
    await expect(page.locator('#dzPlpFilterOverlay')).toBeVisible();
    await expect(page.locator('#dzPlpFilterBody [data-storefront-sort="true"]')).toBeVisible();
    await expect(page.locator('#dzPlpFilterBody [data-dz-filter-key="pickupCity"]')).toHaveCount(0);
    await page.locator('#dzPlpFilterBody [data-storefront-sort-option="price_desc"]').click();
    await page.locator('#dzPlpFilterApply').click();
    await expect(storefront.locator('.dz-storefront-v2-product-name').first()).toHaveText('Премиум куртка');

    await page.evaluate(() => window.scrollTo(0, 320));
    await storefront.locator('.dz-storefront-v2-product-card').nth(2).click();
    await expect(page.locator('#productPage')).toBeVisible();

    await pressTelegramBack(page);
    await expect(storefront).toBeVisible();
    await expect(storefront.locator('[data-category="clothes"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(storefront.locator('.dz-storefront-v2-search-input')).toHaveValue('куртка');
    await expect(storefront.locator('.dz-storefront-v2-product-name').first()).toHaveText('Премиум куртка');
  });

  test('store header keeps identity visible and shares directly', async ({ page }) => {
    await openHome(page, 'light');
    await openStoreFromHome(page);
    const storefront = page.locator('#storefrontPage');
    await expect(storefront.locator('.dz-storefront-v2-title')).toHaveText('DZ Storefront Lab');
    await expect(storefront.locator('.dz-storefront-v2-identity-copy .dz-storefront-v2-subscribe')).toBeVisible();
    const share = storefront.locator('.dz-storefront-v2-share');
    await expect(share).toBeVisible();
    await share.click();
    await expect(page.locator('#dzStorefrontActionsOverlay')).toHaveCount(0);
  });

  test('Stores-origin Back is atomic and never exposes Home between frames', async ({ page }) => {
    await openHome(page, 'dark');

    const storesSection = page.locator('#dzHomeV2 .dz-home-store-rail').locator('xpath=..');
    await storesSection.locator('.dz-home-section-more').click();
    await expect(page.locator('#storesPage')).toBeVisible();
    await expect(page.locator('#dzStoresList .dz-store-card')).toHaveCount(1);

    await page.locator('#dzStoresList .dz-store-card').click();
    await expect(page.locator('#storefrontPage')).toBeVisible();

    await page.evaluate(() => {
      const home = document.getElementById('homePage');
      window.__UI18E_HOME_FLASH__ = [];
      const sample = () => {
        const style = getComputedStyle(home);
        if (!home.hidden && style.display !== 'none' && style.visibility !== 'hidden') {
          window.__UI18E_HOME_FLASH__.push(performance.now());
        }
      };
      const observer = new MutationObserver(sample);
      observer.observe(home, { attributes: true, attributeFilter: ['style', 'hidden', 'aria-hidden', 'class'] });
      window.__UI18E_HOME_OBSERVER__ = observer;
      sample();
    });

    await pressTelegramBack(page);
    await expect(page.locator('#storesPage')).toBeVisible();
    await page.waitForTimeout(80);
    expect(await page.evaluate(() => window.__UI18E_HOME_FLASH__)).toEqual([]);

    await page.evaluate(() => window.__UI18E_HOME_OBSERVER__?.disconnect());
    await pressTelegramBack(page);
    await expect(page.locator('#homePage')).toBeVisible();
  });

  test('bottom navigation exits storefront and clears shop-scoped catalog context', async ({ page }) => {
    await openHome(page, 'light');
    await openStoreFromHome(page);

    await page.locator('#bottomNav [data-nav="profile"]').click();
    await expect(page.locator('#profilePage')).toBeVisible();
    await expect(page.locator('#storefrontPage')).toBeHidden();

    await expect.poll(async () => page.evaluate(() => window._shopSlug || '')).toBe('');
    await expect.poll(async () => page.evaluate(() => (window._catalog || []).length)).toBe(STORE_PRODUCTS.length);

    await page.locator('#bottomNav [data-nav="home"]').click();
    await expect(page.locator('#homePage')).toBeVisible();
    await expect(page.locator('#dzHomeV2 .dz-home-store-card')).toHaveCount(1);
  });
});
