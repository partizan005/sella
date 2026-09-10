(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        root.DZ_STORES_INDEX = api;
        api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'UI18C.0';
    const CATEGORY_LABELS = Object.freeze({
        clothes: 'Одежда',
        shoes: 'Обувь',
        beauty: 'Косметика',
        accessories: 'Аксессуары',
        perfume: 'Парфюмерия'
    });
    const DEFAULT_MERCHANDISING = Object.freeze({
        visible: true,
        featured: false,
        position: 1000
    });

    const state = {
        installed: false,
        storefrontOrigin: '',
        broadCatalogLoaded: false,
        telegramBackHandler: null,
        wrappedHomePicks: false
    };

    function cleanText(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 160);
    }

    function safeUrl(rootRef, value) {
        try {
            if (rootRef && typeof rootRef.safeHttpsUrl === 'function') {
                return rootRef.safeHttpsUrl(value) || '';
            }
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) {
            return '';
        }
    }

    function normalizeMerchandising(raw) {
        const source = raw && typeof raw === 'object' ? raw : {};
        const visible = source.visible !== false;
        const featured = source.featured === true && visible;
        const position = Number(source.position);
        return {
            visible,
            featured,
            position: Number.isInteger(position) && position >= 0 && position <= 1000000
                ? position
                : DEFAULT_MERCHANDISING.position
        };
    }

    function ratingModel(seller) {
        const rating = Number(seller && (seller.rating_avg || seller.rating || 0));
        const reviewsCount = Math.max(0, Math.trunc(Number(seller && seller.reviews_count) || 0));
        return {
            rating: Number.isFinite(rating) ? rating : 0,
            reviewsCount,
            showRating: Number.isFinite(rating) && rating > 0 && reviewsCount > 0
        };
    }

    function deriveStores(products) {
        const byKey = new Map();
        (Array.isArray(products) ? products : []).forEach(function (product) {
            if (!product || typeof product !== 'object') return;
            const seller = product.sellers && typeof product.sellers === 'object'
                ? product.sellers
                : null;
            if (!seller) return;
            const slug = cleanText(seller.slug, 120).toLowerCase();
            if (!slug) return;
            const merchandising = normalizeMerchandising(seller.merchandising);
            if (!merchandising.visible) return;

            const sellerId = cleanText(
                seller.id != null ? seller.id : product.seller_id,
                32
            );
            const key = sellerId || slug;
            if (!key) return;

            if (!byKey.has(key)) {
                const rating = ratingModel(seller);
                byKey.set(key, {
                    sellerId,
                    slug,
                    name: cleanText(seller.shop_name, 90) || 'Магазин DZ',
                    logo: cleanText(seller.logo, 500),
                    rating: rating.rating,
                    reviewsCount: rating.reviewsCount,
                    showRating: rating.showRating,
                    productCount: 0,
                    categories: [],
                    featured: merchandising.featured,
                    position: merchandising.position,
                    _categoryKeys: new Set()
                });
            }

            const store = byKey.get(key);
            store.productCount += 1;
            const category = String(product.category || '').trim().toLowerCase();
            if (CATEGORY_LABELS[category]) store._categoryKeys.add(category);
        });

        const result = Array.from(byKey.values()).map(function (store) {
            store.categories = Array.from(store._categoryKeys)
                .map(function (key) { return CATEGORY_LABELS[key]; })
                .slice(0, 3);
            delete store._categoryKeys;
            return store;
        });

        result.sort(function (a, b) {
            if (a.featured !== b.featured) return a.featured ? -1 : 1;
            if (a.position !== b.position) return a.position - b.position;
            if (a.showRating !== b.showRating) return a.showRating ? -1 : 1;
            if (a.showRating && b.showRating && a.rating !== b.rating) return b.rating - a.rating;
            if (a.productCount !== b.productCount) return b.productCount - a.productCount;
            return a.name.localeCompare(b.name, 'ru');
        });
        return result;
    }

    function plural(value, forms) {
        const count = Math.max(0, Math.trunc(Number(value) || 0));
        const mod10 = count % 10;
        const mod100 = count % 100;
        const form = mod10 === 1 && mod100 !== 11
            ? forms[0]
            : (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? forms[1] : forms[2]);
        return count + ' ' + form;
    }

    function node(rootRef, tag, className, text) {
        const el = rootRef.document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }

    function icon(rootRef, name) {
        const el = node(rootRef, 'i');
        el.setAttribute('data-lucide', name);
        return el;
    }

    function renderIcons(rootRef) {
        try {
            if (typeof rootRef.renderLucide === 'function') rootRef.renderLucide();
            else if (rootRef.lucide && typeof rootRef.lucide.createIcons === 'function') {
                rootRef.lucide.createIcons();
            }
        } catch (_) {}
    }

    function renderStoreList(rootRef, list, stores, onOpen) {
        list.replaceChildren();
        if (!Array.isArray(stores) || !stores.length) {
            const empty = node(rootRef, 'div', 'dz-stores-empty');
            const emptyIcon = node(rootRef, 'span', 'dz-stores-empty-icon');
            emptyIcon.appendChild(icon(rootRef, 'store'));
            empty.appendChild(emptyIcon);
            empty.appendChild(node(rootRef, 'strong', '', 'Пока нет доступных магазинов'));
            empty.appendChild(node(rootRef, 'span', '', 'Здесь появятся магазины с актуальными товарами.'));
            list.appendChild(empty);
            renderIcons(rootRef);
            return;
        }

        stores.forEach(function (store) {
            const button = node(rootRef, 'button', 'dz-store-card');
            button.type = 'button';
            button.setAttribute('aria-label', 'Открыть магазин ' + cleanText(store.name, 90));

            const avatar = node(rootRef, 'span', 'dz-store-card-avatar');
            const logo = safeUrl(rootRef, store.logo);
            if (logo) {
                const image = node(rootRef, 'img');
                image.src = logo;
                image.alt = '';
                image.loading = 'lazy';
                avatar.appendChild(image);
            } else {
                avatar.appendChild(node(
                    rootRef,
                    'span',
                    'dz-store-card-avatar-fallback',
                    cleanText(store.name, 1).toUpperCase() || 'D'
                ));
            }

            const copy = node(rootRef, 'span', 'dz-store-card-copy');
            copy.appendChild(node(rootRef, 'strong', 'dz-store-card-name', store.name));
            const meta = node(rootRef, 'span', 'dz-store-card-meta');
            if (store.showRating) {
                meta.appendChild(node(
                    rootRef,
                    'span',
                    'dz-store-card-rating',
                    '★ ' + Number(store.rating).toFixed(1) + ' · ' +
                    plural(store.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])
                ));
            }
            meta.appendChild(node(
                rootRef,
                'span',
                'dz-store-card-count',
                plural(store.productCount, ['товар', 'товара', 'товаров'])
            ));
            if (store.categories && store.categories.length) {
                meta.appendChild(node(rootRef, 'span', 'dz-store-card-categories', store.categories.join(' · ')));
            }
            copy.appendChild(meta);

            const chevron = node(rootRef, 'span', 'dz-store-card-chevron');
            chevron.appendChild(icon(rootRef, 'chevron-right'));

            button.append(avatar, copy, chevron);
            button.addEventListener('click', function () {
                if (typeof onOpen === 'function') onOpen(store);
            });
            list.appendChild(button);
        });
        renderIcons(rootRef);
    }

    function ensureShell(rootRef) {
        let page = rootRef.document.getElementById('storesPage');
        if (page) return page;

        page = node(rootRef, 'section', 'dz-stores-page');
        page.id = 'storesPage';
        page.style.display = 'none';
        page.hidden = true;
        page.setAttribute('aria-hidden', 'true');
        page.setAttribute('aria-labelledby', 'dzStoresTitle');

        const header = node(rootRef, 'header', 'dz-stores-header');
        header.appendChild(node(rootRef, 'span', 'dz-stores-kicker', 'DZ'));
        const title = node(rootRef, 'h1', '', 'Магазины');
        title.id = 'dzStoresTitle';
        header.appendChild(title);
        header.appendChild(node(rootRef, 'p', '', 'Магазины с актуальными товарами в DZ'));
        page.appendChild(header);

        const list = node(rootRef, 'div', 'dz-stores-list');
        list.id = 'dzStoresList';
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

    function telegramApp(rootRef) {
        return (rootRef.NEVO_TELEGRAM && rootRef.NEVO_TELEGRAM.webApp)
            || (rootRef.Telegram && rootRef.Telegram.WebApp)
            || null;
    }

    function configureTelegramBack(rootRef, handler) {
        const app = telegramApp(rootRef);
        const button = app && app.BackButton;
        if (!button) return;
        if (state.telegramBackHandler && typeof button.offClick === 'function') {
            try { button.offClick(state.telegramBackHandler); } catch (_) {}
        }
        state.telegramBackHandler = handler;
        if (typeof button.onClick === 'function') button.onClick(handler);
        if (typeof button.show === 'function') button.show();
    }

    function releaseTelegramBack(rootRef) {
        const app = telegramApp(rootRef);
        const button = app && app.BackButton;
        if (!button || !state.telegramBackHandler) return;
        if (typeof button.offClick === 'function') {
            try { button.offClick(state.telegramBackHandler); } catch (_) {}
        }
        state.telegramBackHandler = null;
    }

    function showStoresPage(rootRef) {
        const page = ensureShell(rootRef);
        if (typeof rootRef.updatePage === 'function') rootRef.updatePage('homePage');
        const home = rootRef.document.getElementById('homePage');
        if (home) home.style.display = 'none';
        page.hidden = false;
        page.style.display = 'block';
        page.setAttribute('aria-hidden', 'false');
        if (rootRef.document.body && rootRef.document.body.classList) {
            rootRef.document.body.classList.add('dz-stores-open');
        }
        configureTelegramBack(rootRef, function () { back(rootRef); });
    }

    function hideStoresPage(rootRef) {
        const page = rootRef.document.getElementById('storesPage');
        if (page) {
            page.style.display = 'none';
            page.hidden = true;
            page.setAttribute('aria-hidden', 'true');
        }
        if (rootRef.document.body && rootRef.document.body.classList) {
            rootRef.document.body.classList.remove('dz-stores-open');
        }
    }

    function render(rootRef, products) {
        const page = ensureShell(rootRef);
        const list = rootRef.document.getElementById('dzStoresList');
        const stores = deriveStores(products);
        if (list) renderStoreList(rootRef, list, stores, function (store) {
            openStorefront(rootRef, store, { origin: 'stores' });
        });
        page.dataset.build = BUILD;
        return stores;
    }

    function renderError(rootRef) {
        ensureShell(rootRef);
        const list = rootRef.document.getElementById('dzStoresList');
        if (!list) return;
        list.replaceChildren();
        const block = node(rootRef, 'div', 'dz-stores-empty dz-stores-error');
        block.appendChild(node(rootRef, 'strong', '', 'Не удалось обновить магазины'));
        block.appendChild(node(rootRef, 'span', '', 'Проверьте соединение и повторите загрузку.'));
        const retry = node(rootRef, 'button', 'dz-stores-retry', 'Повторить');
        retry.type = 'button';
        retry.addEventListener('click', function () {
            refreshBroadCatalogAndOpen(rootRef).catch(function () {});
        });
        block.appendChild(retry);
        list.appendChild(block);
    }

    function open(rootRef, options) {
        const source = options && options.origin ? String(options.origin) : 'home';
        state.storefrontOrigin = '';
        if (!rootRef._shopSlug && Array.isArray(rootRef._catalog)) {
            render(rootRef, rootRef._catalog);
            state.broadCatalogLoaded = true;
            showStoresPage(rootRef);
            return Promise.resolve(true);
        }
        return refreshBroadCatalogAndOpen(rootRef, source);
    }

    async function refreshBroadCatalogAndOpen(rootRef) {
        rootRef._shopSlug = '';
        rootRef._currentShop = null;
        try {
            if (typeof rootRef.loadCatalog !== 'function') throw new Error('Catalog loader unavailable');
            await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
            state.broadCatalogLoaded = true;
            render(rootRef, Array.isArray(rootRef._catalog) ? rootRef._catalog : []);
            showStoresPage(rootRef);
            return true;
        } catch (error) {
            state.broadCatalogLoaded = false;
            renderError(rootRef);
            showStoresPage(rootRef);
            throw error;
        }
    }

    async function openStorefront(rootRef, store, options) {
        const slug = cleanText(store && store.slug, 120).toLowerCase();
        if (!slug || typeof rootRef.loadCatalog !== 'function') return false;
        const origin = options && options.origin === 'home' ? 'home' : 'stores';
        state.storefrontOrigin = origin;
        hideStoresPage(rootRef);
        releaseTelegramBack(rootRef);
        rootRef._shopSlug = slug;
        rootRef._currentShop = null;
        try {
            await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
            if (typeof rootRef.updatePage === 'function') rootRef.updatePage('homePage');
            configureTelegramBack(rootRef, function () {
                returnFromStorefront(rootRef).catch(function () {});
            });
            return true;
        } catch (error) {
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
            if (origin === 'stores') {
                renderError(rootRef);
                showStoresPage(rootRef);
            } else if (typeof rootRef.openHomePage === 'function') {
                rootRef.openHomePage();
            }
            return false;
        }
    }

    async function returnFromStorefront(rootRef) {
        const origin = state.storefrontOrigin;
        state.storefrontOrigin = '';
        releaseTelegramBack(rootRef);
        rootRef._shopSlug = '';
        rootRef._currentShop = null;

        try {
            if (typeof rootRef.loadCatalog !== 'function') throw new Error('Catalog loader unavailable');
            await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
            state.broadCatalogLoaded = true;
            if (origin === 'stores') {
                render(rootRef, Array.isArray(rootRef._catalog) ? rootRef._catalog : []);
                showStoresPage(rootRef);
            } else if (typeof rootRef.openHomePage === 'function') {
                rootRef.openHomePage();
            } else if (typeof rootRef.updatePage === 'function') {
                rootRef.updatePage('homePage');
            }
            return true;
        } catch (error) {
            state.broadCatalogLoaded = false;
            if (origin === 'stores') {
                renderError(rootRef);
                showStoresPage(rootRef);
            }
            return false;
        }
    }

    function back(rootRef) {
        hideStoresPage(rootRef);
        releaseTelegramBack(rootRef);
        state.storefrontOrigin = '';
        if (typeof rootRef.openHomePage === 'function') {
            rootRef.openHomePage();
        } else if (typeof rootRef.updatePage === 'function') {
            rootRef.updatePage('homePage');
        }
    }

    function deriveHomeStores(rootRef) {
        const products = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
        if (!rootRef.DZ_HOME_V2 || typeof rootRef.DZ_HOME_V2.deriveStoreModel !== 'function') {
            return deriveStores(products).slice(0, 8);
        }
        let audience = 'all';
        try {
            audience = rootRef.localStorage
                ? rootRef.localStorage.getItem(rootRef.DZ_HOME_V2.AUDIENCE_STORAGE_KEY) || 'all'
                : 'all';
        } catch (_) {}
        const base = rootRef.DZ_HOME_V2.deriveStoreModel(products, audience);
        const merchByKey = new Map();
        products.forEach(function (product) {
            const seller = product && product.sellers;
            if (!seller || typeof seller !== 'object') return;
            const key = String(seller.slug || seller.id || product.seller_id || '').trim();
            if (!key || merchByKey.has(key)) return;
            merchByKey.set(key, normalizeMerchandising(seller.merchandising));
        });
        return base.map(function (store, index) {
            const key = String(store.slug || store.id || '').trim();
            const merchandising = merchByKey.get(key) || DEFAULT_MERCHANDISING;
            return Object.assign({}, store, {
                featured: merchandising.featured,
                position: merchandising.position,
                _originalIndex: index,
                _visible: merchandising.visible
            });
        }).filter(function (store) {
            return store._visible;
        }).sort(function (a, b) {
            if (a.featured !== b.featured) return a.featured ? -1 : 1;
            if (a.position !== b.position) return a.position - b.position;
            return a._originalIndex - b._originalIndex;
        }).slice(0, 8);
    }

    function homeStoreButton(rootRef, store) {
        const button = node(rootRef, 'button', 'dz-home-store-card');
        button.type = 'button';
        const avatar = node(rootRef, 'span', 'dz-home-store-avatar');
        const logo = safeUrl(rootRef, store.logo);
        if (logo) {
            const img = node(rootRef, 'img');
            img.src = logo;
            img.alt = '';
            img.loading = 'lazy';
            avatar.appendChild(img);
        } else {
            avatar.textContent = cleanText(store.name, 1).toUpperCase() || 'D';
        }
        const copy = node(rootRef, 'span', 'dz-home-store-copy');
        copy.appendChild(node(rootRef, 'strong', '', store.name));
        if (store.showRating) {
            copy.appendChild(node(
                rootRef,
                'small',
                'dz-home-store-rating',
                '★ ' + Number(store.rating).toFixed(1) + ' · ' +
                plural(store.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])
            ));
        }
        copy.appendChild(node(
            rootRef,
            'small',
            'dz-home-store-count',
            plural(store.productCount, ['товар', 'товара', 'товаров'])
        ));
        button.append(avatar, copy);
        button.addEventListener('click', function () {
            openStorefront(rootRef, store, { origin: 'home' });
        });
        return button;
    }

    function patchHomeStores(rootRef) {
        if (!rootRef.document || !rootRef.document.querySelector) return;
        const rail = rootRef.document.querySelector('#dzHomeV2 .dz-home-store-rail');
        if (!rail) return;
        const stores = deriveHomeStores(rootRef);
        rail.replaceChildren();
        stores.forEach(function (store) {
            rail.appendChild(homeStoreButton(rootRef, store));
        });
        const block = typeof rail.closest === 'function' ? rail.closest('.dz-home-section') : null;
        if (block) block.hidden = stores.length === 0;
        renderIcons(rootRef);
    }

    function install(rootRef) {
        rootRef = rootRef || root;
        if (!rootRef || !rootRef.document || state.installed) return;
        state.installed = true;
        ensureShell(rootRef);

        rootRef.openAllShops = function () {
            return open(rootRef, { origin: 'home' });
        };

        if (typeof rootRef.renderHomePicks === 'function' && !state.wrappedHomePicks) {
            const previous = rootRef.renderHomePicks;
            rootRef.renderHomePicks = function () {
                const result = previous.apply(this, arguments);
                try { patchHomeStores(rootRef); } catch (_) {}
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
                    rootRef.setTimeout(function () { patchHomeStores(rootRef); }, 0);
                    return;
                }
                const block = typeof target.closest === 'function'
                    ? target.closest('.dz-home-section')
                    : null;
                if (!block || !block.querySelector || !block.querySelector('.dz-home-store-rail')) return;
                event.preventDefault();
                if (typeof event.stopImmediatePropagation === 'function') event.stopImmediatePropagation();
                open(rootRef, { origin: 'home' });
            }, true);
        }

        rootRef.setTimeout(function () { patchHomeStores(rootRef); }, 0);
        rootRef.document.documentElement.dataset.dzStoresIndex = BUILD;
    }

    return Object.freeze({
        BUILD,
        CATEGORY_LABELS,
        DEFAULT_MERCHANDISING,
        normalizeMerchandising,
        deriveStores,
        renderStoreList,
        render,
        open: function (options) { return open(root, options); },
        openStorefront: function (store, options) { return openStorefront(root, store, options); },
        returnFromStorefront: function () { return returnFromStorefront(root); },
        back: function () { return back(root); },
        deriveHomeStores: function () { return deriveHomeStores(root); },
        patchHomeStores: function () { return patchHomeStores(root); },
        install: function () { return install(root); }
    });
});
