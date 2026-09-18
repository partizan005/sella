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

    const BUILD = 'UI18E.PDP.6';
    const VALID_CATEGORIES = new Set(['clothes', 'beauty', 'shoes', 'accessories', 'perfume']);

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
        let storefrontFilterSession = null;
        let syncingCanonicalDraft = false;

        const originalOpenProductDirect = typeof rootRef.openProductDirect === 'function'
            ? rootRef.openProductDirect
            : null;
        const originalOpenProductDetail = typeof rootRef.openProductDetail === 'function'
            ? rootRef.openProductDetail
            : null;
        const originalGoBack = typeof rootRef.goBack === 'function'
            ? rootRef.goBack
            : null;

        const canonicalOpenPlpFilterSheet = typeof rootRef.openPlpFilterSheet === 'function'
            ? rootRef.openPlpFilterSheet
            : null;
        const canonicalClosePlpFilterSheet = typeof rootRef.closePlpFilterSheet === 'function'
            ? rootRef.closePlpFilterSheet
            : null;
        const canonicalSetPlpDraftFilter = typeof rootRef.setPlpDraftFilter === 'function'
            ? rootRef.setPlpDraftFilter
            : null;
        const canonicalTogglePlpDraftFilter = typeof rootRef.togglePlpDraftFilter === 'function'
            ? rootRef.togglePlpDraftFilter
            : null;
        const canonicalResetPlpDraft = typeof rootRef.resetPlpDraft === 'function'
            ? rootRef.resetPlpDraft
            : null;
        const canonicalSwitchPlpFilterSheetCategory = typeof rootRef.switchPlpFilterSheetCategory === 'function'
            ? rootRef.switchPlpFilterSheetCategory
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
            else el.setAttribute('data-dz-icon', name);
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
            const existingStyle = documentRef.getElementById('dzStorefrontV2PolishStyles');
            if (existingStyle && typeof existingStyle.remove === 'function') existingStyle.remove();
            const style = documentRef.createElement('style');
            style.id = 'dzStorefrontV2PolishStyles';
            style.textContent = `
                .dz-storefront-v2-identity {
                    grid-template-columns: 54px minmax(0, 1fr) auto !important;
                    align-items: start !important;
                }
                .dz-storefront-v2-identity-copy { min-width: 0 !important; }
                .dz-storefront-v2-subscribe {
                    width: fit-content !important;
                    min-height: 28px !important;
                    margin: 4px 0 0 !important;
                    padding: 0 !important;
                    border-radius: 0 !important;
                    background: transparent !important;
                    color: var(--dz-accent, #0A84FF) !important;
                    font-size: 13px !important;
                    line-height: 1.2 !important;
                    font-weight: 600 !important;
                    display: inline-flex !important;
                    align-items: center !important;
                }
                .dz-storefront-v2-actions {
                    align-self: start !important;
                    flex: 0 0 auto !important;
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
                #dzPlpFilterBody > .dz-plp-sheet-group[data-storefront-sort="true"] {
                    order: -100;
                }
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
            if (routing && typeof routing.suspendForProduct === 'function') routing.suspendForProduct();
        }

        function resumeRoutingBack() {
            const routing = routingController();
            if (routing && typeof routing.resumeAfterProductReturn === 'function') routing.resumeAfterProductReturn();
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
            try { if (typeof button.offClick === 'function') button.offClick(productBackHandler); } catch (_) {}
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
                if (typeof rootRef.scrollTo === 'function') rootRef.scrollTo({ top: saved.scrollY, behavior: 'auto' });
            };
            if (typeof rootRef.requestAnimationFrame === 'function') rootRef.requestAnimationFrame(run);
            else if (typeof rootRef.setTimeout === 'function') rootRef.setTimeout(run, 0);
            else run();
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

        function normalizeSubscriptionText(button) {
            if (!button) return;
            if (String(button.getAttribute && button.getAttribute('aria-pressed') || '') === 'true') {
                if (button.textContent !== 'Подписаны') button.textContent = 'Подписаны';
            } else if (button.textContent !== '+ Подписаться') {
                button.textContent = '+ Подписаться';
            }
        }

        function placeSubscriptionUnderIdentity() {
            const page = rootRef.document.getElementById('storefrontPage');
            if (!page || typeof page.querySelector !== 'function') return;
            const subscribe = page.querySelector('.dz-storefront-v2-subscribe');
            const copy = page.querySelector('.dz-storefront-v2-identity-copy');
            if (!subscribe || !copy) return;
            if (subscribe.parentNode !== copy && typeof copy.appendChild === 'function') copy.appendChild(subscribe);
            normalizeSubscriptionText(subscribe);
            if (!subscribe.__dzSubscriptionObserver && typeof rootRef.MutationObserver === 'function') {
                const observer = new rootRef.MutationObserver(function () { normalizeSubscriptionText(subscribe); });
                observer.observe(subscribe, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ['aria-pressed'] });
                subscribe.__dzSubscriptionObserver = observer;
            }
        }

        function stripPickupFilter(filters) {
            const next = clone(filters || {}) || {};
            delete next.pickupCity;
            return next;
        }

        function defaultFilters(category) {
            const plp = rootRef.DZ_PLP_FILTERS || null;
            let filters = null;
            if (plp && typeof plp.createDefaultFilters === 'function' && category !== 'all') {
                filters = clone(plp.createDefaultFilters(category));
            }
            if (!filters) {
                filters = {
                    audience: '', brands: [], priceBand: '', onlyDiscount: false, inStock: false
                };
            }
            return stripPickupFilter(filters);
        }

        function storeCategories(current) {
            const seen = new Set();
            const list = [];
            (Array.isArray(current && current.products) ? current.products : []).forEach(function (product) {
                const category = String(product && product.category || '').trim();
                if (!VALID_CATEGORIES.has(category) || seen.has(category)) return;
                seen.add(category);
                list.push(category);
            });
            return list;
        }

        function activeFilterCategory(current) {
            const selected = String(current && current.view && current.view.category || 'all');
            if (VALID_CATEGORIES.has(selected)) return selected;
            return storeCategories(current)[0] || '';
        }

        function draftProductCount(session) {
            const current = baseController.getState();
            const api = rootRef.DZ_STOREFRONT_V2 || null;
            if (!session || !current) return 0;
            if (api && typeof api.buildStorefrontModel === 'function') {
                const view = Object.assign({}, current.view || {}, {
                    category: session.activeCategory || current.view.category,
                    filters: stripPickupFilter(session.filters),
                    sortBy: session.sortBy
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
            if (plp && typeof plp.formatShowProductsLabel === 'function') return plp.formatShowProductsLabel(count);
            const n = Math.max(0, Number(count) || 0);
            return 'Показать ' + n + (n === 1 ? ' товар' : ' товаров');
        }

        function removePickupFacet() {
            const body = rootRef.document.getElementById('dzPlpFilterBody');
            if (!body || typeof body.querySelectorAll !== 'function') return;
            Array.from(body.querySelectorAll('.dz-plp-sheet-group') || []).forEach(function (group) {
                const key = String(group && group.dataset && (group.dataset.dzFilterKey || group.dataset.dzFacetGroup) || '');
                const heading = group && typeof group.querySelector === 'function' ? group.querySelector('h3') : null;
                const title = String(heading && heading.textContent || '').trim().toLowerCase();
                if (key === 'pickupCity' || title.includes('самовывоз')) {
                    if (typeof group.remove === 'function') group.remove();
                }
            });
        }

        function syncSortButtons() {
            const body = rootRef.document.getElementById('dzPlpFilterBody');
            if (!body || !storefrontFilterSession || typeof body.querySelectorAll !== 'function') return;
            Array.from(body.querySelectorAll('[data-storefront-sort-option]') || []).forEach(function (button) {
                const active = String(button.dataset && button.dataset.storefrontSortOption || '') === storefrontFilterSession.sortBy;
                button.setAttribute('aria-checked', String(active));
                button.setAttribute('aria-pressed', String(active));
            });
        }

        function injectStorefrontSortGroup() {
            const body = rootRef.document.getElementById('dzPlpFilterBody');
            if (!body || !storefrontFilterSession || typeof body.querySelector !== 'function') return;
            if (body.querySelector('[data-storefront-sort="true"]')) {
                syncSortButtons();
                return;
            }
            const section = node('section', 'dz-plp-sheet-group');
            section.dataset.storefrontSort = 'true';
            section.appendChild(node('h3', '', 'Сортировка'));
            const optionsWrap = node('div', 'dz-plp-sheet-options');
            const options = typeof baseController.getSortOptions === 'function'
                ? baseController.getSortOptions()
                : [
                    { value: 'newest', label: 'Сначала новые' },
                    { value: 'price_asc', label: 'Сначала дешевле' },
                    { value: 'price_desc', label: 'Сначала дороже' },
                    { value: 'discount', label: 'По скидке' }
                ];
            options.forEach(function (option) {
                const button = node('button', 'dz-plp-sheet-option');
                button.type = 'button';
                button.dataset.storefrontSortOption = String(option.value || 'newest');
                button.setAttribute('role', 'radio');
                const label = node('span', '', String(option.label || ''));
                const check = node('span', 'dz-plp-sheet-check', '✓');
                check.setAttribute('aria-hidden', 'true');
                button.append(label, check);
                button.addEventListener('click', function () {
                    if (!storefrontFilterSession) return;
                    storefrontFilterSession.sortBy = String(option.value || 'newest');
                    syncSortButtons();
                    updateCanonicalApplyLabel();
                });
                optionsWrap.appendChild(button);
            });
            section.appendChild(optionsWrap);
            if (typeof body.prepend === 'function') body.prepend(section);
            else if (body.firstChild && typeof body.insertBefore === 'function') body.insertBefore(section, body.firstChild);
            else body.appendChild(section);
            syncSortButtons();
        }

        function updateCanonicalApplyLabel() {
            const apply = rootRef.document.getElementById('dzPlpFilterApply');
            if (!apply || !storefrontFilterSession) return;
            apply.textContent = showProductsLabel(draftProductCount(storefrontFilterSession));
        }

        function applyStorefrontFilters() {
            const session = storefrontFilterSession;
            if (!session) return false;
            storefrontFilterSession = null;
            if (canonicalClosePlpFilterSheet) {
                try { canonicalClosePlpFilterSheet.call(rootRef); } catch (_) {}
            }
            const current = baseController.getState();
            if (session.activeCategory && current && current.view && current.view.category !== session.activeCategory && typeof baseController.setCategory === 'function') {
                baseController.setCategory(session.activeCategory);
            }
            if (typeof baseController.setSort === 'function') baseController.setSort(session.sortBy || 'newest');
            if (typeof baseController.applyFilters === 'function') baseController.applyFilters(stripPickupFilter(session.filters));
            polishStorefrontChrome();
            return true;
        }

        function resetStorefrontFilters() {
            if (!storefrontFilterSession) return false;
            syncingCanonicalDraft = true;
            try {
                if (canonicalResetPlpDraft) canonicalResetPlpDraft.call(rootRef);
            } finally {
                syncingCanonicalDraft = false;
            }
            storefrontFilterSession.filters = defaultFilters(storefrontFilterSession.activeCategory);
            storefrontFilterSession.sortBy = 'newest';
            postProcessCanonicalFilterSheet();
            return true;
        }

        function bindCanonicalFooter() {
            const apply = rootRef.document.getElementById('dzPlpFilterApply');
            const reset = rootRef.document.getElementById('dzPlpFilterReset');
            if (apply && String(apply.dataset && apply.dataset.storefrontBound || '') !== 'true') {
                if (typeof apply.removeAttribute === 'function') apply.removeAttribute('onclick');
                try { apply.onclick = null; } catch (_) {}
                apply.dataset.storefrontBound = 'true';
                apply.addEventListener('click', function (event) {
                    if (event && typeof event.preventDefault === 'function') event.preventDefault();
                    applyStorefrontFilters();
                });
            }
            if (reset && String(reset.dataset && reset.dataset.storefrontBound || '') !== 'true') {
                if (typeof reset.removeAttribute === 'function') reset.removeAttribute('onclick');
                try { reset.onclick = null; } catch (_) {}
                reset.dataset.storefrontBound = 'true';
                reset.addEventListener('click', function (event) {
                    if (event && typeof event.preventDefault === 'function') event.preventDefault();
                    resetStorefrontFilters();
                });
            }
        }

        function postProcessCanonicalFilterSheet() {
            if (!storefrontFilterSession) return;
            removePickupFacet();
            injectStorefrontSortGroup();
            bindCanonicalFooter();
            updateCanonicalApplyLabel();
            renderIcons();
        }

        function seedCanonicalDraft(session) {
            if (!session) return;
            syncingCanonicalDraft = true;
            try {
                if (canonicalResetPlpDraft) canonicalResetPlpDraft.call(rootRef);
                if (canonicalSetPlpDraftFilter) {
                    Object.keys(session.filters || {}).forEach(function (key) {
                        if (key === 'pickupCity') return;
                        const value = session.filters[key];
                        const empty = value == null || value === '' || value === false || (Array.isArray(value) && value.length === 0);
                        if (!empty) canonicalSetPlpDraftFilter.call(rootRef, session.activeCategory, key, clone(value));
                    });
                }
            } finally {
                syncingCanonicalDraft = false;
            }
            postProcessCanonicalFilterSheet();
        }

        function openCanonicalStorefrontFilterSheet() {
            if (!canonicalOpenPlpFilterSheet) {
                return typeof baseController.openFilterSheet === 'function' ? baseController.openFilterSheet() : false;
            }
            if (typeof baseController.closeSheet === 'function') baseController.closeSheet();
            const current = baseController.getState();
            const category = activeFilterCategory(current);
            if (!category) return false;
            const categories = storeCategories(current);
            storefrontFilterSession = {
                activeCategory: category,
                filters: stripPickupFilter(current && current.view && current.view.filters || defaultFilters(category)),
                sortBy: String(current && current.view && current.view.sortBy || 'newest')
            };
            const options = categories.length > 1
                ? { source: 'home', categories: categories, navigateOnApply: false }
                : { source: 'plp', navigateOnApply: false };
            canonicalOpenPlpFilterSheet.call(rootRef, category, options);
            seedCanonicalDraft(storefrontFilterSession);
            return true;
        }

        function installCanonicalFilterHooks() {
            if (!canonicalOpenPlpFilterSheet || rootRef.__DZ_STOREFRONT_CANONICAL_FILTER_HOOKS__) return;
            rootRef.__DZ_STOREFRONT_CANONICAL_FILTER_HOOKS__ = BUILD;

            rootRef.openPlpFilterSheet = function (category, options) {
                const result = canonicalOpenPlpFilterSheet.apply(this, arguments);
                if (storefrontFilterSession) {
                    const next = String(category || '');
                    if (VALID_CATEGORIES.has(next)) storefrontFilterSession.activeCategory = next;
                    postProcessCanonicalFilterSheet();
                }
                return result;
            };

            if (canonicalSetPlpDraftFilter) {
                rootRef.setPlpDraftFilter = function (category, key, value) {
                    const result = canonicalSetPlpDraftFilter.apply(this, arguments);
                    if (storefrontFilterSession && !syncingCanonicalDraft && String(category) === storefrontFilterSession.activeCategory) {
                        if (String(key) !== 'pickupCity') storefrontFilterSession.filters[String(key)] = clone(value);
                        postProcessCanonicalFilterSheet();
                    }
                    return result;
                };
            }

            if (canonicalTogglePlpDraftFilter) {
                rootRef.togglePlpDraftFilter = function (category, key) {
                    const result = canonicalTogglePlpDraftFilter.apply(this, arguments);
                    if (storefrontFilterSession && !syncingCanonicalDraft && String(category) === storefrontFilterSession.activeCategory) {
                        const name = String(key || '');
                        if (name !== 'pickupCity') storefrontFilterSession.filters[name] = !Boolean(storefrontFilterSession.filters[name]);
                        postProcessCanonicalFilterSheet();
                    }
                    return result;
                };
            }

            if (canonicalSwitchPlpFilterSheetCategory) {
                rootRef.switchPlpFilterSheetCategory = function (category) {
                    if (storefrontFilterSession && VALID_CATEGORIES.has(String(category || ''))) {
                        storefrontFilterSession.activeCategory = String(category);
                        storefrontFilterSession.filters = defaultFilters(String(category));
                    }
                    const result = canonicalSwitchPlpFilterSheetCategory.apply(this, arguments);
                    if (storefrontFilterSession) postProcessCanonicalFilterSheet();
                    return result;
                };
            }

            if (canonicalClosePlpFilterSheet) {
                rootRef.closePlpFilterSheet = function () {
                    const result = canonicalClosePlpFilterSheet.apply(this, arguments);
                    storefrontFilterSession = null;
                    return result;
                };
            }
        }

        function polishStorefrontChrome() {
            ensurePolishStyles();
            const page = rootRef.document.getElementById('storefrontPage');
            if (!page || typeof page.querySelector !== 'function') return;

            placeSubscriptionUnderIdentity();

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
            if (filter && String(filter.dataset && filter.dataset.canonicalFilter || '') !== 'true') {
                const next = node('button', 'dz-storefront-v2-filter');
                next.type = 'button';
                next.dataset.canonicalFilter = 'true';
                next.setAttribute('aria-label', filter.getAttribute ? (filter.getAttribute('aria-label') || 'Открыть фильтры') : 'Открыть фильтры');
                next.appendChild(icon('sliders-horizontal'));
                const count = typeof baseController.getActiveFilterCount === 'function'
                    ? Number(baseController.getActiveFilterCount() || 0)
                    : 0;
                if (count > 0) next.appendChild(node('span', 'dz-storefront-v2-filter-badge', String(count)));
                next.addEventListener('click', openCanonicalStorefrontFilterSheet);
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
            productBackHandler = function () { return runProductBack(rootRef, []); };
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
            const fromCatalog = catalog.find(function (product) { return String(product && product.id) === id; });
            if (fromCatalog) return fromCatalog;
            const current = baseController.getState();
            const products = Array.isArray(current && current.products) ? current.products : [];
            return products.find(function (product) { return String(product && product.id) === id; }) || null;
        }

        function openCanonicalProductDirect(productId) {
            const product = findCatalogProduct(productId);
            if (product && originalOpenProductDetail) {
                originalOpenProductDetail.call(rootRef, product);
                return true;
            }
            if (originalOpenProductDirect) return originalOpenProductDirect.call(rootRef, productId);
            return false;
        }

        function openProductFromStorefront(productId) {
            const id = String(productId == null ? '' : productId).trim();
            if (!id) return false;
            captureReturnState();
            suspendRoutingBack();
            const opened = openCanonicalProductDirect(id);
            if (opened === false) {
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
            rootRef.goBack = function () { return runProductBack(this, Array.from(arguments)); };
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

        installCanonicalFilterHooks();
        ensurePolishStyles();

        const controller = Object.freeze(Object.assign({}, baseController, {
            BUILD_PDP_RETURN: BUILD,
            render: renderWithPolish,
            open: openWithPolish,
            openFilterSheet: openCanonicalStorefrontFilterSheet,
            openSortSheet: openCanonicalStorefrontFilterSheet,
            openStoreActionsSheet: shareStoreDirect,
            shareStore: shareStoreDirect,
            closeSheet: function () {
                if (storefrontFilterSession && canonicalClosePlpFilterSheet) {
                    storefrontFilterSession = null;
                    return canonicalClosePlpFilterSheet.call(rootRef);
                }
                return typeof baseController.closeSheet === 'function' ? baseController.closeSheet() : undefined;
            },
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