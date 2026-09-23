/* DZ production reconciliation composition entry.
 * Keeps the verified production composition byte-for-byte in
 * frontend-core-composition.js and layers approved buyer UI owners separately.
 */
(function () {
    'use strict';

    const BUILD = 'PILOT3.1.6B.8';
    const CORE = './js/frontend-core-composition.js?v=' + BUILD;
    const BUYER = './js/dz-buyer-experience-composition.js?v=' + BUILD;
    const PRODUCT_CARD = './js/dz-product-card.js?v=' + BUILD;
    const PRODUCT_CONTROLS = './js/dz-product-list-controls.js?v=' + BUILD;
    window.DZ_CANONICAL_STOREFRONT = BUILD;

    function writeScript(src) {
        document.write('<script src="' + src + '"></script>');
    }

    function appendScript(src, onDone) {
        const script = document.createElement('script');
        script.src = src;
        script.async = false;
        if (typeof onDone === 'function') {
            script.addEventListener('load', onDone, { once: true });
            script.addEventListener('error', onDone, { once: true });
        }
        document.head.appendChild(script);
    }

    function dispatchCatalogLoaded(products, error) {
        if (typeof window.dispatchEvent !== 'function' || typeof window.CustomEvent !== 'function') return;
        window.dispatchEvent(new window.CustomEvent('dz:catalog-loaded', {
            detail: {
                products: Array.isArray(products) ? products : [],
                shop: window._currentShop || null,
                error: error || null
            }
        }));
    }

    function wrapProductionCatalogLoader() {
        const original = window.loadCatalog;
        if (typeof original !== 'function') return false;
        if (original.__dzCatalogHomeBridge === true) return true;

        async function loadCatalogWithHomeSignal() {
            try {
                const result = await original.apply(this, arguments);
                const products = Array.isArray(result)
                    ? result
                    : (Array.isArray(window._catalog) ? window._catalog : []);
                dispatchCatalogLoaded(products, null);
                return result;
            } catch (error) {
                dispatchCatalogLoaded([], error);
                throw error;
            }
        }

        loadCatalogWithHomeSignal.__dzCatalogHomeBridge = true;
        window.loadCatalog = loadCatalogWithHomeSignal;
        return true;
    }

    function installCatalogHomeBridge() {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', wrapProductionCatalogLoader, { once: true });
            return;
        }
        wrapProductionCatalogLoader();
    }

    document.documentElement.dataset.dzFrontendReconciliation = BUILD;
    installCatalogHomeBridge();

    // index.html loads this entry as a classic parser-blocking script. Preserve
    // production composition ordering exactly in that canonical path.
    if (document.readyState === 'loading') {
        writeScript(PRODUCT_CARD);
        writeScript(PRODUCT_CONTROLS);
        writeScript(CORE);
        writeScript(BUYER);
        return;
    }

    // Fail-open fallback for non-canonical dynamic loads (admin tooling/tests).
    appendScript(PRODUCT_CARD, function () {
        appendScript(PRODUCT_CONTROLS, function () {
            appendScript(CORE, function () {
                appendScript(BUYER);
            });
        });
    });
})();
