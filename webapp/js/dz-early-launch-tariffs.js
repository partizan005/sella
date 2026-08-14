/* DZ early-launch seller tariffs.
 * Public pricing is visible while payment methods remain intentionally hidden.
 * No provider calls, invoice creation, observers, or recurring timers.
 */
(function () {
  'use strict';

  const BUILD = '16.EL.0';
  const TARIFFS = Object.freeze([
    {
      name: 'Business',
      price: '9 990 ₽',
      details: '30 дней · до 30 товаров · заказы · аналитика · 0% комиссии'
    },
    {
      name: 'Pro',
      price: '19 990 ₽',
      details: '30 дней · без лимита по тарифу · AI · всё из Business · 0% комиссии'
    }
  ]);

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = String(text);
    return element;
  }

  function buildTariffs() {
    const section = node('section', 'dz-seller-tariffs');
    section.dataset.dzEarlyLaunchTariffs = BUILD;
    section.appendChild(node('strong', '', 'Тарифы продавца'));

    const grid = node('div', 'dz-seller-tariff-grid');
    TARIFFS.forEach(tariff => {
      const card = node('div', 'dz-seller-tariff');
      card.appendChild(node('span', '', tariff.name));
      card.appendChild(node('strong', '', tariff.price));
      card.appendChild(node('small', '', tariff.details));
      grid.appendChild(card);
    });
    section.appendChild(grid);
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
