(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        root.DZ_STOREFRONT_PDP_RETURN = api;
        if (root.DZ_STOREFRONT_V2_CONTROLLER) {
            root.DZ_STOREFRONT_V2_CONTROLLER = api.install(
                root,
                root.DZ_STOREFRONT_V2_CONTROLLER
            );
        }
    }
})(typeof window !== 'undefined' ? window : null, function () {
    'use strict';

    const BUILD = 'UI18E.PDP.3';
    const AUDIENCE_LABELS = Object.freeze({
        men: 'Мужчинам',
        women: 'Женщинам',
        unisex: 'Унисекс',
        kids: 'Детям'
    });

    function install(rootRef, baseController) {
        if (!rootRef || !rootRef.document) throw new Error('Storefront PDP bridge requires document');
        if (!baseController || typeof baseController.getState !== 'function') {
            throw new Error('Storefront PDP bridge requires controller');
        }

        const existing = rootRef.__DZ_STOREFRONT_PDP_RETURN__;
        if (existing && existing.base === baseController && existing.controller) {
            return existing.controller;
        }

        let snapshot = null;
        let restoring = false;
        let productBackHandler = null;
        const originalOpenProductDirect = typeof rootRef.openProductDirect === 'function'
            ? rootRef.openProductDirect
            : null;
        const originalOpenProductDetail = typeof rootRef.openProductDetail === 'function'
            ? rootRef.openProductDetail
            : null;
        const originalGoBack = typeof rootRef.goBack === 'function'
            ? rootRef.goBack
            : null;

        function visibleStorefront() {
            const page = rootRef.document.getElementById('storefrontPage');
            return Boolean(page && !page.hidden && page.style && page.style.display !== 'none');
        }

        function clone(value) {
            return JSON.parse(JSON.stringify(value == null ? null : value));
        }

        function captureReturnState() {
            const current = baseController.getState();
            if (!current || !current.shop) return null;
            const page = rootRef.document.getElementById('storefrontPage');
            snapshot = {
                shop: current.shop,
                products: Array.isArray(current.products) ? current.products.slice() : [],
                view: clone(current.view || {}),
                scrollY: Math.max(0, Math.round(Number(rootRef.scrollY) || 0)),
                pageScrollTop: Math.max(0, Math.round(Number(page && page.scrollTop) || 0))
            };
            return snapshot;
        }

        function routingController() {
            return rootRef.DZ_STORES_ROUTING || null;
        }

        function suspendRoutingBack() {
            const routing = routingController();
            if (routing && typeof routing.suspendForProduct === 'function') {
                routing.suspendForProduct();
            }
        }

        function resumeRoutingBack() {
            const routing = routingController();
            if (routing && typeof routing.resumeAfterProductReturn === 'function') {
                routing.resumeAfterProductReturn();
            }
        }

        function telegramBackButton() {
            const app = (rootRef.NEVO_TELEGRAM && rootRef.NEVO_TELEGRAM.webApp)
                || (rootRef.Telegram && rootRef.Telegram.WebApp)
                || null;
            return app && app.BackButton ? app.BackButton : null;
        }

        function releaseProductBackHandler() {
            const button = telegramBackButton();
            if (!button || !productBackHandler) return;
            try {
                if (typeof button.offClick === 'function') button.offClick(productBackHandler);
            } catch (_) {}
            productBackHandler = null;
        }

        function cleanLegacyBackBinding() {
            const button = telegramBackButton();
            if (!button) return;
            releaseProductBackHandler();
            if (typeof button.offClick !== 'function') return;
            try { if (originalGoBack) button.offClick(originalGoBack); } catch (_) {}
            try { if (rootRef.goBack) button.offClick(rootRef.goBack); } catch (_) {}
        }

        function restoreScroll(saved) {
            const run = function () {
                const page = rootRef.document.getElementById('storefrontPage');
                if (page && saved.pageScrollTop > 0) page.scrollTop = saved.pageScrollTop;
                if (typeof rootRef.scrollTo === 'function') {
                    rootRef.scrollTo({ top: saved.scrollY, behavior: 'auto' });
                }
            };
            if (typeof rootRef.requestAnimationFrame === 'function') {
                rootRef.requestAnimationFrame(run);
            } else if (typeof rootRef.setTimeout === 'function') {
                rootRef.setTimeout(run, 0);
            } else {
                run();
            }
        }

        function polishStorefrontChrome() {
            const page = rootRef.document.getElementById('storefrontPage');
            if (!page || typeof page.querySelector !== 'function') return;
            const more = page.querySelector('.dz-storefront-v2-more');
            if (!more) return;
            if (typeof more.replaceChildren === 'function') more.replaceChildren();
            else while (more.firstChild) more.removeChild(more.firstChild);
            more.textContent = '•••';
            more.setAttribute('aria-label', 'Ещё действия');
            more.setAttribute('title', 'Ещё действия');
        }

        function localizeAudienceOptions() {
            const overlay = rootRef.document.getElementById('dzStorefrontFilterOverlay');
            if (!overlay || typeof overlay.querySelectorAll !== 'function') return;
            Array.from(overlay.querySelectorAll('[data-filter-key="audience"]') || [])
                .forEach(function (button) {
                    const value = String(button && button.dataset && button.dataset.filterValue || '')
                        .trim().toLowerCase();
                    const label = AUDIENCE_LABELS[value];
                    if (label) button.textContent = label;
                });
        }

        function installPresentationPolish() {
            if (rootRef.__DZ_STOREFRONT_PRESENTATION_POLISH__) return;
            rootRef.__DZ_STOREFRONT_PRESENTATION_POLISH__ = true;
            const documentRef = rootRef.document;
            if (!documentRef || typeof documentRef.addEventListener !== 'function') return;
            documentRef.addEventListener('click', function (event) {
                const target = event && event.target;
                const filterButton = target && typeof target.closest === 'function'
                    ? target.closest('.dz-storefront-v2-filter')
                    : null;
                if (filterButton) localizeAudienceOptions();
            });
        }

        function restoreFromProduct() {
            if (!snapshot || restoring) return false;
            const saved = snapshot;
            snapshot = null;
            restoring = true;
            try {
                baseController.open(saved.shop, saved.products, saved.view);
                polishStorefrontChrome();
                restoreScroll(saved);
                cleanLegacyBackBinding();
                resumeRoutingBack();
                return true;
            } finally {
                restoring = false;
            }
        }

        function runProductBack(thisArg, args) {
            if (!snapshot || restoring) {
                return originalGoBack ? originalGoBack.apply(thisArg || rootRef, args || []) : undefined;
            }
            const result = originalGoBack
                ? originalGoBack.apply(thisArg || rootRef, args || [])
                : undefined;
            restoreFromProduct();
            return result;
        }

        function bindProductBack() {
            const button = telegramBackButton();
            if (!button || !originalGoBack) return false;
            releaseProductBackHandler();
            if (typeof button.offClick === 'function') {
                try { button.offClick(originalGoBack); } catch (_) {}
                try { if (rootRef.goBack) button.offClick(rootRef.goBack); } catch (_) {}
            }
            productBackHandler = function () {
                return runProductBack(rootRef, []);
            };
            if (typeof button.onClick === 'function') button.onClick(productBackHandler);
            if (typeof button.show === 'function') button.show();
            return true;
        }

        function hasPendingProductReturn() {
            return Boolean(snapshot);
        }

        function findCatalogProduct(productId) {
            const id = String(productId == null ? '' : productId).trim();
            if (!id) return null;
            const catalog = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            return catalog.find(function (product) {
                return String(product && product.id) === id;
            }) || null;
        }

        function openCanonicalProductDirect(productId) {
            const product = findCatalogProduct(productId);
            if (product && originalOpenProductDetail) {
                originalOpenProductDetail.call(rootRef, product);
                return true;
            }
            if (originalOpenProductDirect) {
                return originalOpenProductDirect.call(rootRef, productId);
            }
            return false;
        }

        function openProductFromStorefront(productId) {
            const id = String(productId == null ? '' : productId).trim();
            if (!id) return false;
            captureReturnState();
            suspendRoutingBack();
            const opened = openCanonicalProductDirect(id);
            if (!opened) {
                snapshot = null;
                resumeRoutingBack();
                return false;
            }
            bindProductBack();
            return true;
        }

        if (originalOpenProductDirect || originalOpenProductDetail) {
            rootRef.openProductDirect = function (productId) {
                const shouldCapture = visibleStorefront() && !restoring;
                if (shouldCapture) {
                    captureReturnState();
                    suspendRoutingBack();
                }
                const result = openCanonicalProductDirect(productId);
                if (shouldCapture && snapshot && result !== false) bindProductBack();
                if (shouldCapture && result === false) {
                    snapshot = null;
                    resumeRoutingBack();
                }
                return result;
            };
        }

        if (originalGoBack) {
            rootRef.goBack = function () {
                return runProductBack(this, Array.from(arguments));
            };
        }

        function renderWithPolish() {
            const result = baseController.render.apply(baseController, arguments);
            polishStorefrontChrome();
            return result;
        }

        function openWithPolish() {
            const result = baseController.open.apply(baseController, arguments);
            polishStorefrontChrome();
            return result;
        }

        function openFilterSheetWithPolish() {
            const result = baseController.openFilterSheet.apply(baseController, arguments);
            localizeAudienceOptions();
            return result;
        }

        installPresentationPolish();

        const controller = Object.freeze(Object.assign({}, baseController, {
            BUILD_PDP_RETURN: BUILD,
            render: renderWithPolish,
            open: openWithPolish,
            openFilterSheet: openFilterSheetWithPolish,
            captureProductReturnState: captureReturnState,
            openProductFromStorefront,
            hasPendingProductReturn,
            restoreFromProduct
        }));

        rootRef.__DZ_STOREFRONT_PDP_RETURN__ = {
            base: baseController,
            controller,
            originalOpenProductDirect,
            originalOpenProductDetail,
            originalGoBack
        };
        if (rootRef.document.documentElement && rootRef.document.documentElement.dataset) {
            rootRef.document.documentElement.dataset.dzStorefrontPdpReturn = BUILD;
        }
        return controller;
    }

    return Object.freeze({ BUILD, install });
});
