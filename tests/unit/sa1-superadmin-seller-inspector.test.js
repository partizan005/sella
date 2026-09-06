const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const modulePath = path.join(__dirname, '../../webapp/js/dz-superadmin-seller-inspector.js');
const inspector = require(modulePath);

test('seller inspector reads the selected seller and products through authenticated read endpoints', async () => {
  const calls = [];
  const rendered = [];
  const controller = inspector.createController({
    getInitData: () => 'signed-init-data',
    requestJson: async (endpoint, payload) => {
      calls.push({ endpoint, payload });
      if (endpoint === '/seller-profile') {
        return { ok: true, seller: { id: 88, shop_name: 'DZ Shop' } };
      }
      if (endpoint === '/seller-products') {
        return {
          ok: true,
          products: [{ id: 5, name: 'Sneakers' }],
          variants: [{ id: 9, product_id: 5, size: '42', color: 'Black', stock: 3 }],
        };
      }
      throw new Error(`unexpected endpoint ${endpoint}`);
    },
    view: {
      showLoading() {},
      render(payload) { rendered.push(payload); },
      renderError() {},
      close() {},
    },
  });

  await controller.open(88);

  assert.deepEqual(calls, [
    {
      endpoint: '/seller-profile',
      payload: { init_data: 'signed-init-data', seller_id: '88' },
    },
    {
      endpoint: '/seller-products',
      payload: { init_data: 'signed-init-data', seller_id: '88' },
    },
  ]);
  assert.equal(rendered.length, 1);
  assert.equal(rendered[0].seller.id, 88);
  assert.equal(rendered[0].products[0].id, 5);
  assert.equal(rendered[0].variants[0].stock, 3);
});

test('seller inspector stays read-only and does not navigate into seller admin', () => {
  const source = fs.readFileSync(modulePath, 'utf8');
  assert.doesNotMatch(source, /\/seller-action|\/product\/create|\/product\/update|\/product\/delete/);
  assert.doesNotMatch(source, /admin\.html|window\.location|location\.assign|location\.href/);
});

test('seller inspector escapes seller and product text before rendering HTML', () => {
  const html = inspector.renderInspectorHtml({
    seller: {
      id: 88,
      shop_name: '<img src=x onerror=alert(1)>',
      username: 'seller_name',
      telegram_id: '222',
      status: 'active',
      plan: 'basic',
    },
    products: [{
      id: 5,
      name: '<script>alert(1)</script>',
      price: 2490,
      article: 'DZ-5',
      extra_fields: { is_published: true },
    }],
    variants: [],
  });

  assert.doesNotMatch(html, /<script>|<img src=x/i);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
});

test('seller inspector exposes retry on recoverable read failure', async () => {
  let attempts = 0;
  let retry = null;
  const controller = inspector.createController({
    getInitData: () => 'signed-init-data',
    requestJson: async () => {
      attempts += 1;
      if (attempts <= 2) throw new Error('network');
      return attempts === 3
        ? { ok: true, seller: { id: 88, shop_name: 'Recovered' } }
        : { ok: true, products: [], variants: [] };
    },
    view: {
      showLoading() {},
      render() {},
      renderError(_error, retryFn) { retry = retryFn; },
      close() {},
    },
  });

  await controller.open(88);
  assert.equal(typeof retry, 'function');
  await retry();
  assert.equal(attempts, 4);
});

test('frontend composition loads SA-1 inspector only for superadmin surfaces', () => {
  const compositionPath = path.join(__dirname, '../../webapp/js/frontend-composition.js');
  const source = fs.readFileSync(compositionPath, 'utf8');
  assert.match(source, /DZ_SUPERADMIN_SELLER_INSPECTOR_BUILD\s*=\s*'SA1\.0'/);
  assert.match(source, /function loadDzSuperadminSellerInspector\(\)\s*\{[\s\S]*?if \(!isSuperadmin\) return;/);
  assert.match(source, /\.\/css\/dz-superadmin-seller-inspector\.css\?v=/);
  assert.match(source, /\.\/js\/dz-superadmin-seller-inspector\.js\?v=/);
  assert.match(source, /loadDzSuperadminSellerInspector\(\);/);
});

test('seller inspector counts shared stock pools once and keeps exact variant detail visible', () => {
  const html = inspector.renderInspectorHtml({
    seller: { id: 88, shop_name: 'DZ Shop' },
    products: [{ id: 5, name: 'Sneakers', price: 2490 }],
    variants: [
      { id: 1, product_id: 5, size: '41', color: 'Black', stock: 3, stock_pool_id: 'pool-a' },
      { id: 2, product_id: 5, size: '42', color: 'Black', stock: 3, stock_pool_id: 'pool-a' },
      { id: 3, product_id: 5, size: '43', color: 'White', stock: 2, stock_pool_id: null },
    ],
  });

  assert.match(html, /Физ\. остаток: 5/);
  assert.match(html, /41 · Black · 3 шт/);
  assert.match(html, /42 · Black · 3 шт/);
  assert.match(html, /43 · White · 2 шт/);
});

test('seller inspector does not load seller-controlled external image hosts', () => {
  const html = inspector.renderInspectorHtml({
    seller: { id: 88, shop_name: 'DZ Shop', logo: 'https://evil.example/tracker.png' },
    products: [{ id: 5, name: 'Sneakers', photo: 'https://evil.example/product.png' }],
    variants: [],
  });
  assert.doesNotMatch(html, /evil\.example/);
});
