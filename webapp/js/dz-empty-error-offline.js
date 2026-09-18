(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  } else {
    root.DZ_EMPTY_ERROR_OFFLINE = api;
    api.installBrowserAdapter(root);
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const BUILD = 'UI16.0';
  const CATEGORY_GRID_IDS = Object.freeze({
    clothes: 'clothesGrid',
    beauty: 'beautyGrid',
    shoes: 'shoesGrid',
    perfume: 'perfumeGrid',
    accessories: 'accessoriesGrid',
  });
  const ALLOWED_ICONS = new Set(['wifi-off', 'inbox', 'circle-alert', 'package-search']);

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function defaultsFor(kind) {
    if (kind === 'offline') {
      return {
        title: 'Нет соединения',
        body: 'Проверьте интернет. Мы попробуем восстановить данные.',
        actionLabel: 'Повторить',
      };
    }
    if (kind === 'empty') {
      return {
        title: 'Здесь пока пусто',
        body: '',
        actionLabel: '',
      };
    }
    return {
      title: 'Не удалось загрузить данные',
      body: 'Попробуйте ещё раз.',
      actionLabel: 'Повторить',
    };
  }

  function renderStateHtml(options) {
    const kind = ['empty', 'error', 'offline'].includes(String(options && options.kind || ''))
      ? String(options.kind)
      : 'error';
    const fallback = defaultsFor(kind);
    const title = escapeHtml(options && options.title || fallback.title);
    const body = escapeHtml(options && options.body || fallback.body);
    const actionLabel = escapeHtml(options && options.actionLabel || fallback.actionLabel);
    const defaultIcon = kind === 'offline' ? 'wifi-off' : kind === 'empty' ? 'inbox' : 'circle-alert';
    const requestedIcon = String(options && options.icon || '').trim();
    const icon = ALLOWED_ICONS.has(requestedIcon) ? requestedIcon : defaultIcon;
    return `
      <section class="dz-state-surface dz-state-${kind}" data-dz-state="${kind}" role="status" aria-live="polite">
        <span class="dz-state-icon" aria-hidden="true"><i data-dz-icon="${icon}"></i></span>
        <strong class="dz-state-title">${title}</strong>
        ${body ? `<span class="dz-state-body">${body}</span>` : ''}
        ${actionLabel ? `<button type="button" class="dz-state-action">${actionLabel}</button>` : ''}
      </section>`;
  }

  function renderCategoryEmptyHtml() {
    return renderStateHtml({
      kind: 'empty',
      icon: 'package-search',
      title: 'Товаров пока нет',
      body: 'В этой категории пока нет товаров.',
      actionLabel: 'Перейти в каталог',
    });
  }

  function shouldNormalizeCategoryEmpty(snapshot) {
    const state = snapshot || {};
    const text = String(state.text || '').replace(/\s+/g, ' ').trim();
    return text === 'Товары не найдены'
      && Number(state.childCount || 0) === 1
      && !state.hasCanonical
      && !state.hasCards;
  }

  function createCatalogStateController(options) {
    const isOnline = options && typeof options.isOnline === 'function'
      ? options.isOnline
      : () => true;
    const retry = options && typeof options.retry === 'function'
      ? options.retry
      : () => {};

    function describeCatalogFailure() {
      const online = Boolean(isOnline());
      if (!online) {
        return {
          kind: 'offline',
          title: 'Нет соединения',
          body: 'Проверьте интернет. Мы попробуем восстановить данные.',
          actionLabel: 'Повторить',
          onAction: retry,
        };
      }
      return {
        kind: 'error',
        title: 'Не удалось загрузить товары',
        body: 'Не получилось получить данные. Повторите загрузку.',
        actionLabel: 'Повторить',
        onAction: retry,
      };
    }

    function onReconnect(context) {
      if (context && context.stateKind === 'offline' && isOnline()) retry();
    }

    return { describeCatalogFailure, onReconnect };
  }

  function installBrowserAdapter(browserRoot) {
    const rootWindow = browserRoot && browserRoot.window === browserRoot ? browserRoot : browserRoot;
    if (!rootWindow || !rootWindow.document) return null;

    function install() {
      if (rootWindow.__DZ_UI16_INSTALLED__) return rootWindow.DZ_EMPTY_ERROR_OFFLINE_INSTANCE || null;
      rootWindow.__DZ_UI16_INSTALLED__ = true;

      const doc = rootWindow.document;
      const getOnline = () => !rootWindow.navigator || rootWindow.navigator.onLine !== false;
      const retry = () => {
        if (typeof rootWindow.retryMarketplaceData === 'function') {
          return rootWindow.retryMarketplaceData();
        }
        if (typeof rootWindow.scheduleMarketplaceRecovery === 'function') {
          return rootWindow.scheduleMarketplaceRecovery('ui16-retry');
        }
        return undefined;
      };
      const controller = createCatalogStateController({ isOnline: getOnline, retry });

      function wireStateAction(container, state) {
        const button = container && container.querySelector('.dz-state-action');
        if (button && typeof state.onAction === 'function') {
          button.addEventListener('click', state.onAction, { once: true });
        }
        if (rootWindow.DZ_ICONS && typeof rootWindow.DZ_ICONS.render === 'function') rootWindow.DZ_ICONS.render(rootWindow.document || document);
      }

      function renderCatalogFailureState() {
        const container = doc.querySelector('.home-load-retry');
        if (!container) return null;
        const state = controller.describeCatalogFailure();
        container.innerHTML = renderStateHtml(state);
        container.dataset.dzUi16State = state.kind;
        wireStateAction(container, state);
        return state.kind;
      }

      function normalizeCategoryEmpty(category) {
        const gridId = CATEGORY_GRID_IDS[String(category || '').trim()];
        if (!gridId) return false;
        const grid = doc.getElementById(gridId);
        if (!grid) return false;
        const snapshot = {
          text: grid.textContent || '',
          childCount: grid.children ? grid.children.length : 0,
          hasCanonical: Boolean(grid.querySelector('.nv-catalog-empty, .dz-state-surface')),
          hasCards: Boolean(grid.querySelector('.nv-catalog-card, .product-card')),
        };
        if (!shouldNormalizeCategoryEmpty(snapshot)) return false;

        const state = {
          kind: 'empty',
          icon: 'package-search',
          title: 'Товаров пока нет',
          body: 'В этой категории пока нет товаров.',
          actionLabel: 'Перейти в каталог',
          onAction: () => {
            if (typeof rootWindow.goHome === 'function') rootWindow.goHome();
          },
        };
        grid.innerHTML = renderStateHtml(state);
        wireStateAction(grid.querySelector('.dz-state-surface'), state);
        return true;
      }

      const originalRenderCatalogRetry = typeof rootWindow.renderCatalogRetry === 'function'
        ? rootWindow.renderCatalogRetry
        : null;
      if (originalRenderCatalogRetry) {
        rootWindow.renderCatalogRetry = function ui16RenderCatalogRetry(error) {
          const result = originalRenderCatalogRetry.apply(this, arguments);
          renderCatalogFailureState();
          return result;
        };
      }

      const originalLoadProducts = typeof rootWindow.loadProducts === 'function'
        ? rootWindow.loadProducts
        : null;
      if (originalLoadProducts) {
        rootWindow.loadProducts = async function ui16LoadProducts(category) {
          const result = await originalLoadProducts.apply(this, arguments);
          normalizeCategoryEmpty(category);
          return result;
        };
      }

      function onOffline() {
        const container = doc.querySelector('.home-load-retry');
        if (container) renderCatalogFailureState();
      }

      function onOnline() {
        const container = doc.querySelector('.home-load-retry');
        const stateKind = container && container.dataset ? container.dataset.dzUi16State : '';
        controller.onReconnect({ stateKind });
      }

      rootWindow.addEventListener('offline', onOffline);
      rootWindow.addEventListener('online', onOnline);

      const existing = doc.querySelector('.home-load-retry');
      if (existing) renderCatalogFailureState();

      const instance = {
        build: BUILD,
        refreshCatalogFailure: renderCatalogFailureState,
        normalizeCategoryEmpty,
        destroy() {
          rootWindow.removeEventListener('offline', onOffline);
          rootWindow.removeEventListener('online', onOnline);
          if (originalRenderCatalogRetry) rootWindow.renderCatalogRetry = originalRenderCatalogRetry;
          if (originalLoadProducts) rootWindow.loadProducts = originalLoadProducts;
          rootWindow.__DZ_UI16_INSTALLED__ = false;
        },
      };
      rootWindow.DZ_EMPTY_ERROR_OFFLINE_INSTANCE = instance;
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
    renderStateHtml,
    renderCategoryEmptyHtml,
    shouldNormalizeCategoryEmpty,
    createCatalogStateController,
    installBrowserAdapter,
  };
});
