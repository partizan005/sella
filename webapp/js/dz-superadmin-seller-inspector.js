(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  } else {
    root.DZ_SUPERADMIN_SELLER_INSPECTOR = api;
    api.installBrowserAdapter(root);
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const BUILD = 'SA1.0';
  const TRUSTED_MEDIA_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function safeHttpsUrl(value) {
    const raw = String(value || '').trim();
    if (!raw) return '';
    try {
      const parsed = new URL(raw);
      return parsed.protocol === 'https:' && parsed.hostname === TRUSTED_MEDIA_HOST ? parsed.href : '';
    } catch (_) {
      return '';
    }
  }

  function formatMoney(value) {
    const amount = Number(value);
    if (!Number.isFinite(amount)) return '—';
    return `${Math.round(amount).toLocaleString('ru-RU')} ₽`;
  }

  function sellerStatusLabel(seller) {
    const status = String(seller && seller.status || '').trim().toLowerCase();
    if (status === 'active' && seller && seller.active === true) return 'Активен';
    if (status === 'pending') return 'На проверке';
    if (status === 'blocked') return 'Заблокирован';
    if (status === 'rejected') return 'Отклонён';
    return status ? status : 'Статус не указан';
  }

  function planLabel(seller) {
    const value = String(
      seller && (seller.plan || seller.tariff || seller.subscription_plan) || 'free'
    ).trim();
    return value || 'free';
  }

  function groupVariants(variants) {
    const byProduct = new Map();
    for (const variant of Array.isArray(variants) ? variants : []) {
      const productId = String(variant && variant.product_id || '').trim();
      if (!productId) continue;
      if (!byProduct.has(productId)) byProduct.set(productId, []);
      byProduct.get(productId).push(variant);
    }
    return byProduct;
  }

  function productPhoto(product) {
    const direct = safeHttpsUrl(product && product.photo);
    if (direct) return direct;
    const photos = Array.isArray(product && product.photos) ? product.photos : [];
    for (const item of photos) {
      const url = safeHttpsUrl(item);
      if (url) return url;
    }
    return '';
  }

  function physicalStock(product, variants) {
    const variantRows = Array.isArray(variants) ? variants : [];
    if (!variantRows.length) {
      const fallback = Number(product && product.stock);
      return Number.isFinite(fallback) ? Math.max(0, fallback) : 0;
    }

    const physical = new Map();
    variantRows.forEach((row, index) => {
      const poolId = String(row && row.stock_pool_id || '').trim();
      const rowId = String(row && row.id || index);
      const key = poolId ? `pool:${poolId}` : `variant:${rowId}`;
      const stock = Number(row && row.stock);
      const normalized = Number.isFinite(stock) ? Math.max(0, stock) : 0;
      physical.set(key, Math.max(physical.get(key) || 0, normalized));
    });
    return Array.from(physical.values()).reduce((sum, stock) => sum + stock, 0);
  }

  function variantMeta(variants) {
    const sizes = new Set();
    const colors = new Set();
    for (const row of Array.isArray(variants) ? variants : []) {
      const size = String(row && row.size || '').trim();
      const color = String(row && row.color || '').trim();
      if (size) sizes.add(size);
      if (color) colors.add(color);
    }
    const parts = [];
    if (sizes.size) parts.push(`Размеры: ${escapeHtml(Array.from(sizes).join(', '))}`);
    if (colors.size) parts.push(`Цвета: ${escapeHtml(Array.from(colors).join(', '))}`);
    return parts.join(' · ');
  }

  function variantDetails(variants) {
    return (Array.isArray(variants) ? variants : []).map((row) => {
      const size = escapeHtml(String(row && row.size || '—').trim() || '—');
      const color = escapeHtml(String(row && row.color || '—').trim() || '—');
      const stockRaw = Number(row && row.stock);
      const stock = Number.isFinite(stockRaw) ? Math.max(0, stockRaw) : 0;
      const shared = String(row && row.stock_pool_id || '').trim();
      return `<span class="dz-sa-inspector-variant">${size} · ${color} · ${escapeHtml(stock)} шт${shared ? ' · общий остаток' : ''}</span>`;
    }).join('');
  }

  function renderInspectorHtml(payload) {
    const seller = payload && payload.seller || {};
    const products = Array.isArray(payload && payload.products) ? payload.products : [];
    const variants = Array.isArray(payload && payload.variants) ? payload.variants : [];
    const variantsByProduct = groupVariants(variants);
    const username = String(seller.username || '').replace(/^@+/, '').trim();
    const shopName = escapeHtml(seller.shop_name || seller.name || 'Магазин');
    const logo = safeHttpsUrl(seller.logo);
    const status = escapeHtml(sellerStatusLabel(seller));
    const plan = escapeHtml(planLabel(seller));
    const sellerId = escapeHtml(seller.id || '—');
    const telegramId = escapeHtml(seller.telegram_id || '—');
    const slug = escapeHtml(seller.slug || '—');
    const description = escapeHtml(seller.description || 'Описание не заполнено');

    const productRows = products.map((product) => {
      const id = String(product && product.id || '').trim();
      const productVariants = variantsByProduct.get(id) || [];
      const stock = physicalStock(product, productVariants);
      const published = !(product && product.extra_fields && product.extra_fields.is_published === false);
      const photo = productPhoto(product);
      const meta = variantMeta(productVariants);
      const detail = variantDetails(productVariants);
      const article = escapeHtml(product && product.article || 'Без артикула');
      const name = escapeHtml(product && product.name || 'Без названия');
      const price = escapeHtml(formatMoney(product && product.price));

      return `
        <article class="dz-sa-inspector-product" data-product-id="${escapeHtml(id)}">
          <div class="dz-sa-inspector-product-media">
            ${photo
              ? `<img src="${escapeHtml(photo)}" alt="" loading="lazy" referrerpolicy="no-referrer">`
              : '<span aria-hidden="true">▦</span>'}
          </div>
          <div class="dz-sa-inspector-product-copy">
            <div class="dz-sa-inspector-product-head">
              <strong>${name}</strong>
              <span class="dz-sa-inspector-state ${published ? 'is-live' : 'is-draft'}">${published ? 'Опубликован' : 'Скрыт'}</span>
            </div>
            <div class="dz-sa-inspector-product-price">${price}</div>
            <div class="dz-sa-inspector-product-meta">${article} · Физ. остаток: ${escapeHtml(stock)}</div>
            ${meta ? `<div class="dz-sa-inspector-product-meta">${meta}</div>` : ''}
            ${detail ? `<div class="dz-sa-inspector-variants">${detail}</div>` : ''}
          </div>
        </article>`;
    }).join('');

    return `
      <section class="dz-sa-inspector-summary">
        <div class="dz-sa-inspector-identity">
          <div class="dz-sa-inspector-avatar">
            ${logo
              ? `<img src="${escapeHtml(logo)}" alt="" referrerpolicy="no-referrer">`
              : '<span aria-hidden="true">DZ</span>'}
          </div>
          <div>
            <h2>${shopName}</h2>
            <p>${username ? `@${escapeHtml(username)}` : 'Username не указан'}</p>
          </div>
          <span class="dz-sa-inspector-state is-seller">${status}</span>
        </div>
        <p class="dz-sa-inspector-description">${description}</p>
        <dl class="dz-sa-inspector-facts">
          <div><dt>Seller ID</dt><dd>${sellerId}</dd></div>
          <div><dt>Telegram ID</dt><dd>${telegramId}</dd></div>
          <div><dt>Тариф</dt><dd>${plan}</dd></div>
          <div><dt>Slug</dt><dd>${slug}</dd></div>
        </dl>
      </section>
      <section class="dz-sa-inspector-catalog">
        <div class="dz-sa-inspector-section-head">
          <div><h3>Товары</h3><p>Read-only просмотр ассортимента и остатков.</p></div>
          <strong>${escapeHtml(products.length)}</strong>
        </div>
        <div class="dz-sa-inspector-products">
          ${productRows || '<div class="dz-sa-inspector-empty">У продавца пока нет товаров.</div>'}
        </div>
      </section>`;
  }

  function createController(options) {
    const getInitData = options && options.getInitData;
    const requestJson = options && options.requestJson;
    const view = options && options.view;
    if (typeof getInitData !== 'function' || typeof requestJson !== 'function' || !view) {
      throw new TypeError('seller inspector dependencies are required');
    }

    let sequence = 0;
    let activeSellerId = '';

    async function open(sellerId) {
      const normalizedId = String(sellerId == null ? '' : sellerId).trim();
      if (!normalizedId) throw new TypeError('seller_id is required');
      activeSellerId = normalizedId;
      const requestSequence = ++sequence;
      view.showLoading(normalizedId);

      const initData = String(getInitData() || '');
      const requestPayload = { init_data: initData, seller_id: normalizedId };

      try {
        const [profileResult, productsResult] = await Promise.all([
          requestJson('/seller-profile', requestPayload),
          requestJson('/seller-products', requestPayload),
        ]);
        if (requestSequence !== sequence || normalizedId !== activeSellerId) return;
        if (!profileResult || !profileResult.ok || !profileResult.seller) {
          throw new Error('Seller profile unavailable');
        }
        if (!productsResult || !productsResult.ok) {
          throw new Error('Seller products unavailable');
        }
        view.render({
          seller: profileResult.seller,
          products: Array.isArray(productsResult.products) ? productsResult.products : [],
          variants: Array.isArray(productsResult.variants) ? productsResult.variants : [],
        });
      } catch (error) {
        if (requestSequence !== sequence || normalizedId !== activeSellerId) return;
        view.renderError(error, () => open(normalizedId));
      }
    }

    function close() {
      sequence += 1;
      activeSellerId = '';
      view.close();
    }

    return { open, close };
  }

  function installBrowserAdapter(browserRoot) {
    const rootWindow = browserRoot && browserRoot.window === browserRoot
      ? browserRoot
      : browserRoot;
    if (!rootWindow || !rootWindow.document) return null;

    function install() {
      if (rootWindow.__DZ_SA1_INSPECTOR_INSTALLED__) {
        return rootWindow.DZ_SUPERADMIN_SELLER_INSPECTOR_INSTANCE || null;
      }
      if (!String(rootWindow.document.body && rootWindow.document.body.className || '').includes('superadmin-app')) {
        return null;
      }
      rootWindow.__DZ_SA1_INSPECTOR_INSTALLED__ = true;

      const doc = rootWindow.document;
      const overlay = doc.createElement('div');
      overlay.className = 'dz-sa-inspector-overlay';
      overlay.hidden = true;
      overlay.innerHTML = `
        <section class="dz-sa-inspector-panel" role="dialog" aria-modal="true" aria-labelledby="dzSaInspectorTitle">
          <header class="dz-sa-inspector-header">
            <button class="dz-sa-inspector-back" type="button" aria-label="Вернуться к продавцам">‹</button>
            <div>
              <div class="dz-sa-inspector-eyebrow">Seller Inspector</div>
              <h1 id="dzSaInspectorTitle">Проверка магазина</h1>
            </div>
            <span class="dz-sa-inspector-readonly">Только просмотр</span>
          </header>
          <main class="dz-sa-inspector-body">
            <div class="dz-sa-inspector-loading">Загрузка магазина…</div>
          </main>
        </section>`;
      doc.body.appendChild(overlay);

      const body = overlay.querySelector('.dz-sa-inspector-body');
      const backButton = overlay.querySelector('.dz-sa-inspector-back');
      let previousOverflow = '';

      function openShell() {
        previousOverflow = doc.body.style.overflow;
        doc.body.style.overflow = 'hidden';
        overlay.hidden = false;
        requestAnimationFrame(() => overlay.classList.add('is-visible'));
      }

      function closeShell() {
        overlay.classList.remove('is-visible');
        doc.body.style.overflow = previousOverflow;
        setTimeout(() => { overlay.hidden = true; }, 180);
      }

      const view = {
        showLoading() {
          openShell();
          body.innerHTML = '<div class="dz-sa-inspector-loading">Загрузка магазина…</div>';
        },
        render(payload) {
          body.innerHTML = renderInspectorHtml(payload);
          if (typeof rootWindow.renderLucide === 'function') rootWindow.renderLucide();
        },
        renderError(_error, retry) {
          body.innerHTML = `
            <div class="dz-sa-inspector-error">
              <strong>Не удалось загрузить магазин</strong>
              <p>Проверьте соединение и повторите загрузку.</p>
              <button type="button" class="dz-sa-inspector-retry">Повторить</button>
            </div>`;
          const button = body.querySelector('.dz-sa-inspector-retry');
          if (button) button.addEventListener('click', retry, { once: true });
        },
        close: closeShell,
      };

      async function requestJson(endpoint, payload) {
        if (typeof rootWindow.apiFetch !== 'function') {
          throw new Error('API client unavailable');
        }
        const response = await rootWindow.apiFetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          timeoutMs: 10000,
          body: JSON.stringify(payload),
        });
        let data = null;
        try {
          data = await response.json();
        } catch (_) {
          throw new Error('Некорректный ответ сервера');
        }
        if (!response.ok || !data || data.ok !== true) {
          throw new Error(data && data.error || `HTTP ${response.status}`);
        }
        return data;
      }

      const controller = createController({
        getInitData: () => typeof rootWindow.getTelegramInitData === 'function'
          ? rootWindow.getTelegramInitData()
          : '',
        requestJson,
        view,
      });

      function closeInspector() {
        controller.close();
      }

      backButton.addEventListener('click', closeInspector);
      overlay.addEventListener('click', (event) => {
        if (event.target === overlay) closeInspector();
      });
      doc.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !overlay.hidden) closeInspector();
      });

      rootWindow.openSellerAdmin = function openSellerAdminAsInspector(sellerId) {
        return controller.open(sellerId);
      };

      const instance = { open: controller.open, close: closeInspector, build: BUILD };
      rootWindow.DZ_SUPERADMIN_SELLER_INSPECTOR_INSTANCE = instance;
      doc.documentElement.dataset.dzSaSellerInspector = BUILD;
      return instance;
    }

    if (rootWindow.document.readyState === 'loading') {
      rootWindow.document.addEventListener('DOMContentLoaded', install, { once: true });
      return null;
    }
    return install();
  }

  return {
    BUILD,
    createController,
    escapeHtml,
    renderInspectorHtml,
    installBrowserAdapter,
  };
});
