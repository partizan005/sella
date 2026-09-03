const { test, expect } = require('@playwright/test');

async function mountCatalogGeometryFixture(page) {
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await page.evaluate(() => {
    document.body.classList.add('nevo-native-app');
    document.body.innerHTML = `
      <main class="native-catalog-page">
        <section class="native-products-grid" data-geometry-fixture>
          <article class="nv-catalog-card" data-card="rich">
            <div class="nv-catalog-media"></div>
            <div class="nv-catalog-card-body">
              <div class="product-brand">LOCOMOTIVE</div>
              <div class="product-name">Рубашка с длинным названием в две строки</div>
              <div class="nv-catalog-card-footer">
                <div class="product-price">4 000 ₽ <span class="old-price">6 300 ₽</span></div>
              </div>
            </div>
          </article>
          <article class="nv-catalog-card" data-card="plain">
            <div class="nv-catalog-media"></div>
            <div class="nv-catalog-card-body">
              <div class="product-name">Вдаль</div>
              <div class="nv-catalog-card-footer">
                <div class="product-price">3 333 ₽</div>
              </div>
            </div>
          </article>
        </section>
      </main>`;
  });
}

test.describe('DZ catalog card geometry', () => {
  test('keeps cards and current-price baselines aligned despite optional metadata', async ({ page }) => {
    await mountCatalogGeometryFixture(page);

    const geometry = await page.evaluate(() => {
      const rich = document.querySelector('[data-card="rich"]');
      const plain = document.querySelector('[data-card="plain"]');
      const richPrice = rich.querySelector('.product-price');
      const plainPrice = plain.querySelector('.product-price');
      const richRect = rich.getBoundingClientRect();
      const plainRect = plain.getBoundingClientRect();
      const richPriceRect = richPrice.getBoundingClientRect();
      const plainPriceRect = plainPrice.getBoundingClientRect();
      return {
        richHeight: richRect.height,
        plainHeight: plainRect.height,
        richBottom: richRect.bottom,
        plainBottom: plainRect.bottom,
        richPriceTop: richPriceRect.top,
        plainPriceTop: plainPriceRect.top,
      };
    });

    expect(Math.abs(geometry.richHeight - geometry.plainHeight)).toBeLessThanOrEqual(1);
    expect(Math.abs(geometry.richBottom - geometry.plainBottom)).toBeLessThanOrEqual(1);
    expect(Math.abs(geometry.richPriceTop - geometry.plainPriceTop)).toBeLessThanOrEqual(1);
  });

  test('keeps the canonical 3:4 media ratio', async ({ page }) => {
    await mountCatalogGeometryFixture(page);
    const media = page.locator('[data-card="rich"] .nv-catalog-media');
    const box = await media.boundingBox();
    expect(box).not.toBeNull();
    expect(Math.abs((box.width / box.height) - (3 / 4))).toBeLessThan(0.01);
  });
});
