(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        root.DZ_HOME_V2 = api;
        api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'PILOT3.1.6B.7';
    const AUDIENCE_STORAGE_KEY = 'dz_home_audience';
    const AUDIENCES = Object.freeze(['men', 'women', 'kids']);
    const HOME_AUDIENCES = Object.freeze(['men', 'women', 'kids', 'all']);
    const PRODUCT_AUDIENCES = Object.freeze(['men', 'women', 'unisex', 'kids']);
    const AUDIENCE_AUTHORITY = root && root.DZ_PLP_FILTERS
        ? root.DZ_PLP_FILTERS
        : (typeof module === 'object' && module.exports ? require('./dz-plp-filter-architecture.js') : null);
    const CATEGORY_ORDER = Object.freeze(['clothes', 'shoes', 'accessories', 'perfume', 'beauty']);
    const CATEGORY_META = Object.freeze({
        clothes: Object.freeze({ label: 'Одежда', filterLabel: 'Фильтры одежды' }),
        shoes: Object.freeze({ label: 'Обувь', filterLabel: 'Фильтры обуви' }),
        accessories: Object.freeze({ label: 'Аксессуары', filterLabel: 'Фильтры аксессуаров' }),
        perfume: Object.freeze({ label: 'Парфюмерия', filterLabel: 'Фильтры парфюма' }),
        beauty: Object.freeze({ label: 'Косметика', filterLabel: 'Фильтры косметики' })
    });
    const AUDIENCE_LABELS = Object.freeze({
        men: 'Мужчинам', women: 'Женщинам', kids: 'Детям'
    });
    const TRUST_ITEMS = Object.freeze([
        Object.freeze({ key: 'delivery', icon: 'truck', title: 'Быстрая', subtitle: 'доставка' }),
        Object.freeze({ key: 'verified', icon: 'shield-check', title: 'Проверенные', subtitle: 'магазины' }),
        Object.freeze({ key: 'offers', icon: 'gift', title: 'Выгодные', subtitle: 'предложения' }),
        Object.freeze({ key: 'support', icon: 'message-circle', title: 'Поддержка', subtitle: 'в Telegram' })
    ]);
    const MERCHANDISING_COPY = Object.freeze({
        recommendationTitle: 'Рекомендуем для тебя',
        recommendationSubtitle: 'Подборка из актуального ассортимента',
        storesTitle: 'Лучшие магазины',
        promoEyebrow: 'Выгодно сейчас',
        promoSubtitle: 'На товары со сниженной ценой'
    });
    const DEFAULT_PROMO_CONFIG = Object.freeze({
        enabled: true,
        eyebrow: MERCHANDISING_COPY.promoEyebrow,
        headlinePrefix: 'Скидки до',
        subtitle: MERCHANDISING_COPY.promoSubtitle,
        ctaLabel: 'Смотреть',
        minDiscountPercent: 1,
        minProductCount: 2,
        productLimit: 8
    });
    const LEGACY_PERFUME_AUDIENCE = Object.freeze({
        'мужской': 'men', 'мужские': 'men', 'men': 'men',
        'женский': 'women', 'женские': 'women', 'women': 'women',
        'унисекс': 'unisex', 'unisex': 'unisex'
    });

    const state = {
        installed: false,
        catalogListenerInstalled: false,
        products: [],
        audience: 'all',
        hero: null,
        heroLoaded: false,
        homeConfig: null,
        promoConfigs: Object.freeze({ all: DEFAULT_PROMO_CONFIG }),
        promoLoaded: !root,
        needsAudienceChoice: false
    };

    function normalizeAudience(value) {
        const key = String(value || '').trim().toLowerCase();
        return HOME_AUDIENCES.includes(key) ? key : 'all';
    }

    function normalizeBuyerAudience(value) {
        if (AUDIENCE_AUTHORITY && typeof AUDIENCE_AUTHORITY.normalizeBuyerAudience === 'function') {
            return AUDIENCE_AUTHORITY.normalizeBuyerAudience(value);
        }
        const key = String(value || '').trim().toLowerCase();
        return AUDIENCES.includes(key) ? key : '';
    }

    function getProductAudience(product) {
        if (AUDIENCE_AUTHORITY && typeof AUDIENCE_AUTHORITY.getProductAudience === 'function') {
            return AUDIENCE_AUTHORITY.getProductAudience(product);
        }
        const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
            ? product.extra_fields : {};
        const direct = String(extra.audience || '').trim().toLowerCase();
        if (PRODUCT_AUDIENCES.includes(direct)) return direct;
        if (String(product && product.category || '') === 'perfume') {
            const legacy = String(product && product.subcategory || '').trim().toLowerCase();
            return LEGACY_PERFUME_AUDIENCE[legacy] || '';
        }
        return '';
    }

    function matchesAudience(product, audience) {
        if (AUDIENCE_AUTHORITY && typeof AUDIENCE_AUTHORITY.matchesAudience === 'function') {
            return AUDIENCE_AUTHORITY.matchesAudience(product, audience);
        }
        const active = normalizeAudience(audience);
        if (active === 'all') return true;
        const value = getProductAudience(product);
        if (active === 'men') return value === 'men' || value === 'unisex';
        if (active === 'women') return value === 'women' || value === 'unisex';
        return active === 'kids' && value === 'kids';
    }

    function hasPositiveStock(product) {
        const variants = Array.isArray(product && product.variants) ? product.variants : [];
        if (variants.length) return variants.some(function (row) { return Number(row && row.stock) > 0; });
        const status = String(product && product.stock_status || '').trim().toLowerCase();
        if (['out_of_stock', 'out_stock', 'sold_out', 'none'].includes(status)) return false;
        if (product && product.stock != null) return Number(product.stock) > 0 || status === 'in_stock';
        return true;
    }

    function eligibleForHome(product, audience) {
        if (!product || !CATEGORY_META[String(product.category || '')]) return false;
        const extra = product.extra_fields && typeof product.extra_fields === 'object' ? product.extra_fields : {};
        if (extra.is_published === false) return false;
        return hasPositiveStock(product) && matchesAudience(product, audience);
    }

    function filteredProducts(products, audience) {
        return (Array.isArray(products) ? products : []).filter(function (product) {
            return eligibleForHome(product, audience);
        });
    }

    function productImage(product) {
        const photos = Array.isArray(product && product.photos) ? product.photos : [];
        return String(product && (product.photo || photos[0]) || '').trim();
    }

    function categoryAuthorityImage(key) {
        const registry = root && root.DZ_TAXONOMY_REGISTRY;
        const row = registry && typeof registry.get === 'function' ? registry.get(key) : null;
        return String(row && row.image_url || '').trim();
    }

    function deriveCategoryModel(products, audience) {
        const list = filteredProducts(products, audience);
        return CATEGORY_ORDER.map(function (key) {
            const items = list.filter(function (product) { return String(product.category || '') === key; });
            if (!items.length) return null;
            return {
                key: key,
                label: CATEGORY_META[key].label,
                filterLabel: CATEGORY_META[key].filterLabel,
                image: categoryAuthorityImage(key),
                count: items.length
            };
        }).filter(Boolean);
    }

    function productPriceSummary(product) {
        const api = root.DZ_PRODUCT_CARD;
        if (api && typeof api.priceSummary === 'function') return api.priceSummary(product);
        const fallback = Math.max(0, Number(product && product.price) || 0);
        return { min: fallback, max: fallback, varies: false, count: 1 };
    }

    function discountPercent(product) {
        const summary = productPriceSummary(product);
        if (summary.varies) return 0;
        const price = Number(summary.min);
        const previous = Number(product && product.previous_price);
        if (!Number.isFinite(price) || !Number.isFinite(previous) || price <= 0 || previous <= price) return 0;
        return Math.max(1, Math.min(99, Math.round((1 - price / previous) * 100)));
    }

    function boundedPromoInt(value, fallback, minimum, maximum) {
        const parsed = Number(value);
        if (!Number.isInteger(parsed) || parsed < minimum || parsed > maximum) return fallback;
        return parsed;
    }

    function normalizePromoConfig(raw) {
        const source = raw && typeof raw === 'object' ? raw : {};
        const eyebrow = cleanText(
            source.eyebrow == null ? DEFAULT_PROMO_CONFIG.eyebrow : source.eyebrow,
            80
        );
        const headlinePrefix = cleanText(
            source.headline_prefix == null
                ? (source.headlinePrefix == null ? DEFAULT_PROMO_CONFIG.headlinePrefix : source.headlinePrefix)
                : source.headline_prefix,
            80
        ) || DEFAULT_PROMO_CONFIG.headlinePrefix;
        const subtitle = cleanText(
            source.subtitle == null ? DEFAULT_PROMO_CONFIG.subtitle : source.subtitle,
            220
        );
        const ctaLabel = cleanText(
            source.cta_label == null
                ? (source.ctaLabel == null ? DEFAULT_PROMO_CONFIG.ctaLabel : source.ctaLabel)
                : source.cta_label,
            40
        ) || DEFAULT_PROMO_CONFIG.ctaLabel;
        return {
            enabled: source.enabled !== false,
            eyebrow: eyebrow,
            headlinePrefix: headlinePrefix,
            subtitle: subtitle,
            ctaLabel: ctaLabel,
            minDiscountPercent: boundedPromoInt(
                source.min_discount_percent == null ? source.minDiscountPercent : source.min_discount_percent,
                DEFAULT_PROMO_CONFIG.minDiscountPercent,
                1,
                99
            ),
            minProductCount: boundedPromoInt(
                source.min_product_count == null ? source.minProductCount : source.min_product_count,
                DEFAULT_PROMO_CONFIG.minProductCount,
                1,
                50
            ),
            productLimit: boundedPromoInt(
                source.product_limit == null ? source.productLimit : source.product_limit,
                DEFAULT_PROMO_CONFIG.productLimit,
                1,
                20
            )
        };
    }

    function normalizePromoConfigs(rawPromos, legacyPromo) {
        const source = rawPromos && typeof rawPromos === 'object' ? rawPromos : {};
        const normalized = {};
        HOME_AUDIENCES.forEach(function (audience) {
            const raw = source[audience];
            if (raw && typeof raw === 'object') normalized[audience] = normalizePromoConfig(raw);
        });
        if (!normalized.all) {
            normalized.all = normalizePromoConfig(
                legacyPromo && typeof legacyPromo === 'object' ? legacyPromo : DEFAULT_PROMO_CONFIG
            );
        }
        return normalized;
    }

    function derivePromoModel(products, audience, config) {
        const settings = normalizePromoConfig(config);
        const discounted = filteredProducts(products, audience)
            .map(function (product) { return { product: product, discount: discountPercent(product) }; })
            .filter(function (entry) { return entry.discount >= settings.minDiscountPercent; })
            .sort(function (a, b) { return b.discount - a.discount; });
        const maxDiscount = discounted[0] ? discounted[0].discount : 0;
        return {
            visible: settings.enabled && discounted.length >= settings.minProductCount,
            maxDiscount: maxDiscount,
            title: settings.headlinePrefix + (maxDiscount ? ' ' + maxDiscount + '%' : ''),
            eyebrow: settings.eyebrow,
            subtitle: settings.subtitle,
            ctaLabel: settings.ctaLabel,
            productLimit: settings.productLimit,
            minDiscountPercent: settings.minDiscountPercent,
            products: discounted.map(function (entry) { return entry.product; })
        };
    }

    function sellerFromProduct(product) {
        const seller = product && product.sellers;
        return seller && typeof seller === 'object' ? seller : null;
    }

    function deriveStoreModel(products, audience) {
        const activeAudience = normalizeAudience(audience);
        const byKey = new Map();
        filteredProducts(products, 'all').forEach(function (product) {
            const seller = sellerFromProduct(product);
            if (!seller) return;
            const slug = String(seller.slug || '').trim();
            const id = String(seller.id != null ? seller.id : product.seller_id || '').trim();
            const key = slug || id;
            if (!key) return;
            if (!byKey.has(key)) {
                const rating = Number(seller.rating_avg || seller.rating || 0);
                const reviews = Math.max(0, Number(seller.reviews_count) || 0);
                byKey.set(key, {
                    id: id,
                    slug: slug,
                    name: String(seller.shop_name || 'Магазин DZ').trim() || 'Магазин DZ',
                    logo: String(seller.logo || '').trim(),
                    rating: Number.isFinite(rating) ? rating : 0,
                    reviewsCount: reviews,
                    showRating: Number.isFinite(rating) && rating > 0 && reviews > 0,
                    audienceMatch: false,
                    productCount: 0
                });
            }
            const store = byKey.get(key);
            store.productCount += 1;
            if (activeAudience !== 'all' && matchesAudience(product, activeAudience)) store.audienceMatch = true;
        });
        return Array.from(byKey.values()).sort(function (a, b) {
            if (activeAudience !== 'all' && a.audienceMatch !== b.audienceMatch) return a.audienceMatch ? -1 : 1;
            if (a.showRating !== b.showRating) return a.showRating ? -1 : 1;
            if (a.showRating && b.showRating && b.rating !== a.rating) return b.rating - a.rating;
            return b.productCount - a.productCount || a.name.localeCompare(b.name, 'ru');
        });
    }

    function dateValue(product) {
        const parsed = new Date(product && product.created_at || 0).getTime();
        return Number.isFinite(parsed) ? parsed : 0;
    }

    function newestProducts(products, audience, limit) {
        return filteredProducts(products, audience).slice().sort(function (a, b) {
            return dateValue(b) - dateValue(a) || Number(b.id || 0) - Number(a.id || 0);
        }).slice(0, Math.max(0, Number(limit) || 0));
    }

    function primaryProducts(products, audience, limit) {
        const list = newestProducts(products, audience, 100);
        const chosen = [];
        const sellerCounts = new Map();
        const categoryCounts = new Map();
        list.slice().sort(function (a, b) {
            const discountDelta = discountPercent(b) - discountPercent(a);
            if (discountDelta) return discountDelta;
            return dateValue(b) - dateValue(a);
        }).forEach(function (product) {
            if (chosen.length >= limit) return;
            const seller = sellerFromProduct(product);
            const sellerKey = String(seller && (seller.slug || seller.id) || product.seller_id || '');
            const category = String(product.category || '');
            const sellerCount = sellerCounts.get(sellerKey) || 0;
            const categoryCount = categoryCounts.get(category) || 0;
            if (chosen.length < Math.min(4, limit) && (sellerCount >= 2 || categoryCount >= 3)) return;
            chosen.push(product);
            sellerCounts.set(sellerKey, sellerCount + 1);
            categoryCounts.set(category, categoryCount + 1);
        });
        if (chosen.length < limit) {
            list.forEach(function (product) {
                if (chosen.length < limit && !chosen.includes(product)) chosen.push(product);
            });
        }
        return chosen.slice(0, limit);
    }

    function buildHomeModel(products, audience) {
        const activeAudience = normalizeAudience(audience);
        const promoConfig = state.promoConfigs[activeAudience] || state.promoConfigs.all || DEFAULT_PROMO_CONFIG;
        const promo = derivePromoModel(products, activeAudience, promoConfig);
        if (root && !state.promoLoaded) promo.visible = false;
        return {
            audience: activeAudience,
            categories: deriveCategoryModel(products, activeAudience).slice(0, 4),
            primary: primaryProducts(products, activeAudience, 3),
            promo: promo,
            stores: deriveStoreModel(products, activeAudience).slice(0, 8),
            newest: newestProducts(products, activeAudience, 8)
        };
    }

    function createHomeFilterLaunch(products, audience) {
        const categories = deriveCategoryModel(products, audience).map(function (category) { return category.key; });
        if (!categories.length) return null;
        return {
            category: categories[0],
            options: {
                source: 'home',
                categories: categories,
                navigateOnApply: true,
                audience: normalizeBuyerAudience(audience)
            }
        };
    }

    function cleanText(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 200);
    }

    function safeUrl(value) {
        try {
            if (root && typeof root.safeHttpsUrl === 'function') return root.safeHttpsUrl(value) || '';
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function node(tag, className, text) {
        const el = root.document.createElement(tag);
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
            if (root.DZ_ICONS && typeof root.DZ_ICONS.render === 'function') {
                root.DZ_ICONS.render(root.document || document);
            }
        } catch (_) {}
    }

    function readAudiencePreference() {
        try {
            const raw = root.localStorage.getItem(AUDIENCE_STORAGE_KEY);
            const normalized = normalizeBuyerAudience(raw);
            if (normalized) return normalized;
            if (raw) root.localStorage.removeItem(AUDIENCE_STORAGE_KEY);
            return '';
        } catch (_) { return ''; }
    }

    function writeAudiencePreference(value) {
        const normalized = normalizeBuyerAudience(value);
        try {
            if (normalized) root.localStorage.setItem(AUDIENCE_STORAGE_KEY, normalized);
            else root.localStorage.removeItem(AUDIENCE_STORAGE_KEY);
        } catch (_) {}
        return normalized;
    }

    function haptic() {
        try {
            if (typeof root.hapticSelection === 'function') root.hapticSelection();
            else if (root.Telegram && root.Telegram.WebApp && root.Telegram.WebApp.HapticFeedback) {
                root.Telegram.WebApp.HapticFeedback.selectionChanged();
            }
        } catch (_) {}
    }

    function openProduct(product) {
        const id = product && product.id;
        if (id == null) return;
        if (typeof root.openProductDirect === 'function') root.openProductDirect(id);
    }

    function openCategory(key) {
        if (typeof root.navigateToCategory === 'function') {
            const buyerAudience = normalizeBuyerAudience(state.audience);
            root.navigateToCategory(key, {
                subcategory: '', presetKey: '', presetLabel: '',
                ...(buyerAudience ? { audience: buyerAudience } : {})
            });
            return;
        }
        if (typeof root.openCategory === 'function') root.openCategory(key);
    }

    function openStore(store) {
        if (!store || !store.slug) return;
        const routing = root.DZ_STORES_ROUTING;
        if (routing && typeof routing.openStorefront === 'function') {
            const buyerAudience = normalizeBuyerAudience(state.audience);
            Promise.resolve(routing.openStorefront(store, {
                origin: 'home',
                ...(buyerAudience ? { audience: buyerAudience } : {})
            })).catch(function () {});
            return;
        }
        // Fail closed while the routing runtime is still composing: keep only
        // shop data context, never revive the retired embedded Home storefront.
        root._shopSlug = store.slug;
        const homeRoot = root.document.getElementById('dzHomeV2');
        if (homeRoot) homeRoot.hidden = true;
        if (typeof root.loadCatalog === 'function') {
            Promise.resolve(root.loadCatalog({ throwOnError: true })).then(function () {
                const lateRouting = root.DZ_STORES_ROUTING;
                if (lateRouting && typeof lateRouting.activateDeepLinkedStorefront === 'function') {
                    lateRouting.activateDeepLinkedStorefront();
                }
            }).catch(function () {
                root._shopSlug = '';
                if (homeRoot) homeRoot.hidden = false;
            });
        }
    }

    function favoriteState(product) {
        try { return typeof root.isFavorite === 'function' && root.isFavorite(product.id); }
        catch (_) { return false; }
    }

    function formatMoney(value) {
        const amount = Number(value);
        if (!Number.isFinite(amount)) return '';
        return Math.round(amount).toLocaleString('ru-RU').replace(/\u00a0/g, ' ') + ' ₽';
    }

    function formatRussianCount(value, forms) {
        const count = Math.max(0, Math.trunc(Number(value) || 0));
        const mod10 = count % 10;
        const mod100 = count % 100;
        const form = mod10 === 1 && mod100 !== 11
            ? forms[0]
            : (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? forms[1] : forms[2]);
        return count + ' ' + form;
    }

    function formatProductCount(value) {
        return formatRussianCount(value, ['товар', 'товара', 'товаров']);
    }

    function formatReviewCount(value) {
        return formatRussianCount(value, ['отзыв', 'отзыва', 'отзывов']);
    }

    function getProductCardModel(product) {
        const source = product && typeof product === 'object' ? product : {};
        const extra = source.extra_fields && typeof source.extra_fields === 'object' ? source.extra_fields : {};
        const seller = sellerFromProduct(source);
        const summary = productPriceSummary(source);
        const price = Number(summary.min);
        const discount = discountPercent(source);
        const rating = Number(source._avgStars || 0);
        const reviewsCount = Math.max(0, Math.trunc(Number(source._reviewCount) || 0));
        return {
            brand: cleanText(source.brand || extra.brand, 50),
            title: cleanText(source.name, 100) || 'Товар',
            price: Number.isFinite(price) ? price : 0,
            pricePrefix: summary.varies ? 'от ' : '',
            previousPrice: discount ? Number(source.previous_price) : null,
            discount: discount,
            storeName: seller ? cleanText(seller.shop_name, 70) : '',
            rating: Number.isFinite(rating) ? rating : 0,
            reviewsCount: reviewsCount,
            showRating: Number.isFinite(rating) && rating > 0 && reviewsCount > 0
        };
    }

    function productCard(product) {
        if (root.DZ_PRODUCT_CARD && typeof root.DZ_PRODUCT_CARD.create === 'function') {
            return root.DZ_PRODUCT_CARD.create(product, {
                surface: 'home',
                hasStock: hasPositiveStock,
                isFavorite: favoriteState,
                onFavorite: function (event, item) {
                    if (typeof root.onFavClick === 'function') root.onFavClick(event, item.id);
                    else if (typeof root.toggleFavorite === 'function') root.toggleFavorite(item.id);
                },
                onOpen: openProduct
            });
        }
        const model = getProductCardModel(product);
        const card = node('article', 'dz-home-product-card');
        card.tabIndex = 0;
        card.setAttribute('role', 'button');
        const media = node('div', 'dz-home-product-media');
        const imageUrl = safeUrl(productImage(product));
        if (imageUrl) {
            const image = node('img');
            image.src = imageUrl;
            image.alt = '';
            image.loading = 'lazy';
            media.appendChild(image);
        } else {
            media.appendChild(icon('shopping-bag'));
        }

        const favorite = favoriteState(product);
        const fav = node(
            'button',
            'dz-home-product-favorite home-favorite-btn' + (favorite ? ' is-active active' : '')
        );
        fav.type = 'button';
        fav.dataset.id = String(product.id || '');
        fav.setAttribute('aria-label', favorite ? 'Удалить из избранного' : 'Добавить в избранное');
        fav.setAttribute('aria-pressed', String(favorite));
        fav.appendChild(icon('heart'));
        fav.addEventListener('click', function (event) {
            event.stopPropagation();
            if (typeof root.onFavClick === 'function') root.onFavClick(event, product.id);
            else if (typeof root.toggleFavorite === 'function') root.toggleFavorite(product.id);
        });
        media.appendChild(fav);

        card.appendChild(media);

        card.appendChild(node('strong', 'dz-home-product-name', model.title));
        const priceRow = node('div', 'dz-home-product-price-row');
        priceRow.appendChild(node('strong', 'dz-home-product-price', (model.pricePrefix || '') + formatMoney(model.price)));
        card.appendChild(priceRow);
        if (model.discount) {
            const priceMeta = node('div', 'dz-home-product-price-meta');
            priceMeta.appendChild(node('span', 'dz-home-product-old-price', formatMoney(model.previousPrice)));
            priceMeta.appendChild(node('span', 'dz-home-product-price-discount', '−' + model.discount + '%'));
            card.appendChild(priceMeta);
        }
        if (model.storeName) card.appendChild(node('span', 'dz-home-product-store', model.storeName));
        if (model.showRating) {
            const rating = node('span', 'dz-home-product-rating');
            rating.appendChild(icon('star'));
            rating.appendChild(node('strong', '', model.rating.toFixed(1)));
            rating.appendChild(node('small', '', formatReviewCount(model.reviewsCount)));
            card.appendChild(rating);
        }
        card.addEventListener('click', function () { openProduct(product); });
        card.addEventListener('keydown', function (event) {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                openProduct(product);
            }
        });
        return card;
    }

    function section(title, subtitle, actionLabel) {
        const block = node('section', 'dz-home-section');
        const head = node('header', 'dz-home-section-head');
        const copy = node('div');
        copy.appendChild(node('h2', '', title));
        if (subtitle) copy.appendChild(node('p', '', subtitle));
        head.appendChild(copy);
        if (actionLabel) {
            const action = node('button', 'dz-home-section-more', actionLabel);
            action.type = 'button';
            head.appendChild(action);
        }
        block.appendChild(head);
        return block;
    }

    function ensureTopbar() {
        const topbar = root.document.querySelector('#homePage .buyer-topbar');
        if (!topbar) return;
        const caption = topbar.querySelector('.buyer-brand-caption');
        if (caption) {
            caption.textContent = 'Больше, чем покупки в Telegram';
            caption.classList.add('dz-home-brand-caption-v2');
        }
        const actions = topbar.querySelector('.buyer-top-actions');
        if (actions && !actions.querySelector('[data-dz-home-favorites]')) {
            const button = node('button', 'buyer-icon-btn dz-home-top-favorite');
            button.type = 'button';
            button.dataset.dzHomeFavorites = '1';
            button.setAttribute('aria-label', 'Открыть избранное');
            button.appendChild(icon('heart'));
            button.addEventListener('click', function () {
                if (typeof root.openFavorites === 'function') root.openFavorites('home');
            });
            actions.appendChild(button);
        }

        const search = root.document.getElementById('topSearchInput');
        if (search) search.placeholder = 'Поиск товаров, брендов и магазинов…';
        const searchBar = root.document.getElementById('topSearchBar');
        if (searchBar && !searchBar.querySelector('[data-dz-home-filter]')) {
            const filter = node('button', 'dz-home-search-filter');
            filter.type = 'button';
            filter.dataset.dzHomeFilter = '1';
            filter.setAttribute('aria-label', 'Открыть фильтры');
            filter.appendChild(icon('sliders-horizontal'));
            filter.addEventListener('click', function (event) {
                event.preventDefault();
                event.stopPropagation();
                openDzHomeFilterSheet();
            });
            searchBar.appendChild(filter);
        }
    }

    function ensureRoot() {
        const page = root.document.getElementById('homePage');
        if (!page) return null;
        let home = root.document.getElementById('dzHomeV2');
        if (!home) {
            home = node('main', 'dz-home-v2');
            home.id = 'dzHomeV2';
            const inline = root.document.getElementById('inlineSearchResults');
            if (inline && inline.parentNode === page) inline.insertAdjacentElement('afterend', home);
            else page.appendChild(home);
        }
        page.classList.add('dz-home-v2-ready');
        if (root.document.body) root.document.body.classList.remove('dz-home-v2-pending');
        return home;
    }

    function renderAudience(home, model) {
        if (state.needsAudienceChoice) {
            const prompt = node('div', 'dz-home-audience-prompt');
            prompt.appendChild(node('strong', '', 'Что показать?'));
            prompt.appendChild(node('span', '', 'Выберите подборку — это можно изменить в любой момент.'));
            home.appendChild(prompt);
        }
        const nav = node('div', 'dz-home-audience');
        nav.setAttribute('role', 'tablist');
        AUDIENCES.forEach(function (key) {
            const button = node(
                'button',
                'dz-home-audience-option' + (model.audience === key ? ' is-active' : ''),
                AUDIENCE_LABELS[key]
            );
            button.type = 'button';
            button.dataset.audience = key;
            button.setAttribute('role', 'tab');
            button.setAttribute('aria-selected', String(model.audience === key));
            button.addEventListener('click', function () {
                state.audience = writeAudiencePreference(key) || 'all';
                state.needsAudienceChoice = false;
                state.hero = null;
                haptic();
                render({ products: state.products, skipHeroFetch: state.heroLoaded });
            });
            nav.appendChild(button);
        });
        home.appendChild(nav);
    }

    function heroFallbackForAudience(audience) {
        const copy = {
            men: ['DZ · Мужчинам', 'Новое для мужчин', 'Актуальные товары от магазинов DZ'],
            women: ['DZ · Женщинам', 'Новое для женщин', 'Актуальные товары от магазинов DZ'],
            kids: ['DZ · Детям', 'Новое для детей', 'Актуальные товары от магазинов DZ'],
            all: ['DZ · Marketplace', 'Новое в DZ', 'Свежие поступления от магазинов']
        }[normalizeAudience(audience)];
        return {
            audience: normalizeAudience(audience),
            kicker: copy[0],
            title: copy[1],
            subtitle: copy[2],
            cta_label: 'Смотреть',
            image_url: '',
            target_type: 'none',
            target_value: null
        };
    }

    function heroIsUsable(banner, model) {
        if (!banner || typeof banner !== 'object') return false;
        const type = String(banner.target_type || 'none');
        if (type === 'category') {
            const value = String(banner.target_value || '');
            return Array.isArray(model && model.categories)
                && model.categories.some(function (category) { return category.key === value; });
        }
        return ['none', 'product', 'shop'].includes(type);
    }

    function chooseHero(payload, model) {
        const banners = Array.isArray(payload && payload.banners) ? payload.banners : [];
        const activeAudience = normalizeAudience(model && model.audience);
        const byAudience = {};
        banners.forEach(function (banner) {
            const audience = normalizeAudience(banner && banner.audience);
            if (!byAudience[audience] && heroIsUsable(banner, model)) byAudience[audience] = banner;
        });
        return byAudience[activeAudience] || byAudience.all || null;
    }

    function renderHero(home, model) {
        const hero = node('section', 'dz-home-hero');
        const banner = state.hero || heroFallbackForAudience(model.audience);
        const imageUrl = safeUrl(banner.image_url);
        if (imageUrl) hero.style.backgroundImage = 'url(' + JSON.stringify(imageUrl) + ')';
        const shade = node('div', 'dz-home-hero-shade');
        const content = node('div', 'dz-home-hero-copy');
        content.appendChild(node('span', 'dz-home-hero-kicker', cleanText(banner.kicker, 80)));
        content.appendChild(node('h1', '', cleanText(banner.title, 160) || 'Новое в DZ'));
        content.appendChild(node('p', '', cleanText(banner.subtitle, 220)));
        const cta = node('button', 'dz-home-hero-cta', cleanText(banner.cta_label, 40) || 'Смотреть');
        cta.type = 'button';
        cta.appendChild(icon('arrow-right'));
        cta.addEventListener('click', function () { navigateHero(banner, model); });
        content.appendChild(cta);
        hero.append(shade, content);
        home.appendChild(hero);
    }

    function navigateHero(banner, model) {
        const type = String(banner && banner.target_type || 'none');
        const value = String(banner && banner.target_value || '');
        if (type === 'category' && model.categories.some(function (category) { return category.key === value; })) {
            return openCategory(value);
        }
        if (type === 'product' && value && typeof root.openProductDirect === 'function') return root.openProductDirect(value);
        if (type === 'shop' && value) return openStore({ slug: value });
        const first = model.categories[0];
        if (first) openCategory(first.key);
    }

    function renderTrust(home) {
        const trust = node('section', 'dz-home-trust');
        TRUST_ITEMS.forEach(function (entry) {
            const item = node('div', 'dz-home-trust-item');
            item.dataset.trust = entry.key;
            const badge = node('span', 'dz-home-trust-icon');
            badge.appendChild(icon(entry.icon));
            const copy = node('span');
            copy.appendChild(node('strong', '', entry.title));
            copy.appendChild(node('small', '', entry.subtitle));
            item.append(badge, copy);
            trust.appendChild(item);
        });
        home.appendChild(trust);
    }

    function renderCategories(home, model) {
        if (!model.categories.length) return;
        const block = section('Популярные категории', '', 'Все ›');
        const rail = node('div', 'dz-home-category-rail');
        model.categories.forEach(function (category) {
            const button = node('button', 'dz-home-category-card');
            button.type = 'button';
            const media = node('span', 'dz-home-category-media');
            const url = safeUrl(category.image);
            if (url) {
                const image = node('img');
                image.src = url;
                image.alt = '';
                image.loading = 'lazy';
                media.appendChild(image);
            } else {
                media.appendChild(icon('shopping-bag'));
            }
            button.append(
                media,
                node('strong', '', category.label),
                node('small', 'dz-home-category-count', formatProductCount(category.count))
            );
            button.addEventListener('click', function () { openCategory(category.key); });
            rail.appendChild(button);
        });
        const more = block.querySelector('.dz-home-section-more');
        if (more) more.addEventListener('click', function () {
            if (typeof root.openAllCategoriesSheet === 'function') root.openAllCategoriesSheet();
        });
        block.appendChild(rail);
        home.appendChild(block);
    }

    function renderProductRail(home, title, subtitle, products, className) {
        if (!products.length) return null;
        const block = section(title, subtitle, 'Все ›');
        if (className) block.classList.add(className);
        const rail = node('div', 'dz-home-product-rail');
        products.forEach(function (product) { rail.appendChild(productCard(product)); });
        const more = block.querySelector('.dz-home-section-more');
        if (more) more.addEventListener('click', function () {
            if (typeof root.openCatalog === 'function') root.openCatalog();
        });
        block.appendChild(rail);
        home.appendChild(block);
        return block;
    }

    function renderPromo(home, model) {
        if (!model.promo.visible) return;
        const promo = node('button', 'dz-home-promo');
        promo.type = 'button';
        const gift = node('span', 'dz-home-promo-icon');
        gift.appendChild(icon('gift'));
        const copy = node('span', 'dz-home-promo-copy');
        copy.appendChild(node('small', '', model.promo.eyebrow));
        copy.appendChild(node('strong', '', model.promo.title));
        copy.appendChild(node('span', '', model.promo.subtitle));
        const cta = node('span', 'dz-home-promo-cta', model.promo.ctaLabel);
        cta.appendChild(icon('arrow-right'));
        const percent = node('span', 'dz-home-promo-percent', '%');
        percent.setAttribute('aria-hidden', 'true');
        promo.append(gift, copy, cta, percent);
        promo.addEventListener('click', function () {
            if (typeof root.openDiscountsLanding === 'function') {
                root.openDiscountsLanding({
                    audience: model.audience,
                    minDiscountPercent: model.promo.minDiscountPercent,
                    subtitle: model.promo.subtitle,
                    maxDiscount: model.promo.maxDiscount
                });
                return;
            }
            if (typeof root.openCatalog === 'function') root.openCatalog();
        });
        home.appendChild(promo);
    }

    function createStoreCard(store, onOpen) {
        const button = node('button', 'dz-home-store-card');
        button.type = 'button';
        const avatar = node('span', 'dz-home-store-avatar');
        const identity = root && root.DZ_SELLER_IDENTITY;
        if (identity && typeof identity.render === 'function') {
            identity.render(avatar, {
                shop_name: store.name,
                logo: store.logo
            });
        } else {
            avatar.textContent = root && typeof root.DZ_STORE_INITIALS === 'function'
                ? root.DZ_STORE_INITIALS(store.name)
                : (cleanText(store.name, 1).toUpperCase() || 'D');
        }
        const copy = node('span', 'dz-home-store-copy');
        copy.appendChild(node('strong', '', store.name));
        if (store.showRating) {
            copy.appendChild(node('small', 'dz-home-store-rating', '★ ' + store.rating.toFixed(1) + ' · ' + formatReviewCount(store.reviewsCount)));
        }
        copy.appendChild(node('small', 'dz-home-store-count', formatProductCount(store.productCount)));
        button.append(avatar, copy);
        button.addEventListener('click', function () {
            if (typeof onOpen === 'function') onOpen(store);
            else openStore(store);
        });
        return button;
    }

    function renderStores(home, model) {
        if (!model.stores.length) return;
        const block = section(MERCHANDISING_COPY.storesTitle, '', 'Все ›');
        const rail = node('div', 'dz-home-store-rail');
        model.stores.forEach(function (store) {
            rail.appendChild(createStoreCard(store));
        });
        const more = block.querySelector('.dz-home-section-more');
        if (more) more.addEventListener('click', function () {
            if (typeof root.openAllShops === 'function') root.openAllShops();
        });
        block.appendChild(rail);
        home.appendChild(block);
    }

    function renderSellerCta(home) {
        const block = node('section', 'dz-home-seller-cta');
        const copy = node('div');
        copy.appendChild(node('strong', '', 'Продаёте товары?'));
        copy.appendChild(node('span', '', 'Откройте магазин в DZ и продавайте внутри Telegram.'));
        const button = node('button', '', 'Стать продавцом');
        button.type = 'button';
        button.appendChild(icon('arrow-right'));
        button.addEventListener('click', function () {
            try {
                const url = 'https://t.me/dz_seller_bot';
                if (root.Telegram && root.Telegram.WebApp && typeof root.Telegram.WebApp.openTelegramLink === 'function') {
                    root.Telegram.WebApp.openTelegramLink(url);
                } else {
                    root.open(url, '_blank', 'noopener');
                }
            } catch (_) {}
        });
        block.append(copy, button);
        home.appendChild(block);
    }

    function openDzHomeFilterSheet() {
        const launch = createHomeFilterLaunch(state.products, state.audience);
        if (!launch || typeof root.openPlpFilterSheet !== 'function') return;
        root.openPlpFilterSheet(launch.category, launch.options);
    }

    async function loadHero(model) {
        if (!root || typeof root.apiJson !== 'function') {
            state.heroLoaded = true;
            state.promoLoaded = true;
            return;
        }
        try {
            const result = await root.apiJson('/public/home', { method: 'GET', timeoutMs: 5000 });
            state.heroLoaded = true;
            state.promoLoaded = true;
            if (!result || !result.ok) {
                render({ products: state.products, skipHeroFetch: true });
                return;
            }
            state.homeConfig = result.data && typeof result.data === 'object' ? result.data : null;
            state.promoConfigs = normalizePromoConfigs(
                state.homeConfig && state.homeConfig.promos,
                state.homeConfig && state.homeConfig.promo
            );
            state.hero = chooseHero(state.homeConfig, model);
            render({ products: state.products, skipHeroFetch: true });
        } catch (_) {
            state.heroLoaded = true;
            state.promoLoaded = true;
            render({ products: state.products, skipHeroFetch: true });
        }
    }

    function render(options) {
        if (!root || !root.document) return null;
        if (root._shopSlug) {
            const existing = root.document.getElementById('dzHomeV2');
            if (existing) existing.hidden = true;
            return null;
        }
        const incoming = options && Array.isArray(options.products) ? options.products : state.products;
        state.products = incoming || [];
        if (!state.products.length && Array.isArray(root._catalog)) state.products = root._catalog;
        state.audience = normalizeAudience(state.audience || readAudiencePreference());
        const model = buildHomeModel(state.products, state.audience);
        if (state.homeConfig) state.hero = chooseHero(state.homeConfig, model);
        ensureTopbar();
        const home = ensureRoot();
        if (!home) return model;
        home.hidden = false;
        home.replaceChildren();
        renderAudience(home, model);
        renderHero(home, model);
        renderTrust(home);
        renderCategories(home, model);
        renderProductRail(
            home,
            MERCHANDISING_COPY.recommendationTitle,
            MERCHANDISING_COPY.recommendationSubtitle,
            model.primary,
            'dz-home-primary'
        );
        renderPromo(home, model);
        renderStores(home, model);
        renderProductRail(home, 'Новинки', 'Свежие поступления от магазинов DZ', model.newest, 'dz-home-newest');
        renderSellerCta(home);
        renderIcons();
        if (root.DZ_STORES_ROUTING && typeof root.DZ_STORES_ROUTING.patchHomeStores === 'function') {
            try { root.DZ_STORES_ROUTING.patchHomeStores(); } catch (_) {}
        }
        root.document.documentElement.dataset.dzHomeV2 = BUILD;
        if (!state.heroLoaded && !(options && options.skipHeroFetch)) loadHero(model);
        return model;
    }

    function attachCatalogListener() {
        if (!root || state.catalogListenerInstalled) return false;
        const onCatalogLoaded = function (event) {
            const detail = event && event.detail && typeof event.detail === 'object' ? event.detail : {};
            const products = Array.isArray(detail.products)
                ? detail.products
                : (Array.isArray(root._catalog) ? root._catalog : []);
            if (root._shopSlug) {
                const home = root.document && root.document.getElementById('dzHomeV2');
                if (home) home.hidden = true;
                return;
            }
            try { render({ products: products }); }
            catch (error) { console.warn('[home-v2] catalog render unavailable', error); }
        };
        if (typeof root.addEventListener === 'function') {
            root.addEventListener('dz:catalog-loaded', onCatalogLoaded);
        }
        state.catalogListenerInstalled = true;
        if (!root._shopSlug && Array.isArray(root._catalog)) {
            render({ products: root._catalog });
        }
        return true;
    }

    function showCanonicalHome(options) {
        if (!root || !root.document) return Promise.resolve(false);
        const hadShopContext = Boolean(root._shopSlug || root._currentShop);
        root._shopSlug = '';
        root._currentShop = null;
        if (typeof root.updatePage === 'function') root.updatePage('homePage');

        const paint = function (products) {
            render({
                products: Array.isArray(products) ? products : (Array.isArray(root._catalog) ? root._catalog : []),
                skipHeroFetch: Boolean(options && options.skipHeroFetch)
            });
            return true;
        };

        if (hadShopContext && typeof root.loadCatalog === 'function') {
            return Promise.resolve(root.loadCatalog({ throwOnError: true }))
                .then(paint)
                .catch(function () { return paint([]); });
        }
        return Promise.resolve(paint(Array.isArray(root._catalog) ? root._catalog : state.products));
    }

    function install() {
        if (!root || !root.document || state.installed) return;
        state.installed = true;
        const storedAudience = readAudiencePreference();
        state.audience = storedAudience || 'all';
        state.needsAudienceChoice = !storedAudience;
        ensureRoot();
        attachCatalogListener();
        if (!root._shopSlug && Array.isArray(root._catalog)) {
            render({ products: root._catalog });
        }
    }

    return Object.freeze({
        BUILD,
        AUDIENCE_STORAGE_KEY,
        AUDIENCES,
        HOME_AUDIENCES,
        PRODUCT_AUDIENCES,
        AUDIENCE_LABELS,
        TRUST_ITEMS,
        MERCHANDISING_COPY,
        DEFAULT_PROMO_CONFIG,
        normalizePromoConfig,
        normalizePromoConfigs,
        normalizeAudience,
        normalizeBuyerAudience,
        getProductAudience,
        matchesAudience,
        hasPositiveStock,
        eligibleForHome,
        deriveCategoryModel,
        discountPercent,
        formatProductCount,
        getProductCardModel,
        derivePromoModel,
        heroFallbackForAudience,
        chooseHero,
        deriveStoreModel,
        createStoreCard,
        newestProducts,
        primaryProducts,
        buildHomeModel,
        createHomeFilterLaunch,
        chooseHero,
        render,
        openDzHomeFilterSheet,
        showCanonicalHome,
        install
    });
});
