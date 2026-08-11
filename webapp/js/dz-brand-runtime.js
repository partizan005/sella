/* DZ external-brand compatibility runtime.
 *
 * Internal NEVO_* browser contracts intentionally stay untouched. This layer
 * only normalizes user-facing labels and Telegram links while the proven
 * runtime is migrated incrementally.
 * No MutationObserver and no recurring timers.
 */
(function () {
  'use strict';

  const BUILD = '16.DZ.0';
  const BOT_USERNAME = 'dz_app_bot';
  const BOT_BASE = `https://t.me/${BOT_USERNAME}`;
  const OLD_BOT_PREFIXES = Object.freeze([
    'https://t.me/nevo_app_bot/nevo',
    'https://t.me/nevo_app_bot'
  ]);

  function brandText(value) {
    let text = String(value == null ? '' : value);
    OLD_BOT_PREFIXES.forEach(prefix => {
      text = text.split(prefix).join(BOT_BASE);
    });
    text = text.replace(/NEVŌ/gi, 'DZ');
    /* \b intentionally preserves identifiers such as NEVO_RUNTIME/NEVO_ERROR. */
    text = text.replace(/\bNEVO\b/gi, 'DZ');
    return text;
  }

  function mainMiniAppUrl(startParam) {
    const value = String(startParam == null ? '' : startParam).trim();
    return value ? `${BOT_BASE}?startapp=${encodeURIComponent(value)}` : BOT_BASE;
  }

  function brandTelegramUrl(value) {
    let raw = brandText(value);
    try {
      const url = new URL(raw);
      if (url.hostname === 't.me' && url.pathname === '/share/url') {
        const shared = url.searchParams.get('url');
        const text = url.searchParams.get('text');
        if (shared) url.searchParams.set('url', brandTelegramUrl(shared));
        if (text) url.searchParams.set('text', brandText(text));
        raw = url.toString();
      }
    } catch (_) {}
    return raw;
  }

  function brandShareData(value) {
    if (!value || typeof value !== 'object') return value;
    return {
      ...value,
      title: value.title == null ? value.title : brandText(value.title),
      text: value.text == null ? value.text : brandText(value.text),
      url: value.url == null ? value.url : brandTelegramUrl(value.url)
    };
  }

  function safeBrandPhrase(text) {
    const value = String(text || '').trim();
    if (!value || value.length > 220) return false;
    return (
      value === 'NEVO' ||
      value === 'NEVŌ' ||
      /Каталог NEVO/i.test(value) ||
      /Баланс NEVO/i.test(value) ||
      /Поддержк[аи] NEVO/i.test(value) ||
      /Открыть NEVO/i.test(value) ||
      /Закрыть NEVO/i.test(value) ||
      /Витрина продавца NEVO/i.test(value) ||
      /Каталог уже внутри NEVO/i.test(value) ||
      /команд(?:ой|а) NEVO/i.test(value) ||
      /суперадминистратор(?:у|а) NEVO/i.test(value) ||
      /NEVO не получает/i.test(value) ||
      /магазин(?:е|ом)? (?:на|в) NEVO/i.test(value) ||
      /приложени[еи] NEVO/i.test(value) ||
      /уведомлени[яй] NEVO/i.test(value) ||
      /услови(?:я|ями) подписки NEVO/i.test(value) ||
      /Покупатель NEVO/i.test(value) ||
      /NEVO\s*[•·]/i.test(value)
    );
  }

  function patchElementText(element) {
    if (!element || !element.childNodes) return;
    element.childNodes.forEach(node => {
      if (node.nodeType !== Node.TEXT_NODE) return;
      if (!safeBrandPhrase(node.nodeValue)) return;
      node.nodeValue = brandText(node.nodeValue);
    });
    ['aria-label', 'title', 'placeholder'].forEach(attribute => {
      const value = element.getAttribute && element.getAttribute(attribute);
      if (value && safeBrandPhrase(value)) {
        element.setAttribute(attribute, brandText(value));
      }
    });
  }

  function patchKnownUi() {
    if (/\bNEVO\b|\bNevo\b|NEVŌ/i.test(document.title || '')) {
      document.title = brandText(document.title);
    }

    const selectors = [
      '#nevoBootSplash',
      '.nevo-splash-name',
      '.nevo-runtime-splash-card',
      '.buyer-wordmark',
      '.native-catalog-kicker',
      '.nv-catalog-hub-kicker',
      '.nevo-ref-balance-copy',
      '.nevo-action-menu-eyebrow',
      '.nevo-action-menu-group',
      '.superadmin-header-logo',
      '.superadmin-access-denied-sub',
      '.admin-stars-note',
      '.seller-workspace-state',
      '.swprofile-terms',
      '.seller-workspace-page-head',
      '.sn-seller-home',
      '.sn-state'
    ];
    document.querySelectorAll(selectors.join(',')).forEach(root => {
      patchElementText(root);
      root.querySelectorAll('*').forEach(patchElementText);
    });

    const splash = document.getElementById('nevoBootSplash');
    if (splash) splash.setAttribute('aria-label', 'DZ загружается');
  }

  function patchTelegramMethods() {
    const app = window.Telegram && window.Telegram.WebApp;
    if (!app) return;

    try {
      if (typeof app.openTelegramLink === 'function' && !app.openTelegramLink.__dzBrandWrapped) {
        const original = app.openTelegramLink.bind(app);
        const wrapped = function (url) {
          return original(brandTelegramUrl(url));
        };
        wrapped.__dzBrandWrapped = true;
        app.openTelegramLink = wrapped;
      }
    } catch (_) {}
  }

  function wrapShareProvider(name) {
    const current = window[name];
    if (typeof current !== 'function' || current.__dzBrandWrapped) return;
    const wrapped = function () {
      return brandShareData(current.apply(this, arguments));
    };
    wrapped.__dzBrandWrapped = true;
    window[name] = wrapped;
  }

  function patchAppFunctions() {
    ['_shareData', '_shareShopData', '_shareProductData'].forEach(wrapShareProvider);

    const toast = window.showToast;
    if (typeof toast === 'function' && !toast.__dzBrandWrapped) {
      const wrappedToast = function (message) {
        const args = Array.from(arguments);
        if (args.length) args[0] = brandText(args[0]);
        return toast.apply(this, args);
      };
      wrappedToast.__dzBrandWrapped = true;
      window.showToast = wrappedToast;
    }

    const copyShopLink = window.copyShopLink;
    if (typeof copyShopLink === 'function' && !copyShopLink.__dzBrandReplaced) {
      const replacement = async function (slug) {
        const value = String(slug == null ? '' : slug).trim().toLowerCase();
        if (!value) return;
        const url = mainMiniAppUrl(`shop_${value}`);
        try {
          await navigator.clipboard.writeText(url);
          if (typeof window.showToast === 'function') window.showToast('Ссылка скопирована');
          return;
        } catch (_) {}

        const area = document.createElement('textarea');
        area.value = url;
        area.setAttribute('readonly', '');
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        try { document.execCommand('copy'); } catch (_) {}
        area.remove();
        if (typeof window.showToast === 'function') window.showToast('Ссылка скопирована');
      };
      replacement.__dzBrandReplaced = true;
      window.copyShopLink = replacement;
    }
  }

  function patchNativeShare() {
    try {
      const original = navigator.share;
      if (typeof original !== 'function' || original.__dzBrandWrapped) return;
      const wrapped = function (data) {
        return original.call(navigator, brandShareData(data));
      };
      wrapped.__dzBrandWrapped = true;
      navigator.share = wrapped;
    } catch (_) {}
  }

  function applyBrand() {
    patchKnownUi();
    patchTelegramMethods();
    patchNativeShare();
    patchAppFunctions();
    document.documentElement.dataset.dzBrandRuntime = BUILD;
  }

  function scheduleApply() {
    window.requestAnimationFrame(applyBrand);
    window.setTimeout(applyBrand, 80);
    window.setTimeout(applyBrand, 260);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      applyBrand();
      window.setTimeout(applyBrand, 400);
      window.setTimeout(applyBrand, 1200);
    }, { once: true });
  } else {
    applyBrand();
    window.setTimeout(applyBrand, 400);
    window.setTimeout(applyBrand, 1200);
  }

  document.addEventListener('click', scheduleApply, true);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') scheduleApply();
  });

  window.DZ_BRAND = Object.freeze({
    build: BUILD,
    botUsername: BOT_USERNAME,
    miniAppUrl: mainMiniAppUrl,
    text: brandText,
    telegramUrl: brandTelegramUrl,
    refresh: applyBrand
  });
})();
