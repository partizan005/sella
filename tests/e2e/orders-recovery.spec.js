const { test, expect } = require('@playwright/test');
const {
  BUYER_PRODUCT,
  BUYER_VARIANTS,
  prepareDzPage,
} = require('./telegram-fixture');

function orderFixture({
  id,
  checkoutId,
  status,
  releaseReason = null,
  createdAt = '2026-09-03T08:00:00Z',
}) {
  return {
    id,
    checkout_id: checkoutId,
    seller_id: BUYER_PRODUCT.seller_id,
    shop_name: BUYER_PRODUCT.sellers.shop_name,
    items: [
      {
        id: BUYER_PRODUCT.id,
        name: BUYER_PRODUCT.name,
        brand: BUYER_PRODUCT.brand,
        photo: null,
        qty: 1,
        price: BUYER_PRODUCT.price,
        size: 'M',
        color: 'Чёрный',
      },
    ],
    total: BUYER_PRODUCT.price,
    status,
    created_at: createdAt,
    buyer_name: 'DZ E2E Buyer',
    buyer_phone: '+79991234567',
    buyer_address: 'Махачкала',
    delivery_method: 'pickup',
    payment_method: 'ask_seller',
    reservation_expires_at: null,
    inventory_state: status.includes('Отмен') ? 'released' : 'confirmed',
    reservation_confirmed_at: status.includes('Выполн') ? createdAt : null,
    inventory_released_at: status.includes('Отмен') ? createdAt : null,
    inventory_release_reason: releaseReason,
  };
}

async function openOrders(page, orders, colorScheme = 'light') {
  await prepareDzPage(page, {
    colorScheme,
    catalog: [BUYER_PRODUCT],
    variants: BUYER_VARIANTS,
    orders,
  });
  await page.goto('/index.html', { waitUntil: 'domcontentloaded' });
  await page.evaluate(async () => {
    await window.openOrders();
  });
  await expect(page.locator('#ordersPage')).toBeVisible();
  await expect(page.locator('#orderTabContent .nv-order-card')).toHaveCount(orders.length);
}

function cardByOrderSuffix(page, suffix) {
  return page.locator('#orderTabContent .nv-order-card').filter({ hasText: suffix });
}

test.describe('DZ orders recovery UX', () => {
  test('shows neutral order numbers and semantic status without legacy brand or emoji', async ({ page }) => {
    const completed = orderFixture({
      id: 'NV-A1B2C3D4E5',
      checkoutId: '11111111-2222-3333-4444-555555555555',
      status: '✔️ Выполнен',
    });
    const cancelled = orderFixture({
      id: 'NV-Z9Y8X7W6V5',
      checkoutId: 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
      status: '❌ Отменён',
      releaseReason: 'seller_cancelled',
      createdAt: '2026-09-02T08:00:00Z',
    });

    await openOrders(page, [completed, cancelled]);

    const content = page.locator('#orderTabContent');
    await expect(content).not.toContainText('NV-');
    await expect(content).not.toContainText('✔️');
    await expect(content).not.toContainText('❌');
    await expect(content).not.toContainText('📦');
    await expect(content).not.toContainText('🚚');

    const completedCard = cardByOrderSuffix(page, 'A1B2C3D4E5');
    const cancelledCard = cardByOrderSuffix(page, 'Z9Y8X7W6V5');
    await expect(completedCard).toContainText('Заказ #A1B2C3D4E5');
    await expect(cancelledCard).toContainText('Заказ #Z9Y8X7W6V5');

    const completedStatus = completedCard.locator('.order-history-status');
    const cancelledStatus = cancelledCard.locator('.order-history-status');
    await expect(completedStatus).toHaveText('Выполнен');
    await expect(cancelledStatus).toHaveText('Отменён');
    await expect(completedStatus.locator('svg')).toHaveCount(1);
    await expect(cancelledStatus.locator('svg')).toHaveCount(1);
    await expect(completedStatus.locator('svg')).toHaveAttribute('data-nevo-icon', 'badge-check');
    await expect(cancelledStatus.locator('svg')).toHaveAttribute('data-nevo-icon', 'circle-x');
  });

  test('uses safe cancellation context and never exposes technical inventory reason', async ({ page }) => {
    const sellerCancelled = orderFixture({
      id: 'NV-CANCEL0001',
      checkoutId: '10000000-0000-0000-0000-000000000001',
      status: '❌ Отменён',
      releaseReason: 'seller_cancelled',
    });
    const repairedLegacy = orderFixture({
      id: 'NV-CANCEL0002',
      checkoutId: '10000000-0000-0000-0000-000000000002',
      status: '❌ Отменён',
      releaseReason: 'repair_cancelled_status_encoding',
      createdAt: '2026-09-02T08:00:00Z',
    });

    await openOrders(page, [sellerCancelled, repairedLegacy]);

    const sellerCard = cardByOrderSuffix(page, 'CANCEL0001');
    const repairCard = cardByOrderSuffix(page, 'CANCEL0002');
    await expect(sellerCard.locator('.nv-order-cancel-context')).toHaveText('Отменён продавцом');
    await expect(repairCard.locator('.nv-order-cancel-context')).toHaveCount(0);
    await expect(page.locator('#orderTabContent')).not.toContainText('seller_cancelled');
    await expect(page.locator('#orderTabContent')).not.toContainText('repair_cancelled_status_encoding');
  });

  test('replaces cancelled progress with recovery action while completed orders keep repeat semantics', async ({ page }) => {
    const completed = orderFixture({
      id: 'NV-REPEAT0001',
      checkoutId: '20000000-0000-0000-0000-000000000001',
      status: '✔️ Выполнен',
    });
    const cancelled = orderFixture({
      id: 'NV-REPEAT0002',
      checkoutId: '20000000-0000-0000-0000-000000000002',
      status: '❌ Отменён',
      releaseReason: 'seller_cancelled',
      createdAt: '2026-09-02T08:00:00Z',
    });

    await openOrders(page, [completed, cancelled]);

    const completedCard = cardByOrderSuffix(page, 'REPEAT0001');
    const cancelledCard = cardByOrderSuffix(page, 'REPEAT0002');
    await expect(completedCard.locator('.nv-order-progress')).toHaveCount(1);
    await expect(cancelledCard.locator('.nv-order-progress')).toHaveCount(0);
    await expect(completedCard.locator('.nv-order-repeat')).toContainText('Повторить заказ');
    await expect(cancelledCard.locator('.nv-order-repeat')).toContainText('Добавить товары снова');

    await cancelledCard.locator('.nv-order-repeat').click();
    await expect(page.locator('#cartPage')).toBeVisible();
    await expect(page.locator('#cartBadge')).toHaveText('1');
    await expect(page.locator('#cartItems')).toContainText(BUYER_PRODUCT.name);
  });

  test('keeps compact order items inside the iPhone viewport in dark mode', async ({ page }) => {
    const completed = orderFixture({
      id: 'NV-COMPACT001',
      checkoutId: '30000000-0000-0000-0000-000000000001',
      status: '✔️ Выполнен',
    });

    await openOrders(page, [completed], 'dark');

    const mediaDiagnostics = await page.locator('.nv-order-item-media').first().evaluate(element => {
      const computed = getComputedStyle(element);
      const matches = [];
      for (const sheet of Array.from(document.styleSheets)) {
        let rules;
        try {
          rules = Array.from(sheet.cssRules || []);
        } catch (_) {
          continue;
        }
        for (const rule of rules) {
          if (!rule.selectorText || !rule.style)
            continue;
          let matched = false;
          try {
            matched = element.matches(rule.selectorText);
          } catch (_) {
            matched = false;
          }
          if (!matched)
            continue;
          const interesting = ['height', 'min-height', 'max-height', 'padding', 'padding-top', 'padding-bottom', 'border', 'border-top-width', 'border-bottom-width', 'box-sizing'];
          const declarations = {};
          for (const property of interesting) {
            const value = rule.style.getPropertyValue(property);
            if (value)
              declarations[property] = value + (rule.style.getPropertyPriority(property) ? ' !important' : '');
          }
          if (Object.keys(declarations).length) {
            matches.push({
              href: sheet.href || 'inline',
              selector: rule.selectorText,
              declarations,
            });
          }
        }
      }
      return {
        rectHeight: element.getBoundingClientRect().height,
        computed: {
          height: computed.height,
          minHeight: computed.minHeight,
          maxHeight: computed.maxHeight,
          paddingTop: computed.paddingTop,
          paddingBottom: computed.paddingBottom,
          borderTopWidth: computed.borderTopWidth,
          borderBottomWidth: computed.borderBottomWidth,
          boxSizing: computed.boxSizing,
        },
        matches,
      };
    });
    console.log('ORDER_MEDIA_DIAGNOSTICS=' + JSON.stringify(mediaDiagnostics));

    const mediaBox = await page.locator('.nv-order-item-media').first().boundingBox();
    expect(mediaBox).not.toBeNull();
    expect(mediaBox.height).toBeLessThanOrEqual(64);

    const viewport = await page.evaluate(() => ({
      width: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }));
    expect(viewport.scrollWidth).toBeLessThanOrEqual(viewport.width);
  });
});
