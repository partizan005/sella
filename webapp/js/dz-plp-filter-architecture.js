(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports)
        module.exports = api;
    if (root)
        root.DZ_PLP_FILTERS = api;
})(typeof window !== 'undefined' ? window : globalThis, function (root) {
    'use strict';

    const BUILD = 'PILOT3.1.3';

    const CATEGORY_SCHEMAS = Object.freeze({
        clothes: Object.freeze({
            category: 'clothes',
            fields: Object.freeze(['subcategory', 'audience', 'sizes', 'colors', 'brands', 'priceBand', 'season', 'fit', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        shoes: Object.freeze({
            category: 'shoes',
            fields: Object.freeze(['subcategory', 'audience', 'sizes', 'colors', 'brands', 'priceBand', 'season', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        beauty: Object.freeze({
            category: 'beauty',
            fields: Object.freeze(['subcategory', 'colors', 'brands', 'priceBand', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        accessories: Object.freeze({
            category: 'accessories',
            fields: Object.freeze(['subcategory', 'colors', 'brands', 'priceBand', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        perfume: Object.freeze({
            category: 'perfume',
            fields: Object.freeze(['subcategory', 'brands', 'priceBand', 'concentration', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        })
    });

    const CATEGORY_PRESENTATION = Object.freeze({
        clothes: Object.freeze({ subcategoryTitle: 'Категория', allLabel: 'Все' }),
        shoes: Object.freeze({ subcategoryTitle: 'Категория', allLabel: 'Все' }),
        beauty: Object.freeze({ subcategoryTitle: 'Категория', allLabel: 'Все' }),
        accessories: Object.freeze({ subcategoryTitle: 'Категория', allLabel: 'Все' }),
        perfume: Object.freeze({ subcategoryTitle: 'Для кого', allLabel: 'Все' })
    });

    const FILTER_SHEET_SUBTITLES = Object.freeze({
        clothes: 'Фильтры для одежды',
        shoes: 'Фильтры для обуви',
        beauty: 'Фильтры для косметики',
        accessories: 'Фильтры для аксессуаров',
        perfume: 'Фильтры для парфюма'
    });

    const FACET_ORDERS = Object.freeze({
        clothes: Object.freeze(['subcategory', 'audience', 'sizes', 'colors', 'priceBand', 'brands', 'fit', 'season', 'onlyDiscount', 'inStock', 'pickupCity']),
        shoes: Object.freeze(['subcategory', 'audience', 'sizes', 'colors', 'priceBand', 'brands', 'season', 'onlyDiscount', 'inStock', 'pickupCity']),
        accessories: Object.freeze(['subcategory', 'colors', 'priceBand', 'brands', 'onlyDiscount', 'inStock', 'pickupCity']),
        perfume: Object.freeze(['subcategory', 'priceBand', 'brands', 'concentration', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity']),
        beauty: Object.freeze(['subcategory', 'priceBand', 'brands', 'colors', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity'])
    });

    const SECONDARY_FACETS = new Set(['brands', 'fit', 'season', 'concentration', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity']);
    const BUYER_AUDIENCES = Object.freeze(['men', 'women', 'kids']);
    const PRODUCT_AUDIENCES = Object.freeze(['men', 'women', 'unisex', 'kids']);
    const AUDIENCE_LABELS = Object.freeze({ men: 'Мужской', women: 'Женский', unisex: 'Унисекс', kids: 'Детский' });
    const LEGACY_PERFUME_AUDIENCE = Object.freeze({
        'мужской': 'men', 'мужские': 'men', men: 'men',
        'женский': 'women', 'женские': 'women', women: 'women',
        'унисекс': 'unisex', unisex: 'unisex'
    });
    const FIT_LABELS = Object.freeze({ Regular: 'Классическая', Loose: 'Свободная', Slim: 'Приталенная', Oversize: 'Оверсайз' });

    const PRICE_BANDS = Object.freeze([
        Object.freeze({ key: 'under_3000', label: 'До 3 000 ₽', min: 0, max: 3000 }),
        Object.freeze({ key: '3000_5000', label: '3 000–5 000 ₽', min: 3000, max: 5000 }),
        Object.freeze({ key: '5000_10000', label: '5 000–10 000 ₽', min: 5000, max: 10000 }),
        Object.freeze({ key: '10000_25000', label: '10 000–25 000 ₽', min: 10000, max: 25000 }),
        Object.freeze({ key: '25000_plus', label: 'От 25 000 ₽', min: 25000, max: Infinity })
    ]);

    const COLOR_SWATCHES = Object.freeze({
        'белый': '#ffffff',
        'чёрный': '#111111',
        'черный': '#111111',
        'коричневый': '#8b5e3c',
        'тёмно-коричневый': '#5b3a29',
        'темно-коричневый': '#5b3a29',
        'голубой': '#7fc8f8',
        'синий': '#2f6fd6',
        'зелёный': '#3f9b63',
        'зеленый': '#3f9b63',
        'хаки': '#7c8050',
        'оранжевый': '#ef8b32',
        'серый': '#8f949c',
        'бежевый': '#d8c3a5',
        'красный': '#d64a4a',
        'розовый': '#e89ab7'
    });

    const SORT_VALUES = new Set(['newest', 'price_asc', 'price_desc', 'rating', 'discount']);
    const MULTI_FIELDS = new Set(['sizes', 'colors', 'brands']);
    const facetDrafts = Object.create(null);
    const expandedFacetGroups = Object.create(null);
    let pendingSheetScrollTop = null;

    function getCategorySchema(category) {
        const key = String(category || '').trim();
        const registry = root && root.DZ_TAXONOMY_REGISTRY;
        const productType = registry && typeof registry.productType === 'function'
            ? String(registry.productType(key) || '').trim()
            : '';
        const template = CATEGORY_SCHEMAS[productType] || CATEGORY_SCHEMAS[key];
        if (template) {
            return Object.freeze({
                category: key || template.category,
                fields: template.fields,
                searchFields: template.searchFields
            });
        }
        return Object.freeze({
            category: key || 'catalog',
            fields: Object.freeze(['subcategory', 'brands', 'priceBand', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        });
    }

    function getCategoryPresentation(category) {
        const key = String(category || '').trim();
        const presentation = CATEGORY_PRESENTATION[key] || CATEGORY_PRESENTATION.clothes;
        return { subcategoryTitle: presentation.subcategoryTitle, allLabel: presentation.allLabel };
    }

    function createFilterSheetContext(category, options) {
        const requested = String(category || '').trim();
        const source = options && options.source === 'home' ? 'home' : 'plp';
        const candidates = source === 'home' && Array.isArray(options && options.categories)
            ? options.categories : [requested];
        const categories = [];
        candidates.forEach(function (value) {
            const key = String(value || '').trim();
            if (CATEGORY_SCHEMAS[key] && !categories.includes(key)) categories.push(key);
        });
        if (CATEGORY_SCHEMAS[requested] && !categories.includes(requested)) categories.unshift(requested);
        const active = categories.includes(requested) ? requested : categories[0] || '';
        return {
            category: active,
            source: source,
            categories: categories,
            navigateOnApply: source === 'home' && Boolean(options && options.navigateOnApply)
        };
    }

    function getFacetOrder(category) {
        const key = String(category || '').trim();
        return (FACET_ORDERS[key] || getCategorySchema(key).fields).slice();
    }

    function normalizeStringList(value) {
        const source = Array.isArray(value) ? value : (value ? [value] : []);
        const seen = new Set();
        const result = [];
        source.forEach(function (item) {
            const normalized = String(item == null ? '' : item).trim();
            if (!normalized || seen.has(normalized))
                return;
            seen.add(normalized);
            result.push(normalized);
        });
        return result;
    }

    function createDefaultFilters(category) {
        getCategorySchema(category);
        return {
            subcategory: '',
            presetKey: '',
            presetLabel: '',
            audience: '',
            sizes: [],
            colors: [],
            brands: [],
            priceBand: '',
            season: '',
            fit: '',
            concentration: '',
            halalOnly: false,
            pickupCity: '',
            onlyDiscount: false,
            inStock: false
        };
    }

    function normalizeSort(value) {
        return SORT_VALUES.has(value) ? value : 'newest';
    }

    function normalizeFilters(raw, category) {
        const source = raw && typeof raw === 'object' ? raw : {};
        const fields = getCategorySchema(category).fields;
        return Object.assign(createDefaultFilters(category), {
            subcategory: String(source.subcategory || '').trim(),
            presetKey: String(source.presetKey || '').trim(),
            presetLabel: String(source.presetLabel || '').trim(),
            audience: fields.includes('audience') ? String(source.audience || '').trim() : '',
            sizes: fields.includes('sizes') ? normalizeStringList(source.sizes) : [],
            colors: fields.includes('colors') ? normalizeStringList(source.colors) : [],
            brands: fields.includes('brands') ? normalizeStringList(source.brands) : [],
            priceBand: fields.includes('priceBand') ? String(source.priceBand || '').trim() : '',
            season: fields.includes('season') ? String(source.season || '').trim() : '',
            fit: fields.includes('fit') ? String(source.fit || '').trim() : '',
            concentration: fields.includes('concentration') ? String(source.concentration || '').trim() : '',
            halalOnly: fields.includes('halalOnly') && Boolean(source.halalOnly),
            pickupCity: fields.includes('pickupCity') ? String(source.pickupCity || '').trim() : '',
            onlyDiscount: fields.includes('onlyDiscount') && Boolean(source.onlyDiscount),
            inStock: fields.includes('inStock') && Boolean(source.inStock)
        });
    }

    function createDefaultState(category) {
        const key = String(category || '').trim();
        return { category: key, query: '', filters: normalizeFilters({}, key), sortBy: 'newest' };
    }

    function normalizeState(raw, category) {
        const key = String(category || (raw && raw.category) || '').trim();
        const source = raw && typeof raw === 'object' ? raw : {};
        return {
            category: key,
            query: String(source.query || '').trim(),
            filters: normalizeFilters(source.filters, key),
            sortBy: normalizeSort(source.sortBy)
        };
    }

    function clone(value) {
        return JSON.parse(JSON.stringify(value));
    }

    function countActiveFilters(state) {
        const filters = normalizeFilters(state && state.filters, state && state.category);
        let count = 0;
        if (filters.subcategory || filters.presetKey)
            count += 1;
        ['sizes', 'colors', 'brands'].forEach(function (key) {
            if (filters[key].length)
                count += 1;
        });
        ['audience', 'priceBand', 'season', 'fit', 'concentration'].forEach(function (key) {
            if (filters[key])
                count += 1;
        });
        if (filters.halalOnly)
            count += 1;
        if (filters.pickupCity)
            count += 1;
        if (filters.onlyDiscount)
            count += 1;
        if (filters.inStock)
            count += 1;
        return count;
    }

    function labelAudience(value) {
        return AUDIENCE_LABELS[value] || String(value || '');
    }

    function labelFit(value) {
        return FIT_LABELS[value] || String(value || '');
    }

    function getPriceBand(value) {
        return PRICE_BANDS.find(function (band) {
            return band.key === value;
        }) || null;
    }

    function normalizeMoney(value) {
        const digits = String(value == null ? '' : value).replace(/[^0-9]/g, '');
        if (!digits)
            return null;
        const amount = Number(digits);
        return Number.isFinite(amount) && amount >= 0 ? Math.round(amount) : null;
    }

    function encodePriceRange(minValue, maxValue) {
        const min = normalizeMoney(minValue);
        const max = normalizeMoney(maxValue);
        if (min === null && max === null)
            return '';
        return `range:${min === null ? '' : min}:${max === null ? '' : max}`;
    }

    function parsePriceFilter(value) {
        const key = String(value || '').trim();
        if (!key)
            return { min: null, max: null, valid: true, custom: false };
        if (key.startsWith('range:')) {
            const parts = key.split(':');
            const min = normalizeMoney(parts[1]);
            const max = normalizeMoney(parts[2]);
            return {
                min: min,
                max: max,
                valid: !(min !== null && max !== null && min > max),
                custom: true
            };
        }
        const band = getPriceBand(key);
        if (!band)
            return { min: null, max: null, valid: false, custom: false };
        return {
            min: Number.isFinite(band.min) && band.min > 0 ? band.min : null,
            max: Number.isFinite(band.max) ? band.max : null,
            valid: true,
            custom: false
        };
    }

    function formatMoney(value) {
        const amount = Number(value);
        return Number.isFinite(amount)
            ? amount.toLocaleString('ru-RU').replace(/\u00a0/g, ' ')
            : '';
    }

    function formatPriceFilterLabel(value) {
        const key = String(value || '').trim();
        const band = getPriceBand(key);
        if (band)
            return band.label;
        const range = parsePriceFilter(key);
        if (!range.valid || (range.min === null && range.max === null))
            return key;
        if (range.min !== null && range.max !== null)
            return `${formatMoney(range.min)}–${formatMoney(range.max)} ₽`;
        if (range.min !== null)
            return `От ${formatMoney(range.min)} ₽`;
        return `До ${formatMoney(range.max)} ₽`;
    }

    function russianProductWord(count) {
        const value = Math.abs(Number(count) || 0);
        const mod100 = value % 100;
        const mod10 = value % 10;
        if (mod100 >= 11 && mod100 <= 14)
            return 'товаров';
        if (mod10 === 1)
            return 'товар';
        if (mod10 >= 2 && mod10 <= 4)
            return 'товара';
        return 'товаров';
    }

    function formatShowProductsLabel(count) {
        const value = Math.max(0, Math.floor(Number(count) || 0));
        return `Показать ${value} ${russianProductWord(value)}`;
    }

    function getActiveFilterEntries(state) {
        const normalized = normalizeState(state);
        const filters = normalized.filters;
        const entries = [];
        if (filters.presetKey)
            entries.push({ key: 'preset', label: filters.presetLabel || filters.presetKey });
        else if (filters.subcategory)
            entries.push({ key: 'subcategory', label: filters.subcategory });
        if (filters.audience)
            entries.push({ key: 'audience', label: labelAudience(filters.audience) });
        if (filters.sizes.length)
            entries.push({ key: 'sizes', label: `Размер: ${filters.sizes.join(', ')}` });
        if (filters.colors.length)
            entries.push({ key: 'colors', label: `Цвет: ${filters.colors.join(', ')}` });
        if (filters.brands.length)
            entries.push({ key: 'brands', label: `Бренд: ${filters.brands.join(', ')}` });
        if (filters.priceBand)
            entries.push({ key: 'priceBand', label: formatPriceFilterLabel(filters.priceBand) });
        if (filters.season)
            entries.push({ key: 'season', label: filters.season });
        if (filters.fit)
            entries.push({ key: 'fit', label: labelFit(filters.fit) });
        if (filters.concentration)
            entries.push({ key: 'concentration', label: filters.concentration });
        if (filters.halalOnly)
            entries.push({ key: 'halalOnly', label: 'Халяль' });
        if (filters.pickupCity)
            entries.push({ key: 'pickupCity', label: filters.pickupCity });
        if (filters.onlyDiscount)
            entries.push({ key: 'onlyDiscount', label: 'Со скидкой' });
        if (filters.inStock)
            entries.push({ key: 'inStock', label: 'В наличии' });
        return entries;
    }

    function normalizeText(value) {
        return String(value || '').trim().toLocaleLowerCase('ru-RU');
    }

    function splitLegacyValues(value) {
        return String(value == null ? '' : value)
            .split(',')
            .map(function (part) { return part.trim(); })
            .filter(Boolean);
    }

    function getAvailableVariants(item) {
        const variants = Array.isArray(item && item.variants) ? item.variants : [];
        return variants.filter(function (variant) {
            return Number(variant && variant.stock || 0) > 0;
        });
    }

    function variantFacetValues(item, field) {
        const variants = getAvailableVariants(item);
        const variantKey = field === 'sizes' ? 'size' : 'color';
        if (variants.length) {
            return normalizeStringList(variants.map(function (variant) {
                return variant && variant[variantKey];
            }));
        }
        return splitLegacyValues(item && item[field]);
    }

    function productMatchesVariantSelections(item, selectedSizes, selectedColors) {
        const sizes = normalizeStringList(selectedSizes);
        const colors = normalizeStringList(selectedColors);
        if (!sizes.length && !colors.length)
            return true;

        const variants = getAvailableVariants(item);
        if (variants.length) {
            return variants.some(function (variant) {
                const size = String(variant && variant.size || '').trim();
                const color = String(variant && variant.color || '').trim();
                return (!sizes.length || sizes.includes(size)) &&
                    (!colors.length || colors.includes(color));
            });
        }

        const legacySizes = splitLegacyValues(item && item.sizes);
        const legacyColors = splitLegacyValues(item && item.colors);
        return (!sizes.length || sizes.some(function (value) { return legacySizes.includes(value); })) &&
            (!colors.length || colors.some(function (value) { return legacyColors.includes(value); }));
    }

    function defaultHasStock(item) {
        const variants = getAvailableVariants(item);
        if (item && item._variantsLoaded && Array.isArray(item.variants) && item.variants.length)
            return variants.length > 0;
        const stock = Number(item && item.stock);
        return (Number.isFinite(stock) && stock > 0) ||
            (item && item.stock === null && !item.size_stock) ||
            (item && item.stock === undefined && !item.size_stock);
    }

    function getDiscount(item) {
        const price = Number(item && item.price);
        const previous = Number(item && item.previous_price);
        if (!Number.isFinite(price) || !Number.isFinite(previous) || previous <= price || previous <= 0)
            return 0;
        return Math.round(((previous - price) / previous) * 100);
    }

    function priceMatchesBand(price, key) {
        if (!key)
            return true;
        const amount = Number(price);
        if (!Number.isFinite(amount))
            return false;
        const range = parsePriceFilter(key);
        if (!range.valid)
            return false;
        if (range.custom) {
            return (range.min === null || amount >= range.min) &&
                (range.max === null || amount <= range.max);
        }
        const band = getPriceBand(key);
        return Boolean(band) && amount >= band.min && amount < band.max;
    }

    function getExtraField(item, key) {
        const extra = item && item.extra_fields;
        return extra && typeof extra === 'object' ? String(extra[key] || '').trim() : '';
    }

    function normalizeBuyerAudience(value) {
        const key = String(value || '').trim().toLowerCase();
        return BUYER_AUDIENCES.includes(key) ? key : '';
    }

    function getProductAudience(item) {
        const direct = getExtraField(item, 'audience').toLowerCase();
        if (PRODUCT_AUDIENCES.includes(direct)) return direct;
        if (String(item && item.category || '').trim().toLowerCase() === 'perfume') {
            const legacy = String(item && item.subcategory || '').trim().toLowerCase();
            return LEGACY_PERFUME_AUDIENCE[legacy] || '';
        }
        return '';
    }

    function matchesAudience(item, audience) {
        const requested = String(audience || '').trim().toLowerCase();
        if (!requested || requested === 'all') return true;
        const productAudience = getProductAudience(item);
        if (requested === 'unisex') return productAudience === 'unisex';
        const buyerAudience = normalizeBuyerAudience(requested);
        if (!buyerAudience) return false;
        if (buyerAudience === 'men') return productAudience === 'men' || productAudience === 'unisex';
        if (buyerAudience === 'women') return productAudience === 'women' || productAudience === 'unisex';
        return productAudience === 'kids';
    }

    function applyCatalogState(items, state, category, options) {
        const normalized = normalizeState(state, category);
        const schema = getCategorySchema(normalized.category);
        const filters = normalized.filters;
        const config = options || {};
        const hasStock = typeof config.hasStock === 'function' ? config.hasStock : defaultHasStock;
        const matchesPreset = typeof config.matchesPreset === 'function'
            ? config.matchesPreset
            : function () { return true; };
        const query = normalizeText(normalized.query);

        let result = (Array.isArray(items) ? items : []).filter(function (item) {
            return String(item && item.category || '') === normalized.category;
        });

        if (query) {
            result = result.filter(function (item) {
                return schema.searchFields.some(function (field) {
                    return normalizeText(item && item[field]).includes(query);
                });
            });
        }
        if (filters.presetKey)
            result = result.filter(function (item) { return matchesPreset(item, normalized.category, filters.presetKey); });
        if (filters.subcategory)
            result = result.filter(function (item) { return String(item && item.subcategory || '') === filters.subcategory; });
        if (filters.audience)
            result = result.filter(function (item) { return matchesAudience(item, filters.audience); });
        if (filters.sizes.length || filters.colors.length)
            result = result.filter(function (item) { return productMatchesVariantSelections(item, filters.sizes, filters.colors); });
        if (filters.brands.length)
            result = result.filter(function (item) { return filters.brands.includes(String(item && item.brand || '').trim()); });
        if (filters.priceBand)
            result = result.filter(function (item) { return priceMatchesBand(item && item.price, filters.priceBand); });
        if (filters.season)
            result = result.filter(function (item) { return getExtraField(item, 'season') === filters.season; });
        if (filters.fit)
            result = result.filter(function (item) { return getExtraField(item, 'fit') === filters.fit; });
        if (filters.concentration)
            result = result.filter(function (item) { return getExtraField(item, 'concentration') === filters.concentration; });
        if (filters.halalOnly)
            result = result.filter(function (item) { return Boolean(item && item.is_halal); });
        if (filters.pickupCity)
            result = result.filter(function (item) { return String(item && item.pickup_city || '') === filters.pickupCity; });
        if (filters.onlyDiscount)
            result = result.filter(function (item) { return getDiscount(item) > 0; });
        if (filters.inStock)
            result = result.filter(function (item) { return Boolean(hasStock(item)); });

        result.sort(function (a, b) {
            if (normalized.sortBy === 'price_asc')
                return Number(a && a.price || 0) - Number(b && b.price || 0);
            if (normalized.sortBy === 'price_desc')
                return Number(b && b.price || 0) - Number(a && a.price || 0);
            if (normalized.sortBy === 'rating') {
                const aRating = Number(a && a._avgStars || 0);
                const bRating = Number(b && b._avgStars || 0);
                const aReviews = Math.max(0, Number(a && a._reviewCount || 0));
                const bReviews = Math.max(0, Number(b && b._reviewCount || 0));
                return bRating - aRating ||
                    bReviews - aReviews ||
                    String(b && b.created_at || '').localeCompare(String(a && a.created_at || ''));
            }
            if (normalized.sortBy === 'discount')
                return getDiscount(b) - getDiscount(a);
            return String(b && b.created_at || '').localeCompare(String(a && a.created_at || ''));
        });
        return result;
    }

    function compareFacetValues(a, b) {
        const aValue = String(a || '');
        const bValue = String(b || '');
        const sizeOrder = ['XXS', 'XS', 'S', 'M', 'L', 'XL', 'XXL', 'XXXL', 'Oversize'];
        const aIndex = sizeOrder.indexOf(aValue);
        const bIndex = sizeOrder.indexOf(bValue);
        if (aIndex >= 0 || bIndex >= 0) {
            if (aIndex < 0) return 1;
            if (bIndex < 0) return -1;
            return aIndex - bIndex;
        }
        const aNumber = Number(aValue.replace(',', '.'));
        const bNumber = Number(bValue.replace(',', '.'));
        if (Number.isFinite(aNumber) && Number.isFinite(bNumber))
            return aNumber - bNumber;
        return aValue.localeCompare(bValue, 'ru');
    }

    function getFacetOptions(category, items) {
        const schema = getCategorySchema(category);
        const list = (Array.isArray(items) ? items : []).filter(function (item) {
            return String(item && item.category || '') === String(category || '');
        });
        const audiences = normalizeStringList(list.map(function (item) { return getProductAudience(item); }))
            .map(function (value) { return { value: value, label: labelAudience(value) }; })
            .sort(function (a, b) { return a.label.localeCompare(b.label, 'ru'); });
        const sizes = normalizeStringList(list.flatMap(function (item) { return variantFacetValues(item, 'sizes'); })).sort(compareFacetValues);
        const colors = normalizeStringList(list.flatMap(function (item) { return variantFacetValues(item, 'colors'); })).sort(compareFacetValues);
        const brands = normalizeStringList(list.map(function (item) { return item && item.brand; })).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        const seasons = normalizeStringList(list.map(function (item) { return getExtraField(item, 'season'); })).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        const fits = normalizeStringList(list.map(function (item) { return getExtraField(item, 'fit'); })).sort(function (a, b) { return labelFit(a).localeCompare(labelFit(b), 'ru'); });
        const concentrations = normalizeStringList(list.map(function (item) { return getExtraField(item, 'concentration'); })).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        const priceBands = PRICE_BANDS
            .filter(function (band) {
                return list.some(function (item) {
                    return priceMatchesBand(item && item.price, band.key);
                });
            })
            .map(function (band) { return { value: band.key, label: band.label }; });

        return {
            schema: schema,
            audience: audiences,
            sizes: sizes,
            colors: colors,
            brands: brands,
            priceBands: priceBands,
            seasons: seasons,
            fits: fits,
            concentrations: concentrations
        };
    }

    function getFacetRenderSignature(category, facets) {
        const safe = facets || {};
        return JSON.stringify({
            category: String(category || ''),
            fields: safe.schema && Array.isArray(safe.schema.fields) ? safe.schema.fields : [],
            available: {
                audience: safe.audience || [],
                sizes: safe.sizes || [],
                colors: safe.colors || [],
                brands: safe.brands || [],
                priceBands: safe.priceBands || [],
                seasons: safe.seasons || [],
                fits: safe.fits || [],
                concentrations: safe.concentrations || []
            }
        });
    }

    function createStore(initial) {
        const states = new Map();
        const drafts = new Map();

        function ensure(category) {
            const key = String(category || '').trim();
            if (!states.has(key))
                states.set(key, normalizeState(initial && initial[key], key));
            return states.get(key);
        }

        function get(category) {
            return clone(ensure(category));
        }

        function setQuery(category, query) {
            const state = ensure(category);
            state.query = String(query || '').trim();
            return get(category);
        }

        function setSort(category, sortBy) {
            const state = ensure(category);
            state.sortBy = normalizeSort(sortBy);
            return get(category);
        }

        function applyFilters(category, patch) {
            const state = ensure(category);
            state.filters = normalizeFilters(Object.assign({}, state.filters, patch || {}), category);
            return get(category);
        }

        function openDraft(category) {
            const state = ensure(category);
            const draft = normalizeFilters(state.filters, category);
            drafts.set(state.category, draft);
            return draft;
        }

        function getDraft(category) {
            const key = String(category || '').trim();
            return drafts.get(key) || openDraft(key);
        }

        function discardDraft(category) {
            drafts.delete(String(category || '').trim());
        }

        function applyDraft(category) {
            const state = ensure(category);
            state.filters = normalizeFilters(getDraft(category), category);
            drafts.delete(state.category);
            return get(category);
        }

        function resetDraft(category) {
            const key = String(category || '').trim();
            const draft = createDefaultFilters(key);
            drafts.set(key, draft);
            return draft;
        }

        function resetFilters(category) {
            const state = ensure(category);
            state.filters = createDefaultFilters(category);
            drafts.delete(state.category);
            return get(category);
        }

        function removeFilter(category, key) {
            const patch = {};
            if (MULTI_FIELDS.has(String(key || ''))) {
                patch[key] = [];
                return applyFilters(category, patch);
            }
            if (String(key || '').includes('::')) {
                const state = ensure(category);
                const parts = String(key).split('::');
                const field = parts.shift();
                const value = parts.join('::');
                if (MULTI_FIELDS.has(field)) {
                    patch[field] = normalizeStringList(state.filters[field]).filter(function (item) {
                        return item !== value;
                    });
                    return applyFilters(category, patch);
                }
            }
            if (key === 'preset') {
                patch.presetKey = '';
                patch.presetLabel = '';
            }
            else if (key === 'subcategory')
                patch.subcategory = '';
            else if (key === 'halalOnly' || key === 'onlyDiscount' || key === 'inStock')
                patch[key] = false;
            else if (key === 'pickupCity')
                patch.pickupCity = '';
            else if (['audience', 'priceBand', 'season', 'fit', 'concentration'].includes(key))
                patch[key] = '';
            return applyFilters(category, patch);
        }

        return {
            get: get,
            setQuery: setQuery,
            setSort: setSort,
            applyFilters: applyFilters,
            openDraft: openDraft,
            getDraft: getDraft,
            discardDraft: discardDraft,
            applyDraft: applyDraft,
            resetDraft: resetDraft,
            resetFilters: resetFilters,
            removeFilter: removeFilter
        };
    }

    function inferFilterSheetCategory() {
        if (typeof document === 'undefined')
            return '';
        const subtitle = String((document.getElementById('dzPlpFilterSubtitle') || {}).textContent || '').toLocaleLowerCase('ru-RU');
        if (subtitle.includes('парфюм')) return 'perfume';
        if (subtitle.includes('аксессуар')) return 'accessories';
        if (subtitle.includes('космет')) return 'beauty';
        if (subtitle.includes('обув')) return 'shoes';
        if (subtitle.includes('одежд')) return 'clothes';

        const pages = [
            ['clothes', 'clothesPage'],
            ['shoes', 'shoesPage'],
            ['beauty', 'beautyPage'],
            ['accessories', 'accessoriesPage'],
            ['perfume', 'perfumePage']
        ];
        const active = pages.find(function (pair) {
            const page = document.getElementById(pair[1]);
            return page && !page.hidden && page.style.display !== 'none';
        });
        return active ? active[0] : '';
    }

    function getAppliedFilters(category) {
        if (typeof window !== 'undefined' && typeof window.getPlpState === 'function') {
            const state = window.getPlpState(category);
            return normalizeFilters(state && state.filters, category);
        }
        return createDefaultFilters(category);
    }

    function ensureFacetDraft(category) {
        const key = String(category || '').trim();
        if (!facetDrafts[key])
            facetDrafts[key] = clone(getAppliedFilters(key));
        return facetDrafts[key];
    }

    function getSheetBody() {
        return typeof document === 'undefined'
            ? null
            : document.getElementById('dzPlpFilterBody');
    }

    function captureSheetScrollTop() {
        const body = getSheetBody();
        if (body)
            pendingSheetScrollTop = body.scrollTop;
        return pendingSheetScrollTop;
    }

    function restorePendingSheetScroll() {
        const body = getSheetBody();
        if (!body || pendingSheetScrollTop === null)
            return;
        const target = pendingSheetScrollTop;
        pendingSheetScrollTop = null;
        body.scrollTop = target;
        if (typeof requestAnimationFrame === 'function') {
            requestAnimationFrame(function () {
                if (body.isConnected)
                    body.scrollTop = target;
            });
        }
    }

    function setFacetValue(category, field, value) {
        const draft = ensureFacetDraft(category);
        const normalized = String(value || '').trim();
        draft[field] = draft[field] === normalized ? '' : normalized;
        if (typeof window !== 'undefined' && typeof window.setPlpDraftFilter === 'function')
            window.setPlpDraftFilter(category, field, draft[field]);
    }

    function toggleFacetValue(category, field, value) {
        const draft = ensureFacetDraft(category);
        const current = normalizeStringList(draft[field]);
        const normalized = String(value || '').trim();
        const next = current.includes(normalized)
            ? current.filter(function (item) { return item !== normalized; })
            : current.concat(normalized);
        draft[field] = next;
        if (typeof window !== 'undefined' && typeof window.setPlpDraftFilter === 'function')
            window.setPlpDraftFilter(category, field, next);
    }

    function createFacetSection(title, field) {
        const section = document.createElement('section');
        section.className = 'dz-plp-sheet-group dz-plp-facet-group';
        section.dataset.dzFacetGroup = field;
        section.dataset.dzFilterKey = field;
        const heading = document.createElement('h3');
        heading.textContent = title;
        section.appendChild(heading);
        return section;
    }

    function createListOption(label, selected, onClick) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'dz-plp-sheet-option';
        button.setAttribute('aria-pressed', selected ? 'true' : 'false');
        const text = document.createElement('span');
        text.textContent = label;
        const check = document.createElement('span');
        check.className = 'dz-plp-sheet-check';
        check.setAttribute('aria-hidden', 'true');
        check.textContent = '✓';
        button.append(text, check);
        button.addEventListener('click', onClick);
        return button;
    }

    function createSingleFacetGroup(category, field, title, options, selectedValue, allLabel) {
        if (!Array.isArray(options) || options.length < 2)
            return null;
        const section = createFacetSection(title, field);
        const list = document.createElement('div');
        list.className = 'dz-plp-sheet-options';
        if (allLabel) {
            list.appendChild(createListOption(allLabel, !selectedValue, function () {
                const draft = ensureFacetDraft(category);
                draft[field] = '';
                if (typeof window.setPlpDraftFilter === 'function')
                    window.setPlpDraftFilter(category, field, '');
            }));
        }
        options.forEach(function (option) {
            const value = typeof option === 'object' ? String(option.value || '') : String(option || '');
            const label = typeof option === 'object' ? String(option.label || value) : value;
            list.appendChild(createListOption(label, selectedValue === value, function () {
                setFacetValue(category, field, value);
            }));
        });
        section.appendChild(list);
        return section;
    }

    function createMultiListFacetGroup(category, field, title, options, selectedValues) {
        if (!Array.isArray(options) || options.length < 2)
            return null;
        const selected = normalizeStringList(selectedValues);
        const section = createFacetSection(title, field);
        const list = document.createElement('div');
        list.className = 'dz-plp-sheet-options';
        options.forEach(function (value) {
            list.appendChild(createListOption(String(value), selected.includes(String(value)), function () {
                toggleFacetValue(category, field, String(value));
            }));
        });
        section.appendChild(list);
        return section;
    }

    function colorSwatch(value) {
        return COLOR_SWATCHES[normalizeText(value)] || '';
    }

    function createChipFacetGroup(category, field, title, options, selectedValues, withSwatch) {
        if (!Array.isArray(options) || options.length < 2)
            return null;
        const selected = normalizeStringList(selectedValues);
        const section = createFacetSection(title, field);
        const grid = document.createElement('div');
        grid.className = 'dz-plp-facet-chip-grid';

        options.forEach(function (value) {
            const textValue = String(value);
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'dz-plp-facet-chip';
            button.setAttribute('aria-pressed', selected.includes(textValue) ? 'true' : 'false');
            if (withSwatch) {
                const swatchColor = colorSwatch(textValue);
                if (swatchColor) {
                    const swatch = document.createElement('span');
                    swatch.className = 'dz-plp-color-swatch';
                    swatch.style.background = swatchColor;
                    swatch.setAttribute('aria-hidden', 'true');
                    button.appendChild(swatch);
                }
            }
            const label = document.createElement('span');
            label.textContent = textValue;
            button.appendChild(label);
            button.addEventListener('click', function () {
                toggleFacetValue(category, field, textValue);
            });
            grid.appendChild(button);
        });

        section.appendChild(grid);
        return section;
    }

    function setTextIfChanged(node, value) {
        if (node && node.textContent !== value)
            node.textContent = value;
    }

    function updateApplyLabelForDraft(category, draft, valid) {
        const apply = document.getElementById('dzPlpFilterApply');
        if (!apply)
            return;

        if (valid === false) {
            apply.disabled = true;
            setTextIfChanged(apply, 'Проверьте цену');
            return;
        }

        apply.disabled = false;
        let count = null;
        const state = typeof window.getPlpState === 'function'
            ? window.getPlpState(category)
            : createDefaultState(category);
        state.filters = normalizeFilters(draft, category);
        const catalog = Array.isArray(window._catalog) ? window._catalog : [];

        try {
            const filtered = typeof window.applyCategoryFilters === 'function'
                ? window.applyCategoryFilters(catalog, category, state)
                : applyCatalogState(catalog, state, category);
            count = Array.isArray(filtered) ? filtered.length : null;
        }
        catch (_) {
            count = null;
        }

        if (count === null) {
            const match = String(apply.textContent || '').match(/\d+/);
            count = match ? Number(match[0]) : 0;
        }
        setTextIfChanged(apply, formatShowProductsLabel(count));
    }

    function createPriceFacetGroup(category, quickOptions, selectedValue) {
        const section = createFacetSection('Цена', 'priceBand');
        section.classList.add('dz-plp-price-group');

        const range = parsePriceFilter(selectedValue);
        const fields = document.createElement('div');
        fields.className = 'dz-plp-price-fields';

        const minWrap = document.createElement('label');
        minWrap.className = 'dz-plp-price-field';
        const maxWrap = document.createElement('label');
        maxWrap.className = 'dz-plp-price-field';

        const minCaption = document.createElement('span');
        minCaption.textContent = 'От, ₽';
        const maxCaption = document.createElement('span');
        maxCaption.textContent = 'До, ₽';

        const minInput = document.createElement('input');
        minInput.className = 'dz-plp-price-input';
        minInput.type = 'text';
        minInput.inputMode = 'numeric';
        minInput.autocomplete = 'off';
        minInput.setAttribute('aria-label', 'Цена от');
        minInput.value = range.min === null ? '' : String(range.min);

        const maxInput = document.createElement('input');
        maxInput.className = 'dz-plp-price-input';
        maxInput.type = 'text';
        maxInput.inputMode = 'numeric';
        maxInput.autocomplete = 'off';
        maxInput.setAttribute('aria-label', 'Цена до');
        maxInput.value = range.max === null ? '' : String(range.max);

        minWrap.append(minCaption, minInput);
        maxWrap.append(maxCaption, maxInput);
        fields.append(minWrap, maxWrap);
        section.appendChild(fields);

        const error = document.createElement('div');
        error.className = 'dz-plp-price-error';
        error.textContent = 'Минимальная цена должна быть не выше максимальной';
        error.hidden = true;
        section.appendChild(error);

        const presets = document.createElement('div');
        presets.className = 'dz-plp-price-presets';

        (quickOptions || []).slice(0, 3).forEach(function (option) {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'dz-plp-price-preset';
            button.textContent = option.label;
            button.dataset.priceValue = option.value;
            button.setAttribute('aria-pressed', selectedValue === option.value ? 'true' : 'false');
            button.addEventListener('click', function () {
                const draft = ensureFacetDraft(category);
                draft.priceBand = option.value;
                if (typeof window.setPlpDraftFilter === 'function')
                    window.setPlpDraftFilter(category, 'priceBand', option.value);
            });
            presets.appendChild(button);
        });

        if (presets.childElementCount)
            section.appendChild(presets);

        function onInput() {
            const token = encodePriceRange(minInput.value, maxInput.value);
            const parsed = parsePriceFilter(token);
            const draft = ensureFacetDraft(category);
            draft.priceBand = token;
            const invalid = !parsed.valid;
            fields.classList.toggle('is-invalid', invalid);
            error.hidden = !invalid;
            presets.querySelectorAll('.dz-plp-price-preset').forEach(function (button) {
                button.setAttribute('aria-pressed', 'false');
            });
            updateApplyLabelForDraft(category, draft, !invalid);
        }

        minInput.addEventListener('input', onInput);
        maxInput.addEventListener('input', onInput);
        return section;
    }

    function identifyBaseGroup(group) {
        if (group.dataset.dzFilterKey)
            return group.dataset.dzFilterKey;
        if (group.dataset.dzFacetGroup)
            return group.dataset.dzFacetGroup;
        if (group.dataset.dzPlpRole === 'subcategory')
            return 'subcategory';

        const heading = group.querySelector('h3');
        const title = String(heading && heading.textContent || '').trim();
        if (title === 'Категория' || title === 'Для кого')
            return 'subcategory';
        if (title === 'Предложения')
            return 'onlyDiscount';
        if (title === 'Наличие')
            return 'inStock';
        if (title === 'Город самовывоза')
            return 'pickupCity';
        if (title === 'Особенности')
            return 'halalOnly';
        return '';
    }

    function selectionCountForKey(draft, key) {
        if (!draft)
            return 0;
        if (MULTI_FIELDS.has(key))
            return normalizeStringList(draft[key]).length;
        if (key === 'halalOnly' || key === 'onlyDiscount' || key === 'inStock')
            return draft[key] ? 1 : 0;
        return draft[key] ? 1 : 0;
    }

    function expandedSet(category) {
        const key = String(category || '').trim();
        if (!expandedFacetGroups[key])
            expandedFacetGroups[key] = new Set();
        return expandedFacetGroups[key];
    }

    function sameNodeOrder(currentOrder, desiredOrder) {
        if (!Array.isArray(currentOrder) || !Array.isArray(desiredOrder) || currentOrder.length !== desiredOrder.length)
            return false;
        return currentOrder.every(function (node, index) {
            return node === desiredOrder[index];
        });
    }

    function applyFacetOrderAndCollapse(category) {
        const body = getSheetBody();
        if (!body)
            return;

        const order = getFacetOrder(category);
        const draft = ensureFacetDraft(category);
        const groups = Array.from(body.querySelectorAll(':scope > .dz-plp-sheet-group'));
        const mapped = new Map();
        const unknown = [];

        groups.forEach(function (group) {
            const key = identifyBaseGroup(group);
            if (key) {
                group.dataset.dzFilterKey = key;
                if (!mapped.has(key))
                    mapped.set(key, group);
            }
            else {
                unknown.push(group);
            }
        });

        const desiredOrder = order
            .map(function (key) { return mapped.get(key); })
            .filter(Boolean)
            .concat(unknown);

        const currentOrder = groups.slice();
        if (!sameNodeOrder(currentOrder, desiredOrder)) {
            desiredOrder.forEach(function (group) {
                body.appendChild(group);
            });
        }

        const expanded = expandedSet(category);
        desiredOrder.forEach(function (group) {
            const key = group.dataset.dzFilterKey;
            const heading = group.querySelector('h3');
            if (!key || !heading || !SECONDARY_FACETS.has(key))
                return;

            group.classList.add('dz-plp-collapsible');
            const isExpanded = expanded.has(key);
            group.classList.toggle('is-collapsed', !isExpanded);
            group.classList.toggle('is-expanded', isExpanded);
            heading.setAttribute('role', 'button');
            heading.setAttribute('tabindex', '0');
            heading.setAttribute('aria-expanded', isExpanded ? 'true' : 'false');

            let badge = heading.querySelector('.dz-plp-group-count');
            const count = selectionCountForKey(draft, key);
            if (!badge) {
                badge = document.createElement('span');
                badge.className = 'dz-plp-group-count';
                heading.appendChild(badge);
            }
            setTextIfChanged(badge, count ? String(count) : '');
            badge.hidden = !count;

            if (!heading.dataset.dzCollapseBound) {
                const toggle = function () {
                    const nowExpanded = group.classList.contains('is-collapsed');
                    group.classList.toggle('is-collapsed', !nowExpanded);
                    group.classList.toggle('is-expanded', nowExpanded);
                    heading.setAttribute('aria-expanded', nowExpanded ? 'true' : 'false');
                    if (nowExpanded)
                        expanded.add(key);
                    else
                        expanded.delete(key);
                };
                heading.addEventListener('click', toggle);
                heading.addEventListener('keydown', function (event) {
                    if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        toggle();
                    }
                });
                heading.dataset.dzCollapseBound = '1';
            }
        });
    }

    function injectFacetGroups(category) {
        if (typeof document === 'undefined')
            return;
        const body = getSheetBody();
        if (!body)
            return;
        if (body.dataset && body.dataset.dzFilterRuntimeOwner)
            return;

        const allItems = Array.isArray(window._catalog)
            ? window._catalog.filter(function (item) { return item && item.category === category; })
            : [];

        const facets = getFacetOptions(category, allItems);
        const draft = ensureFacetDraft(category);
        const signature = getFacetRenderSignature(category, facets);
        const existing = body.querySelector('[data-dz-facet-group]');

        if (existing && body.dataset.dzFacetSignature === signature) {
            applyFacetOrderAndCollapse(category);
            return;
        }

        body.querySelectorAll('[data-dz-facet-group]').forEach(function (node) {
            node.remove();
        });
        body.dataset.dzFacetSignature = signature;

        const fields = facets.schema.fields;
        const sections = [];

        if (fields.includes('audience'))
            sections.push(createSingleFacetGroup(category, 'audience', 'Для кого', facets.audience, draft.audience, 'Все'));
        if (fields.includes('sizes'))
            sections.push(createChipFacetGroup(category, 'sizes', 'Размер', facets.sizes, draft.sizes, false));
        if (fields.includes('colors'))
            sections.push(createChipFacetGroup(category, 'colors', 'Цвет', facets.colors, draft.colors, true));
        if (fields.includes('brands'))
            sections.push(createMultiListFacetGroup(category, 'brands', 'Бренд', facets.brands, draft.brands));
        if (fields.includes('priceBand'))
            sections.push(createPriceFacetGroup(category, facets.priceBands, draft.priceBand));
        if (fields.includes('season'))
            sections.push(createSingleFacetGroup(category, 'season', 'Сезон', facets.seasons, draft.season, 'Все'));
        if (fields.includes('fit')) {
            const fitOptions = facets.fits.map(function (value) {
                return { value: value, label: labelFit(value) };
            });
            sections.push(createSingleFacetGroup(category, 'fit', 'Посадка', fitOptions, draft.fit, 'Все'));
        }
        if (fields.includes('concentration'))
            sections.push(createSingleFacetGroup(category, 'concentration', 'Концентрация', facets.concentrations, draft.concentration, 'Все'));

        sections.filter(Boolean).forEach(function (section) {
            body.appendChild(section);
        });
        applyFacetOrderAndCollapse(category);
    }

    function patchMarketplaceFacetHooks() {
        if (typeof window === 'undefined' || window.__DZ_PLP_FACET_HOOKS__)
            return;
        window.__DZ_PLP_FACET_HOOKS__ = BUILD;

        if (typeof window.setPlpDraftFilter === 'function') {
            const originalSet = window.setPlpDraftFilter;
            window.setPlpDraftFilter = function (category, key, value) {
                captureSheetScrollTop();
                const draft = ensureFacetDraft(category);
                draft[key] = MULTI_FIELDS.has(key) ? normalizeStringList(value) : value;
                if (key === 'subcategory') {
                    draft.presetKey = '';
                    draft.presetLabel = '';
                }
                return originalSet.apply(this, arguments);
            };
        }

        if (typeof window.togglePlpDraftFilter === 'function') {
            const originalToggle = window.togglePlpDraftFilter;
            window.togglePlpDraftFilter = function (category, key) {
                captureSheetScrollTop();
                const draft = ensureFacetDraft(category);
                draft[key] = !draft[key];
                return originalToggle.apply(this, arguments);
            };
        }

        if (typeof window.openPlpFilterSheet === 'function') {
            const originalOpen = window.openPlpFilterSheet;
            window.openPlpFilterSheet = function (category) {
                pendingSheetScrollTop = null;
                facetDrafts[String(category || '')] = clone(getAppliedFilters(category));
                return originalOpen.apply(this, arguments);
            };
        }

        if (typeof window.resetPlpDraft === 'function') {
            const originalReset = window.resetPlpDraft;
            window.resetPlpDraft = function () {
                captureSheetScrollTop();
                const category = inferFilterSheetCategory();
                if (category)
                    facetDrafts[category] = createDefaultFilters(category);
                return originalReset.apply(this, arguments);
            };
        }

        if (typeof window.applyPlpDraft === 'function') {
            const originalApply = window.applyPlpDraft;
            window.applyPlpDraft = function () {
                const category = inferFilterSheetCategory();
                const draft = category ? facetDrafts[category] : null;
                if (category && draft && typeof window.setPlpDraftFilter === 'function')
                    window.setPlpDraftFilter(category, 'priceBand', draft.priceBand || '');
                const result = originalApply.apply(this, arguments);
                if (category)
                    delete facetDrafts[category];
                pendingSheetScrollTop = null;
                return result;
            };
        }

        if (typeof window.closePlpFilterSheet === 'function') {
            const originalClose = window.closePlpFilterSheet;
            window.closePlpFilterSheet = function () {
                const category = inferFilterSheetCategory();
                const result = originalClose.apply(this, arguments);
                if (category)
                    delete facetDrafts[category];
                pendingSheetScrollTop = null;
                return result;
            };
        }
    }

    function polishFilterSheetPresentation() {
        if (typeof document === 'undefined')
            return '';

        const body = getSheetBody();
        const subtitle = document.getElementById('dzPlpFilterSubtitle');
        const apply = document.getElementById('dzPlpFilterApply');
        if (!body)
            return '';
        if (body.dataset && body.dataset.dzFilterRuntimeOwner)
            return '';

        const category = inferFilterSheetCategory();
        if (!category)
            return '';

        const presentation = getCategoryPresentation(category);
        const groups = Array.from(body.querySelectorAll('.dz-plp-sheet-group'));
        const subcategoryGroup = groups.find(function (group) {
            if (group.dataset.dzPlpRole === 'subcategory')
                return true;
            const heading = group.querySelector('h3');
            return Boolean(heading && String(heading.textContent || '').trim() === 'Категория');
        });

        if (subcategoryGroup) {
            subcategoryGroup.dataset.dzPlpRole = 'subcategory';
            subcategoryGroup.dataset.dzFilterKey = 'subcategory';
            const heading = subcategoryGroup.querySelector('h3');
            if (heading && heading.textContent !== presentation.subcategoryTitle)
                heading.textContent = presentation.subcategoryTitle;
            const firstLabel = subcategoryGroup.querySelector('.dz-plp-sheet-option > span:first-child');
            if (firstLabel && firstLabel.textContent !== presentation.allLabel)
                firstLabel.textContent = presentation.allLabel;
        }

        const correctSubtitle = FILTER_SHEET_SUBTITLES[category];
        if (subtitle && correctSubtitle && subtitle.textContent !== correctSubtitle)
            subtitle.textContent = correctSubtitle;

        injectFacetGroups(category);
        applyFacetOrderAndCollapse(category);

        const draft = ensureFacetDraft(category);
        updateApplyLabelForDraft(category, draft, parsePriceFilter(draft.priceBand).valid);

        if (apply && !apply.disabled) {
            const match = String(apply.textContent || '').match(/\d+/);
            if (match)
                setTextIfChanged(apply, formatShowProductsLabel(Number(match[0])));
        }

        document.documentElement.dataset.dzPlpSheetPolish = BUILD;
        restorePendingSheetScroll();
        return category;
    }

    function mountFilterSheetPresentation() {
        if (typeof document === 'undefined' || typeof MutationObserver === 'undefined')
            return;

        const start = function () {
            if (!document.body)
                return;

            patchMarketplaceFacetHooks();

            let scheduled = false;
            const schedulePolish = function () {
                if (scheduled)
                    return;
                scheduled = true;
                requestAnimationFrame(function () {
                    scheduled = false;
                    polishFilterSheetPresentation();
                });
            };

            const observer = new MutationObserver(schedulePolish);
            observer.observe(document.body, {
                childList: true,
                subtree: true,
                attributes: true,
                attributeFilter: ['class']
            });
            schedulePolish();
        };

        if (document.readyState === 'loading')
            document.addEventListener('DOMContentLoaded', start, { once: true });
        else
            start();
    }

    mountFilterSheetPresentation();

    return {
        BUILD: BUILD,
        CATEGORY_SCHEMAS: CATEGORY_SCHEMAS,
        PRICE_BANDS: PRICE_BANDS,
        BUYER_AUDIENCES: BUYER_AUDIENCES,
        PRODUCT_AUDIENCES: PRODUCT_AUDIENCES,
        normalizeBuyerAudience: normalizeBuyerAudience,
        labelAudience: labelAudience,
        getProductAudience: getProductAudience,
        matchesAudience: matchesAudience,
        getCategorySchema: getCategorySchema,
        getCategoryPresentation: getCategoryPresentation,
        createFilterSheetContext: createFilterSheetContext,
        getFacetOrder: getFacetOrder,
        createDefaultFilters: createDefaultFilters,
        createDefaultState: createDefaultState,
        normalizeState: normalizeState,
        countActiveFilters: countActiveFilters,
        getActiveFilterEntries: getActiveFilterEntries,
        encodePriceRange: encodePriceRange,
        formatPriceFilterLabel: formatPriceFilterLabel,
        formatShowProductsLabel: formatShowProductsLabel,
        getFacetOptions: getFacetOptions,
        getFacetRenderSignature: getFacetRenderSignature,
        applyCatalogState: applyCatalogState,
        createStore: createStore,
        polishFilterSheetPresentation: polishFilterSheetPresentation,
        injectFacetGroups: injectFacetGroups,
        applyFacetOrderAndCollapse: applyFacetOrderAndCollapse,
        setFacetValue: setFacetValue,
        toggleFacetValue: toggleFacetValue
    };
});
