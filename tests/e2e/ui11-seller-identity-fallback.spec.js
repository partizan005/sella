const fs = require('fs');
const path = require('path');
const { test, expect } = require('@playwright/test');
const { prepareDzPage } = require('./telegram-fixture');

const ROOT = path.resolve(__dirname, '..', '..');

function source(relativePath) {
  return fs.readFileSync(path.join(ROOT, relativePath), 'utf8');
}

test.describe('DZ UI-11 seller identity fallback integrity', () => {
  test('canonical identity owner resolves logo, shop initial, then neutral store fallback', async ({ page }) => {
    await prepareDzPage(page, { colorScheme: 'light' });
    await page.goto('/index.html', { waitUntil: 'load' });

    const result = await page.evaluate(() => {
      const identity = window.DZ_SELLER_IDENTITY;
      if (!identity || typeof identity.resolve !== 'function') return null;
      return {
        logo: identity.resolve({ shop_name: 'Atlas', logo: 'https://example.com/logo.png' }),
        initial: identity.resolve({ shop_name: 'Atlas', logo: '' }),
        store: identity.resolve({ shop_name: '', logo: '' }),
      };
    });

    expect(result).not.toBeNull();
    expect(result.logo).toMatchObject({ kind: 'image', url: 'https://example.com/logo.png' });
    expect(result.initial).toEqual({ kind: 'initial', text: 'A' });
    expect(result.store).toEqual({ kind: 'icon', icon: 'store' });
  });

  test('legacy seller hero seeds a neutral store fallback instead of a legacy brand letter', () => {
    const html = source('webapp/index.html');
    const match = html.match(/<div[^>]*id=["']profileSellerLogo["'][^>]*>([\s\S]*?)<\/div>/i);

    expect(match, 'profileSellerLogo must exist in the canonical marketplace shell').not.toBeNull();
    expect(match[1].trim()).not.toBe('N');
    expect(match[1]).toContain('data-dz-seller-store-fallback');
  });

  test('seller identity surfaces delegate fallback selection to the canonical owner', () => {
    const files = [
      'webapp/js/marketplace-app.js',
      'webapp/js/seller-workspace-profile.js',
      'webapp/js/seller-workspace-telegram.js',
    ];

    for (const file of files) {
      expect(source(file), `${file} must use the UI-11 identity owner`).toContain('DZ_SELLER_IDENTITY');
    }
  });
});
