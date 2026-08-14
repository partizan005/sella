/* DZ early-launch seller tariffs.
 * Public pricing is visible while payment methods remain intentionally hidden.
 * No provider calls, invoice creation, observers, or recurring timers.
 */
(function () {
  'use strict';

  const BUILD = '16.EL.2';
  const TARIFFS = Object.freeze([
    {
      key: 'business',
      name: 'Business',
      price: '9 990 ₽',
      details: '30 дней · до 30 товаров · заказы · аналитика · 0% комиссии',
      features: Object.freeze([
        'До 30 активных товаров',
        'Размеры, цвета, варианты SKU и точные остатки',
        'Управление заказами и статусами',
        'Доставка и самовывоз',
        'Базовая аналитика магазина',
        'Публичная витрина и ссылка на магазин',
        '0% комиссии DZ с продаж'
      ]),
      extraFeatures: Object.freeze([])
    },
    {
      key: 'pro',
      name: 'Pro',
      price: '19 990 ₽',
      details: '30 дней · без лимита товаров · AI · всё из Business · 0% комиссии',
      features: Object.freeze([
        'Всё из Business'
      ]),
      extraFeatures: Object.freeze([
        'Без лимита товаров по тарифу',
        'AI-помощник для подготовки описаний товаров'
      ])
    }
  ]);

  let selectedTariff = '';

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = String(text);
    return element;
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
    return TARIFFS.find(tariff => tariff.key === key) || null;
  }

  function appendFeatureList(container, features) {
    const list = node('ul', 'dz-seller-tariff-features');
    features.forEach(feature => list.appendChild(node('li', '', feature)));
    container.appendChild(list);
  }

  function renderSelection(section) {
    if (!section) return;
    const detail = section.querySelector('[data-dz-tariff-details]');
    const hint = section.querySelector('.dz-seller-tariff-hint');
    const selected = tariffByKey(selectedTariff);

    section.querySelectorAll('[data-dz-tariff-card]').forEach(card => {
      const active = Boolean(selected && card.dataset.dzTariffCard === selected.key);
      card.classList.toggle('is-selected', active);
      card.setAttribute('aria-expanded', active ? 'true' : 'false');
      const more = card.querySelector('.dz-seller-tariff-more');
      if (more) more.textContent = active ? 'Скрыть' : 'Подробнее';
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

  function toggleTariff(section, key) {
    selectedTariff = selectedTariff === key ? '' : key;
    renderSelection(section);
    try {
      const haptic = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
      if (haptic && typeof haptic.selectionChanged === 'function') haptic.selectionChanged();
    } catch (_) {}
  }

  function buildTariffs() {
    ensureStyles();
    const section = node('section', 'dz-seller-tariffs');
    section.dataset.dzEarlyLaunchTariffs = BUILD;
    section.appendChild(node('strong', '', 'Тарифы продавца'));

    const grid = node('div', 'dz-seller-tariff-grid');
    TARIFFS.forEach(tariff => {
      const card = node('div', 'dz-seller-tariff');
      card.dataset.dzTariffCard = tariff.key;
      card.setAttribute('role', 'button');
      card.setAttribute('tabindex', '0');
      card.setAttribute('aria-expanded', 'false');
      card.setAttribute('aria-label', `${tariff.name}: ${tariff.price}. Подробнее о тарифе`);
      card.appendChild(node('span', '', tariff.name));
      card.appendChild(node('strong', '', tariff.price));
      card.appendChild(node('small', '', tariff.details));
      card.appendChild(node('span', 'dz-seller-tariff-more', 'Подробнее'));
      card.addEventListener('click', () => toggleTariff(section, tariff.key));
      card.addEventListener('keydown', event => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        toggleTariff(section, tariff.key);
      });
      grid.appendChild(card);
    });
    section.appendChild(grid);
    section.appendChild(node('small', 'dz-seller-tariff-hint', 'Нажмите тариф, чтобы посмотреть полный список возможностей.'));

    const detail = node('div', 'dz-seller-tariff-details');
    detail.dataset.dzTariffDetails = '1';
    detail.setAttribute('aria-live', 'polite');
    detail.hidden = true;
    section.appendChild(detail);

    section.appendChild(node(
      'small',
      'dz-seller-tariff-status',
      'Оплата подключается. До запуска платежей списаний не будет.'
    ));
    return section;
  }

  function ensureTariffs() {
    const subscription = document.querySelector('#sellerWorkspacePage [data-swprofile-subscription]');
    if (!subscription) return;
    if (subscription.querySelector('[data-dz-early-launch-tariffs]')) return;

    const section = buildTariffs();
    const compliance = subscription.querySelector('[data-dz-compliance-link="seller-tariffs"]');
    if (compliance) subscription.insertBefore(section, compliance);
    else subscription.appendChild(section);
    renderSelection(section);
    document.documentElement.dataset.dzEarlyLaunchTariffs = BUILD;
  }

  function scheduleRefresh() {
    [80, 400, 1200, 3000, 6000].forEach(delay => window.setTimeout(ensureTariffs, delay));
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', scheduleRefresh, { once: true });
  } else {
    scheduleRefresh();
  }

  document.addEventListener('click', scheduleRefresh, true);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') scheduleRefresh();
  });

  window.DZ_EARLY_LAUNCH_TARIFFS = Object.freeze({
    build: BUILD,
    refresh: ensureTariffs
  });
})();
