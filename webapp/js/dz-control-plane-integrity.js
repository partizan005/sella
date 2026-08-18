/* Stage P2.10C — Control Plane / storefront boundary cleanup.
 *
 * DZ does not custody buyer funds or maintain seller balances. The old seller
 * placeholder labelled “Финансы / Баланс и выплаты” therefore creates the wrong
 * product expectation and duplicates the existing Analytics surface.
 *
 * This module removes that one legacy placeholder from the marketplace seller
 * section. It performs no network requests, mutations, observers, or polling.
 */
(function () {
    'use strict';

    const BUILD = 'P2.10C.0';

    function isMarketplace() {
        const path = String(window.location && window.location.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function retireLegacyFinancePlaceholder() {
        if (!isMarketplace()) return false;
        let removed = false;
        document.querySelectorAll('.nevo-ref-seller-card').forEach(function (card) {
            const title = String(card.querySelector('strong')?.textContent || '').trim();
            const subtitle = String(card.querySelector('small')?.textContent || '').trim();
            if (title === 'Финансы' && subtitle.includes('Баланс и выплаты')) {
                card.remove();
                removed = true;
            }
        });
        document.documentElement.dataset.dzControlPlaneIntegrity = BUILD;
        return removed;
    }

    function boot() {
        retireLegacyFinancePlaceholder();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot, { once: true });
    } else {
        boot();
    }

    window.DZ_CONTROL_PLANE_INTEGRITY = Object.freeze({
        build: BUILD,
        refresh: retireLegacyFinancePlaceholder
    });
})();
