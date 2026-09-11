(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) {
        root.DZ_STOREFRONT_V2 = api;
        if (root.document) root.DZ_STOREFRONT_V2_CONTROLLER = api.createController(root);
    }
})(typeof window !== 'undefined' ? window : globalThis, function () {
    'use strict';

    const BUILD = 'UI18E.0';
    const CATEGORY_ORDER = Object.freeze(['clothes', 'shoes', 'beauty', 'accessories', 'perfume']);
    const CATEGORY_LABELS = Object.freeze({
        clothes: 'Одежда',
        shoes: 'Обувь',
        beauty: 'Косметика',
        accessories: 'Аксессуары',
        perfume: 'Парфюмерия'
    });
    const OUT_OF_STOCK = new Set(['out_of_stock', 'out_stock', 'sold_out', 'none']);
    const SORT_VALUES = new Set(['newest', 'price_asc', 'price_desc', 'discount']);
    const SORT_LABELS = Object.freeze({
        newest: 'Сначала новые',
        price_asc: 'Сначала дешевле',
        price_desc: 'Сначала дороже',
        discount: 'По скидке'
    });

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
                return total + (normalizeCategory(product && product.category) === key && isEligibleProduct(product) ? 1 : 0);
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
                return b.discount - a.discount || String(a.product.id || '').localeCompare(String(b.product.id || ''));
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
            if (sort === 'discount') return calculateDiscountPercent(b) - calculateDiscountPercent(a) || dateValue(b) - dateValue(a);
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
        const brands = Array.isArray(filters.brands) ? filters.brands.map(String) : [];
        if (brands.length) {
            result = result.filter(function (product) {
                return brands.includes(String(product && product.brand || '').trim());
            });
        }
        if (filters.priceBand) result = result.filter(function (product) { return priceMatchesBand(product && product.price, filters.priceBand); });
        if (filters.onlyDiscount) result = result.filter(function (product) { return calculateDiscountPercent(product) > 0; });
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
        const activeState = Object.assign({ category: 'all', query: '', sortBy: 'newest', filters: {} }, state || {});
        const visibleProducts = filterStoreProducts(source, activeState, plpApi || null);
        return {
            build: BUILD,
            shop: normalizeShop(shop),
            state: activeState,
            categories: deriveStoreCategories(source),
            products: visibleProducts,
            productCount: visibleProducts.length,
            eligibleProductCount: source.filter(isEligibleProduct).length,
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
            originalUpdatePage: null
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
                else if (rootRef.lucide && typeof rootRef.lucide.createIcons === 'function') rootRef.lucide.createIcons();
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
            if (bottomNav && bottomNav.parentNode && typeof bottomNav.parentNode.insertBefore === 'function') {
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
                wrap.appendChild(node('span', 'dz-storefront-v2-logo-fallback', cleanText(shop.name, 1).toUpperCase() || 'D'));
            }
            return wrap;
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
                    '★ ' + model.shop.rating.toFixed(1) + ' · ' + plural(model.shop.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])
                ));
            }
            if (model.shop.description) copy.appendChild(node('p', 'dz-storefront-v2-description', model.shop.description));
            header.appendChild(copy);
            const actions = node('div', 'dz-storefront-v2-actions');
            const subscribe = node('button', 'dz-storefront-v2-subscribe', 'Подписаться');
            subscribe.type = 'button';
            subscribe.dataset.role = 'subscribe';
            actions.appendChild(subscribe);
            const more = node('button', 'dz-storefront-v2-more');
            more.type = 'button';
            more.dataset.role = 'more';
            more.setAttribute('aria-label', 'Ещё действия');
            more.appendChild(icon('ellipsis'));
            actions.appendChild(more);
            header.appendChild(actions);
            return header;
        }

        function categoryRail(model) {
            const rail = node('nav', 'dz-storefront-v2-category-rail');
            rail.setAttribute('aria-label', 'Категории магазина');
            const all = node('button', 'dz-storefront-v2-category-chip' + (model.state.category === 'all' ? ' is-active' : ''), 'Все');
            all.type = 'button';
            all.dataset.category = 'all';
            all.setAttribute('aria-pressed', String(model.state.category === 'all'));
            rail.appendChild(all);
            model.categories.forEach(function (category) {
                const active = model.state.category === category.key;
                const chip = node('button', 'dz-storefront-v2-category-chip' + (active ? ' is-active' : ''), category.label);
                chip.type = 'button';
                chip.dataset.category = category.key;
                chip.setAttribute('aria-pressed', String(active));
                rail.appendChild(chip);
            });
            return rail;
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
            searchWrap.appendChild(input);
            const filter = node('button', 'dz-storefront-v2-filter');
            filter.type = 'button';
            filter.setAttribute('aria-label', 'Открыть фильтры');
            filter.appendChild(icon('sliders-horizontal'));
            block.append(searchWrap, filter);
            return block;
        }

        function resultsToolbar(model) {
            const toolbar = node('div', 'dz-storefront-v2-results-toolbar');
            toolbar.appendChild(node('span', 'dz-storefront-v2-result-count', plural(model.productCount, ['товар', 'товара', 'товаров'])));
            const sort = node('button', 'dz-storefront-v2-sort', SORT_LABELS[model.state.sortBy] || SORT_LABELS.newest);
            sort.type = 'button';
            sort.setAttribute('aria-label', 'Сортировка товаров');
            sort.appendChild(icon('chevron-down'));
            toolbar.appendChild(sort);
            return toolbar;
        }

        function productCardModel(product) {
            if (rootRef.DZ_HOME_V2 && typeof rootRef.DZ_HOME_V2.getProductCardModel === 'function') {
                return rootRef.DZ_HOME_V2.getProductCardModel(product);
            }
            const discount = calculateDiscountPercent(product);
            const rating = Number(product && product._avgStars || 0);
            const reviewsCount = Math.max(0, Math.trunc(Number(product && product._reviewCount) || 0));
            return {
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
                try { return typeof rootRef.isFavorite === 'function' && rootRef.isFavorite(product.id); }
                catch (_) { return false; }
            })();
            const fav = node('button', 'dz-home-product-favorite home-favorite-btn dz-storefront-v2-favorite' + (favorite ? ' is-active active' : ''));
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
            card.appendChild(node('strong', 'dz-home-product-name dz-storefront-v2-product-name', model.title));
            const priceRow = node('div', 'dz-home-product-price-row');
            priceRow.appendChild(node('strong', 'dz-home-product-price', formatMoney(model.price)));
            card.appendChild(priceRow);
            if (model.discount) {
                const meta = node('div', 'dz-home-product-price-meta');
                meta.appendChild(node('span', 'dz-home-product-old-price', formatMoney(model.previousPrice)));
                meta.appendChild(node('span', 'dz-home-product-price-discount', '−' + model.discount + '%'));
                card.appendChild(meta);
            }
            if (model.showRating) {
                const rating = node('span', 'dz-home-product-rating dz-storefront-v2-product-rating');
                rating.appendChild(icon('star'));
                rating.appendChild(node('strong', '', Number(model.rating).toFixed(1)));
                rating.appendChild(node('small', '', plural(model.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])));
                card.appendChild(rating);
            }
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
            return promo;
        }

        function productFlow(model) {
            const flow = node('div', 'dz-storefront-v2-product-flow');
            if (!model.eligibleProductCount) {
                const empty = node('div', 'dz-storefront-v2-empty');
                empty.appendChild(node('strong', '', 'Пока нет товаров'));
                empty.appendChild(node('span', '', 'У этого магазина сейчас нет доступного ассортимента.'));
                flow.appendChild(empty);
                return flow;
            }
            if (!model.products.length) {
                const empty = node('div', 'dz-storefront-v2-empty dz-storefront-v2-no-results');
                empty.appendChild(node('strong', '', 'Ничего не найдено'));
                empty.appendChild(node('span', '', 'Измените поиск или фильтры.'));
                flow.appendChild(empty);
                return flow;
            }
            const promo = promoBlock(model);
            model.products.forEach(function (product, index) {
                if (promo && index === 4) flow.appendChild(promo);
                flow.appendChild(productCard(product));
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
                trust.appendChild(trustRow('message-square', 'Отзывы', plural(model.shop.reviewsCount, ['отзыв', 'отзыва', 'отзывов']), 'reviews'));
            }
            if (model.shop.delivery) trust.appendChild(trustRow('truck', 'Доставка', model.shop.delivery, 'delivery'));
            if (model.shop.returns) trust.appendChild(trustRow('rotate-ccw', 'Возврат и обмен', model.shop.returns, 'returns'));
            if (model.shop.about) trust.appendChild(trustRow('store', 'О магазине', model.shop.about, 'about'));
            if (model.shop.contact) trust.appendChild(trustRow('message-circle', 'Связаться с продавцом', model.shop.contact, 'contact'));
            return trust;
        }

        function defaultFiltersForCategory(category) {
            const key = category === 'all' ? 'all' : normalizeCategory(category);
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            if (key !== 'all' && plpApi && typeof plpApi.createDefaultFilters === 'function') {
                return plpApi.createDefaultFilters(key);
            }
            return {};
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
            if (state.view.category !== 'all' && plpApi && typeof plpApi.countActiveFilters === 'function') {
                return plpApi.countActiveFilters({
                    category: state.view.category,
                    filters: state.view.filters || {}
                });
            }
            return genericActiveFilterCount(state.view.filters);
        }

        function setCategory(value) {
            const requested = String(value || '').trim().toLowerCase();
            const category = requested === 'all' ? 'all' : normalizeCategory(requested);
            if (!category) return getState();
            if (state.view.category !== category) {
                state.view.category = category;
                state.view.filters = defaultFiltersForCategory(category);
            }
            recalculateModel();
            return getState();
        }

        function setQuery(value) {
            state.view.query = cleanText(value, 200);
            recalculateModel();
            return getState();
        }

        function setSort(value) {
            const sortBy = SORT_VALUES.has(String(value || '')) ? String(value) : 'newest';
            state.view.sortBy = sortBy;
            recalculateModel();
            return getState();
        }

        function applyFilters(patch) {
            const next = patch && typeof patch === 'object' ? patch : {};
            state.view.filters = Object.assign({}, state.view.filters || {}, next);
            recalculateModel();
            return getState();
        }

        function resetFilters() {
            state.view.filters = defaultFiltersForCategory(state.view.category);
            recalculateModel();
            return getState();
        }

        function applyDiscountPromo() {
            return applyFilters({ onlyDiscount: true });
        }

        function render(shop, products, viewState) {
            state.shop = shop && typeof shop === 'object' ? shop : {};
            state.products = Array.isArray(products) ? products.slice() : [];
            state.view = Object.assign({ category: 'all', query: '', sortBy: 'newest', filters: {} }, viewState || {});
            const plpApi = rootRef.DZ_PLP_FILTERS || null;
            const model = buildStorefrontModel(state.shop, state.products, state.view, plpApi);
            state.lastModel = model;
            const page = ensurePage();
            page.replaceChildren();
            const shell = node('div', 'dz-storefront-v2-shell');
            shell.appendChild(identity(model));
            shell.appendChild(categoryRail(model));
            shell.appendChild(browseControls(model));
            shell.appendChild(resultsToolbar(model));
            shell.appendChild(productFlow(model));
            const trust = trustZone(model);
            if (trust.children && trust.children.length) shell.appendChild(trust);
            page.appendChild(shell);
            page.hidden = false;
            page.style.display = 'block';
            page.setAttribute('aria-hidden', 'false');
            page.dataset.build = BUILD;
            const legacyBanner = rootRef.document.getElementById('shopBanner');
            if (legacyBanner) legacyBanner.style.display = 'none';
            renderIcons();
            return page;
        }

        function open(shop, products, viewState) {
            const page = render(shop, products, viewState);
            if (typeof rootRef.updatePage === 'function') rootRef.updatePage('storefrontPage');
            page.hidden = false;
            page.style.display = 'block';
            page.setAttribute('aria-hidden', 'false');
            return page;
        }

        function hide() {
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
                model: state.lastModel
            };
        }

        return Object.freeze({
            install: install,
            ensurePage: ensurePage,
            render: render,
            open: open,
            hide: hide,
            setCategory: setCategory,
            setQuery: setQuery,
            setSort: setSort,
            applyFilters: applyFilters,
            resetFilters: resetFilters,
            applyDiscountPromo: applyDiscountPromo,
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
        createController: createController
    });
});