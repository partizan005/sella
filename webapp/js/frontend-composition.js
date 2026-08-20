/* Stage 17.6A / P2.10D / P2.8B / P2.11 / P2.12A / P2.12B / P2.12C / P2.12D / P2.12E / P2.13 / P2.14 / P2.15A / P2.17A / P2.17A.1 — explicit frontend feature composition owner.
 * This file composes reviewed feature assets only. It contains no data authority,
 * business mutations, privileged credentials, DOM observers, or recurring loops.
 */
(function () {
    'use strict';

    const BUILD = '17.6.0';
    const DZ_RELEASE_COMPOSITION_BUILD = 'P2.10D.0';
    const DZ_BRAND_BUILD = '16.DZ.1';
    const DZ_EARLY_LAUNCH_BUILD = '16.EL.0';
    const DZ_PAYMENT_KILL_SWITCH_BUILD = '17.1.0';
    const DZ_STAGE16_5_BUILD = '16.5.5';
    const DZ_TRIAL_CONTROL_BUILD = 'P2.7.0';
    const DZ_FIRST_SELLER_LAUNCH_BUILD = 'P2.8A.0';
    const DZ_SELLER_APPROVAL_HANDOFF_BUILD = 'P2.8B.0';
    const DZ_BUYER_CHECKOUT_HANDOFF_BUILD = 'P2.9A.1';
    const DZ_SELLER_IDENTITY_BUILD = 'P2.10A.0';
    const DZ_CONTROL_PLANE_INTEGRITY_BUILD = 'P2.10C.0';
    const DZ_ENTITLEMENT_ORIGIN_BUILD = 'P2.11.0';
    const DZ_BUYER_MERCHANDISING_BUILD = 'P2.12A.0';
    const DZ_CATEGORY_SEARCH_CONVERSION_BUILD = 'P2.12B.0';
    const DZ_MERCHANDISING_COLLECTIONS_BUILD = 'P2.12C.0';
    const DZ_BUYER_TRUST_DECISION_BUILD = 'P2.12D.0';
    const DZ_SELLER_TRUST_PROFILE_BUILD = 'P2.12E.0';
    const DZ_POST_ORDER_CONFIDENCE_BUILD = 'P2.14.0';
    const DZ_PRODUCT_MEDIA_GRID_BUILD = 'P2.15A.0';
    const DZ_CATEGORY_TAXONOMY_BUILD = 'P2.17A.0';
    const DZ_GENERIC_CATEGORY_ROUTING_BUILD = 'P2.17A.1';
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
            './css/stage16-2g-telegram-ui.css?v=16.2G.0',
            'nevoStage16_2gUi',
            '16.2G.0'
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
            './js/control-plane-runtime.js?v=16.1.1',
            'nevoControlPlaneRuntime',
            '16.1.1',
            { async: true }
        );
    }

    function loadDzTrialControlPlane() {
        if (!isSuperadmin) return;
        addStyle(
            'link[data-dz-trial-control-plane-style]',
            './css/dz-trial-control-plane.css?v=' + encodeURIComponent(DZ_TRIAL_CONTROL_BUILD),
            'dzTrialControlPlaneStyle',
            DZ_TRIAL_CONTROL_BUILD
        );
        addScript(
            'script[data-dz-trial-control-plane-loader]',
            './js/dz-trial-control-plane.js?v=' + encodeURIComponent(DZ_TRIAL_CONTROL_BUILD),
            'dzTrialControlPlaneLoader',
            DZ_TRIAL_CONTROL_BUILD,
            { async: true }
        );
    }

    function loadDzEntitlementOrigin() {
        if (!isSuperadmin) return;
        addStyle(
            'link[data-dz-entitlement-origin-style]',
            './css/dz-entitlement-origin.css?v=' + encodeURIComponent(DZ_ENTITLEMENT_ORIGIN_BUILD),
            'dzEntitlementOriginStyle',
            DZ_ENTITLEMENT_ORIGIN_BUILD
        );
        addScript(
            'script[data-dz-entitlement-origin-loader]',
            './js/dz-entitlement-origin.js?v=' + encodeURIComponent(DZ_ENTITLEMENT_ORIGIN_BUILD),
            'dzEntitlementOriginLoader',
            DZ_ENTITLEMENT_ORIGIN_BUILD,
            { async: true }
        );
    }

    function loadDzGenericCategoryRouting() {
        if (!isMarketplace) return;
        addScript(
            'script[data-dz-generic-category-routing-runtime]',
            './js/dz-generic-category-routing.js?v=' + encodeURIComponent(DZ_GENERIC_CATEGORY_ROUTING_BUILD),
            'dzGenericCategoryRoutingRuntime',
            DZ_GENERIC_CATEGORY_ROUTING_BUILD,
            { async: false }
        );
    }

    function loadDzBuyerMerchandising() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-buyer-merchandising-style]',
            './css/dz-buyer-merchandising.css?v=' + encodeURIComponent(DZ_BUYER_MERCHANDISING_BUILD),
            'dzBuyerMerchandisingStyle',
            DZ_BUYER_MERCHANDISING_BUILD
        );
        addScript(
            'script[data-dz-buyer-merchandising-runtime]',
            './js/dz-buyer-merchandising.js?v=' + encodeURIComponent(DZ_BUYER_MERCHANDISING_BUILD),
            'dzBuyerMerchandisingRuntime',
            DZ_BUYER_MERCHANDISING_BUILD,
            { async: false }
        );
    }

    function loadDzCategorySearchConversion() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-category-search-conversion-style]',
            './css/dz-category-search-conversion.css?v=' + encodeURIComponent(DZ_CATEGORY_SEARCH_CONVERSION_BUILD),
            'dzCategorySearchConversionStyle',
            DZ_CATEGORY_SEARCH_CONVERSION_BUILD
        );
        addScript(
            'script[data-dz-category-search-conversion-runtime]',
            './js/dz-category-search-conversion.js?v=' + encodeURIComponent(DZ_CATEGORY_SEARCH_CONVERSION_BUILD),
            'dzCategorySearchConversionRuntime',
            DZ_CATEGORY_SEARCH_CONVERSION_BUILD,
            { async: false }
        );
    }

    function loadDzMerchandisingCollections() {
        if (isMarketplace) {
            addStyle(
                'link[data-dz-merchandising-collections-style]',
                './css/dz-merchandising-collections.css?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD),
                'dzMerchandisingCollectionsStyle',
                DZ_MERCHANDISING_COLLECTIONS_BUILD
            );
            addScript(
                'script[data-dz-merchandising-collections-runtime]',
                './js/dz-merchandising-collections.js?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD),
                'dzMerchandisingCollectionsRuntime',
                DZ_MERCHANDISING_COLLECTIONS_BUILD,
                { async: false }
            );
        }
        if (isSuperadmin) {
            addStyle(
                'link[data-dz-merchandising-control-plane-style]',
                './css/dz-merchandising-control-plane.css?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD),
                'dzMerchandisingControlPlaneStyle',
                DZ_MERCHANDISING_COLLECTIONS_BUILD
            );
            addScript(
                'script[data-dz-merchandising-control-plane-runtime]',
                './js/dz-merchandising-control-plane.js?v=' + encodeURIComponent(DZ_MERCHANDISING_COLLECTIONS_BUILD),
                'dzMerchandisingControlPlaneRuntime',
                DZ_MERCHANDISING_COLLECTIONS_BUILD,
                { async: false }
            );
        }
    }

    function loadDzCategoryTaxonomy() {
        if (!isMarketplace && !isSuperadmin) return;
        if (isSuperadmin) {
            addStyle(
                'link[data-dz-category-control-plane-style]',
                './css/dz-category-control-plane.css?v=' + encodeURIComponent(DZ_CATEGORY_TAXONOMY_BUILD),
                'dzCategoryControlPlaneStyle',
                DZ_CATEGORY_TAXONOMY_BUILD
            );
        }
        addScript(
            'script[data-dz-category-taxonomy-runtime]',
            './js/dz-category-taxonomy.js?v=' + encodeURIComponent(DZ_CATEGORY_TAXONOMY_BUILD),
            'dzCategoryTaxonomyRuntime',
            DZ_CATEGORY_TAXONOMY_BUILD,
            { async: false }
        );
    }

    function loadDzBuyerTrustDecision() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-buyer-trust-decision-style]',
            './css/dz-buyer-trust-decision.css?v=' + encodeURIComponent(DZ_BUYER_TRUST_DECISION_BUILD),
            'dzBuyerTrustDecisionStyle',
            DZ_BUYER_TRUST_DECISION_BUILD
        );
        addScript(
            'script[data-dz-buyer-trust-decision-runtime]',
            './js/dz-buyer-trust-decision.js?v=' + encodeURIComponent(DZ_BUYER_TRUST_DECISION_BUILD),
            'dzBuyerTrustDecisionRuntime',
            DZ_BUYER_TRUST_DECISION_BUILD,
            { async: false }
        );
    }

    function loadDzPostOrderConfidence() {
        if (!isMarketplace) return;
        addScript(
            'script[data-dz-post-order-confidence-runtime]',
            './js/dz-post-order-confidence.js?v=' + encodeURIComponent(DZ_POST_ORDER_CONFIDENCE_BUILD),
            'dzPostOrderConfidenceRuntime',
            DZ_POST_ORDER_CONFIDENCE_BUILD,
            { async: false }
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
        addScript(
            'script[data-nevo-seller-products-runtime]',
            './js/seller-workspace-products.js?v=16.2I.1',
            'nevoSellerProductsRuntime',
            '16.2I.1',
            { async: true }
        );
        addScript(
            'script[data-nevo-seller-profile-runtime]',
            './js/seller-workspace-profile.js?v=16.2I.1',
            'nevoSellerProfileRuntime',
            '16.2I.1',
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
                './js/seller-workspace-telegram.js?v=16.2F.1',
                'nevoSellerTelegramRuntime',
                '16.2F.1',
                { async: false, load: loadSellerPolish, error: loadSellerNavigationStability }
            );
        } else if (window.NEVO_SELLER_TELEGRAM) {
            loadSellerPolish();
        } else {
            existingNative.addEventListener('load', loadSellerPolish, { once: true });
        }
    }

    function loadDzSellerTrustProfileCompleteness() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-seller-trust-profile-style]',
            './css/dz-seller-trust-profile-completeness.css?v=' + encodeURIComponent(DZ_SELLER_TRUST_PROFILE_BUILD),
            'dzSellerTrustProfileStyle',
            DZ_SELLER_TRUST_PROFILE_BUILD
        );
        addScript(
            'script[data-dz-seller-trust-profile-runtime]',
            './js/dz-seller-trust-profile-completeness.js?v=' + encodeURIComponent(DZ_SELLER_TRUST_PROFILE_BUILD),
            'dzSellerTrustProfileRuntime',
            DZ_SELLER_TRUST_PROFILE_BUILD,
            { async: false }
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

    function loadDzFirstSellerLaunch() {
        if (!isAdmin) return;
        addStyle(
            'link[data-dz-first-seller-launch-style]',
            './css/dz-first-seller-launch.css?v=' + encodeURIComponent(DZ_FIRST_SELLER_LAUNCH_BUILD),
            'dzFirstSellerLaunchStyle',
            DZ_FIRST_SELLER_LAUNCH_BUILD
        );
        addScript(
            'script[data-dz-first-seller-launch-runtime]',
            './js/dz-first-seller-launch.js?v=' + encodeURIComponent(DZ_SELLER_APPROVAL_HANDOFF_BUILD),
            'dzFirstSellerLaunchRuntime',
            DZ_SELLER_APPROVAL_HANDOFF_BUILD,
            { async: false }
        );
    }

    function loadDzBuyerCheckoutHandoff() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-buyer-checkout-handoff-style]',
            './css/dz-buyer-checkout-handoff.css?v=' + encodeURIComponent(DZ_BUYER_CHECKOUT_HANDOFF_BUILD),
            'dzBuyerCheckoutHandoffStyle',
            DZ_BUYER_CHECKOUT_HANDOFF_BUILD
        );
        addScript(
            'script[data-dz-buyer-checkout-handoff-runtime]',
            './js/dz-buyer-checkout-handoff.js?v=' + encodeURIComponent(DZ_BUYER_CHECKOUT_HANDOFF_BUILD),
            'dzBuyerCheckoutHandoffRuntime',
            DZ_BUYER_CHECKOUT_HANDOFF_BUILD,
            { async: false }
        );
    }

    function loadDzSellerIdentityIntegrity() {
        if (!isMarketplace && !isSuperadmin) return;
        addScript(
            'script[data-dz-seller-identity-integrity-loader]',
            './js/dz-seller-identity-integrity.js?v=' + encodeURIComponent(DZ_SELLER_IDENTITY_BUILD),
            'dzSellerIdentityIntegrityLoader',
            DZ_SELLER_IDENTITY_BUILD,
            { async: false }
        );
    }

    function loadDzControlPlaneIntegrity() {
        if (!isMarketplace) return;
        addScript(
            'script[data-dz-control-plane-integrity-loader]',
            './js/dz-control-plane-integrity.js?v=' + encodeURIComponent(DZ_CONTROL_PLANE_INTEGRITY_BUILD),
            'dzControlPlaneIntegrityLoader',
            DZ_CONTROL_PLANE_INTEGRITY_BUILD,
            { async: false }
        );
    }

    function loadDzStage16_5() {
        if (isAdmin || isSuperadmin) return;

        addStyle(
            'link[data-dz-stage16-5-style-loader]',
            './css/stage16-5-size-fit.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5StyleLoader',
            DZ_STAGE16_5_BUILD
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
        addStyle(
            'link[data-dz-stage16-5-5-style]',
            './css/stage16-5-5-buyer-variant-ux.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5_5Style',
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
            'script[data-dz-stage16-5-buyer-loader]',
            './js/stage16-5-buyer-size-fit.js?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD),
            'dzStage16_5BuyerLoader',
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

    function loadDzProductMediaGridConsistency() {
        if (!isMarketplace) return;
        addStyle(
            'link[data-dz-product-media-grid-style]',
            './css/dz-product-media-grid-consistency.css?v=' + encodeURIComponent(DZ_PRODUCT_MEDIA_GRID_BUILD),
            'dzProductMediaGridStyle',
            DZ_PRODUCT_MEDIA_GRID_BUILD
        );
    }

    loadStage16_2g();
    loadControlPlane();
    loadDzTrialControlPlane();
    loadDzEntitlementOrigin();
    loadDzGenericCategoryRouting();
    loadDzBuyerMerchandising();
    loadDzCategorySearchConversion();
    loadDzMerchandisingCollections();
    loadDzCategoryTaxonomy();
    loadDzBuyerTrustDecision();
    loadDzPostOrderConfidence();
    loadSellerWorkspace();
    loadDzSellerTrustProfileCompleteness();
    loadDzBrandRuntime();
    loadDzEarlyLaunchTariffs();
    loadDzPaymentKillSwitch();
    loadDzFirstSellerLaunch();
    loadDzBuyerCheckoutHandoff();
    loadDzSellerIdentityIntegrity();
    loadDzControlPlaneIntegrity();
    loadDzStage16_5();
    loadDzProductMediaGridConsistency();
    document.documentElement.dataset.dzFrontendComposition = BUILD;
    document.documentElement.dataset.dzReleaseComposition = DZ_RELEASE_COMPOSITION_BUILD;
    document.documentElement.dataset.dzEntitlementOrigin = DZ_ENTITLEMENT_ORIGIN_BUILD;
    document.documentElement.dataset.dzGenericCategoryRouting = DZ_GENERIC_CATEGORY_ROUTING_BUILD;
    document.documentElement.dataset.dzBuyerMerchandising = DZ_BUYER_MERCHANDISING_BUILD;
    document.documentElement.dataset.dzCategorySearchConversion = DZ_CATEGORY_SEARCH_CONVERSION_BUILD;
    document.documentElement.dataset.dzMerchandisingCollections = DZ_MERCHANDISING_COLLECTIONS_BUILD;
    document.documentElement.dataset.dzCategoryTaxonomy = DZ_CATEGORY_TAXONOMY_BUILD;
    document.documentElement.dataset.dzBuyerTrustDecision = DZ_BUYER_TRUST_DECISION_BUILD;
    document.documentElement.dataset.dzSellerTrustProfileCompleteness = DZ_SELLER_TRUST_PROFILE_BUILD;
    document.documentElement.dataset.dzPostOrderConfidence = DZ_POST_ORDER_CONFIDENCE_BUILD;
    document.documentElement.dataset.dzProductMediaGridConsistency = DZ_PRODUCT_MEDIA_GRID_BUILD;
})();
