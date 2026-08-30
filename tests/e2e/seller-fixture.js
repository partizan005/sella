const {
  MOCK_INIT_DATA,
  MOCK_USER,
  installTelegramMock,
} = require('./telegram-fixture');

const SELLER_PROFILE = Object.freeze({
  id: 'e2e-seller-1',
  telegram_id: String(MOCK_USER.id),
  username: 'dz_e2e_shop',
  shop_name: 'DZ E2E Seller Shop',
  slug: 'dz-e2e-seller-shop',
  description: 'Deterministic Playwright seller workspace fixture.',
  status: 'active',
  active: true,
  plan: 'business',
  plan_expires_at: '2099-01-01T00:00:00Z',
  pickup_city: 'Махачкала',
  pickup_address: 'ул. Тестовая, 1',
  logo: null,
});

const SELLER_PRODUCT_PHOTO = [
  'https://afuqlhopqxuxiyrmckwo.supabase.co',
  '/storage/v1/object/public/products/sellers/e2e-seller-1/product-images/e2e-product.jpg',
].join('');

const SELLER_PRODUCT = Object.freeze({
  id: 'e2e-seller-product-1',
  seller_id: SELLER_PROFILE.id,
  seller_username: SELLER_PROFILE.username,
  name: 'DZ Seller E2E Hoodie',
  brand: 'DZ Test',
  price: 9900,
  previous_price: 11900,
  category: 'clothes',
  subcategory: 'Худи',
  description: 'Seller E2E product used only by deterministic browser tests.',
  sizes: 'M,L',
  colors: 'Чёрный,Белый',
  stock: 0,
  size_stock: { M: 4, L: 2 },
  specs: { Материал: 'Хлопок' },
  extra_fields: {
    audience: 'men',
    is_published: true,
    size_behavior: 'true_to_size',
    size_scheme: 'clothes_intl',
  },
  is_halal: false,
  photo: SELLER_PRODUCT_PHOTO,
  photos: [SELLER_PRODUCT_PHOTO],
  video_url: null,
  created_at: '2026-08-27T00:00:00Z',
});

const SELLER_VARIANTS = Object.freeze([
  {
    id: 'e2e-seller-variant-m-black',
    product_id: SELLER_PRODUCT.id,
    size: 'M',
    color: 'Чёрный',
    stock: 3,
    is_unassigned: false,
    stock_pool_id: null,
  },
  {
    id: 'e2e-seller-variant-m-white',
    product_id: SELLER_PRODUCT.id,
    size: 'M',
    color: 'Белый',
    stock: 1,
    is_unassigned: false,
    stock_pool_id: null,
  },
  {
    id: 'e2e-seller-variant-l-black',
    product_id: SELLER_PRODUCT.id,
    size: 'L',
    color: 'Чёрный',
    stock: 2,
    is_unassigned: false,
    stock_pool_id: null,
  },
  {
    id: 'e2e-seller-variant-l-white',
    product_id: SELLER_PRODUCT.id,
    size: 'L',
    color: 'Белый',
    stock: 0,
    is_unassigned: false,
    stock_pool_id: null,
  },
]);

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function requestBody(request) {
  try {
    return request.postDataJSON();
  } catch (_) {
    return null;
  }
}

function normalizedVariants(productId, incoming, previous) {
  const old = new Map(
    (previous || []).map((row) => [
      `${row.size || ''}\u0000${row.color || ''}`,
      row,
    ]),
  );

  return (Array.isArray(incoming) ? incoming : []).map((row, index) => {
    const key = `${row.size || ''}\u0000${row.color || ''}`;
    const existing = old.get(key) || {};
    return {
      id: existing.id || `e2e-seller-variant-${index + 1}`,
      product_id: productId,
      size: row.size == null || row.size === '' ? null : String(row.size),
      color: row.color == null || row.color === '' ? null : String(row.color),
      stock: Math.max(0, Number(row.stock) || 0),
      is_unassigned: false,
      stock_pool_id: existing.stock_pool_id || null,
    };
  });
}

async function installSellerNetwork(page, options = {}) {
  const state = {
    requests: [],
    product: clone(options.product || SELLER_PRODUCT),
    variants: clone(options.variants || SELLER_VARIANTS),
    uploadCount: 0,
  };

  await page.route('https://telegram.org/js/telegram-web-app.js', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/javascript; charset=utf-8',
      body: '/* Telegram SDK replaced by deterministic DZ seller E2E mock. */',
    });
  });

  await page.route('https://afuqlhopqxuxiyrmckwo.supabase.co/**', async (route) => {
    const request = route.request();
    const pathname = new URL(request.url()).pathname;
    state.requests.push({
      origin: 'supabase',
      method: request.method(),
      pathname,
    });

    if (pathname.includes('/storage/v1/object/public/products/')) {
      await route.fulfill({
        status: 200,
        contentType: 'image/svg+xml; charset=utf-8',
        headers: { 'Content-Length': '176' },
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200"><rect width="900" height="1200" fill="#ddd"/><rect x="260" y="150" width="380" height="900" fill="#666"/></svg>',
      });
      return;
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify([]),
    });
  });

  await page.route('https://nevo-api.twc1.net/**', async (route) => {
    const request = route.request();
    const pathname = new URL(request.url()).pathname;
    const body = requestBody(request);

    state.requests.push({
      origin: 'api',
      pathname,
      method: request.method(),
      headers: request.headers(),
      body,
    });

    let status = 200;
    let payload = { ok: true };

    if (pathname === '/public-catalog') {
      payload = { ok: true, products: [], variants: [], shop: null };
    } else if (pathname === '/public/home') {
      payload = { ok: true, banners: [], sections: [] };
    } else if (pathname === '/session-context') {
      payload = {
        ok: true,
        telegram_id: String(MOCK_USER.id),
        is_superadmin: false,
        buyer_profile: {
          telegram_id: String(MOCK_USER.id),
          first_name: MOCK_USER.first_name,
          last_name: MOCK_USER.last_name,
        },
        seller: clone(SELLER_PROFILE),
      };
    } else if (pathname === '/favorites/list') {
      payload = { ok: true, product_ids: [], pagination: { has_more: false } };
    } else if (pathname === '/reviews/public') {
      payload = { ok: true, summaries: {}, seller_summary: null, reviews: [] };
    } else if (pathname === '/notification-preferences') {
      payload = { ok: true, order_updates_enabled: true };
    } else if (pathname === '/my-orders') {
      payload = { ok: true, orders: [] };
    } else if (pathname === '/verify-seller') {
      payload = {
        ok: true,
        telegram_id: String(MOCK_USER.id),
        seller: clone(SELLER_PROFILE),
      };
    } else if (pathname === '/superadmin-data') {
      status = 403;
      payload = { ok: false, error: 'FORBIDDEN' };
    } else if (pathname === '/seller-analytics') {
      payload = {
        ok: true,
        summary: { orders: 2, revenue: 19800, views: 120, favorites: 7 },
        product_stats: {
          [state.product.id]: {
            product_id: state.product.id,
            name: state.product.name,
            views: 120,
            favorites: 7,
          },
        },
      };
    } else if (pathname === '/seller-products') {
      payload = {
        ok: true,
        products: [clone(state.product)],
        pagination: { has_more: false },
      };
    } else if (pathname === '/seller-product-variants') {
      payload = { ok: true, variants: clone(state.variants) };
    } else if (pathname === '/media/upload') {
      state.uploadCount += 1;
      payload = {
        ok: true,
        url: `https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/sellers/${SELLER_PROFILE.id}/product-images/e2e-upload-${state.uploadCount}.jpg`,
      };
    } else if (pathname === '/media/delete') {
      payload = { ok: true, deleted: true };
    } else if (pathname === '/update-product') {
      const incoming = body && typeof body === 'object' ? body : {};
      const {
        init_data: _initData,
        seller_id: _sellerId,
        variants: incomingVariants,
        ...productFields
      } = incoming;

      state.product = {
        ...state.product,
        ...clone(productFields),
        id: state.product.id,
        seller_id: SELLER_PROFILE.id,
      };
      state.variants = normalizedVariants(
        state.product.id,
        incomingVariants,
        state.variants,
      );

      payload = {
        ok: true,
        product: clone(state.product),
        variants: clone(state.variants),
      };
    }

    await route.fulfill({
      status,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(payload),
    });
  });

  return state;
}

async function prepareDzSellerPage(page, options = {}) {
  await installTelegramMock(page, {
    colorScheme: options.colorScheme || 'dark',
  });
  return installSellerNetwork(page, options);
}

module.exports = {
  SELLER_PRODUCT,
  SELLER_PROFILE,
  SELLER_VARIANTS,
  prepareDzSellerPage,
};
