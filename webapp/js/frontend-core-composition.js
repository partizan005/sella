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

    const BUILD = '17.7.13-SUPERADMIN2B';
    const DZ_INTERACTION_LIFECYCLE_BUILD = 'UI1.1';
    const DZ_BRAND_BUILD = '16.DZ.0';
    const DZ_EARLY_LAUNCH_BUILD = '16.EL.7';
    const DZ_PAYMENT_KILL_SWITCH_BUILD = '17.1.0';
    const DZ_STAGE16_5_BUILD = 'SUPERADMIN2B.0';
    const DZ_IMAGE_PIPELINE_BUILD = 'PIP.2';
    const DZ_SELLER_PRODUCTS_BUILD = 'SUPERADMIN2B.0';
    const DZ_SELLER_TELEGRAM_BUILD = 'LAUNCH1R.0';
    const DZ_TYPOGRAPHY_BUILD = 'TP.2';
    const DZ_BUYER_PRODUCT_BUILD = 'LAUNCH4D1R1.0';
    const DZ_BUYER_SIZE_FIT_BUILD = 'SUPERADMIN2B.0';
    const DZ_BUYER_STOCK_POOLS_BUILD = '1.0.0';
    const DZ_SELLER_SIZE_FIT_BUILD = '1.0.0';
    const DZ_BUYER_NOTIFICATION_PREFERENCE_BUILD = 'LAUNCH3C.0';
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

    function ensureStyleReady(selector, href, dataName, dataValue) {
        return new Promise(resolve => {
            let style = document.querySelector(selector);
            if (!style) style = addStyle(selector, href, dataName, dataValue);
            if (!style) {
                resolve(null);
                return;
            }
            if (style.sheet) {
                resolve(style);
                return;
            }
            let settled = false;
            const finish = () => {
                if (settled) return;
                settled = true;
                resolve(style);
            };
            style.addEventListener('load', finish, { once: true });
            style.addEventListener('error', finish, { once: true });
            window.setTimeout(finish, 2500);
        });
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
            './js/control-plane-runtime.js?v=SUPERADMIN2D.1',
            'nevoControlPlaneRuntime',
            'SUPERADMIN2D.1',
            { async: true }
        );
    }

    async function loadSellerWorkspace() {
        if (!isMarketplace) return;

        await Promise.all([
            ensureStyleReady(
                'link[data-nevo-seller-workspace-v2]',
                './css/seller-workspace-v2.css?v=16.2F.2',
                'nevoSellerWorkspaceV2',
                '16.2F.2'
            ),
            ensureStyleReady(
                'link[data-nevo-seller-telegram-native]',
                './css/seller-workspace-telegram.css?v=' + encodeURIComponent(DZ_SELLER_TELEGRAM_BUILD),
                'nevoSellerTelegramNative',
                DZ_SELLER_TELEGRAM_BUILD
            ),
            ensureStyleReady(
                'link[data-dz-launch2-seller-tabs-polish]',
                './css/launch2-seller-tabs-polish.css?v=LAUNCH2.2',
                'dzLaunch2SellerTabsPolish',
                'LAUNCH2.2'
            )
        ]);

        addScript(
            'script[data-nevo-seller-workspace-runtime]',
            './js/seller-workspace-runtime.js?v=LAUNCH3C.0',
            'nevoSellerWorkspaceRuntime',
            '16.2.1',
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
                './js/seller-workspace-telegram.js?v=' + encodeURIComponent(DZ_SELLER_TELEGRAM_BUILD),
                'nevoSellerTelegramRuntime',
                DZ_SELLER_TELEGRAM_BUILD,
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
            'dzStage16_5SellerLoader',
            DZ_STAGE16_5_BUILD,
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
            { async: false }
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
    loadDzBuyerProduct();
    document.documentElement.dataset.dzFrontendComposition = BUILD;
})();
