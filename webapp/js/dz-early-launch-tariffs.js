/* DZ seller tariff bridge.
 * Seller Workspace exposes plan capabilities only. Current prices, payment
 * methods and entitlement activation are owned by the trusted DZ Seller backend.
 */
(function () {
  'use strict';

  const BUILD = 'PILOT2.0';
  const TERMS_URL = './terms.html#tariffs';
  const SELLER_BOT_URL = 'https://t.me/dz_seller_bot';
  const FALLBACK_TARIFFS = Object.freeze([
    {
      key: 'free',
      internalKey: 'free',
      name: 'Free',
      price: '',
      details: 'Без срока · до 5 товаров · основные инструменты продавца',
      features: Object.freeze([
        'До 5 активных товаров',
        'Размеры, цвета, варианты SKU и точные остатки',
        'Управление заказами и статусами',
        'Доставка и самовывоз',
        'Базовая аналитика магазина',
        'Публичная витрина и ссылка на магазин',
        '0% комиссии DZ с продаж на текущих тарифах'
      ]),
      extraFeatures: Object.freeze([])
    },
    {
      key: 'business',
      internalKey: 'basic',
      name: 'Start',
      price: '',
      details: '30 дней · до 30 товаров · основные инструменты продавца',
      features: Object.freeze([
        'До 30 активных товаров',
        'Размеры, цвета, варианты SKU и точные остатки',
        'Управление заказами и статусами',
        'Доставка и самовывоз',
        'Базовая аналитика магазина',
        'Публичная витрина и ссылка на магазин',
        '0% комиссии DZ с продаж на текущих тарифах'
      ]),
      extraFeatures: Object.freeze([])
    },
    {
      key: 'pro',
      internalKey: 'pro',
      name: 'Growth',
      price: '',
      details: '30 дней · без лимита товаров · AI · основные инструменты продавца',
      features: Object.freeze([
        'Без лимита активных товаров по тарифу',
        'Размеры, цвета, варианты SKU и точные остатки',
        'Управление заказами и статусами',
        'Доставка и самовывоз',
        'Базовая аналитика магазина',
        'Публичная витрина и ссылка на магазин',
        '0% комиссии DZ с продаж на текущих тарифах'
      ]),
      extraFeatures: Object.freeze([
        'AI-помощник для подготовки описаний товаров'
      ])
    }
  ]);

  function serverTariffs() {
    const source = Array.isArray(window.DZ_SELLER_PLAN_CATALOG)
      ? window.DZ_SELLER_PLAN_CATALOG
      : [];
    if (!source.length) return FALLBACK_TARIFFS;

    const mapped = source
      .filter(item => item && ['free', 'basic', 'pro'].includes(String(item.key || '').toLowerCase()))
      .map(item => {
        const internalKey = String(item.key || '').toLowerCase();
        const key = internalKey === 'basic' ? 'business' : internalKey;
        const unlimited = item.unlimited_products === true || item.product_limit == null;
        const period = internalKey === 'free' ? 'Без срока' : '30 дней';
        const productText = unlimited
          ? 'без лимита товаров'
          : `до ${Number(item.product_limit) || 0} товаров`;
        return {
          key,
          internalKey,
          name: String(item.name || '').trim() || (internalKey === 'basic' ? 'Start' : internalKey === 'pro' ? 'Growth' : 'Free'),
          price: '',
          details: `${period} · ${productText}${item.ai_description ? ' · AI' : ''}`,
          features: Object.freeze(Array.isArray(item.features) ? item.features.map(String) : []),
          extraFeatures: Object.freeze([]),
          freeMode: item.free_mode === true
        };
      });
    return mapped.length === 3 ? mapped : FALLBACK_TARIFFS;
  }

  function freeModeEnabled() {
    if (window.DZ_SELLER_FREE_MODE === true) return true;
    const source = Array.isArray(window.DZ_SELLER_PLAN_CATALOG)
      ? window.DZ_SELLER_PLAN_CATALOG
      : [];
    return source.length > 0 && source.every(item => item && item.free_mode === true);
  }

  let selectedTariff = '';
  let checkoutTariff = '';

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = String(text);
    return element;
  }

  function haptic(type) {
      if (type === 'success' || type === 'error' || type === 'warning') {
          if (typeof window.hapticNotification === 'function') window.hapticNotification(type);
          return;
      }
      if (type === 'impact') {
          if (typeof window.hapticImpact === 'function') window.hapticImpact('light');
          return;
      }
      if (typeof window.hapticSelection === 'function') window.hapticSelection();
  }

  function ensureStyles() {
    if (document.querySelector('link[data-dz-tariff-details-style]')) return;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = './css/dz-tariff-details.css?v=' + encodeURIComponent(BUILD);
    link.dataset.dzTariffDetailsStyle = BUILD;
    document.head.appendChild(link);
  }

  function tariffByKey(key) {
    return serverTariffs().find(tariff => tariff.key === key) || null;
  }

  function appendFeatureList(container, features) {
    const list = node('ul', 'dz-seller-tariff-features');
    features.forEach(feature => list.appendChild(node('li', '', feature)));
    container.appendChild(list);
  }

  function openSellerBot() {
    const app = window.Telegram && window.Telegram.WebApp;
    try {
      if (app && typeof app.openTelegramLink === 'function') {
        app.openTelegramLink(SELLER_BOT_URL);
        return;
      }
      if (app && typeof app.openLink === 'function') {
        app.openLink(SELLER_BOT_URL);
        return;
      }
    } catch (_) {}
    window.location.href = SELLER_BOT_URL;
  }

  function renderSelection(section) {
    if (!section) return;
    const detail = section.querySelector('[data-dz-tariff-details]');
    const hint = section.querySelector('.dz-seller-tariff-hint');
    const selected = tariffByKey(selectedTariff);

    section.querySelectorAll('[data-dz-tariff-card]').forEach(card => {
      const active = Boolean(selected && card.dataset.dzTariffCard === selected.key);
      card.classList.toggle('is-selected', active);
      const more = card.querySelector('.dz-seller-tariff-more');
      if (more) {
        more.textContent = active ? 'Скрыть' : 'Подробнее';
        more.setAttribute('aria-expanded', active ? 'true' : 'false');
      }
    });

    if (hint) hint.hidden = Boolean(selected);
    if (!detail) return;
    detail.replaceChildren();
    if (!selected) {
      detail.hidden = true;
      return;
    }

    detail.hidden = false;
    const head = node('div', 'dz-seller-tariff-details-head');
    head.appendChild(node('strong', '', `Что входит в ${selected.name}`));
    detail.appendChild(head);

    appendFeatureList(detail, selected.features);

    if (selected.extraFeatures.length) {
      detail.appendChild(node('div', 'dz-seller-tariff-details-subhead', `Дополнительно в ${selected.name}`));
      appendFeatureList(detail, selected.extraFeatures);
    }
  }

  function renderCheckout(section) {
    if (!section) return;
    const host = section.querySelector('[data-dz-tariff-checkout]');
    const selected = tariffByKey(checkoutTariff);
    if (!host) return;

    host.replaceChildren();
    if (!selected) {
      host.hidden = true;
      return;
    }

    host.hidden = false;
    const panel = node('div', 'dz-seller-tariff-checkout-panel');
    const head = node('div', 'dz-seller-tariff-checkout-head');
    const copy = node('div', 'dz-seller-tariff-checkout-title');
    copy.appendChild(node('strong', '', `Оформление ${selected.name}`));
    copy.appendChild(node('span', '', '30 дней'));
    head.appendChild(copy);
    head.appendChild(node('strong', 'dz-seller-tariff-checkout-price', 'Цена в DZ Seller'));
    panel.appendChild(head);
    panel.appendChild(node(
      'p',
      'dz-seller-tariff-checkout-copy',
      'Актуальная стоимость и доступные способы оплаты показываются в DZ Seller перед оформлением. Оплата разовая, без автопродления.'
    ));

    const open = node('button', 'dz-seller-tariff-checkout-action', 'Открыть DZ Seller');
    open.type = 'button';
    open.addEventListener('click', () => {
      haptic('impact');
      openSellerBot();
    });
    panel.appendChild(open);

    const close = node('button', 'dz-seller-tariff-checkout-close', 'Закрыть');
    close.type = 'button';
    close.addEventListener('click', () => {
      checkoutTariff = '';
      renderCheckout(section);
    });
    panel.appendChild(close);
    host.appendChild(panel);
  }

  function toggleTariff(section, key) {
    selectedTariff = selectedTariff === key ? '' : key;
    renderSelection(section);
    haptic();
  }

  function openCheckout(section, key) {
    checkoutTariff = key;
    renderCheckout(section);
    const host = section.querySelector('[data-dz-tariff-checkout]');
    if (host && typeof host.scrollIntoView === 'function') {
      host.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    haptic('impact');
  }

  function buildFreeModeSection() {
    ensureStyles();
    const section = node('section', 'dz-seller-tariffs dz-seller-free-mode');
    section.dataset.dzEarlyLaunchTariffs = BUILD;
    section.dataset.dzFreeMode = '1';
    section.appendChild(node('strong', '', 'Тарифы продавца'));
    section.appendChild(node('span', 'dz-seller-free-mode-badge', 'Бесплатный режим'));
    section.appendChild(node(
      'p',
      'dz-seller-free-mode-copy',
      'Сейчас все основные возможности DZ доступны продавцам бесплатно. Оплата подписки не требуется.'
    ));
    const list = node('ul', 'dz-seller-tariff-features');
    [
      'Товары — Без ограничений',
      'Управление магазином, заказами и доставкой',
      'AI-описания товаров в пределах дневного лимита',
      'Новые товары сверх лимита тарифа после завершения бесплатного режима'
    ].forEach(text => list.appendChild(node('li', '', text)));
    section.appendChild(list);
    return section;
  }

  function buildTariffs() {
    if (freeModeEnabled()) return buildFreeModeSection();
    ensureStyles();
    const section = node('section', 'dz-seller-tariffs');
    section.dataset.dzEarlyLaunchTariffs = BUILD;
    section.appendChild(node('strong', '', 'Тарифы продавца'));

    const grid = node('div', 'dz-seller-tariff-grid');
    serverTariffs().forEach(tariff => {
      const card = node('article', 'dz-seller-tariff');
      card.dataset.dzTariffCard = tariff.key;
      const periodLabel = tariff.key === 'free' ? 'Без срока' : '30 дней';
      card.setAttribute('aria-label', `${tariff.name}: ${periodLabel.toLowerCase()}`);
      card.appendChild(node('span', '', tariff.name));
      card.appendChild(node('strong', '', periodLabel));
      card.appendChild(node('small', '', tariff.details));

      const actions = node('div', 'dz-seller-tariff-actions');
      const more = node('button', 'dz-seller-tariff-more', 'Подробнее');
      more.type = 'button';
      more.setAttribute('aria-expanded', 'false');
      more.addEventListener('click', () => toggleTariff(section, tariff.key));

      actions.appendChild(more);
      if (tariff.key !== 'free') {
        const checkout = node('button', 'dz-seller-tariff-checkout-action', `Оформить ${tariff.name}`);
        checkout.type = 'button';
        checkout.addEventListener('click', () => openCheckout(section, tariff.key));
        actions.appendChild(checkout);
      }
      card.appendChild(actions);
      grid.appendChild(card);
    });
    section.appendChild(grid);
    section.appendChild(node('small', 'dz-seller-tariff-hint', 'Нажмите «Подробнее», чтобы посмотреть полный список возможностей.'));

    const detail = node('div', 'dz-seller-tariff-details');
    detail.dataset.dzTariffDetails = '1';
    detail.setAttribute('aria-live', 'polite');
    detail.hidden = true;
    section.appendChild(detail);

    const checkout = node('div', 'dz-seller-tariff-checkout');
    checkout.dataset.dzTariffCheckout = '1';
    checkout.setAttribute('aria-live', 'polite');
    checkout.hidden = true;
    section.appendChild(checkout);

    section.appendChild(node(
      'small',
      'dz-seller-tariff-status',
      'Актуальная стоимость и способы оплаты — в DZ Seller. Автопродление не включается.'
    ));
    return section;
  }

  function openLegalTerms() {
    const url = new URL(TERMS_URL, window.location.href).href;
    const app = window.Telegram && window.Telegram.WebApp;
    try {
      if (app && typeof app.openLink === 'function') {
        app.openLink(url);
        return;
      }
    } catch (_) {}
    window.location.href = url;
  }

  function closeTariffSheet() {
    const overlay = document.querySelector('[data-dz-tariff-sheet]');
    if (!overlay) return;
    overlay.remove();
    document.documentElement.classList.remove('dz-tariff-sheet-open');
  }

  function openTariffSheet() {
    ensureStyles();
    const existing = document.querySelector('[data-dz-tariff-sheet]');
    if (existing) return;

    selectedTariff = '';
    checkoutTariff = '';

    const overlay = node('div', 'dz-tariff-sheet-backdrop');
    overlay.dataset.dzTariffSheet = BUILD;
    const sheet = node('div', 'dz-tariff-sheet');
    sheet.setAttribute('role', 'dialog');
    sheet.setAttribute('aria-modal', 'true');
    sheet.setAttribute('aria-label', 'Тарифы продавца DZ');

    const header = node('div', 'dz-tariff-sheet-header');
    const heading = node('div', 'dz-tariff-sheet-heading');
    heading.appendChild(node('strong', '', 'Тарифы DZ'));
    heading.appendChild(node('span', '', 'Для продавцов'));
    const close = node('button', 'dz-tariff-sheet-x', '×');
    close.type = 'button';
    close.setAttribute('aria-label', 'Закрыть тарифы');
    close.addEventListener('click', closeTariffSheet);
    header.append(heading, close);
    sheet.appendChild(header);

    const content = node('div', 'dz-tariff-sheet-content');
    const tariffs = buildTariffs();
    content.appendChild(tariffs);
    renderSelection(tariffs);
    renderCheckout(tariffs);
    sheet.appendChild(content);

    const terms = node('button', 'dz-tariff-sheet-terms', 'Условия подписки');
    terms.type = 'button';
    terms.addEventListener('click', openLegalTerms);
    sheet.appendChild(terms);

    overlay.appendChild(sheet);
    overlay.addEventListener('click', event => {
      if (event.target === overlay) closeTariffSheet();
    });
    overlay.addEventListener('keydown', event => {
      if (event.key === 'Escape') closeTariffSheet();
    });
    document.body.appendChild(overlay);
    document.documentElement.classList.add('dz-tariff-sheet-open');
    close.focus({ preventScroll: true });
  }

  function ensureTariffs() {
    const subscription = document.querySelector('#sellerWorkspacePage [data-swprofile-subscription]');
    if (!subscription) return;
    const existing = subscription.querySelector('[data-dz-early-launch-tariffs]');
    const wantFree = freeModeEnabled();
    if (existing && (existing.dataset.dzFreeMode === '1') === wantFree) return;
    if (existing) existing.remove();

    const section = buildTariffs();
    const compliance = subscription.querySelector('[data-dz-compliance-link="seller-tariffs"]');
    if (compliance) subscription.insertBefore(section, compliance);
    else subscription.appendChild(section);
    renderSelection(section);
    renderCheckout(section);
    document.documentElement.dataset.dzEarlyLaunchTariffs = BUILD;
  }

  function handleInAppTariffEntry(event) {
    const target = event.target && event.target.closest
      ? event.target.closest('[data-dz-compliance-link="tariffs"], [data-dz-compliance-link="seller-tariffs"]')
      : null;
    if (!target) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    openTariffSheet();
  }

  function scheduleRefresh() {
    [80, 400, 1200, 3000, 6000].forEach(delay => window.setTimeout(ensureTariffs, delay));
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', scheduleRefresh, { once: true });
  } else {
    scheduleRefresh();
  }

  document.addEventListener('click', handleInAppTariffEntry, true);
  document.addEventListener('click', scheduleRefresh, true);
  document.addEventListener('dz:open-seller-tariffs', openTariffSheet);
  document.addEventListener('dz:seller-plan-catalog', event => {
    if (event && event.detail && typeof event.detail.freeMode === 'boolean') {
      window.DZ_SELLER_FREE_MODE = event.detail.freeMode;
    }
    scheduleRefresh();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') scheduleRefresh();
  });

  window.DZ_EARLY_LAUNCH_TARIFFS = Object.freeze({
    build: BUILD,
    refresh: ensureTariffs,
    open: openTariffSheet,
    close: closeTariffSheet
  });
})();