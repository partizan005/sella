const { test, expect } = require('@playwright/test');

const PIXEL = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Z8WQAAAAASUVORK5CYII=',
  'base64'
);

async function installFrameFixture(page) {
  await page.route('**/lab/scroll-video/frames/manifest.json', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ frameCount: 3, pattern: 'frame_%04d.webp' }),
    });
  });

  await page.route('**/lab/scroll-video/frames/frame_*.webp', async (route) => {
    await route.fulfill({ status: 200, contentType: 'image/png', body: PIXEL });
  });
}

test.describe('DZ scroll-video lab', () => {
  test('scrubs from first to last frame and back without leaving the isolated lab route', async ({ page }) => {
    await installFrameFixture(page);

    const response = await page.goto('/lab/scroll-video/', { waitUntil: 'domcontentloaded' });
    expect(response && response.status()).toBe(200);

    const root = page.locator('[data-scroll-video-lab]');
    const canvas = page.locator('canvas[data-scroll-video-canvas]');

    await expect(root).toHaveAttribute('data-state', 'ready');
    await expect(canvas).toBeVisible();
    await expect(root).toHaveAttribute('data-current-frame', '0');

    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await expect.poll(async () => Number(await root.getAttribute('data-current-frame'))).toBe(2);

    await page.evaluate(() => window.scrollTo(0, 0));
    await expect.poll(async () => Number(await root.getAttribute('data-current-frame'))).toBe(0);

    expect(new URL(page.url()).pathname).toBe('/lab/scroll-video/');
  });

  test('honors reduced motion by holding the first frame', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await installFrameFixture(page);
    await page.goto('/lab/scroll-video/', { waitUntil: 'domcontentloaded' });

    const root = page.locator('[data-scroll-video-lab]');
    await expect(root).toHaveAttribute('data-state', 'ready');
    await expect(root).toHaveAttribute('data-reduced-motion', 'true');

    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(150);
    await expect(root).toHaveAttribute('data-current-frame', '0');
  });

  test('fails closed when no generated frame manifest exists', async ({ page }) => {
    await page.goto('/lab/scroll-video/', { waitUntil: 'domcontentloaded' });
    const root = page.locator('[data-scroll-video-lab]');
    await expect(root).toHaveAttribute('data-state', 'missing-media');
    await expect(page.locator('canvas[data-scroll-video-canvas]')).toHaveCount(1);
  });
});
