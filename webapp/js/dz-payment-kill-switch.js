/* Stage 17.1 — legacy Telegram Stars kill switch.
 *
 * The trusted provider integration is not live yet. Old standalone admin
 * controls must not reopen the previous Stars checkout. This compatibility
 * layer redirects those legacy entry points to the canonical DZ tariff sheet
 * and never creates an invoice or calls a payment provider.
 */
(function () {
  'use strict';

  const BUILD = '17.1.0';
  const LEGACY_TRIGGER_SELECTOR = [
    '[onclick*="openSubscriptionSheet"]',
    '[data-buy-plan]',
    '#subscriptionTestPaymentButton'
  ].join(',');

  function closeLegacyOverlay() {
    const overlay = document.getElementById('subscriptionOverlay');
    if (!overlay) return;
    overlay.hidden = true;
    overlay.classList.remove('visible');
  }

  function openCanonicalTariffs() {
    closeLegacyOverlay();

    const tariffs = window.DZ_EARLY_LAUNCH_TARIFFS;
    if (tariffs && typeof tariffs.open === 'function') {
      tariffs.open();
      return;
    }

    document.dispatchEvent(new CustomEvent('dz:open-seller-tariffs'));
  }

  function handleLegacyPaymentClick(event) {
    const target = event.target && event.target.closest
      ? event.target.closest(LEGACY_TRIGGER_SELECTOR)
      : null;
    if (!target) return;

    event.preventDefault();
    event.stopImmediatePropagation();
    openCanonicalTariffs();
  }

  function installGlobalKillSwitch() {
    closeLegacyOverlay();

    const legacyOpen = window.openSubscriptionSheet;
    if (typeof legacyOpen === 'function' && !legacyOpen.__dzPaymentKillSwitch) {
      const blockedOpen = function () {
        openCanonicalTariffs();
      };
      blockedOpen.__dzPaymentKillSwitch = true;
      window.openSubscriptionSheet = blockedOpen;
    }

    const legacyBuy = window.buySubscription;
    if (typeof legacyBuy === 'function' && !legacyBuy.__dzPaymentKillSwitch) {
      const blockedBuy = async function () {
        openCanonicalTariffs();
        return false;
      };
      blockedBuy.__dzPaymentKillSwitch = true;
      window.buySubscription = blockedBuy;
    }
  }

  document.documentElement.dataset.dzPaymentKillSwitch = BUILD;
  document.addEventListener('click', handleLegacyPaymentClick, true);

  [0, 80, 300, 900, 1800].forEach(delay => {
    window.setTimeout(installGlobalKillSwitch, delay);
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', installGlobalKillSwitch, { once: true });
  } else {
    installGlobalKillSwitch();
  }

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') installGlobalKillSwitch();
  });

  window.DZ_PAYMENT_KILL_SWITCH = Object.freeze({
    build: BUILD,
    openCanonicalTariffs
  });
})();
