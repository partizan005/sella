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

    const BUILD = 'UI18E.PDP.4';
    const AUDIENCE_LABELS = Object.freeze({
        men: 'Мужчинам',
        women: 'Женщинам',
        unisex: 'Унисекс',
        kids: 'Детям'
    });
    const MULTI_FILTERS = new Set(['sizes', 'colors', 'brands']);
    const BOOLEAN_FILTERS = new Set(['halalOnly', 'onlyDiscount', 'inStock']);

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
        let unifiedOverlay = null;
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

        function node(tag, className, text) {
            const el = rootRef.document.createElement(tag);
            if (className) el.className = className;
            if (text != null) el.textContent = String(text);
            return el;
        }

        function icon(name) {
            const el = node('i');
            if (el.dataset) el.dataset.lucide = name;
            else el.setAttribute('data-lucide', name);
            return el;
        }

        function renderIcons() {
            try {
                if (typeof rootRef.renderLucide === 'function') rootRef.renderLucide();
                else if (rootRef.lucide && typeof rootRef.lucide.createIcons === 'function') {
                    rootRef.lucide.createIcons();
                }
            } catch (_) {}
        }

        function ensurePolishStyles() {
            const documentRef = rootRef.document;
            if (!documentRef || !documentRef.head || typeof documentRef.createElement !== 'function') return;
            if (documentRef.getElementById('dzStorefrontV2PolishStyles')) return;
            const style = documentRef.createElement('style');
            style.id = 'dzStorefrontV2PolishStyles';
            style.textContent = `
                .dz-storefront-v2-subscribe {
                    min-height: 40px !important;
                    padding: 0 2px !important;
                    border-radius: 0 !important;
                    background: transparent !important;
                    color: var(--dz-accent, #0A84FF) !important;
                    font-size: 16px !important;
                    font-weight: 700 !important;
                    display: inline-flex !important;
                    align-items: center !important;
                    gap: 5px !important;
                }
                .dz-storefront-v2-subscribe::before {
                    content: '+';
                    display: inline-block;
                    color: var(--dz-accent, #0A84FF);
                    font-size: 20px;
                    line-height: 1;
                    font-weight: 500;
                    transform: translateY(-1px);
                }
                .dz-storefront-v2-subscribe[aria-pressed="true"]::before {
                    content: '✓';
                    font-size: 16px;
                    font-weight: 700;
                    transform: none;
                }
                .dz-storefront-v2-share {
                    width: 40px;
                    min-height: 40px;
                    border: 0;
                    border-radius: 12px;
                    display: grid;
                    place-items: center;
                    background: var(--tg-theme-secondary-bg-color, #f1f3f5);
                    color: var(--dz-accent, #0A84FF);
                    -webkit-tap-highlight-color: transparent;
                }
                .dz-storefront-v2-share svg { width: 19px; height: 19px; }
                .dz-storefront-v2-sort { display: none !important; }
                .dz-storefront-v2-results-toolbar { margin-bottom: 4px !important; }
            `;
            documentRef.head.appendChild(style);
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

        function replaceNode(oldNode, nextNode) {
            if (!oldNode || !nextNode) return false;
            if (typeof oldNode.replaceWith === 'function') {
                oldNode.replaceWith(nextNode);
                return true;
            }
            if (oldNode.parentNode && typeof oldNode.parentNode.replaceChild === 'function') {
                oldNode.parentNode.replaceChild(nextNode, oldNode);
                return true;
            }
            return false;
        }

        function shareStoreDirect() {
            try {
                if (typeof rootRef.shareShop === 'function') {
                    rootRef.shareShop();
                    return true;
                }
                const current = baseController.getState();
                const slug = String(current && current.shop && current.shop.slug || '').trim();
                if (slug && typeof rootRef.shareShopBySlug === 'function') {
                    rootRef.shareShopBySlug(slug);
                    return true;
                }
            } catch (_) {}
            if (typeof rootRef.showToast === 'function') rootRef.showToast('Не удалось поделиться магазином');
            return false;
        }

        function closeUnifiedSheet() {
            if (!unifiedOverlay) return;
            const overlay = unifiedOverlay;
            unifiedOverlay = null;
            if (typeof overlay.remove === 'function') overlay.remove();
            else if (overlay.parentNode && Array.isArray(overlay.parentNode.children)) {
                overlay.parentNode.children = overlay.parentNode.children.filter(function (item) {
                    return item !== overlay;
                });
            }
        }

        function defaultFilters(category) {
            const plp = rootRef.DZ_PLP_FILTERS || null;
            if (plp && typeof plp.createDefaultFilters === 'function' && category !== 'all') {
                return clone(plp.createDefaultFilters(category));
            }
            return {
                audience: '',
                brands: [],
                priceBand: '',
                onlyDiscount: false,
                inStock: false,
                pickupCity: ''
            };
        }

        function selectedFilter(draft, key, value) {
            if (BOOLEAN_FILTERS.has(key)) return Boolean(draft[key]);
            if (MULTI_FILTERS.has(key)) {
                return Array.isArray(draft[key]) && draft[key].map(String).includes(String(value));
            }
            return String(draft[key] || '') === String(value || '');
        }

        function toggleDraftFilter(draft, key, value) {
            if (BOOLEAN_FILTERS.has(key)) {
                draft[key] = !Boolean(draft[key]);
                return;
            }
            if (MULTI_FILTERS.has(key)) {
                const list = Array.isArray(draft[key]) ? draft[key].map(String) : [];
                const wanted = String(value || '');
                const index = list.indexOf(wanted);
                if (index >= 0) list.splice(index, 1);
                else list.push(wanted);
                draft[key] = list;
                return;
            }
            draft[key] = String(draft[key] || '') === String(value || '') ? '' : String(value || '');
        }

        function optionLabel(groupKey, option) {
            const value = String(option && option.value || '').trim();
            if (groupKey === 'audience' && AUDIENCE_LABELS[value.toLowerCase()]) {
                return AUDIENCE_LABELS[value.toLowerCase()];
            }
            return String(option && option.label || value);
        }

        function draftProductCount(draftFilters, draftSort) {
            const current = baseController.getState();
            const api = rootRef.DZ_STOREFRONT_V2 || null;
            if (api && typeof api.buildStorefrontModel === 'function') {
                const view = Object.assign({}, current.view || {}, {
                    filters: clone(draftFilters),
                    sortBy: draftSort
                });
                return api.buildStorefrontModel(
                    current.shop,
                    current.products,
                    view,
                    rootRef.DZ_PLP_FILTERS || null
                ).productCount;
            }
            return Number(current && current.model && current.model.productCount || 0);
        }

        function showProductsLabel(count) {
            const plp = rootRef.DZ_PLP_FILTERS || null;
            if (plp && typeof plp.formatShowProductsLabel === 'function') {
                return plp.formatShowProductsLabel(count);
            }
            const n = Math.max(0, Number(count) || 0);
            return 'Показать ' + n + (n === 1 ? ' товар' : ' товаров');
        }

        function openUnifiedFilterSheet() {
            closeUnifiedSheet();
            if (typeof baseController.closeSheet === 'function') baseController.closeSheet();

            const current = baseController.getState();
            const category = String(current && current.view && current.view.category || 'all');
            let draftFilters = clone(current && current.view && current.view.filters || defaultFilters(category));
            let draftSort = String(current && current.view && current.view.sortBy || 'newest');
            const descriptor = typeof baseController.getFilterDescriptor === 'function'
                ? baseController.getFilterDescriptor()
                : { groups: [] };
            const sortOptions = typeof baseController.getSortOptions === 'function'
                ? baseController.getSortOptions()
                : [];

            const overlay = node('div', 'dz-plp-sheet-overlay is-open');
            overlay.id = 'dzStorefrontFilterOverlay';
            overlay.setAttribute('aria-hidden', 'false');
            const sheet = node('section', 'dz-plp-sheet');
            sheet.setAttribute('role', 'dialog');
            sheet.setAttribute('aria-modal', 'true');
            sheet.setAttribute('aria-labelledby', 'dzStorefrontFilterTitle');
            const handle = node('span', 'dz-plp-sheet-handle');
            handle.setAttribute('aria-hidden', 'true');
            const header = node('header', 'dz-plp-sheet-header');
            const title = node('h2', 'dz-plp-sheet-title', 'Фильтры');
            title.id = 'dzStorefrontFilterTitle';
            const close = node('button', 'dz-plp-sheet-close');
            close.type = 'button';
            close.setAttribute('aria-label', 'Закрыть');
            close.appendChild(icon('x'));
            close.addEventListener('click', closeUnifiedSheet);
            header.append(title, close);
            const body = node('div', 'dz-plp-sheet-body');
            const footer = node('footer', 'dz-plp-sheet-footer');
            const reset = node('button', 'dz-plp-sheet-reset', 'Сбросить');
            reset.type = 'button';
            reset.dataset.action = 'reset-filters';
            const apply = node('button', 'dz-plp-sheet-apply');
            apply.type = 'button';
            apply.dataset.action = 'apply-filters';
            footer.append(reset, apply);

            const sortButtons = [];
            const filterButtons = [];
            const sortGroup = node('section', 'dz-plp-sheet-group');
            sortGroup.appendChild(node('div', 'dz-plp-sheet-group-label', 'Сортировка'));
            const sortList = node('div', 'dz-plp-sheet-options');
            sortOptions.forEach(function (option) {
                const button = node('button', 'dz-plp-sheet-option');
                button.type = 'button';
                button.dataset.sort = String(option.value || '');
                button.setAttribute('role', 'radio');
                const label = node('span', '', String(option.label || ''));
                const check = node('span', 'dz-plp-sheet-check', '✓');
                check.setAttribute('aria-hidden', 'true');
                button.append(label, check);
                button.addEventListener('click', function () {
                    draftSort = String(option.value || 'newest');
                    syncDraft();
                });
                sortButtons.push(button);
                sortList.appendChild(button);
            });
            sortGroup.appendChild(sortList);
            body.appendChild(sortGroup);

            (descriptor.groups || []).forEach(function (group) {
                const key = String(group && group.key || '');
                if (!key) return;
                const section = node('section', 'dz-plp-sheet-group');
                section.appendChild(node('div', 'dz-plp-sheet-group-label', String(group.label || key)));
                if (BOOLEAN_FILTERS.has(key)) {
                    const toggle = node('button', 'dz-plp-sheet-toggle');
                    toggle.type = 'button';
                    toggle.dataset.filterKey = key;
                    toggle.dataset.filterValue = '1';
                    toggle.appendChild(node('span', '', String(group.label || key)));
                    const check = node('span', 'dz-plp-sheet-check', '✓');
                    check.setAttribute('aria-hidden', 'true');
                    toggle.appendChild(check);
                    toggle.addEventListener('click', function () {
                        toggleDraftFilter(draftFilters, key, '1');
                        syncDraft();
                    });
                    filterButtons.push(toggle);
                    section.appendChild(toggle);
                    body.appendChild(section);
                    return;
                }
                const options = Array.isArray(group.options) ? group.options : [];
                if (!options.length) return;
                const choices = node('div', 'dz-plp-facet-chip-grid');
                options.forEach(function (option) {
                    const button = node('button', 'dz-plp-facet-chip');
                    button.type = 'button';
                    button.dataset.filterKey = key;
                    button.dataset.filterValue = String(option.value || '');
                    button.textContent = optionLabel(key, option);
                    button.addEventListener('click', function () {
                        toggleDraftFilter(draftFilters, key, option.value);
                        syncDraft();
                    });
                    filterButtons.push(button);
                    choices.appendChild(button);
                });
                section.appendChild(choices);
                body.appendChild(section);
            });

            function syncDraft() {
                sortButtons.forEach(function (button) {
                    const active = String(button.dataset.sort || '') === draftSort;
                    button.className = 'dz-plp-sheet-option' + (active ? ' is-active' : '');
                    button.setAttribute('aria-checked', String(active));
                });
                filterButtons.forEach(function (button) {
                    const key = String(button.dataset.filterKey || '');
                    const value = String(button.dataset.filterValue || '');
                    const active = selectedFilter(draftFilters, key, value);
                    const baseClass = BOOLEAN_FILTERS.has(key) ? 'dz-plp-sheet-toggle' : 'dz-plp-facet-chip';
                    button.className = baseClass + (active ? ' is-active' : '');
                    button.setAttribute('aria-pressed', String(active));
                });
                apply.textContent = showProductsLabel(draftProductCount(draftFilters, draftSort));
            }

            reset.addEventListener('click', function () {
                draftFilters = defaultFilters(category);
                draftSort = 'newest';
                syncDraft();
            });
            apply.addEventListener('click', function () {
                if (typeof baseController.setSort === 'function') baseController.setSort(draftSort);
                if (typeof baseController.applyFilters === 'function') baseController.applyFilters(clone(draftFilters));
                closeUnifiedSheet();
                polishStorefrontChrome();
            });
            overlay.addEventListener('click', function (event) {
                if (event && event.target === overlay) closeUnifiedSheet();
            });
            sheet.append(handle, header, body, footer);
            overlay.appendChild(sheet);
            if (rootRef.document.body) rootRef.document.body.appendChild(overlay);
            unifiedOverlay = overlay;
            syncDraft();
            renderIcons();
            return true;
        }

        function polishStorefrontChrome() {
            ensurePolishStyles();
            const page = rootRef.document.getElementById('storefrontPage');
            if (!page || typeof page.querySelector !== 'function') return;

            const more = page.querySelector('.dz-storefront-v2-more');
            if (more) {
                const share = node('button', 'dz-storefront-v2-share');
                share.type = 'button';
                share.dataset.role = 'share';
                share.setAttribute('aria-label', 'Поделиться магазином');
                share.setAttribute('title', 'Поделиться магазином');
                share.appendChild(icon('share-2'));
                share.addEventListener('click', shareStoreDirect);
                replaceNode(more, share);
            }

            const filter = page.querySelector('.dz-storefront-v2-filter');
            if (filter && String(filter.dataset && filter.dataset.unifiedFilter || '') !== 'true') {
                const next = node('button', 'dz-storefront-v2-filter');
                next.type = 'button';
                next.dataset.unifiedFilter = 'true';
                next.setAttribute('aria-label', filter.getAttribute ? (filter.getAttribute('aria-label') || 'Открыть фильтры') : 'Открыть фильтры');
                next.appendChild(icon('sliders-horizontal'));
                const count = typeof baseController.getActiveFilterCount === 'function'
                    ? Number(baseController.getActiveFilterCount() || 0)
                    : 0;
                if (count > 0) next.appendChild(node('span', 'dz-storefront-v2-filter-badge', String(count)));
                next.addEventListener('click', openUnifiedFilterSheet);
                replaceNode(filter, next);
            }

            const sort = page.querySelector('.dz-storefront-v2-sort');
            if (sort && typeof sort.remove === 'function') sort.remove();
            renderIcons();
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
            const fromCatalog = catalog.find(function (product) {
                return String(product && product.id) === id;
            });
            if (fromCatalog) return fromCatalog;
            const current = baseController.getState();
            const products = Array.isArray(current && current.products) ? current.products : [];
            return products.find(function (product) {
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

        ensurePolishStyles();

        const controller = Object.freeze(Object.assign({}, baseController, {
            BUILD_PDP_RETURN: BUILD,
            render: renderWithPolish,
            open: openWithPolish,
            openFilterSheet: openUnifiedFilterSheet,
            openSortSheet: openUnifiedFilterSheet,
            openStoreActionsSheet: shareStoreDirect,
            shareStore: shareStoreDirect,
            closeSheet: closeUnifiedSheet,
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
