/* DZ RECON.1 — approved Preview buyer presentation composed over production. */
(function () {
    'use strict';

    const BUILD = 'PILOT3.1.6B.8';
    const pathname = String(window.location && window.location.pathname || '').toLowerCase();
    const isMarketplace = pathname === '/' || pathname.endsWith('/index.html');
    const isSuperadmin = pathname.endsWith('/superadmin.html');

    function addStyle(selector, href, dataName, dataValue) {
        if (document.querySelector(selector)) return null;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = href;
        if (dataName) link.dataset[dataName] = dataValue;
        document.head.appendChild(link);
        return link;
    }

    function addScript(selector, src, dataName, dataValue, options) {
        const existing = document.querySelector(selector);
        if (existing) {
            if (options && typeof options.ready === 'function') options.ready(existing);
            return existing;
        }
        const script = document.createElement('script');
        script.src = src;
        script.async = Boolean(options && options.async);
        if (dataName) script.dataset[dataName] = dataValue;
        if (options && options.load) script.addEventListener('load', options.load, { once: true });
        if (options && options.error) script.addEventListener('error', options.error, { once: true });
        document.head.appendChild(script);
        return script;
    }

    function loadMarketplaceOwners() {
        if (!isMarketplace) return;

        addStyle('link[data-dz-reconciliation]', './css/dz-reconciliation.css?v=' + BUILD, 'dzReconciliation', BUILD);
        addStyle('link[data-dz-buyer-notifications]', './css/dz-buyer-notifications.css?v=UI17.4', 'dzBuyerNotifications', 'UI17.4');
        addStyle('link[data-dz-empty-error-offline]', './css/dz-empty-error-offline.css?v=UI16.0', 'dzEmptyErrorOffline', 'UI16.0');
        addStyle('link[data-dz-product-discovery-density]', './css/dz-product-discovery-density.css?v=UI16A.0', 'dzProductDiscoveryDensity', 'UI16A.0');
        addStyle('link[data-dz-plp-filter-architecture]', './css/dz-plp-filter-architecture.css?v=PILOT3.1.6', 'dzPlpFilterArchitecture', 'PILOT3.1.6');
        addStyle('link[data-dz-plp-sheet-swipe]', './css/dz-plp-sheet-swipe.css?v=UI16D.1', 'dzPlpSheetSwipe', 'UI16D.1');
        const homeStyle = addStyle('link[data-dz-home-v2]', './css/dz-home-v2.css?v=PILOT3.1.6B.4', 'dzHomeV2', 'PILOT3.1.6B.7') || document.querySelector('link[data-dz-home-v2]');
        addStyle('link[data-dz-home-v2-interactions]', './css/dz-home-v2-interactions.css?v=SUPERADMIN2C1B.0', 'dzHomeV2Interactions', 'UI18B.2');
        addStyle('link[data-dz-catalog-hub-v2]', './css/dz-catalog-hub-v2.css?v=UI18B.2', 'dzCatalogHubV2', 'UI18B.2');
        addStyle('link[data-dz-stores-index]', './css/dz-stores-index.css?v=UI18C.0', 'dzStoresIndex', 'UI18C.0');
        addStyle('link[data-dz-storefront-v2]', './css/dz-storefront-v2.css?v=PILOT3.1.6B', 'dzStorefrontV2', 'PILOT3.1.6B');
        addStyle('link[data-dz-product-card]', './css/dz-product-card.css?v=PILOT3.1.6B', 'dzProductCard', 'PILOT3.1.6B');

        addScript('script[data-dz-taxonomy-registry]', './js/dz-taxonomy-registry.js?v=SUPERADMIN2B.0', 'dzTaxonomyRegistry', 'SUPERADMIN2B.0', { async: false });
        addScript('script[data-dz-plp-filter-architecture]', './js/dz-plp-filter-architecture.js?v=PILOT3.1.6', 'dzPlpFilterArchitecture', 'PILOT3.1.6', { async: false });

        function loadFilterRecoveryRuntime(attempt) {
            const tries = Number(attempt) || 0;
            const marketplaceReady = typeof window.loadProducts === 'function'
                && typeof window.navigateToCategory === 'function';
            const filterAuthorityReady = window.DZ_PLP_FILTERS
                && typeof window.DZ_PLP_FILTERS.createStore === 'function';

            if (marketplaceReady && filterAuthorityReady) {
                addScript(
                    'script[data-dz-plp-filter-runtime]',
                    './js/dz-plp-filter-runtime.js?v=PILOT3.1.6',
                    'dzPlpFilterRuntime',
                    'PILOT3.1.6',
                    { async: false }
                );
                return;
            }
            if (tries < 40) {
                window.setTimeout(function () {
                    loadFilterRecoveryRuntime(tries + 1);
                }, 40);
            }
        }
        addScript('script[data-dz-plp-sheet-swipe]', './js/dz-plp-sheet-swipe.js?v=UI16D.1', 'dzPlpSheetSwipe', 'UI16D.1', { async: false });
        addScript('script[data-dz-buyer-notifications]', './js/dz-buyer-notifications.js?v=UI17.4', 'dzBuyerNotifications', 'UI17.4', { async: false });
        addScript('script[data-dz-favorite-feedback]', './js/dz-favorite-feedback.js?v=UI13.0', 'dzFavoriteFeedback', 'UI13.0', { async: false });
        addScript('script[data-dz-empty-error-offline]', './js/dz-empty-error-offline.js?v=LAUNCH3C.0', 'dzEmptyErrorOffline', 'UI16.0', { async: false });
        function revealLegacyHomeFallback() {
            const page = document.getElementById('homePage');
            if (document.body && !(page && page.classList.contains('dz-home-v2-ready'))) {
                document.body.classList.remove('dz-home-v2-pending');
            }
        }

        function loadHomeRuntime() {
            addScript(
                'script[data-dz-home-v2]',
                './js/dz-home-v2.js?v=PILOT3.1.6B.7',
                'dzHomeV2',
                'PILOT3.1.6B.7',
                {
                    async: false,
                    load: function () {
                        const page = document.getElementById('homePage');
                        if (!(page && page.classList.contains('dz-home-v2-ready'))) revealLegacyHomeFallback();
                    },
                    error: revealLegacyHomeFallback
                }
            );
        }

        if (!homeStyle || homeStyle.sheet) {
            loadHomeRuntime();
        } else {
            homeStyle.addEventListener('load', loadHomeRuntime, { once: true });
            homeStyle.addEventListener('error', revealLegacyHomeFallback, { once: true });
        }
        addScript('script[data-dz-catalog-hub-v2]', './js/dz-catalog-hub-v2.js?v=SUPERADMIN2B.0', 'dzCatalogHubV2', 'SUPERADMIN2B.0', { async: false });
        addScript('script[data-dz-taxonomy-merchandising]', './js/dz-taxonomy-merchandising.js?v=SUPERADMIN2C1B.0', 'dzTaxonomyMerchandising', 'SUPERADMIN2B.0', { async: false });
        addScript('script[data-dz-seller-taxonomy-bridge]', './js/dz-seller-taxonomy-bridge.js?v=SUPERADMIN2B.0', 'dzSellerTaxonomyBridge', 'SUPERADMIN2B.0', { async: false });

        function finishStorefront(controller) {
            const current = controller || window.DZ_STOREFRONT_V2_CONTROLLER || null;
            if (current && typeof current.install === 'function') {
                try { current.install(); } catch (_) {}
            }
            return current;
        }

        let resolveStorefront;
        if (!window.DZ_STOREFRONT_V2_READY || typeof window.DZ_STOREFRONT_V2_READY.then !== 'function') {
            window.DZ_STOREFRONT_V2_READY = new Promise(function (resolve) { resolveStorefront = resolve; });
        }

        function loadStoresRouting() {
            addScript('script[data-dz-stores-routing]', './js/dz-stores-routing.js?v=PILOT3.1.6B.5', 'dzStoresRouting', 'PILOT3.1.6B.5', { async: false });
        }

        function loadStorefrontReturnBridge() {
            addScript(
                'script[data-dz-storefront-pdp-return]',
                './js/dz-storefront-pdp-return.js?v=LAUNCH4E2.0',
                'dzStorefrontPdpReturn',
                'LAUNCH4E2.0',
                {
                    async: false,
                    load: function () {
                        const controller = finishStorefront();
                        if (resolveStorefront) resolveStorefront(controller);
                        loadStoresRouting();
                    },
                    error: function () {
                        if (resolveStorefront) resolveStorefront(null);
                        loadStoresRouting();
                    }
                }
            );
        }

        function loadStorefrontRuntime() {
            addScript(
                'script[data-dz-storefront-v2]',
                './js/dz-storefront-v2.js?v=PILOT3.1.6B.1',
                'dzStorefrontV2',
                'PILOT3.1.6B.1',
                { async: false, load: loadStorefrontReturnBridge, error: loadStoresRouting }
            );
        }

        function loadStoresModel() {
            addScript(
                'script[data-dz-stores-index]',
                './js/dz-stores-index.js?v=PILOT3.1.6B.2',
                'dzStoresIndex',
                'PILOT3.1.6B.2',
                { async: false, load: loadStorefrontRuntime, error: loadStorefrontRuntime }
            );
        }

        // marketplace-app.js is declared after frontend-composition.js. Delay
        // routing installation until its global navigation functions exist.
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', loadStoresModel, { once: true });
            document.addEventListener('DOMContentLoaded', function () {
                loadFilterRecoveryRuntime(0);
            }, { once: true });
        } else {
            loadStoresModel();
            loadFilterRecoveryRuntime(0);
        }

        document.documentElement.dataset.dzBuyerExperienceComposition = BUILD;
    }

    function loadCategoryControlPlane() {
        addScript(
            'script[data-dz-category-control-plane]',
            './js/dz-category-control-plane.js?v=SUPERADMIN2B.0',
            'dzCategoryControlPlane',
            'LAUNCH3B.0',
            { async: false }
        );
    }

    function loadStoreControlPlane() {
        if (!isSuperadmin) return;
        addStyle('link[data-dz-store-control-plane]', './css/dz-store-control-plane.css?v=UI18C.0', 'dzStoreControlPlane', 'UI18C.0');
        addStyle('link[data-dz-category-control-plane]', './css/dz-category-control-plane.css?v=SUPERADMIN2B.0', 'dzCategoryControlPlane', 'LAUNCH3A2.0');
        addScript('script[data-dz-taxonomy-registry]', './js/dz-taxonomy-registry.js?v=SUPERADMIN2B.0', 'dzTaxonomyRegistry', 'SUPERADMIN2B.0', { async: false });
        addScript(
            'script[data-dz-store-control-plane]',
            './js/dz-store-control-plane.js?v=SUPERADMIN2A.0',
            'dzStoreControlPlane',
            'UI18C.0',
            { async: false, load: loadCategoryControlPlane, error: loadCategoryControlPlane }
        );
    }

    loadMarketplaceOwners();
    loadStoreControlPlane();
})();