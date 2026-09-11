(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.DZ_STOREFRONT_V2 = api;
})(typeof window !== 'undefined' ? window : globalThis, function (root) {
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
            description: cleanText(source.description || source.about, 320),
            rating: normalizedRating,
            reviewsCount: reviewsCount,
            showRating: normalizedRating > 0 && reviewsCount > 0,
            delivery: cleanText(source.delivery_text || source.delivery, 320),
            returns: cleanText(source.returns_text || source.returns || source.exchange_returns, 320),
            about: cleanText(source.about_text || source.about, 500),
            contact: cleanText(source.contact_text || source.contact, 240)
        };
    }

    function buildStorefrontModel(shop, products, state) {
        const source = Array.isArray(products) ? products : [];
        const activeState = Object.assign({ category: 'all', query: '', sortBy: 'newest', filters: {} }, state || {});
        const plpApi = root && root.DZ_PLP_FILTERS ? root.DZ_PLP_FILTERS : null;
        const visibleProducts = filterStoreProducts(source, activeState, plpApi);
        return {
            build: BUILD,
            shop: normalizeShop(shop),
            state: activeState,
            categories: deriveStoreCategories(source),
            products: visibleProducts,
            productCount: visibleProducts.length,
            promo: deriveDiscountPromo(visibleProducts)
        };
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
        buildStorefrontModel: buildStorefrontModel
    });
});
