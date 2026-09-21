/* DZ external-brand compatibility runtime.
 *
 * Internal NEVO_* browser contracts intentionally stay untouched. This layer
 * only normalizes user-facing labels and Telegram links while the proven
 * runtime is migrated incrementally.
 * No MutationObserver and no recurring timers.
 */
(function () {
  'use strict';

  const BUILD = 'PILOT1.0';
  const BOT_USERNAME = 'dz_app_bot';
  const BOT_BASE = `https://t.me/${BOT_USERNAME}`;
  const COMPLIANCE_URLS = Object.freeze({
    tariffs: './terms.html#tariffs',
    documents: './documents.html',
    support: './support.html'
  });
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

  function scheduleComplianceRefresh() {
    window.setTimeout(patchComplianceUi, 100);
    window.setTimeout(patchComplianceUi, 600);
    window.setTimeout(patchComplianceUi, 1200);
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

    const openSellerLink = window.openSellerLink;
    if (typeof openSellerLink === 'function' && !openSellerLink.__dzComplianceWrapped) {
      const wrappedSellerLink = function () {
        const result = openSellerLink.apply(this, arguments);
        scheduleComplianceRefresh();
        return result;
      };
      wrappedSellerLink.__dzComplianceWrapped = true;
      window.openSellerLink = wrappedSellerLink;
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

  function ensurePaymentReadinessStyles() {
    if (!document.querySelector('link[data-dz-payment-readiness]')) {
      const readiness = document.createElement('link');
      readiness.rel = 'stylesheet';
      readiness.href = './css/payment-readiness.css?v=16.PR.0';
      readiness.dataset.dzPaymentReadiness = '16.PR.0';
      document.head.appendChild(readiness);
    }

    if (!document.querySelector('link[data-dz-profile-seller-hub]')) {
      const hub = document.createElement('link');
      hub.rel = 'stylesheet';
      hub.href = './css/dz-profile-seller-hub.css?v=UI16B.1';
      hub.dataset.dzProfileSellerHub = 'UI16B.1';
      document.head.appendChild(hub);
    }
  }

  function openCompliancePage(path) {
    const url = new URL(path, window.location.href).href;
    const app = window.Telegram && window.Telegram.WebApp;
    try {
      if (app && typeof app.openLink === 'function') {
        app.openLink(url);
        return;
      }
    } catch (_) {}
    window.location.href = url;
  }

  function makeComplianceRow(key, title, subtitle, path) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'nevo-ref-list-row';
    button.dataset.dzComplianceLink = key;

    const icon = document.createElement('span');
    icon.className = 'nevo-ref-line-icon is-blue';
    icon.textContent = key === 'tariffs' ? '₽' : '§';

    const copy = document.createElement('span');
    copy.style.minWidth = '0';
    copy.style.flex = '1';
    const strong = document.createElement('strong');
    strong.textContent = title;
    strong.style.display = 'block';
    const small = document.createElement('small');
    small.textContent = subtitle;
    small.style.display = 'block';
    copy.append(strong, small);

    const chevron = document.createElement('span');
    chevron.className = 'nevo-ref-chevron';
    chevron.textContent = '›';

    button.append(icon, copy, chevron);
    button.addEventListener('click', () => openCompliancePage(path));
    return button;
  }

  function ensureProfileSellerHub(buyerLinks) {
    if (!buyerLinks) return;
    const profilePage = document.getElementById('profilePage');
    const entry = document.getElementById('profileSellerEntry');
    const tariffs = profilePage && profilePage.querySelector('[data-dz-compliance-link="tariffs"]');
    const documents = profilePage && profilePage.querySelector('[data-dz-compliance-link="documents"]');
    if (!profilePage || !entry || !tariffs || !documents || !buyerLinks.parentNode) return;

    let hub = profilePage.querySelector('.dz-profile-seller-hub');
    if (!hub) {
      hub = document.createElement('section');
      hub.className = 'dz-profile-seller-hub';
      hub.setAttribute('aria-label', 'Продавцу');
      buyerLinks.parentNode.insertBefore(hub, buyerLinks);
    }

    if (entry.parentNode !== hub) hub.appendChild(entry);
    if (tariffs.parentNode !== hub) hub.appendChild(tariffs);
    if (documents.parentNode !== hub) hub.appendChild(documents);
  }

  function patchComplianceUi() {
    document.documentElement.dataset.dzPaymentReadiness = '1';
    ensurePaymentReadinessStyles();

    const buyerLinks = document.querySelector('.nevo-ref-bottom-links');
    const profilePage = document.getElementById('profilePage');
    if (buyerLinks && profilePage && !profilePage.querySelector('[data-dz-compliance-link="tariffs"]')) {
      buyerLinks.prepend(makeComplianceRow('documents', 'Документы', 'Политика и пользовательское соглашение', COMPLIANCE_URLS.documents));
      buyerLinks.prepend(makeComplianceRow('tariffs', 'Тарифы для продавцов', 'Start и Growth', COMPLIANCE_URLS.tariffs));
    }
    ensureProfileSellerHub(buyerLinks);

    const gateCard = document.querySelector('#nevoTelegramOnlyGate .nevo-telegram-only-card');
    if (gateCard && !gateCard.querySelector('.dz-public-gate-links')) {
      const links = document.createElement('div');
      links.className = 'dz-public-gate-links';
      [
        ['Тарифы', COMPLIANCE_URLS.tariffs],
        ['Документы', COMPLIANCE_URLS.documents],
        ['Поддержка', COMPLIANCE_URLS.support]
      ].forEach(([label, path]) => {
        const anchor = document.createElement('a');
        anchor.href = new URL(path, window.location.href).href;
        anchor.textContent = label;
        links.appendChild(anchor);
      });
      gateCard.appendChild(links);
    }

    const subscription = document.querySelector('#sellerWorkspacePage [data-swprofile-subscription]');
    if (subscription && !subscription.querySelector('[data-dz-compliance-link="seller-tariffs"]')) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'seller-workspace-primary-button';
      button.dataset.dzComplianceLink = 'seller-tariffs';
      button.textContent = 'Тарифы и условия';
      button.addEventListener('click', () => openCompliancePage(COMPLIANCE_URLS.tariffs));
      subscription.appendChild(button);
    }
  }

  function applyBrand() {
    patchKnownUi();
    patchTelegramMethods();
    patchNativeShare();
    patchAppFunctions();
    patchComplianceUi();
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
    refresh: applyBrand,
    complianceUrls: COMPLIANCE_URLS
  });
})();
