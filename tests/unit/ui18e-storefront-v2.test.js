const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

let api = null;
try {
  api = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));
} catch (_) {}

function expectApi() {
  assert.ok(api, 'Storefront V2 module must exist');
  return api;
}

function product(overrides = {}) {
  return Object.assign({
    id: 'p-' + Math.random(),
    category: 'clothes',
    name: 'Футболка',
    brand: 'DZ',
    article: 'A-1',
    description: 'Описание',
    price: 1000,
    previous_price: null,
    created_at: '2026-09-10T10:00:00Z',
    stock: 3,
    stock_status: 'in_stock',
    extra_fields: { is_published: true },
    sellers: { id: 7, slug: 'shop', shop_name: 'Shop DZ' }
  }, overrides);
}

test('deriveStoreCategories keeps Catalog V2 order and only eligible categories', () => {
  const { deriveStoreCategories } = expectApi();
  const result = deriveStoreCategories([
    product({ category: 'perfume', name: 'Парфюм' }),
    product({ category: 'shoes', name: 'Кеды' }),
    product({ category: 'clothes', name: 'Футболка' }),
    product({ category: 'beauty', stock: 0, stock_status: 'out_of_stock' }),
    product({ category: 'accessories', extra_fields: { is_published: false } }),
    product({ category: 'unknown' })
  ]);
  assert.deepEqual(result, [
    { key: 'clothes', label: 'Одежда', count: 1 },
    { key: 'shoes', label: 'Обувь', count: 1 },
    { key: 'perfume', label: 'Парфюмерия', count: 1 }
  ]);
});

test('calculateDiscountPercent validates, rounds and clamps price data', () => {
  const { calculateDiscountPercent } = expectApi();
  assert.equal(calculateDiscountPercent({ price: 800, previous_price: 1000 }), 20);
  assert.equal(calculateDiscountPercent({ price: '749', previous_price: '999' }), 25);
  assert.equal(calculateDiscountPercent({ price: 0, previous_price: 1000 }), 0);
  assert.equal(calculateDiscountPercent({ price: 1000, previous_price: 1000 }), 0);
  assert.equal(calculateDiscountPercent({ price: 1100, previous_price: 1000 }), 0);
  assert.equal(calculateDiscountPercent({ price: 1, previous_price: 100000 }), 99);
});

test('deriveDiscountPromo requires two real discounts and max at least 15 percent', () => {
  const { deriveDiscountPromo } = expectApi();
  assert.equal(deriveDiscountPromo([
    product({ id: 'a', price: 900, previous_price: 1000 }),
    product({ id: 'b', price: 950, previous_price: 1000 })
  ]), null);
  assert.equal(deriveDiscountPromo([
    product({ id: 'a', price: 700, previous_price: 1000 })
  ]), null);
  const promo = deriveDiscountPromo([
    product({ id: 'a', price: 850, previous_price: 1000 }),
    product({ id: 'b', price: 600, previous_price: 1000 }),
    product({ id: 'c', price: 1000, previous_price: 1000 })
  ]);
  assert.equal(promo.visible, true);
  assert.equal(promo.maxDiscount, 40);
  assert.equal(promo.title, 'Скидки до 40%');
  assert.deepEqual(promo.productIds, ['b', 'a']);
});

test('filterStoreProducts keeps all-category query shop-scoped and sorts globally', () => {
  const { filterStoreProducts } = expectApi();
  const items = [
    product({ id: '1', category: 'clothes', name: 'Белая рубашка', price: 2000, created_at: '2026-09-01T00:00:00Z' }),
    product({ id: '2', category: 'shoes', name: 'Белые кеды', price: 3000, created_at: '2026-09-02T00:00:00Z' }),
    product({ id: '3', category: 'perfume', name: 'Аромат', price: 5000, created_at: '2026-09-03T00:00:00Z' })
  ];
  const result = filterStoreProducts(items, { category: 'all', query: 'бел', sortBy: 'price_desc', filters: {} });
  assert.deepEqual(result.map(item => item.id), ['2', '1']);
});

test('filterStoreProducts delegates category-specific filter semantics to DZ_PLP_FILTERS', () => {
  const { filterStoreProducts } = expectApi();
  const items = [product({ id: 'c1', category: 'clothes' }), product({ id: 's1', category: 'shoes' })];
  const calls = [];
  const plpApi = {
    applyCatalogState(source, state, category) {
      calls.push({ source, state, category });
      return source.filter(item => item.category === category).slice().reverse();
    }
  };
  const result = filterStoreProducts(items, { category: 'clothes', query: '', sortBy: 'newest', filters: {} }, plpApi);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].category, 'clothes');
  assert.strictEqual(calls[0].source, items);
  assert.deepEqual(result.map(item => item.id), ['c1']);
});

test('buildStorefrontModel exposes truthful optional identity and current visible count', () => {
  const { buildStorefrontModel } = expectApi();
  const shop = {
    id: 7,
    slug: 'shop',
    shop_name: '  Магазин DZ  ',
    logo: 'https://cdn.example/logo.png',
    description: '  Короткое описание  ',
    rating_avg: 4.8,
    reviews_count: 12,
    delivery_text: '',
    returns_text: null
  };
  const model = buildStorefrontModel(shop, [
    product({ id: '1', category: 'clothes', name: 'Рубашка' }),
    product({ id: '2', category: 'shoes', name: 'Кеды' })
  ], { category: 'clothes', query: '', sortBy: 'newest', filters: {} });
  assert.equal(model.shop.name, 'Магазин DZ');
  assert.equal(model.shop.description, 'Короткое описание');
  assert.equal(model.shop.showRating, true);
  assert.equal(model.shop.rating, 4.8);
  assert.equal(model.shop.reviewsCount, 12);
  assert.equal(model.productCount, 1);
  assert.equal(model.shop.delivery, '');
  assert.equal(model.shop.returns, '');
  assert.deepEqual(model.categories.map(item => item.key), ['clothes', 'shoes']);
});

test('buildStorefrontModel hides rating when reviews are absent', () => {
  const { buildStorefrontModel } = expectApi();
  const model = buildStorefrontModel({ shop_name: 'DZ', rating_avg: 5, reviews_count: 0 }, [product()], { category: 'all' });
  assert.equal(model.shop.showRating, false);
  assert.equal(model.shop.reviewsCount, 0);
});
