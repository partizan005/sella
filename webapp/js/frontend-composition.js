/* DZ frontend feature composition owner.
 * Core modules stay narrow:
 *   config.js             -> public configuration only
 *   api-client.js         -> HTTP + Telegram-only request boundary
 *   runtime-stability.js  -> splash / Telegram lifecycle / runtime state
 *
 * This file owns feature asset composition only. It contains no data authority,
 * business mutations, privileged credentials, DOM observers, or recurring loops.
 */
(function () {
    'use strict';

    const BUILD = '17.7.27';
    const DZ_INTERACTION_LIFECYCLE_BUILD = 'UI1.1';
    const DZ_BRAND_BUILD = '16.DZ.0';
    const DZ_EARLY_LAUNCH_BUILD = '16.EL.7';
    const DZ_PAYMENT_KILL_SWITCH_BUILD = '17.1.0';
    const DZ_STAGE16_5_BUILD = '16.5.5';
    const DZ_IMAGE_PIPELINE_BUILD = 'PIP.2';
    const DZ_SELLER_PRODUCTS_BUILD = '16.2I.7';
    const DZ_TYPOGRAPHY_BUILD = 'TP.2';
    const DZ_BUYER_PRODUCT_BUILD = '1.5.1';
    const DZ_PDP_SHARE_BUILD = 'UI16D.2';
    const DZ_BUYER_SIZE_FIT_BUILD = '1.1.0';
    const DZ_BUYER_STOCK_POOLS_BUILD = '1.0.0';
    const DZ_SELLER_SIZE_FIT_BUILD = '1.0.0';
    const DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD = 'UI8.0';
    const DZ_FAVORITE_FEEDBACK_BUILD = 'UI13.0';
    const DZ_EMPTY_ERROR_OFFLINE_BUILD = 'UI16.0';
    const DZ_PRODUCT_DISCOVERY_DENSITY_BUILD = 'UI16A.0';
    const DZ_PLP_SHEET_SWIPE_BUILD = 'UI16D.1';
    const DZ_HOME_V2_BUILD = 'UI18B.2';
    const DZ_CATALOG_HUB_V2_BUILD = 'UI18B.2';
    const DZ_STORES_INDEX_BUILD = 'UI18C.0';
    const DZ_STOREFRONT_V2_BUILD = 'UI18E.0';
    const DZ_STORE_CONTROL_PLANE_BUILD = 'UI18C.0';
    const pathname = String(window.location && window.location.pathname || '').toLowerCase();
    const isMarketplace = pathname === '/' || pathname.endsWith('/index.html');
    const isAdmin = pathname.endsWith('/admin.html');
    const isSuperadmin = pathname.endsWith('/superadmin.html');

    function addStyle(selector, href, dataName, dataValue) {
        if (document.querySelector(selector)) return null;
        const style = document.createElement('link');
        style.rel = 'stylesheet';
        style.href = href;
        if (dataName) style.dataset[dataName] = dataValue;
        document.head.appendChild(style);
        return style;
    }

    function addScript(selector, src, dataName, dataValue, options) {
        const existing = document.querySelector(selector);
        if (existing) return existing;
        const script = document.createElement('script');
        script.src = src;
        script.async = Boolean(options && options.async);
        if (dataName) script.dataset[dataName] = dataValue;
        if (options && options.load) script.addEventListener('load', options.load, { once: true });
        if (options && options.error) script.addEventListener('error', options.error, { once: true });
        document.head.appendChild(script);
        return script;
    }

    function loadStage16_2g() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-nevo-stage16-2g-ui]',
            './css/stage16-2g-telegram-ui.css?v=16.2G.1',
            'nevoStage16_2gUi',
            '16.2G.1'
        );
        addScript(
            'script[data-nevo-stage16-2g-ui]',
            './js/stage16-2g-telegram-ui.js?v=16.2I.1',
            'nevoStage16_2gUi',
            '16.2I.1',
            { async: false }
        );
    }

    function loadControlPlane() {
        if (!isMarketplace && !isSuperadmin) return;
        addScript(
            'script[data-nevo-control-plane-runtime]',
            './js/control-plane-runtime.js?v=16.1.0',
            'nevoControlPlaneRuntime',
            '16.1.0',
            { async: true }
        );
    }

    function loadSellerWorkspace() {
        if (!isMarketplace) return;

        addScript(
            'script[data-nevo-seller-workspace-runtime]',
            './js/seller-workspace-runtime.js?v=16.2.0',
            'nevoSellerWorkspaceRuntime',
            '16.2.0',
            { async: true }
        );

        function loadSellerProducts() {
            addScript(
                'script[data-nevo-seller-products-runtime]',
                './js/seller-workspace-products.js?v=' + encodeURIComponent(DZ_SELLER_PRODUCTS_BUILD),
                'nevoSellerProductsRuntime',
                DZ_SELLER_PRODUCTS_BUILD,
                { async: true }
            );
        }

        const existingImagePipeline = document.querySelector('script[data-dz-seller-image-pipeline]');
        if (!existingImagePipeline) {
            addScript(
                'script[data-dz-seller-image-pipeline]',
                './js/seller-image-pipeline.js?v=' + encodeURIComponent(DZ_IMAGE_PIPELINE_BUILD),
                'dzSellerImagePipeline',
                DZ_IMAGE_PIPELINE_BUILD,
                { async: false, load: loadSellerProducts, error: loadSellerProducts }
            );
        } else if (window.DZ_SELLER_IMAGE_PIPELINE) {
            loadSellerProducts();
        } else {
            existingImagePipeline.addEventListener('load', loadSellerProducts, { once: true });
            existingImagePipeline.addEventListener('error', loadSellerProducts, { once: true });
        }

        addScript(
            'script[data-nevo-seller-profile-runtime]',
            './js/seller-workspace-profile.js?v=16.2J.0',
            'nevoSellerProfileRuntime',
            '16.2J.0',
            { async: true }
        );

        function loadSellerNavigationStability() {
            addScript(
                'script[data-nevo-seller-navigation-stability]',
                './js/seller-navigation-stability.js?v=16.2F.0',
                'nevoSellerNavigationStability',
                '16.2F.0',
                { async: false }
            );
        }

        function loadSellerPolish() {
            const existing = document.querySelector('script[data-nevo-seller-polish-runtime]');
            if (existing) {
                if (window.NEVO_SELLER_TELEGRAM) loadSellerNavigationStability();
                else existing.addEventListener('load', loadSellerNavigationStability, { once: true });
                return;
            }
            addScript(
                'script[data-nevo-seller-polish-runtime]',
                './js/seller-workspace-polish.js?v=16.2I.1',
                'nevoSellerPolishRuntime',
                '16.2I.1',
                { async: true, load: loadSellerNavigationStability, error: loadSellerNavigationStability }
            );
        }

        const existingNative = document.querySelector('script[data-nevo-seller-telegram-runtime]');
        if (!existingNative) {
            addScript(
                'script[data-nevo-seller-telegram-runtime]',
                './js/seller-workspace-telegram.js?v=16.2F.0',
                'nevoSellerTelegramRuntime',
                '16.2F.0',
                { async: false, load: loadSellerPolish, error: loadSellerNavigationStability }
            );
        } else if (window.NEVO_SELLER_TELEGRAM) {
            loadSellerPolish();
        } else {
            existingNative.addEventListener('load', loadSellerPolish, { once: true });
        }
    }

    function loadDzInteractionLifecycle() {
        if (!isMarketplace) return;
        const selector = 'script[data-dz-interaction-lifecycle]';
        const existing = document.querySelector(selector);
        if (existing) {
            if (window.DZ_INTERACTION_LIFECYCLE) loadSellerWorkspace();
            else {
                existing.addEventListener('load', loadSellerWorkspace, { once: true });
                existing.addEventListener('error', loadSellerWorkspace, { once: true });
            }
            return;
        }
        addScript(
            selector,
            './js/dz-interaction-lifecycle.js?v=' + encodeURIComponent(DZ_INTERACTION_LIFECYCLE_BUILD),
            'dzInteractionLifecycle',
            DZ_INTERACTION_LIFECYCLE_BUILD,
            { async: false, load: loadSellerWorkspace, error: loadSellerWorkspace }
        );
    }

    function loadDzBrandRuntime() {
        addScript(
            'script[data-dz-brand-runtime-loader]',
            './js/dz-brand-runtime.js?v=' + encodeURIComponent(DZ_BRAND_BUILD),
            'dzBrandRuntimeLoader',
            DZ_BRAND_BUILD,
            { async: false }
        );
    }

    function loadDzEarlyLaunchTariffs() {
        addScript(
            'script[data-dz-early-launch-tariffs-loader]',
            './js/dz-early-launch-tariffs.js?v=' + encodeURIComponent(DZ_EARLY_LAUNCH_BUILD),
            'dzEarlyLaunchTariffsLoader',
            DZ_EARLY_LAUNCH_BUILD,
            { async: false }
        );
    }

    function loadDzPaymentKillSwitch() {
        addScript(
            'script[data-dz-payment-kill-switch-loader]',
            './js/dz-payment-kill-switch.js?v=' + encodeURIComponent(DZ_PAYMENT_KILL_SWITCH_BUILD),
            'dzPaymentKillSwitchLoader',
            DZ_PAYMENT_KILL_SWITCH_BUILD,
            { async: false }
        );
    }

    function loadDzSellerEditingCompatibility() {
        if (isAdmin || isSuperadmin) return;
        addStyle(
            'link[data-dz-seller-size-fit]',
            './css/dz-seller-size-fit.css?v=' + encodeURIComponent(DZ_SELLER_SIZE_FIT_BUILD),
            'dzSellerSizeFit',
            DZ_SELLER_SIZE_FIT_BUILD
        );
        addStyle(
            'link[data-dz-stage16-5-2-style]',
            './css/stage16-5-2-editor-canonical.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_2Style',
            DZ_STAGE16_5_BUILD
        );
        addStyle(
            'link[data-dz-stage16-5-4-style]',
            './css/stage16-5-4-category-sizing.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_4Style',
            DZ_STAGE16_5_BUILD
        );
        addScript(
            'script[data-dz-stage16-5-seller-loader]',
            './js/stage16-5-seller-size-fit.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzSellerSizeFit',
            DZ_SELLER_SIZE_FIT_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-stage16-5-editor-guard-loader]',
            './js/stage16-5-editor-dirty-guard.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5EditorGuardLoader',
            DZ_STAGE16_5_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-stage16-5-2-editor-loader]',
            './js/stage16-5-2-editor-canonical.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_2EditorLoader',
            DZ_STAGE16_5_BUILD,
            { async: false }
        );
    }

    function loadDzTypographyPolish() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-typography-polish]',
            './css/dz-typography-polish.css?v=' + encodeURIComponent(DZ_TYPOGRAPHY_BUILD),
            'dzTypographyPolish',
            DZ_TYPOGRAPHY_BUILD
        );
    }

    function loadDzBuyerNotificationPreference() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-buyer-notification-preference]',
            './css/dz-buyer-notification-preference.css?v=' + encodeURIComponent(DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD),
            'dzBuyerNotificationPreference',
            DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD
        );
        addScript(
            'script[data-dz-buyer-notification-preference]',
            './js/dz-buyer-notification-preference.js?v=' + encodeURIComponent(DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD),
            'dzBuyerNotificationPreference',
            DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD,
            { async: false }
        );
    }

    function loadDzFavoriteFeedback() {
        if (!isMarketplace) return;
        addScript(
            'script[data-dz-favorite-feedback]',
            './js/dz-favorite-feedback.js?v=' + encodeURIComponent(DZ_FAVORITE_FEEDBACK_BUILD),
            'dzFavoriteFeedback',
            DZ_FAVORITE_FEEDBACK_BUILD,
            { async: false }
        );
    }

    function loadDzEmptyErrorOffline() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-empty-error-offline]',
            './css/dz-empty-error-offline.css?v=' + encodeURIComponent(DZ_EMPTY_ERROR_OFFLINE_BUILD),
            'dzEmptyErrorOffline',
            DZ_EMPTY_ERROR_OFFLINE_BUILD
        );
        addScript(
            'script[data-dz-empty-error-offline]',
            './js/dz-empty-error-offline.js?v=' + encodeURIComponent(DZ_EMPTY_ERROR_OFFLINE_BUILD),
            'dzEmptyErrorOffline',
            DZ_EMPTY_ERROR_OFFLINE_BUILD,
            { async: false }
        );
    }

    function loadDzProductDiscoveryDensity() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-product-discovery-density]',
            './css/dz-product-discovery-density.css?v=' + encodeURIComponent(DZ_PRODUCT_DISCOVERY_DENSITY_BUILD),
            'dzProductDiscoveryDensity',
            DZ_PRODUCT_DISCOVERY_DENSITY_BUILD
        );
    }

    function loadDzPlpSheetSwipe() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-plp-sheet-swipe]',
            './css/dz-plp-sheet-swipe.css?v=' + encodeURIComponent(DZ_PLP_SHEET_SWIPE_BUILD),
            'dzPlpSheetSwipe',
            DZ_PLP_SHEET_SWIPE_BUILD
        );
        addScript(
            'script[data-dz-plp-sheet-swipe]',
            './js/dz-plp-sheet-swipe.js?v=' + encodeURIComponent(DZ_PLP_SHEET_SWIPE_BUILD),
            'dzPlpSheetSwipe',
            DZ_PLP_SHEET_SWIPE_BUILD,
            { async: false }
        );
    }

    function loadDzHomeV2() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-home-v2]',
            './css/dz-home-v2.css?v=' + encodeURIComponent(DZ_HOME_V2_BUILD),
            'dzHomeV2',
            DZ_HOME_V2_BUILD
        );
        addStyle(
            'link[data-dz-home-v2-interactions]',
            './css/dz-home-v2-interactions.css?v=' + encodeURIComponent(DZ_HOME_V2_BUILD),
            'dzHomeV2Interactions',
            DZ_HOME_V2_BUILD
        );

        const loadRuntime = function () {
            addScript(
                'script[data-dz-home-v2]',
                './js/dz-home-v2.js?v=' + encodeURIComponent(DZ_HOME_V2_BUILD),
                'dzHomeV2',
                DZ_HOME_V2_BUILD,
                { async: false }
            );
        };

        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', loadRuntime, { once: true });
        } else {
            loadRuntime();
        }
    }

    function loadDzCatalogHubV2() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-catalog-hub-v2]',
            './css/dz-catalog-hub-v2.css?v=' + encodeURIComponent(DZ_CATALOG_HUB_V2_BUILD),
            'dzCatalogHubV2',
            DZ_CATALOG_HUB_V2_BUILD
        );
        addScript(
            'script[data-dz-catalog-hub-v2]',
            './js/dz-catalog-hub-v2.js?v=' + encodeURIComponent(DZ_CATALOG_HUB_V2_BUILD),
            'dzCatalogHubV2',
            DZ_CATALOG_HUB_V2_BUILD,
            { async: false }
        );
    }

    function loadDzStorefrontV2(onReady) {
        if (!isMarketplace) {
            if (typeof onReady === 'function') onReady();
            return;
        }
        addStyle(
            'link[data-dz-storefront-v2]',
            './css/dz-storefront-v2.css?v=' + encodeURIComponent(DZ_STOREFRONT_V2_BUILD),
            'dzStorefrontV2',
            DZ_STOREFRONT_V2_BUILD
        );

        const existingReady = window.DZ_STOREFRONT_V2_READY;
        if (existingReady && typeof existingReady.then === 'function') {
            existingReady.then(function () {
                if (typeof onReady === 'function') onReady();
            });
            return;
        }

        let resolveReady;
        window.DZ_STOREFRONT_V2_READY = new Promise(function (resolve) {
            resolveReady = resolve;
        });
        let completed = false;
        const finish = function (controller) {
            if (completed) return;
            completed = true;
            const current = controller || window.DZ_STOREFRONT_V2_CONTROLLER || null;
            if (current && typeof current.install === 'function') {
                try { current.install(); } catch (_) {}
            }
            resolveReady(current);
            if (typeof onReady === 'function') onReady();
        };
        const fail = function () {
            if (completed) return;
            completed = true;
            resolveReady(null);
            if (typeof onReady === 'function') onReady();
        };
        const loadBridge = function () {
            if (window.DZ_STOREFRONT_PDP_RETURN && window.DZ_STOREFRONT_V2_CONTROLLER) {
                finish(window.DZ_STOREFRONT_V2_CONTROLLER);
                return;
            }
            const existingBridge = document.querySelector('script[data-dz-storefront-pdp-return]');
            if (!existingBridge) {
                addScript(
                    'script[data-dz-storefront-pdp-return]',
                    './js/dz-storefront-pdp-return.js?v=' + encodeURIComponent(DZ_STOREFRONT_V2_BUILD),
                    'dzStorefrontPdpReturn',
                    DZ_STOREFRONT_V2_BUILD,
                    {
                        async: false,
                        load: function () { finish(window.DZ_STOREFRONT_V2_CONTROLLER); },
                        error: fail
                    }
                );
            } else if (window.DZ_STOREFRONT_PDP_RETURN) {
                finish(window.DZ_STOREFRONT_V2_CONTROLLER);
            } else {
                existingBridge.addEventListener(
                    'load',
                    function () { finish(window.DZ_STOREFRONT_V2_CONTROLLER); },
                    { once: true }
                );
                existingBridge.addEventListener('error', fail, { once: true });
            }
        };

        const existingRuntime = document.querySelector('script[data-dz-storefront-v2]');
        if (!existingRuntime) {
            addScript(
                'script[data-dz-storefront-v2]',
                './js/dz-storefront-v2.js?v=' + encodeURIComponent(DZ_STOREFRONT_V2_BUILD),
                'dzStorefrontV2',
                DZ_STOREFRONT_V2_BUILD,
                { async: false, load: loadBridge, error: fail }
            );
        } else if (window.DZ_STOREFRONT_V2_CONTROLLER) {
            loadBridge();
        } else {
            existingRuntime.addEventListener('load', loadBridge, { once: true });
            existingRuntime.addEventListener('error', fail, { once: true });
        }
    }

    function loadDzStoresIndex() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-stores-index]',
            './css/dz-stores-index.css?v=' + encodeURIComponent(DZ_STORES_INDEX_BUILD),
            'dzStoresIndex',
            DZ_STORES_INDEX_BUILD
        );

        const loadRouting = function () {
            addScript(
                'script[data-dz-stores-routing]',
                './js/dz-stores-routing.js?v=' + encodeURIComponent(DZ_STORES_INDEX_BUILD),
                'dzStoresRouting',
                DZ_STORES_INDEX_BUILD,
                { async: false }
            );
        };

        const loadStorefrontThenRouting = function () {
            loadDzStorefrontV2(loadRouting);
        };

        const loadStoresRuntime = function () {
            const existing = document.querySelector('script[data-dz-stores-index]');
            if (!existing) {
                addScript(
                    'script[data-dz-stores-index]',
                    './js/dz-stores-index.js?v=' + encodeURIComponent(DZ_STORES_INDEX_BUILD),
                    'dzStoresIndex',
                    DZ_STORES_INDEX_BUILD,
                    { async: false, load: loadStorefrontThenRouting }
                );
            } else if (window.DZ_STORES_INDEX_MODEL) {
                loadStorefrontThenRouting();
            } else {
                existing.addEventListener('load', loadStorefrontThenRouting, { once: true });
            }
        };

        // marketplace-app.js is declared after frontend-composition.js in index.html.
        // Delay Stores ownership until DOM ready so the legacy openAllShops()
        // declaration cannot overwrite the internal UI18C route.
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', loadStoresRuntime, { once: true });
        } else {
            loadStoresRuntime();
        }
    }

    function loadDzStoreControlPlane() {
        if (!isSuperadmin) return;
        addStyle(
            'link[data-dz-store-control-plane]',
            './css/dz-store-control-plane.css?v=' + encodeURIComponent(DZ_STORE_CONTROL_PLANE_BUILD),
            'dzStoreControlPlane',
            DZ_STORE_CONTROL_PLANE_BUILD
        );
        const loadRuntime = function () {
            addScript(
                'script[data-dz-store-control-plane]',
                './js/dz-store-control-plane.js?v=' + encodeURIComponent(DZ_STORE_CONTROL_PLANE_BUILD),
                'dzStoreControlPlane',
                DZ_STORE_CONTROL_PLANE_BUILD,
                { async: true }
            );
        };
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', loadRuntime, { once: true });
        } else {
            loadRuntime();
        }
    }

    function loadDzPdpShareAccessibility() {
        if (!isMarketplace) return;
        addScript(
            'script[data-dz-pdp-share-accessibility]',
            './js/dz-pdp-share-accessibility.js?v=' + encodeURIComponent(DZ_PDP_SHARE_BUILD),
            'dzPdpShareAccessibility',
            DZ_PDP_SHARE_BUILD,
            { async: false }
        );
    }

    function loadDzBuyerProduct() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-buyer-size-fit]',
            './css/dz-buyer-size-fit.css?v=' + encodeURIComponent(DZ_BUYER_SIZE_FIT_BUILD),
            'dzBuyerSizeFit',
            DZ_BUYER_SIZE_FIT_BUILD
        );
        addStyle(
            'link[data-dz-buyer-stock-pools]',
            './css/dz-buyer-stock-pools.css?v=' + encodeURIComponent(DZ_BUYER_STOCK_POOLS_BUILD),
            'dzBuyerStockPools',
            DZ_BUYER_STOCK_POOLS_BUILD
        );
        addStyle(
            'link[data-dz-buyer-product]',
            './css/dz-buyer-product.css?v=' + encodeURIComponent(DZ_BUYER_PRODUCT_BUILD),
            'dzBuyerProduct',
            DZ_BUYER_PRODUCT_BUILD
        );
        addStyle(
            'link[data-dz-pdp-share-accessibility]',
            './css/dz-pdp-share-accessibility.css?v=' + encodeURIComponent(DZ_PDP_SHARE_BUILD),
            'dzPdpShareAccessibility',
            DZ_PDP_SHARE_BUILD
        );
        addScript(
            'script[data-dz-buyer-size-fit]',
            './js/dz-buyer-size-fit.js?v=' + encodeURIComponent(DZ_BUYER_SIZE_FIT_BUILD),
            'dzBuyerSizeFit',
            DZ_BUYER_SIZE_FIT_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-buyer-stock-pools]',
            './js/dz-buyer-stock-pools.js?v=' + encodeURIComponent(DZ_BUYER_STOCK_POOLS_BUILD),
            'dzBuyerStockPools',
            DZ_BUYER_STOCK_POOLS_BUILD,
            { async: false }
        );
        addScript(
            'script[data-dz-buyer-product]',
            './js/dz-buyer-product.js?v=' + encodeURIComponent(DZ_BUYER_PRODUCT_BUILD),
            'dzBuyerProduct',
            DZ_BUYER_PRODUCT_BUILD,
            { async: false, load: loadDzPdpShareAccessibility, error: loadDzPdpShareAccessibility }
        );
    }

    loadStage16_2g();
    loadControlPlane();
    loadDzInteractionLifecycle();
    loadDzBrandRuntime();
    loadDzEarlyLaunchTariffs();
    loadDzPaymentKillSwitch();
    loadDzSellerEditingCompatibility();
    loadDzTypographyPolish();
    loadDzBuyerNotificationPreference();
    loadDzFavoriteFeedback();
    loadDzEmptyErrorOffline();
    loadDzProductDiscoveryDensity();
    loadDzPlpSheetSwipe();
    loadDzHomeV2();
    loadDzCatalogHubV2();
    loadDzStoresIndex();
    loadDzStoreControlPlane();
    loadDzBuyerProduct();
    document.documentElement.dataset.dzFrontendComposition = BUILD;
})();