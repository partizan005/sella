(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports)
        module.exports = api;
    if (root)
        root.DZ_PLP_FILTERS = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
    'use strict';

    const CATEGORY_SCHEMAS = Object.freeze({
        clothes: Object.freeze({
            category: 'clothes',
            fields: Object.freeze(['subcategory', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        shoes: Object.freeze({
            category: 'shoes',
            fields: Object.freeze(['subcategory', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        beauty: Object.freeze({
            category: 'beauty',
            fields: Object.freeze(['subcategory', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        accessories: Object.freeze({
            category: 'accessories',
            fields: Object.freeze(['subcategory', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        }),
        perfume: Object.freeze({
            category: 'perfume',
            fields: Object.freeze(['subcategory', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        })
    });
    const SORT_VALUES = new Set(['newest', 'price_asc', 'price_desc', 'discount']);

    function getCategorySchema(category) {
        const key = String(category || '').trim();
        return CATEGORY_SCHEMAS[key] || Object.freeze({
            category: key || 'catalog',
            fields: Object.freeze(['subcategory', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        });
    }

    function createDefaultFilters(category) {
        const schema = getCategorySchema(category);
        return {
            subcategory: '',
            presetKey: '',
            presetLabel: '',
            halalOnly: false,
            pickupCity: '',
            onlyDiscount: false,
            inStock: false,
            _schema: schema.category
        };
    }

    function normalizeSort(value) {
        return SORT_VALUES.has(value) ? value : 'newest';
    }

    function normalizeFilters(raw, category) {
        const source = raw && typeof raw === 'object' ? raw : {};
        const fields = getCategorySchema(category).fields;
        const defaults = createDefaultFilters(category);
        const result = {
            subcategory: String(source.subcategory || '').trim(),
            presetKey: String(source.presetKey || '').trim(),
            presetLabel: String(source.presetLabel || '').trim(),
            halalOnly: fields.includes('halalOnly') && Boolean(source.halalOnly),
            pickupCity: fields.includes('pickupCity') ? String(source.pickupCity || '').trim() : '',
            onlyDiscount: fields.includes('onlyDiscount') && Boolean(source.onlyDiscount),
            inStock: fields.includes('inStock') && Boolean(source.inStock)
        };
        return Object.assign(defaults, result);
    }

    function createDefaultState(category) {
        const key = String(category || '').trim();
        return {
            category: key,
            query: '',
            filters: normalizeFilters({}, key),
            sortBy: 'newest'
        };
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

    function getActiveFilterEntries(state) {
        const normalized = normalizeState(state);
        const filters = normalized.filters;
        const entries = [];
        if (filters.presetKey) {
            entries.push({ key: 'preset', label: filters.presetLabel || filters.presetKey });
        }
        else if (filters.subcategory) {
            entries.push({ key: 'subcategory', label: filters.subcategory });
        }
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

    function defaultHasStock(item) {
        const stock = Number(item && item.stock);
        if (item && item._variantsLoaded)
            return Number.isFinite(stock) && stock > 0;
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

    function applyCatalogState(items, state, category, options) {
        const normalized = normalizeState(state, category);
        const schema = getCategorySchema(normalized.category);
        const filters = normalized.filters;
        const config = options || {};
        const hasStock = typeof config.hasStock === 'function' ? config.hasStock : defaultHasStock;
        const matchesPreset = typeof config.matchesPreset === 'function' ? config.matchesPreset : function () { return true; };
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
            if (normalized.sortBy === 'discount')
                return getDiscount(b) - getDiscount(a);
            return String(b && b.created_at || '').localeCompare(String(a && a.created_at || ''));
        });
        return result;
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
            const draft = getDraft(category);
            state.filters = normalizeFilters(draft, category);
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
            const state = ensure(category);
            const patch = {};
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

    return {
        CATEGORY_SCHEMAS: CATEGORY_SCHEMAS,
        getCategorySchema: getCategorySchema,
        createDefaultFilters: createDefaultFilters,
        createDefaultState: createDefaultState,
        normalizeState: normalizeState,
        countActiveFilters: countActiveFilters,
        getActiveFilterEntries: getActiveFilterEntries,
        applyCatalogState: applyCatalogState,
        createStore: createStore
    };
});
