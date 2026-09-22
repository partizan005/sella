(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) {
        root.DZ_STOREFRONT_V2 = api;
        if (root.document) root.DZ_STOREFRONT_V2_CONTROLLER = api.createController(root);
    }
})(typeof window !== 'undefined' ? window : globalThis, function () {
    'use strict';

    const BUILD = 'PILOT3.1.5';
    const CATEGORY_ORDER = Object.freeze(['clothes', 'shoes', 'beauty', 'accessories', 'perfume']);
    const CATEGORY_LABELS = Object.freeze({
        clothes: 'Одежда',
        shoes: 'Обувь',
        beauty: 'Косметика',
        accessories: 'Аксессуары',
        perfume: 'Парфюмерия'
    });
    const OUT_OF_STOCK = new Set(['out_of_stock', 'out_stock', 'sold_out', 'none']);
    const SORT_VALUES = new Set(['newest', 'price_asc', 'price_desc', 'rating', 'discount']);
    const SORT_LABELS = Object.freeze({
        newest: 'Сначала новые',
        price_asc: 'Сначала дешевле',
        price_desc: 'Сначала дороже',
        rating: 'По рейтингу',
        discount: 'По размеру скидки'
    });
    const SORT_SHORT_LABELS = Object.freeze({
        newest: 'Новые',
        price_asc: 'Дешевле',
        price_desc: 'Дороже',
        rating: 'Рейтинг',
        discount: 'Скидка'
    });
    const SHARED_FILTER_FIELDS = Object.freeze([
        'audience', 'brands', 'priceBand', 'onlyDiscount', 'inStock', 'pickupCity'
    ]);
    const AUDIENCE_AUTHORITY = typeof window !== 'undefined' && window.DZ_PLP_FILTERS
        ? window.DZ_PLP_FILTERS
        : (typeof module === 'object' && module.exports ? require('./dz-plp-filter-architecture.js') : null);

    function cleanText(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 200);
    }

    function normalizeCategory(value) {
        const key = String(value || '').trim().toLowerCase();
        return CATEGORY_ORDER.includes(key) ? key : '';
    }

    function hasPositiveStock(product) {
        const variants = Array.isArray(product && product.variants) ? product.variants : [];
        if (variants.length) {
            return variants.some(function (variant) {
                return Number(variant && variant.stock) > 0;
            });
        }
        const status = String(product && product.stock_status || '').trim().toLowerCase();
        if (OUT_OF_STOCK.has(status)) return false;
        if (product && product.stock != null) {
            return Number(product.stock) > 0 || status === 'in_stock';
        }
        return true;
    }

    function isEligibleProduct(product) {
        if (!product || !normalizeCategory(product.category)) return false;
        const extra = product.extra_fields && typeof product.extra_fields === 'object'
            ? product.extra_fields
            : {};
        if (extra.is_published === false) return false;
        return hasPositiveStock(product);
    }

    function deriveStoreCategories(products) {
        const source = Array.isArray(products) ? products : [];
        return CATEGORY_ORDER.map(function (key) {
            const count = source.reduce(function (total, product) {
                return total + (
                    normalizeCategory(product && product.category) === key && isEligibleProduct(product)
                        ? 1 : 0
                );
            }, 0);
            return count ? { key: key, label: CATEGORY_LABELS[key], count: count } : null;
        }).filter(Boolean);
    }

    function calculateDiscountPercent(product) {
        const price = Number(product && product.price);
        const previous = Number(product && product.previous_price);
        if (!Number.isFinite(price) || !Number.isFinite(previous) || price <= 0 || previous <= price) return 0;
        return Math.max(1, Math.min(99, Math.round((1 - price / previous) * 100)));
    }

    function deriveDiscountPromo(products) {
        const discounted = (Array.isArray(products) ? products : [])
            .filter(isEligibleProduct)
            .map(function (product) {
                return { product: product, discount: calculateDiscountPercent(product) };
            })
            .filter(function (entry) { return entry.discount > 0; })
            .sort(function (a, b) {
                return b.discount - a.discount ||
                    String(a.product.id || '').localeCompare(String(b.product.id || ''));
            });
        if (discounted.length < 2) return null;
        const maxDiscount = discounted[0].discount;
        if (maxDiscount < 15) return null;
        return {
            visible: true,
            maxDiscount: maxDiscount,
            title: 'Скидки до ' + maxDiscount + '%',
            productIds: discounted.map(function (entry) { return String(entry.product.id); }),
            products: discounted.map(function (entry) { return entry.product; })
        };
    }

    function normalizeText(value) {
        return cleanText(value, 1000).toLocaleLowerCase('ru-RU');
    }

    function dateValue(product) {
        const parsed = new Date(product && product.created_at || 0).getTime();
        return Number.isFinite(parsed) ? parsed : 0;
    }

    function sortProducts(items, sortBy) {
        const sort = SORT_VALUES.has(sortBy) ? sortBy : 'newest';
        return items.slice().sort(function (a, b) {
            if (sort === 'price_asc') return Number(a && a.price || 0) - Number(b && b.price || 0);
            if (sort === 'price_desc') return Number(b && b.price || 0) - Number(a && a.price || 0);
            if (sort === 'rating') {
                const aRating = Number(a && a._avgStars || 0);
                const bRating = Number(b && b._avgStars || 0);
                const aReviews = Math.max(0, Number(a && a._reviewCount || 0));
                const bReviews = Math.max(0, Number(b && b._reviewCount || 0));
                return bRating - aRating || bReviews - aReviews || dateValue(b) - dateValue(a);
            }
            if (sort === 'discount') {
                return calculateDiscountPercent(b) - calculateDiscountPercent(a) || dateValue(b) - dateValue(a);
            }
            return dateValue(b) - dateValue(a) || Number(b && b.id || 0) - Number(a && a.id || 0);
        });
    }

    function priceMatchesBand(price, key) {
        if (!key) return true;
        const value = Number(price);
        if (!Number.isFinite(value)) return false;
        const bands = {
            under_3000: [0, 3000],
            '3000_5000': [3000, 5000],
            '5000_10000': [5000, 10000],
            '10000_25000': [10000, 25000],
            '25000_plus': [25000, Infinity]
        };
        if (String(key).startsWith('range:')) {
            const parts = String(key).split(':');
            const min = parts[1] === '' ? null : Number(parts[1]);
            const max = parts[2] === '' ? null : Number(parts[2]);
            if ((min !== null && !Number.isFinite(min)) || (max !== null && !Number.isFinite(max))) return false;
            if (min !== null && max !== null && min > max) return false;
            return (min === null || value >= min) && (max === null || value <= max);
        }
        const band = bands[key];
        return Boolean(band) && value >= band[0] && value < band[1];
    }

    function productAudience(product) {
        if (AUDIENCE_AUTHORITY && typeof AUDIENCE_AUTHORITY.getProductAudience === 'function') {
            return AUDIENCE_AUTHORITY.getProductAudience(product);
        }
        const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
            ? product.extra_fields
            : {};
        return String(extra.audience || '').trim().toLowerCase();
    }

    function normalizeBuyerAudience(value) {
        if (AUDIENCE_AUTHORITY && typeof AUDIENCE_AUTHORITY.normalizeBuyerAudience === 'function') {
            return AUDIENCE_AUTHORITY.normalizeBuyerAudience(value);
        }
        const key = String(value || '').trim().toLowerCase();
        return ['men', 'women', 'kids'].includes(key) ? key : '';
    }

    function matchesAudience(product, audience) {
        if (AUDIENCE_AUTHORITY && typeof AUDIENCE_AUTHORITY.matchesAudience === 'function') {
            return AUDIENCE_AUTHORITY.matchesAudience(product, audience);
        }
        const requested = String(audience || '').trim().toLowerCase();
        if (!requested || requested === 'all') return true;
        const actual = productAudience(product);
        if (requested === 'men') return actual === 'men' || actual === 'unisex';
        if (requested === 'women') return actual === 'women' || actual === 'unisex';
        if (requested === 'kids') return actual === 'kids';
        return actual === requested;
    }

    function genericFilter(items, state) {
        const source = Array.isArray(items) ? items : [];
        const filters = state && state.filters && typeof state.filters === 'object' ? state.filters : {};
        const query = normalizeText(state && state.query);
        let result = source.filter(isEligibleProduct);

        if (query) {
            result = result.filter(function (product) {
                return ['name', 'brand', 'article', 'description'].some(function (key) {
                    return normalizeText(product && product[key]).includes(query);
                });
            });
        }
        if (filters.audience) {
            result = result.filter(function (product) {
                return matchesAudience(product, filters.audience);
            });
        }
        const brands = Array.isArray(filters.brands) ? filters.brands.map(String) : [];
        if (brands.length) {
            result = result.filter(function (product) {
                return brands.includes(String(product && product.brand || '').trim());
            });
        }
        if (filters.priceBand) {
            result = result.filter(function (product) {
                return priceMatchesBand(product && product.price, filters.priceBand);
            });
        }
        if (filters.onlyDiscount) {
            result = result.filter(function (product) { return calculateDiscountPercent(product) > 0; });
        }
        if (filters.inStock) result = result.filter(hasPositiveStock);
        if (filters.pickupCity) {
            result = result.filter(function (product) {
                return String(product && product.pickup_city || '').trim() === String(filters.pickupCity).trim();
            });
        }
        return sortProducts(result, state && state.sortBy);
    }

    function filterStoreProducts(products, state, plpApi) {
        const source = Array.isArray(products) ? products : [];
        const activeState = state && typeof state === 'object' ? state : {};
        const category = String(activeState.category || 'all').trim().toLowerCase() || 'all';
        if (category !== 'all' && normalizeCategory(category)) {
            if (plpApi && typeof plpApi.applyCatalogState === 'function') {
                return plpApi.applyCatalogState(source, activeState, category);
            }
            return genericFilter(source.filter(function (product) {
                return normalizeCategory(product && product.category) === category;
            }), activeState);
        }
        return genericFilter(source, activeState);
    }

    function normalizeShop(shop) {
        const source = shop && typeof shop === 'object' ? shop : {};
        const rating = Number(source.rating_avg != null ? source.rating_avg : source.rating);
        const reviewsCount = Math.max(0, Math.trunc(Number(source.reviews_count) || 0));
        const normalizedRating = Number.isFinite(rating) && rating > 0 ? rating : 0;
        return {
            id: source.id != null ? String(source.id) : '',
            slug: cleanText(source.slug, 120).toLowerCase(),
            name: cleanText(source.shop_name || source.name, 90) || 'Магазин DZ',
            logo: cleanText(source.logo, 500),
            description: cleanText(source.description, 320),
            rating: normalizedRating,
            reviewsCount: reviewsCount,
            showRating: normalizedRating > 0 && reviewsCount > 0,
            delivery: cleanText(source.delivery_text || source.delivery, 320),
            returns: cleanText(source.returns_text || source.returns || source.exchange_returns, 320),
            about: cleanText(source.about_text || source.about, 500),
            contact: cleanText(source.contact_text || source.contact, 240)
        };
    }

    function buildStorefrontModel(shop, products, state, plpApi) {
        const source = Array.isArray(products) ? products : [];
        const activeState = Object.assign(
            { category: 'all', query: '', sortBy: 'newest', filters: {} },
            state || {}
        );
        const visibleProducts = filterStoreProducts(source, activeState, plpApi || null);
        const eligibleProducts = source.filter(isEligibleProduct);
        const audience = normalizeBuyerAudience(activeState.filters && activeState.filters.audience);
        const audienceScope = activeState.category && activeState.category !== 'all'
            ? eligibleProducts.filter(function (product) {
                return normalizeCategory(product && product.category) === normalizeCategory(activeState.category);
            })
            : eligibleProducts;
        const audienceHasProducts = !audience || audienceScope.some(function (product) {
            return matchesAudience(product, audience);
        });
        return {
            build: BUILD,
            shop: normalizeShop(shop),
            state: activeState,
            categories: deriveStoreCategories(source),
            products: visibleProducts,
            productCount: visibleProducts.length,
            eligibleProductCount: eligibleProducts.length,
            activeBuyerAudience: audience,
            audienceHasProducts: audienceHasProducts,
            promo: deriveDiscountPromo(visibleProducts)
        };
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

    function formatMoney(value) {
        const amount = Number(value);
        if (!Number.isFinite(amount)) return '';
        return Math.round(amount).toLocaleString('ru-RU').replace(/\u00a0/g, ' ') + ' ₽';
    }

    function createController(rootRef) {
        if (!rootRef || !rootRef.document) throw new Error('Storefront V2 requires document');

        const state = {
            shop: null,
            products: [],
            view: { category: 'all', query: '', sortBy: 'newest', filters: {} },
            lastModel: null,
            installed: false,
            originalUpdatePage: null,
            activeSheet: null,
            subscription: { loaded: false, subscribed: false, pending: false }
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

    function safeUrl(value) {
            try {
                if (typeof rootRef.safeHttpsUrl === 'function') return rootRef.safeHttpsUrl(value) || '';
                const url = new URL(String(value || ''));
                return url.protocol === 'https:' ? url.href : '';
            } catch (_) { return ''; }
        }

        function productImage(product) {
            const candidates = [
                product && product.image_url,
                product && product.image,
                product && product.photo,
                Array.isArray(product && product.images) ? product.images[0] : ''
            ];
            return candidates.map(safeUrl).find(Boolean) || '';
        }

        function findInPage(selector) {
            const page = rootRef.document.getElementById('storefrontPage');
            return page && typeof page.querySelector === 'function' ? page.querySelector(selector) : null;
        }

        function ensurePage() {
            let page = rootRef.document.getElementById('storefrontPage');
            if (page) return page;
            page = node('section', 'dz-storefront-v2-page');
            page.id = 'storefrontPage';
            page.dataset.build = BUILD;
            page.hidden = true;
            page.setAttribute('aria-hidden', 'true');
            page.setAttribute('aria-labelledby', 'dzStorefrontTitle');
            const bottomNav = rootRef.document.querySelector
                ? rootRef.document.querySelector('.bottom-nav, .buyer-bottom-nav, #bottomNav')
                : null;
            if (
                bottomNav && bottomNav.parentNode &&
                typeof bottomNav.parentNode.insertBefore === 'function'
            ) {
                bottomNav.parentNode.insertBefore(page, bottomNav);
            } else if (rootRef.document.body) {
                rootRef.document.body.appendChild(page);
            }
            return page;
        }

        function storeLogo(shop) {
            const wrap = node('span', 'dz-storefront-v2-logo');
            const url = safeUrl(shop.logo);
            if (url) {
                const image = node('img');
                image.src = url;
                image.alt = '';
                image.loading = 'lazy';
                wrap.appendChild(image);
            } else {
                wrap.appendChild(node(
                    'span',
                    'dz-storefront-v2-logo-fallback',
                    cleanText(shop.name, 1).toUpperCase() || 'D'
                ));
            }
            return wrap;
        }

        function getInitData() {
            try {
                if (typeof rootRef.getTelegramInitData === 'function') {
                    return String(rootRef.getTelegramInitData() || '');
                }
            } catch (_) {}
            try {
                const app = (rootRef.NEVO_TELEGRAM && rootRef.NEVO_TELEGRAM.webApp)
                    || (rootRef.Telegram && rootRef.Telegram.WebApp)
                    || null;
                return String(app && app.initData || '');
            } catch (_) {
                return '';
            }
        }

        function paintSubscriptionButton(button) {
            if (!button) return;
            const loaded = Boolean(state.subscription.loaded);
            const subscribed = loaded && Boolean(state.subscription.subscribed);
            const pending = Boolean(state.subscription.pending);

            button.replaceChildren();
            if (pending) {
                button.appendChild(node('span', '', 'Сохраняем…'));
            } else if (!loaded) {
                button.appendChild(node('span', '', 'Подписка'));
            } else if (subscribed) {
                button.append(icon('check'), node('span', '', 'Вы подписаны'));
            } else {
                button.append(icon('plus'), node('span', '', 'Подписаться'));
            }

            button.disabled = pending || !loaded;
            button.setAttribute('aria-busy', String(pending));
            button.setAttribute('aria-pressed', String(subscribed));
            button.setAttribute(
                'aria-label',
                !loaded
                    ? 'Статус подписки загружается'
                    : (subscribed ? 'Отписаться от магазина' : 'Подписаться на магазин')
            );
            if (button.classList && typeof button.classList.toggle === 'function') {
                button.classList.toggle('is-subscribed', subscribed);
                button.classList.toggle('is-pending', pending);
                button.classList.toggle('is-unknown', !loaded && !pending);
            }
            renderIcons();
        }

        function syncSubscriptionButton() {
            paintSubscriptionButton(findInPage('.dz-storefront-v2-subscribe'));
        }

        async function refreshSubscription() {
            const shop = normalizeShop(state.shop);
            const initData = getInitData();
            if (!shop.id || !initData || typeof rootRef.apiJson !== 'function') {
                state.subscription.loaded = false;
                syncSubscriptionButton();
                return false;
            }
            try {
                const result = await rootRef.apiJson('/shop-subscriptions/status', {
                    method: 'POST',
                    json: { init_data: initData, seller_id: String(shop.id) }
                });
                if (!result || !result.ok) {
                    const status = result && result.response ? result.response.status : 0;
                    throw new Error(result && result.data && result.data.error || 'Subscription status failed: ' + status);
                }
                state.subscription.loaded = true;
                state.subscription.subscribed = Boolean(result.data && result.data.subscribed);
                syncSubscriptionButton();
                return state.subscription.subscribed;
            } catch (error) {
                state.subscription.loaded = false;
                syncSubscriptionButton();
                return false;
            }
        }

        async function toggleSubscription() {
            if (state.subscription.pending) return state.subscription.subscribed;
            const shop = normalizeShop(state.shop);
            const initData = getInitData();
            if (!shop.id || !initData || typeof rootRef.apiJson !== 'function') {
                if (typeof rootRef.showToast === 'function') {
                    rootRef.showToast('Подписка доступна внутри Telegram');
                }
                return state.subscription.subscribed;
            }
            const previous = Boolean(state.subscription.subscribed);
            const desired = !previous;
            state.subscription.pending = true;
            state.subscription.subscribed = desired;
            syncSubscriptionButton();
            try {
                const result = await rootRef.apiJson('/shop-subscriptions/set', {
                    method: 'POST',
                    json: {
                        init_data: initData,
                        seller_id: String(shop.id),
                        subscribed: desired
                    }
                });
                if (!result || !result.ok) {
                    const status = result && result.response ? result.response.status : 0;
                    throw new Error(result && result.data && result.data.error || 'Subscription update failed: ' + status);
                }
                state.subscription.loaded = true;
                state.subscription.subscribed = Boolean(result.data && result.data.subscribed);
                return state.subscription.subscribed;
            } catch (error) {
                state.subscription.subscribed = previous;
                if (typeof rootRef.showToast === 'function') {
                    rootRef.showToast('Не удалось обновить подписку');
                }
                return previous;
            } finally {
                state.subscription.pending = false;
                syncSubscriptionButton();
            }
        }

        function identity(model) {
            const header = node('header', 'dz-storefront-v2-identity');
            header.appendChild(storeLogo(model.shop));
            const copy = node('div', 'dz-storefront-v2-identity-copy');
            const title = node('h1', 'dz-storefront-v2-title', model.shop.name);
            title.id = 'dzStorefrontTitle';
            copy.appendChild(title);
            if (model.shop.showRating) {
                copy.appendChild(node(
                    'span',
                    'dz-storefront-v2-rating',
                    '★ ' + model.shop.rating.toFixed(1) + ' · ' +
                    plural(model.shop.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])
                ));
            }
            if (model.shop.description) {
                copy.appendChild(node('p', 'dz-storefront-v2-description', model.shop.description));
            }

            const subscribe = node('button', 'dz-storefront-v2-subscribe');
            subscribe.type = 'button';
            subscribe.dataset.role = 'subscribe';
            paintSubscriptionButton(subscribe);
            subscribe.addEventListener('click', function () {
                toggleSubscription().catch(function () {});
            });
            copy.appendChild(subscribe);
            header.appendChild(copy);

            const actions = node('div', 'dz-storefront-v2-actions');
            const share = node('button', 'dz-storefront-v2-more dz-storefront-v2-share');
            share.type = 'button';
            share.dataset.role = 'share';
            share.setAttribute('aria-label', 'Поделиться магазином');
            share.appendChild(icon('share-2'));
            share.addEventListener('click', function () {
                const shop = normalizeShop(state.shop);
                if (typeof rootRef.shareShop === 'function') rootRef.shareShop();
                else if (shop.slug && typeof rootRef.shareShopBySlug === 'function') rootRef.shareShopBySlug(shop.slug);
            });
            actions.appendChild(share);
            header.appendChild(actions);
            return header;
        }

        function categoryButton(category, label, active) {
            const chip = node(
                'button',
                'dz-storefront-v2-category-chip' + (active ? ' is-active' : ''),
                label
            );
            chip.type = 'button';
            chip.dataset.category = category;
            chip.setAttribute('aria-pressed', String(active));
            chip.addEventListener('click', function () { setCategory(category); });
            return chip;
        }

        function categoryRail(model) {
            const rail = node('nav', 'dz-storefront-v2-category-rail');
            rail.setAttribute('aria-label', 'Категории магазина');
            rail.appendChild(categoryButton('all', 'Все', model.state.category === 'all'));
            model.categories.forEach(function (category) {
                rail.appendChild(categoryButton(
                    category.key,
                    category.label,
                    model.state.category === category.key
                ));
            });
            return rail;
        }

        function filterBadge(button) {
            const count = getActiveFilterCount();
            let badge = button && typeof button.querySelector === 'function'
                ? button.querySelector('.dz-storefront-v2-filter-count')
                : null;
            if (!count) {
                if (badge && typeof badge.remove === 'function') badge.remove();
                if (button) button.setAttribute('aria-label', 'Открыть фильтры');
                return;
            }
            if (!badge) {
                badge = node('span', 'dz-plp-action-count dz-storefront-v2-filter-count');
                button.appendChild(badge);
            }
            badge.textContent = String(count);
            badge.setAttribute('aria-label', count + ' активных');
            button.setAttribute('aria-label', 'Открыть фильтры, активно: ' + count);
        }

        function closeForeignPlpSheets() {
            ['dzPlpFilterOverlay', 'dzPlpSortOverlay'].forEach(function (id) {
                const overlay = rootRef.document && rootRef.document.getElementById(id);
                if (!overlay) return;
                if (overlay.classList) overlay.classList.remove('is-open');
                overlay.setAttribute('aria-hidden', 'true');
            });
        }

        function claimControlEvent(event) {
            if (!event) return;
            if (typeof event.preventDefault === 'function') event.preventDefault();
            if (typeof event.stopPropagation === 'function') event.stopPropagation();
            if (typeof event.stopImmediatePropagation === 'function') event.stopImmediatePropagation();
        }

        function browseControls(model) {
            const block = node('div', 'dz-storefront-v2-browse');
            const searchWrap = node('label', 'dz-storefront-v2-search');
            searchWrap.appendChild(icon('search'));
            const input = node('input', 'dz-storefront-v2-search-input');
            input.type = 'search';
            input.value = cleanText(model.state.query, 200);
            input.placeholder = 'Поиск в магазине';
            input.setAttribute('aria-label', 'Поиск товаров в магазине');
            input.addEventListener('input', function (event) {
                setQuery(event && event.target ? event.target.value : input.value);
            });
            searchWrap.appendChild(input);
            block.appendChild(searchWrap);
            return block;
        }

        function storefrontFilterButton() {
            const filter = node('button', 'dz-plp-action dz-storefront-v2-filter');
            filter.type = 'button';
            filter.setAttribute('aria-label', 'Открыть фильтры');
            filter.append(icon('sliders-horizontal'), node('span', 'dz-storefront-v2-filter-label', 'Фильтры'));
            filter.addEventListener('click', function (event) {
                claimControlEvent(event);
                closeForeignPlpSheets();
                openFilterSheet();
            });
            filterBadge(filter);
            return filter;
        }

        function resultsToolbar(model) {
            const toolbar = node('div', 'dz-storefront-v2-results-toolbar');
            toolbar.appendChild(node(
                'span',
                'dz-storefront-v2-result-count',
                plural(model.productCount, ['товар', 'товара', 'товаров'])
            ));

            const sortLabel = SORT_SHORT_LABELS[model.state.sortBy] || SORT_SHORT_LABELS.newest;
            const controlsApi = rootRef.DZ_PRODUCT_LIST_CONTROLS || null;
            if (controlsApi && typeof controlsApi.createActions === 'function') {
                toolbar.appendChild(controlsApi.createActions({
                    className: 'dz-storefront-v2-result-controls',
                    filterClass: 'dz-storefront-v2-filter',
                    sortClass: 'dz-storefront-v2-sort',
                    filterCount: getActiveFilterCount(),
                    sortLabel: sortLabel,
                    onFilter: function (event) {
                        claimControlEvent(event);
                        closeForeignPlpSheets();
                        openFilterSheet();
                    },
                    onSort: function (event) {
                        claimControlEvent(event);
                        closeForeignPlpSheets();
                        openSortSheet();
                    }
                }));
                return toolbar;
            }

            const controls = node('div', 'dz-plp-actions dz-storefront-v2-result-controls');
            controls.appendChild(storefrontFilterButton());
            const sort = node('button', 'dz-plp-action dz-storefront-v2-sort');
            sort.type = 'button';
            sort.setAttribute('aria-label', 'Открыть сортировку');
            sort.append(icon('arrow-down-up'), node('span', 'dz-storefront-v2-sort-label', 'Сортировка · ' + sortLabel));
            sort.addEventListener('click', function (event) {
                claimControlEvent(event);
                closeForeignPlpSheets();
                openSortSheet();
            });
            controls.appendChild(sort);
            toolbar.appendChild(controls);
            return toolbar;
        }

        function productBrand(product) {
            const brand = cleanText(product && product.brand, 80);
            if (!brand) return '';
            const key = brand.toLocaleLowerCase('ru-RU').replace(/[\s_-]+/g, ' ').trim();
            if (['no brand', 'nobrand', 'без бренда', 'none', 'null', 'n/a'].includes(key)) return '';
            const shopName = cleanText(normalizeShop(state.shop).name, 80)
                .toLocaleLowerCase('ru-RU')
                .replace(/[\s_-]+/g, ' ')
                .trim();
            if (shopName && key === shopName) return '';
            return brand;
        }

        function productCardModel(product) {
            if (
                rootRef.DZ_HOME_V2 &&
                typeof rootRef.DZ_HOME_V2.getProductCardModel === 'function'
            ) {
                return Object.assign({}, rootRef.DZ_HOME_V2.getProductCardModel(product), {
                    brand: productBrand(product)
                });
            }
            const discount = calculateDiscountPercent(product);
            const rating = Number(product && product._avgStars || 0);
            const reviewsCount = Math.max(0, Math.trunc(Number(product && product._reviewCount) || 0));
            return {
                brand: productBrand(product),
                title: cleanText(product && product.name, 100) || 'Товар',
                price: Number(product && product.price) || 0,
                previousPrice: discount ? Number(product && product.previous_price) : null,
                discount: discount,
                rating: Number.isFinite(rating) ? rating : 0,
                reviewsCount: reviewsCount,
                showRating: Number.isFinite(rating) && rating > 0 && reviewsCount > 0
            };
        }

        function productCard(product) {
            if (rootRef.DZ_PRODUCT_CARD && typeof rootRef.DZ_PRODUCT_CARD.create === 'function') {
                return rootRef.DZ_PRODUCT_CARD.create(product, {
                    className: 'dz-storefront-v2-product-card',
                    shopName: normalizeShop(state.shop).name,
                    isFavorite: function (item) {
                        try {
                            return typeof rootRef.isFavorite === 'function' && rootRef.isFavorite(item.id);
                        } catch (_) { return false; }
                    },
                    onFavorite: function (event, item) {
                        if (typeof rootRef.onFavClick === 'function') rootRef.onFavClick(event, item.id);
                        else if (typeof rootRef.toggleFavorite === 'function') rootRef.toggleFavorite(item.id);
                    },
                    onOpen: function (item) {
                        if (typeof rootRef.openProductDirect === 'function') rootRef.openProductDirect(item.id);
                    }
                });
            }
            const model = productCardModel(product);
            const card = node('article', 'dz-home-product-card dz-storefront-v2-product-card');
            card.tabIndex = 0;
            card.setAttribute('role', 'button');
            const media = node('div', 'dz-home-product-media dz-storefront-v2-product-media');
            const imageUrl = productImage(product);
            if (imageUrl) {
                const image = node('img');
                image.src = imageUrl;
                image.alt = '';
                image.loading = 'lazy';
                media.appendChild(image);
            } else {
                media.appendChild(icon('shopping-bag'));
            }

            const favorite = (() => {
                try {
                    return typeof rootRef.isFavorite === 'function' && rootRef.isFavorite(product.id);
                } catch (_) {
                    return false;
                }
            })();
            const fav = node(
                'button',
                'dz-home-product-favorite home-favorite-btn dz-storefront-v2-favorite' +
                (favorite ? ' is-active active' : '')
            );
            fav.type = 'button';
            fav.dataset.id = String(product && product.id || '');
            fav.setAttribute('aria-label', favorite ? 'Удалить из избранного' : 'Добавить в избранное');
            fav.setAttribute('aria-pressed', String(favorite));
            fav.appendChild(icon('heart'));
            fav.addEventListener('click', function (event) {
                if (event && typeof event.stopPropagation === 'function') event.stopPropagation();
                if (typeof rootRef.onFavClick === 'function') rootRef.onFavClick(event, product.id);
                else if (typeof rootRef.toggleFavorite === 'function') rootRef.toggleFavorite(product.id);
            });
            media.appendChild(fav);
            card.appendChild(media);
            if (model.brand) {
                card.appendChild(node('span', 'dz-storefront-v2-product-brand', model.brand));
            }
            card.appendChild(node(
                'strong',
                'dz-home-product-name dz-storefront-v2-product-name',
                model.title
            ));
            const priceRow = node('div', 'dz-home-product-price-row');
            priceRow.appendChild(node('strong', 'dz-home-product-price', formatMoney(model.price)));
            card.appendChild(priceRow);
            const meta = node(
                'div',
                'dz-home-product-price-meta dz-storefront-v2-price-meta' + (model.discount ? '' : ' is-empty')
            );
            if (model.discount) {
                meta.appendChild(node('span', 'dz-home-product-old-price', formatMoney(model.previousPrice)));
                meta.appendChild(node('span', 'dz-home-product-price-discount', '−' + model.discount + '%'));
            } else {
                meta.setAttribute('aria-hidden', 'true');
            }
            card.appendChild(meta);

            const rating = node(
                'span',
                'dz-home-product-rating dz-storefront-v2-product-rating' + (model.showRating ? '' : ' is-empty')
            );
            if (model.showRating) {
                rating.appendChild(icon('star'));
                rating.appendChild(node('strong', '', Number(model.rating).toFixed(1)));
                rating.appendChild(node(
                    'small',
                    '',
                    plural(model.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])
                ));
            } else {
                rating.setAttribute('aria-hidden', 'true');
            }
            card.appendChild(rating);
            const open = function () {
                if (typeof rootRef.openProductDirect === 'function') rootRef.openProductDirect(product.id);
            };
            card.addEventListener('click', open);
            card.addEventListener('keydown', function (event) {
                if (event && (event.key === 'Enter' || event.key === ' ')) {
                    if (typeof event.preventDefault === 'function') event.preventDefault();
                    open();
                }
            });
            return card;
        }

        function promoBlock(model) {
            if (!model.promo || model.products.length < 4) return null;
            const promo = node('button', 'dz-storefront-v2-promo');
            promo.type = 'button';
            promo.dataset.role = 'discount-promo';
            promo.appendChild(node('span', 'dz-storefront-v2-promo-kicker', 'Предложения магазина'));
            promo.appendChild(node('strong', '', model.promo.title));
            promo.appendChild(node('span', '', 'Показать товары со скидкой'));
            promo.appendChild(icon('arrow-right'));
            promo.addEventListener('click', showDiscounts);
            return promo;
        }

        function productFlow(model) {
            const flow = node('div', 'dz-storefront-v2-product-flow');
            if (model.products.length === 1) flow.classList.add('is-single');
            if (!model.eligibleProductCount) {
                const empty = node('div', 'dz-storefront-v2-empty');
                empty.appendChild(node('strong', '', 'Пока нет товаров'));
                empty.appendChild(node(
                    'span',
                    '',
                    'У этого магазина сейчас нет доступного ассортимента.'
                ));
                flow.appendChild(empty);
                return flow;
            }
            if (!model.products.length) {
                const empty = node('div', 'dz-storefront-v2-empty dz-storefront-v2-no-results');
                if (model.activeBuyerAudience && !model.audienceHasProducts) {
                    const audienceCopy = {
                        men: 'для мужчин',
                        women: 'для женщин',
                        kids: 'для детей'
                    }[model.activeBuyerAudience] || '';
                    empty.appendChild(node('strong', '', 'В этом магазине пока нет товаров ' + audienceCopy));
                    empty.appendChild(node('span', '', 'Можно посмотреть весь доступный ассортимент магазина.'));
                    const showAll = node('button', 'dz-storefront-v2-empty-action', 'Показать все товары магазина');
                    showAll.type = 'button';
                    showAll.addEventListener('click', function () { applyFilters({ audience: '' }); });
                    empty.appendChild(showAll);
                } else {
                    empty.appendChild(node('strong', '', 'Ничего не найдено'));
                    empty.appendChild(node('span', '', 'Измените поиск или фильтры.'));
                }
                flow.appendChild(empty);
                return flow;
            }
            const promo = promoBlock(model);
            model.products.forEach(function (product, index) {
                flow.appendChild(productCard(product));
                if (promo && index === 3) flow.appendChild(promo);
            });
            return flow;
        }

        function trustRow(iconName, title, value, role) {
            const row = node('button', 'dz-storefront-v2-trust-row');
            row.type = 'button';
            row.dataset.role = role;
            const glyph = node('span', 'dz-storefront-v2-trust-icon');
            glyph.appendChild(icon(iconName));
            const copy = node('span', 'dz-storefront-v2-trust-copy');
            copy.appendChild(node('strong', '', title));
            if (value) copy.appendChild(node('small', '', value));
            row.append(glyph, copy, icon('chevron-right'));
            return row;
        }

        function trustZone(model) {
            const trust = node('section', 'dz-storefront-v2-trust');
            if (model.shop.showRating) {
                trust.appendChild(trustRow(
                    'message-square',
                    'Отзывы',
                    plural(model.shop.reviewsCount, ['отзыв', 'отзыва', 'отзывов']),
                    'reviews'
                ));
            }
            if (model.shop.delivery) {
                trust.appendChild(trustRow('truck', 'Доставка', model.shop.delivery, 'delivery'));
            }
            if (model.shop.returns) {
                trust.appendChild(trustRow('rotate-ccw', 'Возврат и обмен', model.shop.returns, 'returns'));
            }
            if (model.shop.about) {
                trust.appendChild(trustRow('store', 'О магазине', model.shop.about, 'about'));
            }
            if (model.shop.contact) {
                trust.appendChild(trustRow(
                    'message-circle',
                    'Связаться с продавцом',
                    model.shop.contact,
                    'contact'
                ));
            }
            return trust;
        }

        function defaultFiltersForCategory(category) {
            const key = category === 'all' ? 'all' : normalizeCategory(category);
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            if (
                key !== 'all' &&
                plpApi &&
                typeof plpApi.createDefaultFilters === 'function'
            ) {
                return plpApi.createDefaultFilters(key);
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

        function recalculateModel() {
            state.lastModel = buildStorefrontModel(
                state.shop,
                state.products,
                state.view,
                rootRef.DZ_PLP_FILTERS || null
            );
            return state.lastModel;
        }

        function genericActiveFilterCount(filters) {
            const source = filters && typeof filters === 'object' ? filters : {};
            let count = 0;
            Object.keys(source).forEach(function (key) {
                if (key === 'presetLabel') return;
                const value = source[key];
                if (Array.isArray(value)) {
                    if (value.length) count += 1;
                    return;
                }
                if (typeof value === 'boolean') {
                    if (value) count += 1;
                    return;
                }
                if (value != null && String(value).trim()) count += 1;
            });
            return count;
        }

        function getActiveFilterCount() {
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            if (
                state.view.category !== 'all' &&
                plpApi &&
                typeof plpApi.countActiveFilters === 'function'
            ) {
                return plpApi.countActiveFilters({
                    category: state.view.category,
                    filters: state.view.filters || {}
                });
            }
            return genericActiveFilterCount(state.view.filters);
        }

        function genericActiveFilterEntries(filters) {
            const source = filters && typeof filters === 'object' ? filters : {};
            const entries = [];
            const audienceLabels = { men: 'Мужчинам', women: 'Женщинам', kids: 'Детям' };
            const priceLabels = {
                under_3000: 'До 3 000 ₽',
                '3000_5000': '3 000–5 000 ₽',
                '5000_10000': '5 000–10 000 ₽',
                '10000_25000': '10 000–25 000 ₽',
                '25000_plus': 'От 25 000 ₽'
            };
            if (source.audience) entries.push({ key: 'audience', label: audienceLabels[source.audience] || source.audience });
            if (Array.isArray(source.brands) && source.brands.length) {
                entries.push({ key: 'brands', label: 'Бренд: ' + source.brands.join(', ') });
            }
            if (source.priceBand) entries.push({ key: 'priceBand', label: priceLabels[source.priceBand] || source.priceBand });
            if (source.pickupCity) entries.push({ key: 'pickupCity', label: source.pickupCity });
            if (source.onlyDiscount) entries.push({ key: 'onlyDiscount', label: 'Со скидкой' });
            if (source.inStock) entries.push({ key: 'inStock', label: 'В наличии' });
            return entries;
        }

        function getActiveFilterEntries() {
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            if (
                state.view.category !== 'all' &&
                plpApi &&
                typeof plpApi.getActiveFilterEntries === 'function'
            ) {
                return plpApi.getActiveFilterEntries({
                    category: state.view.category,
                    filters: state.view.filters || {}
                });
            }
            return genericActiveFilterEntries(state.view.filters);
        }

        function removeActiveFilter(key) {
            const next = Object.assign({}, state.view.filters || {});
            if (key === 'preset') {
                next.presetKey = '';
                next.presetLabel = '';
            } else if (['sizes', 'colors', 'brands'].includes(key)) {
                next[key] = [];
            } else if (['onlyDiscount', 'inStock', 'halalOnly'].includes(key)) {
                next[key] = false;
            } else {
                next[key] = '';
            }
            state.view.filters = next;
            refreshMerchandise();
            return getState();
        }

        function activeFiltersRail() {
            const entries = getActiveFilterEntries();
            const controlsApi = rootRef.DZ_PRODUCT_LIST_CONTROLS || null;
            if (controlsApi && typeof controlsApi.createChips === 'function') {
                return controlsApi.createChips({
                    entries: entries,
                    className: 'dz-storefront-v2-active-filters',
                    chipClass: 'dz-storefront-v2-active-filter',
                    resetClass: 'dz-storefront-v2-active-filter dz-storefront-v2-active-filter-reset',
                    onRemove: removeActiveFilter,
                    onReset: resetFilters
                });
            }

            const rail = node('div', 'dz-plp-active-chips dz-storefront-v2-active-filters');
            rail.hidden = entries.length === 0;
            if (!entries.length) return rail;
            rail.setAttribute('aria-label', 'Активные фильтры');
            entries.forEach(function (entry) {
                const chip = node('button', 'dz-plp-chip dz-storefront-v2-active-filter');
                chip.type = 'button';
                chip.setAttribute('aria-label', 'Убрать фильтр ' + entry.label);
                chip.append(node('span', '', entry.label), node('strong', 'dz-storefront-v2-active-filter-remove', '×'));
                chip.addEventListener('click', function () { removeActiveFilter(entry.key); });
                rail.appendChild(chip);
            });
            if (entries.length > 1) {
                const reset = node('button', 'dz-plp-chip dz-storefront-v2-active-filter dz-storefront-v2-active-filter-reset', 'Сбросить все');
                reset.type = 'button';
                reset.addEventListener('click', resetFilters);
                rail.appendChild(reset);
            }
            return rail;
        }

        function replaceActiveFilters(page) {
            if (!page || typeof page.querySelector !== 'function') return;
            const current = page.querySelector('.dz-storefront-v2-active-filters');
            const next = activeFiltersRail();
            if (current && typeof current.replaceWith === 'function') current.replaceWith(next);
        }

        function replaceResultsToolbar(page, model) {
            if (!page || typeof page.querySelector !== 'function') return;
            const current = page.querySelector('.dz-storefront-v2-results-toolbar');
            const next = resultsToolbar(model);
            if (!current) return;
            if (typeof current.replaceWith === 'function') {
                current.replaceWith(next);
                return;
            }
            if (current.parentNode && typeof current.parentNode.replaceChild === 'function') {
                current.parentNode.replaceChild(next, current);
            }
        }

        function replaceFlow(target, model) {
            if (!target || typeof target.replaceChildren !== 'function') return;
            const next = productFlow(model);
            target.replaceChildren.apply(target, Array.from(next.children || []));
        }

        function refreshMerchandise() {
            const model = recalculateModel();
            const page = ensurePage();
            if (page && typeof page.querySelectorAll === 'function') {
                Array.from(page.querySelectorAll('.dz-storefront-v2-category-chip') || [])
                    .forEach(function (chip) {
                        const active = String(chip.dataset && chip.dataset.category || '') === model.state.category;
                        if (chip.classList && typeof chip.classList.toggle === 'function') {
                            chip.classList.toggle('is-active', active);
                        }
                        if (typeof chip.setAttribute === 'function') {
                            chip.setAttribute('aria-pressed', String(active));
                        }
                    });
            }
            if (page && typeof page.querySelector === 'function') {
                replaceResultsToolbar(page, model);
                const filter = page.querySelector('.dz-storefront-v2-filter');
                if (filter) filterBadge(filter);
                replaceActiveFilters(page);
                replaceFlow(page.querySelector('.dz-storefront-v2-product-flow'), model);
            }
            renderIcons();
            return model;
        }
        function refreshData(shop, products) {
            resetSubscriptionForShop(state.shop, shop);
            state.shop = shop && typeof shop === 'object' ? shop : state.shop;
            state.products = Array.isArray(products) ? products.slice() : [];
            const model = recalculateModel();
            const page = ensurePage();

            if (page && typeof page.querySelector === 'function') {
                const rail = page.querySelector('.dz-storefront-v2-category-rail');
                const nextRail = categoryRail(model);
                if (rail && typeof rail.replaceWith === 'function') {
                    rail.replaceWith(nextRail);
                } else if (rail && rail.parentNode && typeof rail.parentNode.replaceChild === 'function') {
                    rail.parentNode.replaceChild(nextRail, rail);
                }

                replaceResultsToolbar(page, model);
                const filter = page.querySelector('.dz-storefront-v2-filter');
                if (filter) filterBadge(filter);
                replaceActiveFilters(page);
                replaceFlow(page.querySelector('.dz-storefront-v2-product-flow'), model);
                page.dataset.refreshSource = 'network';
            }

            renderIcons();
            return getState();
        }


        function setCategory(value) {
            const requested = String(value || '').trim().toLowerCase();
            const category = requested === 'all' ? 'all' : normalizeCategory(requested);
            if (!category) return getState();
            if (state.view.category !== category) {
                const audience = String(state.view.filters && state.view.filters.audience || '').trim();
                state.view.category = category;
                state.view.filters = defaultFiltersForCategory(category);
                if (audience) state.view.filters.audience = audience;
            }
            refreshMerchandise();
            return getState();
        }

        function setQuery(value) {
            state.view.query = cleanText(value, 200);
            refreshMerchandise();
            return getState();
        }

        function setSort(value) {
            state.view.sortBy = SORT_VALUES.has(String(value || '')) ? String(value) : 'newest';
            refreshMerchandise();
            return getState();
        }

        function applyFilters(patch) {
            state.view.filters = Object.assign(
                {},
                state.view.filters || {},
                patch && typeof patch === 'object' ? patch : {}
            );
            refreshMerchandise();
            return getState();
        }

        function resetFilters() {
            state.view.filters = defaultFiltersForCategory(state.view.category);
            refreshMerchandise();
            return getState();
        }

        function showDiscounts() {
            return applyFilters({ onlyDiscount: true });
        }

        function applyDiscountPromo() {
            return showDiscounts();
        }

        function resetBrowse() {
            state.view = {
                category: 'all',
                query: '',
                sortBy: 'newest',
                filters: defaultFiltersForCategory('all')
            };
            refreshMerchandise();
            return getState();
        }

        function clone(value) {
            return JSON.parse(JSON.stringify(value || {}));
        }

        function closeSheet() {
            if (!state.activeSheet) return;
            const overlay = state.activeSheet;
            state.activeSheet = null;
            if (overlay && typeof overlay.remove === 'function') {
                overlay.remove();
                return;
            }
            if (overlay && overlay.parentNode && Array.isArray(overlay.parentNode.children)) {
                const index = overlay.parentNode.children.indexOf(overlay);
                if (index >= 0) overlay.parentNode.children.splice(index, 1);
                overlay.parentNode = null;
            }
        }

        function createSheet(title) {
            closeSheet();
            const overlay = node('div', 'dz-storefront-v2-sheet-overlay dz-storefront-v2-sheet-backdrop');
            const sheet = node('section', 'dz-storefront-v2-sheet');
            sheet.setAttribute('role', 'dialog');
            sheet.setAttribute('aria-modal', 'true');
            const handle = node('span', 'dz-storefront-v2-sheet-handle');
            handle.setAttribute('aria-hidden', 'true');
            const header = node('header', 'dz-storefront-v2-sheet-header');
            header.appendChild(node('h2', '', title));
            const close = node('button', 'dz-storefront-v2-sheet-close');
            close.type = 'button';
            close.setAttribute('aria-label', 'Закрыть');
            close.appendChild(icon('x'));
            close.addEventListener('click', closeSheet);
            header.appendChild(close);
            const body = node('div', 'dz-storefront-v2-sheet-body');
            const footer = node('footer', 'dz-storefront-v2-sheet-footer dz-storefront-v2-sheet-actions');
            sheet.append(handle, header, body, footer);
            overlay.appendChild(sheet);
            overlay.addEventListener('click', function (event) {
                if (event && event.target === overlay) closeSheet();
            });
            if (rootRef.document.body) rootRef.document.body.appendChild(overlay);
            state.activeSheet = overlay;
            return { backdrop: overlay, sheet: sheet, body: body, footer: footer };
        }

        function getSortOptions() {
            return ['newest', 'price_asc', 'price_desc', 'rating', 'discount'].map(function (value) {
                return { value: value, label: SORT_LABELS[value] };
            });
        }

        function openSortSheet() {
            closeForeignPlpSheets();
            const parts = createSheet('Сортировка');
            parts.backdrop.id = 'dzStorefrontSortOverlay';
            getSortOptions().forEach(function (option) {
                const selected = state.view.sortBy === option.value;
                const button = node(
                    'button',
                    'dz-storefront-v2-sheet-option' + (selected ? ' is-active' : ''),
                    option.label
                );
                button.type = 'button';
                button.dataset.sort = option.value;
                button.setAttribute('aria-pressed', String(selected));
                button.addEventListener('click', function () {
                    setSort(option.value);
                    closeSheet();
                });
                parts.body.appendChild(button);
            });
            renderIcons();
            return true;
        }

        function uniqueStrings(values) {
            const seen = new Set();
            const result = [];
            (Array.isArray(values) ? values : []).forEach(function (value) {
                const text = cleanText(value, 100);
                const key = text.toLocaleLowerCase('ru-RU');
                if (!text || seen.has(key)) return;
                seen.add(key);
                result.push(text);
            });
            return result;
        }

        function categoryItems(category) {
            const source = state.products.filter(isEligibleProduct);
            if (category === 'all') return source;
            return source.filter(function (product) {
                return normalizeCategory(product && product.category) === category;
            });
        }

        function filterDefinition(category) {
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            const items = categoryItems(category);
            if (category === 'all') {
                return {
                    fields: SHARED_FILTER_FIELDS.slice(),
                    facets: {
                        audience: uniqueStrings(items.map(productAudience)).sort().map(function (value) {
                            return { value: value, label: value };
                        }),
                        brands: uniqueStrings(items.map(function (product) { return product && product.brand; })),
                        priceBands: plpApi && Array.isArray(plpApi.PRICE_BANDS)
                            ? plpApi.PRICE_BANDS.map(function (band) {
                                return { value: band.key, label: band.label };
                            })
                            : [],
                        pickupCities: uniqueStrings(items.map(function (product) {
                            return product && product.pickup_city;
                        }))
                    }
                };
            }
            const schema = plpApi && typeof plpApi.getCategorySchema === 'function'
                ? plpApi.getCategorySchema(category)
                : { fields: ['brands', 'priceBand', 'onlyDiscount', 'inStock'] };
            const facets = plpApi && typeof plpApi.getFacetOptions === 'function'
                ? plpApi.getFacetOptions(category, state.products)
                : {};
            facets.pickupCities = uniqueStrings(items.map(function (product) {
                return product && product.pickup_city;
            }));
            facets.subcategories = uniqueStrings(items.map(function (product) {
                return product && product.subcategory;
            }));
            return {
                fields: Array.isArray(schema.fields) ? schema.fields.slice() : [],
                facets: facets
            };
        }

        function optionListForField(field, facets) {
            function objects(values) {
                return (Array.isArray(values) ? values : []).map(function (value) {
                    return value && typeof value === 'object'
                        ? {
                            value: String(value.value || ''),
                            label: String(value.label || value.value || '')
                        }
                        : { value: String(value || ''), label: String(value || '') };
                }).filter(function (item) { return item.value; });
            }
            if (field === 'subcategory') return objects(facets.subcategories);
            if (field === 'audience') return objects(facets.audience);
            if (field === 'sizes') return objects(facets.sizes);
            if (field === 'colors') return objects(facets.colors);
            if (field === 'brands') return objects(facets.brands);
            if (field === 'priceBand') return objects(facets.priceBands);
            if (field === 'season') return objects(facets.seasons);
            if (field === 'fit') return objects(facets.fits);
            if (field === 'concentration') return objects(facets.concentrations);
            if (field === 'pickupCity') return objects(facets.pickupCities);
            return [];
        }

        function filterTitle(field) {
            return {
                subcategory: 'Категория',
                audience: 'Для кого',
                sizes: 'Размер',
                colors: 'Цвет',
                brands: 'Бренд',
                priceBand: 'Цена',
                season: 'Сезон',
                fit: 'Посадка',
                concentration: 'Концентрация',
                pickupCity: 'Самовывоз',
                halalOnly: 'Халяль',
                onlyDiscount: 'Со скидкой',
                inStock: 'В наличии'
            }[field] || field;
        }

        function isMultiFilter(field) {
            return ['sizes', 'colors', 'brands'].includes(field);
        }

        function isBooleanFilter(field) {
            return ['halalOnly', 'onlyDiscount', 'inStock'].includes(field);
        }

        function getFilterDescriptor() {
            const category = state.view.category || 'all';
            const definition = filterDefinition(category);
            return {
                source: category === 'all' ? 'storefront-shared' : 'canonical-plp',
                category: category,
                fields: definition.fields.slice(),
                groups: definition.fields.map(function (field) {
                    return {
                        key: field,
                        label: filterTitle(field),
                        options: optionListForField(field, definition.facets || {})
                    };
                })
            };
        }

        function draftCount(draft) {
            const view = Object.assign({}, state.view, { filters: clone(draft) });
            return buildStorefrontModel(
                state.shop,
                state.products,
                view,
                rootRef.DZ_PLP_FILTERS || null
            ).productCount;
        }

        function showProductsLabel(count) {
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            if (plpApi && typeof plpApi.formatShowProductsLabel === 'function') {
                return plpApi.formatShowProductsLabel(count);
            }
            return 'Показать ' + plural(count, ['товар', 'товара', 'товаров']);
        }

        function openFilterSheet() {
            closeForeignPlpSheets();
            const category = state.view.category || 'all';
            const definition = filterDefinition(category);
            let draft = Object.assign(defaultFiltersForCategory(category), clone(state.view.filters));
            const parts = createSheet('Фильтры');
            parts.backdrop.id = 'dzStorefrontFilterOverlay';

            const reset = node('button', 'dz-storefront-v2-sheet-reset', 'Сбросить');
            reset.type = 'button';
            reset.dataset.action = 'reset-filters';
            const apply = node('button', 'dz-storefront-v2-sheet-apply');
            apply.type = 'button';
            apply.dataset.action = 'apply-filters';
            parts.footer.append(reset, apply);

            function syncOptions() {
                if (typeof parts.sheet.querySelectorAll === 'function') {
                    Array.from(parts.sheet.querySelectorAll('.dz-storefront-v2-filter-option') || [])
                        .forEach(function (button) {
                            const field = String(button.dataset && button.dataset.filterKey || '');
                            const value = String(button.dataset && button.dataset.filterValue || '');
                            let selected = false;
                            if (isBooleanFilter(field)) selected = Boolean(draft[field]);
                            else if (isMultiFilter(field)) {
                                selected = Array.isArray(draft[field]) && draft[field].includes(value);
                            } else {
                                selected = String(draft[field] || '') === value;
                            }
                            if (button.classList && typeof button.classList.toggle === 'function') {
                                button.classList.toggle('is-active', selected);
                            }
                            button.setAttribute('aria-pressed', String(selected));
                        });
                }
                apply.textContent = showProductsLabel(draftCount(draft));
            }

            definition.fields.forEach(function (field) {
                if (isBooleanFilter(field)) {
                    const button = node(
                        'button',
                        'dz-storefront-v2-sheet-option dz-storefront-v2-filter-option dz-storefront-v2-sheet-toggle',
                        filterTitle(field)
                    );
                    button.type = 'button';
                    button.dataset.filterKey = field;
                    button.dataset.filterValue = '1';
                    button.addEventListener('click', function () {
                        draft[field] = !Boolean(draft[field]);
                        syncOptions();
                    });
                    parts.body.appendChild(button);
                    return;
                }
                const options = optionListForField(field, definition.facets || {});
                if (!options.length) return;
                const group = node('section', 'dz-storefront-v2-sheet-group');
                group.dataset.filterGroup = field;
                group.appendChild(node('h3', '', filterTitle(field)));
                const choices = node('div', 'dz-storefront-v2-sheet-choices');
                options.forEach(function (option) {
                    const button = node(
                        'button',
                        'dz-storefront-v2-sheet-option dz-storefront-v2-filter-option',
                        option.label
                    );
                    button.type = 'button';
                    button.dataset.filterKey = field;
                    button.dataset.filterValue = option.value;
                    button.addEventListener('click', function () {
                        if (isMultiFilter(field)) {
                            const current = Array.isArray(draft[field]) ? draft[field].slice() : [];
                            const index = current.indexOf(option.value);
                            if (index >= 0) current.splice(index, 1);
                            else current.push(option.value);
                            draft[field] = current;
                        } else {
                            draft[field] = String(draft[field] || '') === option.value ? '' : option.value;
                        }
                        syncOptions();
                    });
                    choices.appendChild(button);
                });
                group.appendChild(choices);
                parts.body.appendChild(group);
            });

            reset.addEventListener('click', function () {
                draft = defaultFiltersForCategory(category);
                syncOptions();
            });
            apply.addEventListener('click', function () {
                state.view.filters = clone(draft);
                refreshMerchandise();
                closeSheet();
            });
            syncOptions();
            renderIcons();
            return true;
        }

        function openStoreActionsSheet() {
            const parts = createSheet('Магазин');
            parts.backdrop.id = 'dzStorefrontActionsOverlay';
            const share = node('button', 'dz-storefront-v2-sheet-option', 'Поделиться магазином');
            share.type = 'button';
            share.dataset.action = 'share-store';
            share.appendChild(icon('share-2'));
            share.addEventListener('click', function () {
                try {
                    if (typeof rootRef.shareShop === 'function') rootRef.shareShop();
                    else {
                        const shop = normalizeShop(state.shop);
                        if (shop.slug && typeof rootRef.shareShopBySlug === 'function') {
                            rootRef.shareShopBySlug(shop.slug);
                        }
                    }
                } finally {
                    closeSheet();
                }
            });
            parts.body.appendChild(share);
            renderIcons();
            return true;
        }

        function resetSubscriptionForShop(previousShop, nextShop) {
            const previousId = normalizeShop(previousShop).id;
            const nextId = normalizeShop(nextShop).id;
            if (previousId === nextId && previousId) return;
            state.subscription = { loaded: false, subscribed: false, pending: false };
        }

        function render(shop, products, viewState) {
            resetSubscriptionForShop(state.shop, shop);
            state.shop = shop && typeof shop === 'object' ? shop : {};
            state.products = Array.isArray(products) ? products.slice() : [];
            state.view = Object.assign(
                {
                    category: 'all',
                    query: '',
                    sortBy: 'newest',
                    filters: defaultFiltersForCategory('all')
                },
                viewState || {}
            );
            if (!state.view.filters || typeof state.view.filters !== 'object') {
                state.view.filters = defaultFiltersForCategory(state.view.category);
            }
            const model = buildStorefrontModel(
                state.shop,
                state.products,
                state.view,
                rootRef.DZ_PLP_FILTERS || null
            );
            state.lastModel = model;

            const page = ensurePage();
            page.replaceChildren();
            const shell = node('div', 'dz-storefront-v2-shell');
            shell.appendChild(identity(model));
            shell.appendChild(categoryRail(model));
            shell.appendChild(browseControls(model));
            shell.appendChild(resultsToolbar(model));
            shell.appendChild(activeFiltersRail());
            shell.appendChild(productFlow(model));
            const trust = trustZone(model);
            if (trust.children && trust.children.length) shell.appendChild(trust);
            page.appendChild(shell);
            page.hidden = false;
            page.style.display = 'block';
            page.setAttribute('aria-hidden', 'false');
            page.dataset.build = BUILD;
            renderIcons();
            return page;
        }

        function open(shop, products, viewState) {
            closeForeignPlpSheets();
            const page = render(shop, products, viewState);
            if (typeof rootRef.updatePage === 'function') rootRef.updatePage('storefrontPage');
            page.hidden = false;
            page.style.display = 'block';
            page.setAttribute('aria-hidden', 'false');
            refreshSubscription().catch(function () {});
            return page;
        }

        function hide() {
            closeSheet();
            const page = rootRef.document.getElementById('storefrontPage');
            if (!page) return;
            page.hidden = true;
            page.style.display = 'none';
            page.setAttribute('aria-hidden', 'true');
        }

        function install() {
            if (state.installed) return true;
            if (typeof rootRef.updatePage !== 'function') return false;
            state.originalUpdatePage = rootRef.updatePage;
            rootRef.updatePage = function (pageId) {
                const result = state.originalUpdatePage.apply(this, arguments);
                if (pageId === 'storefrontPage') {
                    const page = ensurePage();
                    page.hidden = false;
                    page.style.display = 'block';
                    page.setAttribute('aria-hidden', 'false');
                } else {
                    hide();
                }
                return result;
            };
            state.installed = true;
            if (rootRef.document.documentElement && rootRef.document.documentElement.dataset) {
                rootRef.document.documentElement.dataset.dzStorefrontV2 = BUILD;
            }
            return true;
        }

        function getState() {
            return {
                shop: state.shop,
                products: state.products.slice(),
                view: JSON.parse(JSON.stringify(state.view || {})),
                model: state.lastModel,
                subscription: Object.assign({}, state.subscription)
            };
        }

        return Object.freeze({
            install: install,
            ensurePage: ensurePage,
            render: render,
            open: open,
            refreshData: refreshData,
            hide: hide,
            setCategory: setCategory,
            setQuery: setQuery,
            setSort: setSort,
            applyFilters: applyFilters,
            resetFilters: resetFilters,
            showDiscounts: showDiscounts,
            applyDiscountPromo: applyDiscountPromo,
            resetBrowse: resetBrowse,
            getFilterDescriptor: getFilterDescriptor,
            getSortOptions: getSortOptions,
            openSortSheet: openSortSheet,
            openFilterSheet: openFilterSheet,
            openStoreActionsSheet: openStoreActionsSheet,
            closeSheet: closeSheet,
            refreshSubscription: refreshSubscription,
            toggleSubscription: toggleSubscription,
            getActiveFilterCount: getActiveFilterCount,
            getState: getState
        });
    }

    return Object.freeze({
        BUILD: BUILD,
        CATEGORY_ORDER: CATEGORY_ORDER,
        CATEGORY_LABELS: CATEGORY_LABELS,
        cleanText: cleanText,
        isEligibleProduct: isEligibleProduct,
        deriveStoreCategories: deriveStoreCategories,
        calculateDiscountPercent: calculateDiscountPercent,
        deriveDiscountPromo: deriveDiscountPromo,
        filterStoreProducts: filterStoreProducts,
        buildStorefrontModel: buildStorefrontModel,
        productAudience: productAudience,
        matchesAudience: matchesAudience,
        createController: createController
    });
});
