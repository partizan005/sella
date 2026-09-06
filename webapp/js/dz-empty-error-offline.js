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
    const icon = kind === 'offline' ? 'wifi-off' : kind === 'empty' ? 'inbox' : 'circle-alert';
    return `
      <section class="dz-state-surface dz-state-${kind}" data-dz-state="${kind}" role="status" aria-live="polite">
        <span class="dz-state-icon" aria-hidden="true"><i data-lucide="${icon}"></i></span>
        <strong class="dz-state-title">${title}</strong>
        ${body ? `<span class="dz-state-body">${body}</span>` : ''}
        ${actionLabel ? `<button type="button" class="dz-state-action">${actionLabel}</button>` : ''}
      </section>`;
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
        if (typeof rootWindow.renderLucide === 'function') rootWindow.renderLucide();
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
        destroy() {
          rootWindow.removeEventListener('offline', onOffline);
          rootWindow.removeEventListener('online', onOnline);
          if (originalRenderCatalogRetry) rootWindow.renderCatalogRetry = originalRenderCatalogRetry;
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
    createCatalogStateController,
    installBrowserAdapter,
  };
});
