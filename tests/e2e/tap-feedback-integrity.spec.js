const { test, expect } = require('@playwright/test');
const { prepareDzPage } = require('./telegram-fixture');

function transparentTapColor(value) {
  const normalized = String(value || '').replace(/\s+/g, '').toLowerCase();
  return normalized === 'transparent'
    || normalized === 'rgba(0,0,0,0)'
    || normalized === 'rgba(0,0,0,0.0)';
}

async function mountTapFixture(page) {
  await prepareDzPage(page, { colorScheme: 'light' });
  await page.goto('/index.html', { waitUntil: 'load' });
  await page.evaluate(() => {
    document.documentElement.setAttribute('data-nevo-theme', 'light');
    document.body.className = 'nevo-native-app theme-neutral';
    document.body.innerHTML = `
      <main style="padding:20px;display:grid;gap:18px">
        <section aria-label="home-search" style="display:grid;gap:10px">
          <button class="buyer-icon-btn" data-ui7="home-action" type="button">A</button>
          <button class="inline-search-result-item" data-ui7="search-result" type="button">
            <span class="inline-search-result-ph"></span>
            <span class="inline-search-result-info"><span class="inline-search-result-name">DZ search</span></span>
          </button>
          <button class="home-category-row" data-ui7="home-category" type="button">Категория</button>
          <button class="search-result-card" data-ui7="full-search-result" type="button">
            <span class="search-result-img"></span>
            <span class="search-result-body"><span class="search-result-name">DZ full search</span></span>
          </button>
        </section>

        <section class="native-catalog-page" style="padding:0;min-height:auto">
          <div class="native-products-grid">
            <button class="nv-catalog-card" data-ui7="catalog-card" type="button">
              <span class="nv-catalog-media"></span>
              <span class="nv-catalog-card-body">
                <span class="product-name">DZ catalog</span>
                <span class="nv-catalog-card-footer"><span class="product-price">9 900 ₽</span></span>
              </span>
            </button>
          </div>
        </section>

        <section id="productPage" data-dz-product-owner="dz-buyer-product" style="display:block;padding:0">
          <button class="dz-product-trust-row" data-ui7="pdp-row" type="button">
            <span class="dz-product-trust-copy"><strong>Доставка</strong><small>Проверенная строка PDP</small></span>
            <span class="dz-product-trust-arrow">›</span>
          </button>
        </section>

        <section>
          <button class="nv-primary-action" data-ui7="cart-action" type="button">Продолжить</button>
        </section>
      </main>`;
  });
}

async function styleSnapshot(locator) {
  return locator.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      backgroundColor: style.backgroundColor,
      tapHighlight: style.webkitTapHighlightColor,
      transform: style.transform,
    };
  });
}

async function pressedSnapshot(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  expect(box).not.toBeNull();
  const before = await styleSnapshot(locator);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.waitForTimeout(100);
  const pressed = await styleSnapshot(locator);
  await page.mouse.up();
  return { before, pressed };
}

test.describe('DZ UI-7 tap feedback integrity', () => {
  test('suppresses WebKit tap highlight across canonical buyer surfaces', async ({ page }) => {
    await mountTapFixture(page);

    for (const id of [
      'home-action',
      'search-result',
      'home-category',
      'full-search-result',
      'catalog-card',
      'pdp-row',
      'cart-action',
    ]) {
      const style = await styleSnapshot(page.locator(`[data-ui7="${id}"]`));
      expect(transparentTapColor(style.tapHighlight), `${id} tap highlight: ${style.tapHighlight}`).toBe(true);
    }
  });

  test('navigation rows do not flash grey while lightweight feedback remains elsewhere', async ({ page }) => {
    await mountTapFixture(page);

    const home = await pressedSnapshot(page, page.locator('[data-ui7="home-action"]'));
    expect(home.pressed.backgroundColor).toBe(home.before.backgroundColor);
    expect(home.pressed.transform).not.toBe(home.before.transform);

    for (const id of ['search-result', 'home-category', 'full-search-result']) {
      const state = await pressedSnapshot(page, page.locator(`[data-ui7="${id}"]`));
      expect(state.pressed.backgroundColor, `${id} must keep its idle background while pressed`).toBe(state.before.backgroundColor);
    }

    const catalog = await pressedSnapshot(page, page.locator('[data-ui7="catalog-card"]'));
    expect(catalog.pressed.backgroundColor).toBe(catalog.before.backgroundColor);
    expect(catalog.pressed.transform).not.toBe(catalog.before.transform);

    const pdp = await pressedSnapshot(page, page.locator('[data-ui7="pdp-row"]'));
    expect(transparentTapColor(pdp.pressed.tapHighlight)).toBe(true);

    const cart = await pressedSnapshot(page, page.locator('[data-ui7="cart-action"]'));
    expect(transparentTapColor(cart.pressed.tapHighlight)).toBe(true);
    expect(cart.pressed.transform).not.toBe(cart.before.transform);
  });
});
