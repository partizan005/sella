(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        const model = root.DZ_STORES_INDEX_MODEL || root.DZ_STORES_INDEX;
        if (model) {
            root.DZ_STORES_ROUTING = api.createController(root, model);
            root.DZ_STORES_ROUTING.install();
        }
    }
})(typeof window !== 'undefined' ? window : null, function () {
    'use strict';

    const BUILD = 'PILOT3.1.2';

    function createController(rootRef, modelApi) {
        if (!rootRef || !rootRef.document) throw new Error('Stores routing requires document');
        if (!modelApi || typeof modelApi.deriveStores !== 'function') {
            throw new Error('Stores model is unavailable');
        }

        const state = {
            installed: false,
            storefrontOrigin: '',
            stores: [],
            storesVisible: false,
            telegramBackHandler: null,
            originalUpdatePage: null,
            storefrontReady: null,
            broadCatalogRestore: null,
            storefrontReturnProduct: null,
            storefrontScopedCatalog: false,
            storefrontRefreshToken: 0
        };

        function node(tag, className, text) {
            const el = rootRef.document.createElement(tag);
            if (className) el.className = className;
            if (text != null) el.textContent = String(text);
            return el;
        }

        function icon(name) {
            const el = node('i');
            el.setAttribute('data-dz-icon', name);
            return el;
        }

        function renderIcons() {
        try {
            if (rootRef.DZ_ICONS && typeof rootRef.DZ_ICONS.render === 'function') {
                rootRef.DZ_ICONS.render(rootRef.document || document);
            }
        } catch (_) {}
    }

    function storefrontController() {
            return rootRef.DZ_STOREFRONT_V2_CONTROLLER || null;
        }

        function hideLegacyShopBanner() {
            const banner = rootRef.document.getElementById('shopBanner');
            if (!banner) return false;
            banner.style.display = 'none';
            banner.setAttribute('aria-hidden', 'true');
            const actions = rootRef.document.getElementById('shopActionsBlock');
            if (actions) actions.style.display = 'none';
            return true;
        }

        function installStorefrontController(controller) {
            if (controller && typeof controller.install === 'function') {
                try { controller.install(); } catch (_) {}
            }
            return controller;
        }

        function ensureStorefrontRuntime() {
            const existing = storefrontController();
            if (existing) return Promise.resolve(installStorefrontController(existing));
            if (state.storefrontReady) return state.storefrontReady;
            const readiness = rootRef.DZ_STOREFRONT_V2_READY;
            if (!readiness || typeof readiness.then !== 'function') {
                return Promise.reject(new Error('Storefront V2 readiness unavailable'));
            }
            state.storefrontReady = Promise.resolve(readiness).then(function (controller) {
                const current = installStorefrontController(controller || storefrontController());
                if (!current) throw new Error('Storefront V2 controller unavailable after composition');
                return current;
            });
            return state.storefrontReady;
        }

        function registerMockId(id, element) {
            if (typeof rootRef.document.register === 'function') rootRef.document.register(id, element);
        }

        function ensureShell() {
            let page = rootRef.document.getElementById('storesPage');
            if (page) return page;

            page = node('section', 'dz-stores-page');
            page.id = 'storesPage';
            registerMockId('storesPage', page);
            page.style.display = 'none';
            page.hidden = true;
            page.setAttribute('aria-hidden', 'true');
            page.setAttribute('aria-labelledby', 'dzStoresTitle');

            const header = node('header', 'dz-stores-header');
            header.appendChild(node('span', 'dz-stores-kicker', 'DZ'));
            const title = node('h1', '', 'Магазины');
            title.id = 'dzStoresTitle';
            registerMockId('dzStoresTitle', title);
            header.appendChild(title);
            header.appendChild(node('p', '', 'Магазины с актуальными товарами в DZ'));
            page.appendChild(header);

            const list = node('div', 'dz-stores-list');
            list.id = 'dzStoresList';
            registerMockId('dzStoresList', list);
            list.setAttribute('aria-live', 'polite');
            page.appendChild(list);

            const bottomNav = rootRef.document.querySelector
                ? rootRef.document.querySelector('.bottom-nav, .buyer-bottom-nav, #bottomNav')
                : null;
            if (bottomNav && bottomNav.parentNode && typeof bottomNav.parentNode.insertBefore === 'function') {
                bottomNav.parentNode.insertBefore(page, bottomNav);
            } else if (rootRef.document.body) {
                rootRef.document.body.appendChild(page);
            }
            return page;
        }

        function telegramBackButton() {
            const app = (rootRef.NEVO_TELEGRAM && rootRef.NEVO_TELEGRAM.webApp)
                || (rootRef.Telegram && rootRef.Telegram.WebApp)
                || null;
            return app && app.BackButton ? app.BackButton : null;
        }

        function releaseBackButton() {
            const button = telegramBackButton();
            if (!button || !state.telegramBackHandler) return;
            try {
                if (typeof button.offClick === 'function') button.offClick(state.telegramBackHandler);
            } catch (_) {}
            state.telegramBackHandler = null;
        }

        function bindBackButton(handler) {
            releaseBackButton();
            const button = telegramBackButton();
            if (!button) return;
            state.telegramBackHandler = handler;
            if (typeof button.onClick === 'function') button.onClick(handler);
            if (typeof button.show === 'function') button.show();
        }

        function suspendForProduct() {
            releaseBackButton();
            return true;
        }

        function resumeAfterProductReturn() {
            bindBackButton(function () {
                returnFromStorefront().catch(function () {});
            });
            return true;
        }

        function isStorefrontVisible() {
            const page = rootRef.document.getElementById('storefrontPage');
            if (!page) return false;
            return !page.hidden && (!page.style || page.style.display !== 'none');
        }

        function showCanonicalHome() {
            const home = rootRef.DZ_HOME_V2;
            if (home && typeof home.showCanonicalHome === 'function') {
                Promise.resolve(home.showCanonicalHome()).catch(function () {});
                return true;
            }
            // Fail closed: #homePage now contains no legacy Home content.
            callBaseUpdatePage('homePage');
            return false;
        }

        function invokeBottomNavAction(navKey) {
            const key = String(navKey || '').trim().toLowerCase();
            if (key === 'home') return showCanonicalHome();
            const actions = {
                catalog: ['openCatalog', '', 'catalogHubPage'],
                cart: ['openCart', '', 'cartPage'],
                orders: ['openOrders', '', 'ordersPage'],
                profile: ['openProfile', '', 'profilePage']
            };
            const action = actions[key];
            if (!action) return false;
            if (action[0] && typeof rootRef[action[0]] === 'function') {
                rootRef[action[0]]();
                return true;
            }
            if (action[1] && typeof rootRef[action[1]] === 'function') {
                rootRef[action[1]]();
                return true;
            }
            callBaseUpdatePage(action[2]);
            return true;
        }

        function restoreBroadCatalog() {
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
            if (state.broadCatalogRestore) return state.broadCatalogRestore;
            if (typeof rootRef.loadCatalog !== 'function') return Promise.resolve(false);
            state.broadCatalogRestore = Promise.resolve(
                rootRef.loadCatalog({ throwOnError: true })
            ).then(function () {
                return true;
            }).catch(function () {
                return false;
            }).finally(function () {
                state.broadCatalogRestore = null;
            });
            return state.broadCatalogRestore;
        }

        function clearPdpReturnProduct() {
            const snapshot = state.storefrontReturnProduct;
            state.storefrontReturnProduct = null;
            return snapshot;
        }

        function resolvePdpReturnProduct(snapshot) {
            const original = snapshot && snapshot.product && typeof snapshot.product === 'object'
                ? snapshot.product
                : null;
            const id = String(original && original.id || '').trim();
            if (id && Array.isArray(rootRef._catalog)) {
                const current = rootRef._catalog.find(function (product) {
                    return String(product && product.id || '').trim() === id;
                });
                if (current) return current;
            }
            return original;
        }

        function restorePdpScroll(snapshot) {
            const top = Math.max(0, Math.round(Number(snapshot && snapshot.scrollY) || 0));
            const run = function () {
                if (typeof rootRef.scrollTo === 'function') {
                    rootRef.scrollTo({ top: top, left: 0, behavior: 'auto' });
                }
            };
            if (typeof rootRef.requestAnimationFrame === 'function') {
                rootRef.requestAnimationFrame(function () {
                    rootRef.requestAnimationFrame(run);
                });
            } else if (typeof rootRef.setTimeout === 'function') {
                rootRef.setTimeout(run, 0);
            } else {
                run();
            }
        }

        async function restorePdpOrigin() {
            const snapshot = clearPdpReturnProduct();
            const scopedCatalog = takeScopedCatalogFlag();
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
            const product = resolvePdpReturnProduct(snapshot);
            hideStoresPage();

            const currentId = String(rootRef._openProduct && rootRef._openProduct.id || '').trim();
            const targetId = String(product && product.id || '').trim();
            if (targetId && currentId === targetId && typeof rootRef.updatePage === 'function') {
                rootRef.updatePage('productPage');
                restorePdpScroll(snapshot);
                return true;
            }
            if (product && typeof rootRef.openProductDetail === 'function') {
                rootRef.openProductDetail(product);
                restorePdpScroll(snapshot);
                return true;
            }

            if (!scopedCatalog) {
                const restored = await restoreBroadCatalog();
                if (!restored) rootRef._catalog = [];
            }
            showCanonicalHome();
            return false;
        }

        async function recoverCanonicalHome() {
            state.storefrontOrigin = '';
            clearPdpReturnProduct();
            releaseBackButton();
            const storefront = storefrontController();
            if (storefront && typeof storefront.hide === 'function') storefront.hide();
            const restored = await restoreBroadCatalog();
            if (!restored) rootRef._catalog = [];
            hideStoresPage();
            showCanonicalHome();
            return restored;
        }

        async function exitStorefrontToNav(navKey) {
            const key = String(navKey || '').trim().toLowerCase();
            if (!['home', 'catalog', 'cart', 'orders', 'profile'].includes(key)) return false;
            state.storefrontOrigin = '';
            const scopedCatalog = takeScopedCatalogFlag();
            clearPdpReturnProduct();
            releaseBackButton();
            const storefront = storefrontController();
            if (storefront && typeof storefront.hide === 'function') storefront.hide();
            hideStoresPage();
            rootRef._shopSlug = '';
            rootRef._currentShop = null;

            if (scopedCatalog) {
                invokeBottomNavAction(key);
                return true;
            }

            const refresh = restoreBroadCatalog();
            if (key === 'home' || key === 'catalog') {
                await refresh;
                invokeBottomNavAction(key);
                return true;
            }

            invokeBottomNavAction(key);
            await refresh;
            return true;
        }

        function hideStoresPage() {
            state.storesVisible = false;
            const page = rootRef.document.getElementById('storesPage');
            if (page) {
                page.hidden = true;
                page.style.display = 'none';
                page.setAttribute('aria-hidden', 'true');
            }
            if (rootRef.document.body && rootRef.document.body.classList) {
                rootRef.document.body.classList.remove('dz-stores-open');
            }
        }

        function callBaseUpdatePage(pageId) {
            if (typeof state.originalUpdatePage === 'function') {
                return state.originalUpdatePage.call(rootRef, pageId);
            }
            if (typeof rootRef.updatePage === 'function') return rootRef.updatePage(pageId);
            return undefined;
        }

        function showStoresPage(options) {
            const page = ensureShell();
            const skipPageReset = options && options.skipPageReset === true;
            if (!skipPageReset) callBaseUpdatePage('homePage');
            const home = rootRef.document.getElementById('homePage');
            if (home) home.style.display = 'none';
            page.hidden = false;
            page.style.display = 'block';
            page.setAttribute('aria-hidden', 'false');
            state.storesVisible = true;
            if (rootRef.document.body && rootRef.document.body.classList) {
                rootRef.document.body.classList.add('dz-stores-open');
            }
            bindBackButton(backToHome);
        }

        function renderList(products) {
            state.stores = modelApi.deriveStores(products);
            const list = rootRef.document.getElementById('dzStoresList');
            if (list) {
                modelApi.renderStoreList(rootRef, list, state.stores, function (store) {
                    openStorefront(store, { origin: 'stores' });
                });
            }
            const page = ensureShell();
            page.dataset.build = BUILD;
            return state.stores;
        }

        function renderError() {
            ensureShell();
            const list = rootRef.document.getElementById('dzStoresList');
            if (!list) return;
            list.replaceChildren();
            const block = node('div', 'dz-stores-empty dz-stores-error');
            block.appendChild(node('strong', '', 'Не удалось обновить магазины'));
            block.appendChild(node('span', '', 'Проверьте соединение и повторите загрузку.'));
            const retry = node('button', 'dz-stores-retry', 'Повторить');
            retry.type = 'button';
            retry.addEventListener('click', function () {
                refreshBroadCatalogAndOpen().catch(function () {});
            });
            block.appendChild(retry);
            list.appendChild(block);
        }

        async function refreshBroadCatalogAndOpen() {
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
            try {
                if (typeof rootRef.loadCatalog !== 'function') throw new Error('Catalog loader unavailable');
                await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
                renderList(Array.isArray(rootRef._catalog) ? rootRef._catalog : []);
                showStoresPage();
                return true;
            } catch (error) {
                renderError();
                showStoresPage();
                throw error;
            }
        }

        function open() {
            state.storefrontOrigin = '';
            clearPdpReturnProduct();
            if (!rootRef._shopSlug && Array.isArray(rootRef._catalog)) {
                renderList(rootRef._catalog);
                showStoresPage();
                return Promise.resolve(true);
            }
            return refreshBroadCatalogAndOpen();
        }

        function loadedShopForSlug(slug) {
            const target = modelApi.cleanText(slug, 120).toLowerCase();
            if (!target) return null;
            const current = rootRef._currentShop && typeof rootRef._currentShop === 'object'
                ? rootRef._currentShop
                : null;
            if (current && modelApi.cleanText(current.slug, 120).toLowerCase() === target) return current;
            const products = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            for (const product of products) {
                const seller = product && product.sellers && typeof product.sellers === 'object'
                    ? product.sellers
                    : null;
                if (seller && modelApi.cleanText(seller.slug, 120).toLowerCase() === target) return seller;
            }
            return null;
        }

        function productBelongsToStore(product, store, slug) {
            if (!product || typeof product !== 'object') return false;
            const targetSlug = modelApi.cleanText(slug, 120).toLowerCase();
            const seller = product.sellers && typeof product.sellers === 'object'
                ? product.sellers
                : null;
            const productSlug = modelApi.cleanText(
                (seller && seller.slug) || product.shop_slug || '',
                120
            ).toLowerCase();
            if (targetSlug && productSlug === targetSlug) return true;

            const targetId = String(store && store.id || '').trim();
            if (!targetId) return false;
            const productSellerId = String(
                (seller && seller.id) || product.seller_id || ''
            ).trim();
            return productSellerId === targetId;
        }

        function cachedStorefrontProducts(store, slug) {
            const source = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            return source.filter(function (product) {
                return productBelongsToStore(product, store, slug);
            });
        }

        function invalidateStorefrontRefresh() {
            state.storefrontRefreshToken += 1;
            return state.storefrontRefreshToken;
        }

        function takeScopedCatalogFlag() {
            const scoped = state.storefrontScopedCatalog === true;
            state.storefrontScopedCatalog = false;
            invalidateStorefrontRefresh();
            return scoped;
        }

        function normalizeBuyerAudience(value) {
            const authority = rootRef.DZ_PLP_FILTERS;
            if (authority && typeof authority.normalizeBuyerAudience === 'function') {
                return authority.normalizeBuyerAudience(value);
            }
            const key = String(value || '').trim().toLowerCase();
            return ['men', 'women', 'kids'].includes(key) ? key : '';
        }

        function storedBuyerAudience() {
            try {
                const key = rootRef.DZ_HOME_V2 && rootRef.DZ_HOME_V2.AUDIENCE_STORAGE_KEY
                    ? rootRef.DZ_HOME_V2.AUDIENCE_STORAGE_KEY
                    : 'dz_home_audience';
                return normalizeBuyerAudience(rootRef.localStorage && rootRef.localStorage.getItem(key));
            } catch (_) {
                return '';
            }
        }

        function superadminPreviewContext() {
            try {
                const location = rootRef.location || {};
                const search = new URLSearchParams(String(location.search || ''));
                if (String(search.get('source') || '').trim().toLowerCase() !== 'superadmin_preview') {
                    return { active: false, sellerId: '' };
                }
                return {
                    active: true,
                    sellerId: String(search.get('seller_preview') || '').trim()
                };
            } catch (_) {
                return { active: false, sellerId: '' };
            }
        }

        function returnToSuperadminPreview() {
            const context = superadminPreviewContext();
            try {
                const baseHref = String(rootRef.location && rootRef.location.href || '');
                const url = new URL('./superadmin.html', baseHref);
                if (context.sellerId) url.searchParams.set('preview_seller', context.sellerId);
                if (rootRef.location && typeof rootRef.location.assign === 'function') {
                    rootRef.location.assign(url.href);
                } else if (rootRef.location) {
                    rootRef.location.href = url.href;
                }
                return true;
            } catch (_) {
                return false;
            }
        }

        function defaultStorefrontView(audience) {
            const normalized = normalizeBuyerAudience(audience);
            return {
                category: 'all',
                query: '',
                sortBy: 'newest',
                filters: normalized ? { audience: normalized } : {}
            };
        }

        async function refreshStorefrontSnapshot(storefront, store, slug, token) {
            if (typeof rootRef.loadStoreCatalogSnapshot !== 'function') return false;
            const snapshot = await rootRef.loadStoreCatalogSnapshot(slug);
            if (token !== state.storefrontRefreshToken) return false;
            if (String(rootRef._shopSlug || '') !== String(slug || '')) return false;
            if (!isStorefrontVisible()) return false;

            const nextShop = snapshot && snapshot.shop && typeof snapshot.shop === 'object'
                ? snapshot.shop
                : store;
            const products = snapshot && Array.isArray(snapshot.products)
                ? snapshot.products
                : [];
            rootRef._currentShop = nextShop || store || null;
            hideLegacyShopBanner();

            if (storefront && typeof storefront.refreshData === 'function') {
                storefront.refreshData(nextShop || store, products);
            } else if (storefront && typeof storefront.render === 'function') {
                const current = storefront.getState && storefront.getState();
                storefront.render(
                    nextShop || store,
                    products,
                    current && current.view ? current.view : defaultStorefrontView()
                );
            }
            return true;
        }


        function hasHigherPriorityEntry() {
            try {
                const location = rootRef.location || {};
                const search = new URLSearchParams(String(location.search || ''));
                if (search.get('product')) return true;
                if (search.get('page')) return true;
                if (/^#product_/i.test(String(location.hash || ''))) return true;
            } catch (_) {}
            const app = (rootRef.NEVO_TELEGRAM && rootRef.NEVO_TELEGRAM.webApp)
                || (rootRef.Telegram && rootRef.Telegram.WebApp)
                || null;
            const startParam = String(app && app.initDataUnsafe && app.initDataUnsafe.start_param || '');
            return startParam.startsWith('product_');
        }

        function activateDeepLinkedStorefront() {
            const slug = modelApi.cleanText(rootRef._shopSlug, 120).toLowerCase();
            if (!slug || hasHigherPriorityEntry()) return false;
            const storefront = storefrontController();
            if (!storefront || typeof storefront.open !== 'function') {
                recoverCanonicalHome().catch(function () {});
                return false;
            }
            const products = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            const shop = loadedShopForSlug(slug);
            if (!shop) {
                recoverCanonicalHome().catch(function () {});
                return false;
            }
            const previewContext = superadminPreviewContext();
            state.storefrontOrigin = previewContext.active ? 'superadmin' : 'home';
            hideStoresPage();
            releaseBackButton();
            hideLegacyShopBanner();
            storefront.open(
                shop,
                products,
                defaultStorefrontView(previewContext.active ? '' : storedBuyerAudience())
            );
            resumeAfterProductReturn();
            return true;
        }

        function armDeepLinkActivation() {
            if (!rootRef._shopSlug || hasHigherPriorityEntry()) return;
            const activate = function () {
                return ensureStorefrontRuntime()
                    .then(function () { return activateDeepLinkedStorefront(); });
            };
            const boot = rootRef.NEVO_MARKETPLACE_BOOT;
            if (boot && typeof boot.then === 'function') {
                Promise.resolve(boot)
                    .then(activate)
                    .catch(function () {});
                return;
            }
            if (Array.isArray(rootRef._catalog)) activate().catch(function () {});
        }

        async function openStorefront(store, options) {
            const slug = modelApi.cleanText(store && store.slug, 120).toLowerCase();
            if (!slug) return false;
            const requestedOrigin = String(options && options.origin || '').trim().toLowerCase();
            const requestedAudience = normalizeBuyerAudience(options && options.audience) || storedBuyerAudience();
            state.storefrontOrigin = requestedOrigin === 'home'
                ? 'home'
                : (requestedOrigin === 'pdp' ? 'pdp' : 'stores');
            state.storefrontReturnProduct = state.storefrontOrigin === 'pdp'
                && options
                && options.returnProduct
                && typeof options.returnProduct === 'object'
                ? {
                    product: options.returnProduct,
                    scrollY: Math.max(0, Math.round(Number(rootRef.scrollY) || 0))
                }
                : null;

            const cachedProducts = cachedStorefrontProducts(store, slug);
            const refreshToken = invalidateStorefrontRefresh();
            state.storefrontScopedCatalog = true;
            hideStoresPage();
            releaseBackButton();
            rootRef._shopSlug = slug;
            rootRef._currentShop = store || null;

            try {
                const storefront = await ensureStorefrontRuntime();
                if (!storefront || typeof storefront.open !== 'function') {
                    throw new Error('Storefront V2 controller unavailable');
                }

                hideLegacyShopBanner();
                storefront.open(store, cachedProducts, defaultStorefrontView(requestedAudience));
                resumeAfterProductReturn();

                Promise.resolve(
                    refreshStorefrontSnapshot(storefront, store, slug, refreshToken)
                ).catch(function (error) {
                    console.warn('[storefront] background refresh failed', error);
                });
                return true;
            } catch (error) {
                state.storefrontScopedCatalog = false;
                invalidateStorefrontRefresh();
                const origin = state.storefrontOrigin;
                state.storefrontOrigin = '';
                if (origin === 'stores') {
                    clearPdpReturnProduct();
                    rootRef._shopSlug = '';
                    rootRef._currentShop = null;
                    renderError();
                    showStoresPage();
                } else if (origin === 'pdp') {
                    await restorePdpOrigin();
                } else {
                    await recoverCanonicalHome();
                }
                return false;
            }
        }

        async function returnFromStorefront() {
            const origin = state.storefrontOrigin;
            state.storefrontOrigin = '';
            releaseBackButton();
            const storefront = storefrontController();
            if (storefront && typeof storefront.hide === 'function') storefront.hide();
            if (origin === 'pdp') {
                return restorePdpOrigin();
            }

            const scopedCatalog = takeScopedCatalogFlag();
            clearPdpReturnProduct();
            rootRef._shopSlug = '';
            rootRef._currentShop = null;

            if (origin === 'superadmin') {
                return returnToSuperadminPreview();
            }

            if (scopedCatalog) {
                if (origin === 'stores') {
                    renderList(Array.isArray(rootRef._catalog) ? rootRef._catalog : []);
                    showStoresPage({ skipPageReset: true });
                } else {
                    hideStoresPage();
                    showCanonicalHome();
                }
                return true;
            }

            if (origin === 'stores') {
                showStoresPage({ skipPageReset: true });
            }
            try {
                if (typeof rootRef.loadCatalog !== 'function') throw new Error('Catalog loader unavailable');
                await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
                if (origin === 'stores') {
                    renderList(Array.isArray(rootRef._catalog) ? rootRef._catalog : []);
                } else {
                    hideStoresPage();
                    showCanonicalHome();
                }
                return true;
            } catch (_) {
                if (origin === 'stores') {
                    renderError();
                } else {
                    rootRef._catalog = [];
                    hideStoresPage();
                    showCanonicalHome();
                }
                return false;
            }
        }

        function backToHome() {
            state.storefrontOrigin = '';
            takeScopedCatalogFlag();
            clearPdpReturnProduct();
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
            hideStoresPage();
            releaseBackButton();
            showCanonicalHome();
        }

        function deriveHomeStores() {
            const products = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            if (!rootRef.DZ_HOME_V2 || typeof rootRef.DZ_HOME_V2.deriveStoreModel !== 'function') {
                return modelApi.deriveStores(products).slice(0, 8);
            }
            let audience = 'all';
            try {
                audience = rootRef.localStorage
                    ? rootRef.localStorage.getItem(rootRef.DZ_HOME_V2.AUDIENCE_STORAGE_KEY) || 'all'
                    : 'all';
            } catch (_) {}
            const base = rootRef.DZ_HOME_V2.deriveStoreModel(products, audience);
            const merchandising = new Map();
            products.forEach(function (product) {
                const seller = product && product.sellers;
                if (!seller || typeof seller !== 'object') return;
                const key = String(seller.slug || seller.id || product.seller_id || '').trim();
                if (!key || merchandising.has(key)) return;
                merchandising.set(key, modelApi.normalizeMerchandising(seller.merchandising));
            });
            return base.map(function (store, index) {
                const key = String(store.slug || store.id || '').trim();
                const merch = merchandising.get(key) || modelApi.DEFAULT_MERCHANDISING;
                return Object.assign({}, store, {
                    featured: merch.featured,
                    position: merch.position,
                    _visible: merch.visible,
                    _baseIndex: index
                });
            }).filter(function (store) {
                return store._visible;
            }).sort(function (a, b) {
                if (a.featured !== b.featured) return a.featured ? -1 : 1;
                if (a.position !== b.position) return a.position - b.position;
                return a._baseIndex - b._baseIndex;
            }).slice(0, 8);
        }

        function homeStoreButton(store) {
            const button = node('button', 'dz-home-store-card');
            button.type = 'button';
            const avatar = node('span', 'dz-home-store-avatar');
            const logo = modelApi.safeUrl(rootRef, store.logo);
            if (logo) {
                const image = node('img');
                image.src = logo;
                image.alt = '';
                image.loading = 'lazy';
                avatar.appendChild(image);
            } else {
                avatar.textContent = modelApi.cleanText(store.name, 1).toUpperCase() || 'D';
            }
            const copy = node('span', 'dz-home-store-copy');
            copy.appendChild(node('strong', '', store.name));
            if (store.showRating) {
                copy.appendChild(node(
                    'small',
                    'dz-home-store-rating',
                    '★ ' + Number(store.rating).toFixed(1) + ' · ' + store.reviewsCount
                ));
            }
            copy.appendChild(node('small', 'dz-home-store-count', String(store.productCount) + ' товаров'));
            button.append(avatar, copy);
            button.addEventListener('click', function () {
                openStorefront(store, { origin: 'home', audience: storedBuyerAudience() });
            });
            return button;
        }

        function patchHomeStores() {
            if (!rootRef.document.querySelector) return;
            const rail = rootRef.document.querySelector('#dzHomeV2 .dz-home-store-rail');
            if (!rail) return;
            const stores = deriveHomeStores();
            rail.replaceChildren();
            stores.forEach(function (store) { rail.appendChild(homeStoreButton(store)); });
            const block = typeof rail.closest === 'function' ? rail.closest('.dz-home-section') : null;
            if (block) block.hidden = stores.length === 0;
            renderIcons();
        }

        function install() {
            if (state.installed) return;
            state.installed = true;
            ensureShell();
            rootRef.openAllShops = function () { return open(); };

            if (typeof rootRef.updatePage === 'function') {
                state.originalUpdatePage = rootRef.updatePage;
                rootRef.updatePage = function () {
                    if (state.storesVisible) {
                        hideStoresPage();
                        releaseBackButton();
                        state.storefrontOrigin = '';
                    }
                    return state.originalUpdatePage.apply(this, arguments);
                };
            }

            if (rootRef.document.addEventListener) {
                rootRef.document.addEventListener('click', function (event) {
                    const navTarget = event && event.target && typeof event.target.closest === 'function'
                        ? event.target.closest('.nevo-ref-tabbar-item[data-nav]')
                        : null;
                    if (navTarget && isStorefrontVisible()) {
                        const navKey = String(navTarget.dataset && navTarget.dataset.nav || '');
                        if (['home', 'catalog', 'cart', 'orders', 'profile'].includes(navKey)) {
                            if (typeof event.preventDefault === 'function') event.preventDefault();
                            if (typeof event.stopImmediatePropagation === 'function') event.stopImmediatePropagation();
                            exitStorefrontToNav(navKey).catch(function () {});
                            return;
                        }
                    }

                    const target = event && event.target && typeof event.target.closest === 'function'
                        ? event.target.closest('.dz-home-section-more, .dz-home-audience-option')
                        : null;
                    if (!target) return;
                    if (target.classList && target.classList.contains('dz-home-audience-option')) {
                        if (typeof rootRef.setTimeout === 'function') {
                            rootRef.setTimeout(function () { patchHomeStores(); }, 0);
                        }
                        return;
                    }
                    const block = typeof target.closest === 'function'
                        ? target.closest('.dz-home-section')
                        : null;
                    if (!block || !block.querySelector || !block.querySelector('.dz-home-store-rail')) return;
                    event.preventDefault();
                    if (typeof event.stopImmediatePropagation === 'function') event.stopImmediatePropagation();
                    open();
                }, true);
            }

            if (typeof rootRef.setTimeout === 'function') {
                rootRef.setTimeout(function () { patchHomeStores(); }, 0);
            }
            armDeepLinkActivation();
            rootRef.document.documentElement.dataset.dzStoresRouting = BUILD;
        }

        return Object.freeze({
            BUILD,
            install,
            open,
            openStorefront,
            activateDeepLinkedStorefront,
            returnFromStorefront,
            backToHome,
            suspendForProduct,
            resumeAfterProductReturn,
            exitStorefrontToNav,
            ensureStorefrontRuntime,
            deriveHomeStores,
            patchHomeStores,
            getStores: function () { return state.stores.slice(); },
            state: function () {
                return {
                    storefrontOrigin: state.storefrontOrigin,
                    storesVisible: state.storesVisible,
                    hasPdpReturnProduct: Boolean(state.storefrontReturnProduct),
                    scopedCatalog: state.storefrontScopedCatalog === true
                };
            }
        });
    }

    return Object.freeze({ BUILD, createController });
});
