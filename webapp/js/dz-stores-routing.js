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

    const BUILD = 'UI18C.0';
    const STOREFRONT_BUILD = 'UI18E.0';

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
            wrappedHomePicks: false,
            originalUpdatePage: null,
            storefrontReady: null
        };

        function node(tag, className, text) {
            const el = rootRef.document.createElement(tag);
            if (className) el.className = className;
            if (text != null) el.textContent = String(text);
            return el;
        }

        function icon(name) {
            const el = node('i');
            el.setAttribute('data-lucide', name);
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

        function storefrontController() {
            return rootRef.DZ_STOREFRONT_V2_CONTROLLER || null;
        }

        function installStorefrontController(controller) {
            if (controller && typeof controller.install === 'function') {
                try { controller.install(); } catch (_) {}
            }
            return controller;
        }

        function ensureStorefrontStyle() {
            if (!rootRef.document.querySelector || !rootRef.document.head) return;
            if (rootRef.document.querySelector('link[data-dz-storefront-v2]')) return;
            const style = rootRef.document.createElement('link');
            style.rel = 'stylesheet';
            style.href = './css/dz-storefront-v2.css?v=' + encodeURIComponent(STOREFRONT_BUILD);
            style.dataset.dzStorefrontV2 = STOREFRONT_BUILD;
            rootRef.document.head.appendChild(style);
        }

        function loadStorefrontScript(selector, src, dataName, dataValue) {
            return new Promise(function (resolve, reject) {
                const existing = rootRef.document.querySelector
                    ? rootRef.document.querySelector(selector)
                    : null;
                if (existing) {
                    if (
                        selector.indexOf('pdp-return') >= 0
                            ? rootRef.DZ_STOREFRONT_PDP_RETURN
                            : storefrontController()
                    ) {
                        resolve(existing);
                        return;
                    }
                    if (typeof existing.addEventListener === 'function') {
                        existing.addEventListener('load', function () { resolve(existing); }, { once: true });
                        existing.addEventListener('error', function () {
                            reject(new Error('Storefront asset failed: ' + src));
                        }, { once: true });
                        return;
                    }
                }
                if (!rootRef.document.head) {
                    reject(new Error('Document head unavailable for Storefront V2'));
                    return;
                }
                const script = rootRef.document.createElement('script');
                script.src = src;
                script.async = false;
                script.dataset[dataName] = dataValue;
                script.addEventListener('load', function () { resolve(script); }, { once: true });
                script.addEventListener('error', function () {
                    reject(new Error('Storefront asset failed: ' + src));
                }, { once: true });
                rootRef.document.head.appendChild(script);
            });
        }

        function ensureStorefrontRuntime() {
            const existing = storefrontController();
            if (existing) return Promise.resolve(installStorefrontController(existing));
            if (state.storefrontReady) return state.storefrontReady;
            if (rootRef.DZ_STOREFRONT_V2_READY && typeof rootRef.DZ_STOREFRONT_V2_READY.then === 'function') {
                state.storefrontReady = Promise.resolve(rootRef.DZ_STOREFRONT_V2_READY)
                    .then(function () {
                        return installStorefrontController(storefrontController());
                    });
                return state.storefrontReady;
            }

            ensureStorefrontStyle();
            state.storefrontReady = loadStorefrontScript(
                'script[data-dz-storefront-v2]',
                './js/dz-storefront-v2.js?v=' + encodeURIComponent(STOREFRONT_BUILD),
                'dzStorefrontV2',
                STOREFRONT_BUILD
            ).then(function () {
                return loadStorefrontScript(
                    'script[data-dz-storefront-pdp-return]',
                    './js/dz-storefront-pdp-return.js?v=' + encodeURIComponent(STOREFRONT_BUILD),
                    'dzStorefrontPdpReturn',
                    STOREFRONT_BUILD
                );
            }).then(function () {
                const controller = installStorefrontController(storefrontController());
                if (!controller) throw new Error('Storefront V2 controller unavailable after load');
                return controller;
            });
            rootRef.DZ_STOREFRONT_V2_READY = state.storefrontReady;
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
            if (!storefront || typeof storefront.open !== 'function') return false;
            const products = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            const shop = loadedShopForSlug(slug);
            if (!shop) return false;
            state.storefrontOrigin = 'home';
            hideStoresPage();
            releaseBackButton();
            storefront.open(
                shop,
                products,
                { category: 'all', query: '', sortBy: 'newest', filters: {} }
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
            if (!slug || typeof rootRef.loadCatalog !== 'function') return false;
            state.storefrontOrigin = options && options.origin === 'home' ? 'home' : 'stores';
            hideStoresPage();
            releaseBackButton();
            rootRef._shopSlug = slug;
            rootRef._currentShop = null;
            try {
                await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
                const storefront = await ensureStorefrontRuntime();
                if (!storefront || typeof storefront.open !== 'function') {
                    throw new Error('Storefront V2 controller unavailable');
                }
                storefront.open(
                    rootRef._currentShop || store,
                    Array.isArray(rootRef._catalog) ? rootRef._catalog : [],
                    { category: 'all', query: '', sortBy: 'newest', filters: {} }
                );
                resumeAfterProductReturn();
                return true;
            } catch (error) {
                const origin = state.storefrontOrigin;
                state.storefrontOrigin = '';
                rootRef._shopSlug = '';
                rootRef._currentShop = null;
                if (origin === 'stores') {
                    renderError();
                    showStoresPage();
                } else if (typeof rootRef.openHomePage === 'function') {
                    rootRef.openHomePage();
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
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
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
                    if (typeof rootRef.openHomePage === 'function') rootRef.openHomePage();
                    else callBaseUpdatePage('homePage');
                }
                return true;
            } catch (_) {
                if (origin === 'stores') {
                    renderError();
                }
                return false;
            }
        }

        function backToHome() {
            state.storefrontOrigin = '';
            hideStoresPage();
            releaseBackButton();
            if (typeof rootRef.openHomePage === 'function') rootRef.openHomePage();
            else callBaseUpdatePage('homePage');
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
                openStorefront(store, { origin: 'home' });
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

            if (typeof rootRef.renderHomePicks === 'function' && !state.wrappedHomePicks) {
                const previous = rootRef.renderHomePicks;
                rootRef.renderHomePicks = function () {
                    const result = previous.apply(this, arguments);
                    try { patchHomeStores(); } catch (_) {}
                    return result;
                };
                state.wrappedHomePicks = true;
            }

            if (rootRef.document.addEventListener) {
                rootRef.document.addEventListener('click', function (event) {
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
            ensureStorefrontRuntime,
            deriveHomeStores,
            patchHomeStores,
            getStores: function () { return state.stores.slice(); },
            state: function () {
                return {
                    storefrontOrigin: state.storefrontOrigin,
                    storesVisible: state.storesVisible
                };
            }
        });
    }

    return Object.freeze({ BUILD, createController });
});