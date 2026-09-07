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

    const AUDIENCE_LABELS = Object.freeze({
        men: 'Мужской',
        women: 'Женский',
        unisex: 'Унисекс',
        kids: 'Детский'
    });

    const FIT_LABELS = Object.freeze({
        Regular: 'Классическая',
        Loose: 'Свободная',
        Slim: 'Приталенная',
        Oversize: 'Оверсайз'
    });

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

    const SORT_VALUES = new Set(['newest', 'price_asc', 'price_desc', 'discount']);
    const MULTI_FIELDS = new Set(['sizes', 'colors', 'brands']);
    const facetDrafts = Object.create(null);

    function getCategorySchema(category) {
        const key = String(category || '').trim();
        return CATEGORY_SCHEMAS[key] || Object.freeze({
            category: key || 'catalog',
            fields: Object.freeze(['subcategory', 'brands', 'priceBand', 'onlyDiscount', 'inStock', 'pickupCity']),
            searchFields: Object.freeze(['name', 'brand', 'article', 'description'])
        });
    }

    function getCategoryPresentation(category) {
        const key = String(category || '').trim();
        const presentation = CATEGORY_PRESENTATION[key] || CATEGORY_PRESENTATION.clothes;
        return {
            subcategoryTitle: presentation.subcategoryTitle,
            allLabel: presentation.allLabel
        };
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
        const defaults = createDefaultFilters(category);
        const result = {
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
        count += filters.sizes.length + filters.colors.length + filters.brands.length;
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
        return PRICE_BANDS.find(function (band) { return band.key === value; }) || null;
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
        if (filters.audience)
            entries.push({ key: 'audience', label: labelAudience(filters.audience) });
        filters.sizes.forEach(function (value) {
            entries.push({ key: `sizes::${value}`, label: `Размер ${value}` });
        });
        filters.colors.forEach(function (value) {
            entries.push({ key: `colors::${value}`, label: `Цвет ${value}` });
        });
        filters.brands.forEach(function (value) {
            entries.push({ key: `brands::${value}`, label: value });
        });
        if (filters.priceBand) {
            const band = getPriceBand(filters.priceBand);
            entries.push({ key: 'priceBand', label: band ? band.label : filters.priceBand });
        }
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
            return normalizeStringList(variants.map(function (variant) { return variant && variant[variantKey]; }));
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
                const sizeMatch = !sizes.length || sizes.includes(size);
                const colorMatch = !colors.length || colors.includes(color);
                return sizeMatch && colorMatch;
            });
        }

        const legacySizes = splitLegacyValues(item && item.sizes);
        const legacyColors = splitLegacyValues(item && item.colors);
        const sizeMatch = !sizes.length || sizes.some(function (value) { return legacySizes.includes(value); });
        const colorMatch = !colors.length || colors.some(function (value) { return legacyColors.includes(value); });
        return sizeMatch && colorMatch;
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
        const band = getPriceBand(key);
        const amount = Number(price);
        if (!band || !Number.isFinite(amount))
            return false;
        return amount >= band.min && amount < band.max;
    }

    function getExtraField(item, key) {
        const extra = item && item.extra_fields;
        return extra && typeof extra === 'object' ? String(extra[key] || '').trim() : '';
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
        if (filters.audience)
            result = result.filter(function (item) { return getExtraField(item, 'audience') === filters.audience; });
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
        const audiences = normalizeStringList(list.map(function (item) { return getExtraField(item, 'audience'); }))
            .map(function (value) { return { value: value, label: labelAudience(value) }; })
            .sort(function (a, b) { return a.label.localeCompare(b.label, 'ru'); });
        const sizes = normalizeStringList(list.flatMap(function (item) { return variantFacetValues(item, 'sizes'); })).sort(compareFacetValues);
        const colors = normalizeStringList(list.flatMap(function (item) { return variantFacetValues(item, 'colors'); })).sort(compareFacetValues);
        const brands = normalizeStringList(list.map(function (item) { return item && item.brand; })).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        const seasons = normalizeStringList(list.map(function (item) { return getExtraField(item, 'season'); })).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        const fits = normalizeStringList(list.map(function (item) { return getExtraField(item, 'fit'); })).sort(function (a, b) { return labelFit(a).localeCompare(labelFit(b), 'ru'); });
        const concentrations = normalizeStringList(list.map(function (item) { return getExtraField(item, 'concentration'); })).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        const priceBands = PRICE_BANDS.filter(function (band) {
            return list.some(function (item) { return priceMatchesBand(item && item.price, band.key); });
        }).map(function (band) { return { value: band.key, label: band.label }; });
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
            if (String(key || '').includes('::')) {
                const parts = String(key).split('::');
                const field = parts.shift();
                const value = parts.join('::');
                if (MULTI_FIELDS.has(field)) {
                    patch[field] = normalizeStringList(state.filters[field]).filter(function (item) { return item !== value; });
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

    function injectFacetGroups(category) {
        if (typeof document === 'undefined')
            return;
        const body = document.getElementById('dzPlpFilterBody');
        if (!body)
            return;
        const allItems = Array.isArray(window._catalog)
            ? window._catalog.filter(function (item) { return item && item.category === category; })
            : [];
        const facets = getFacetOptions(category, allItems);
        const draft = ensureFacetDraft(category);
        const signature = JSON.stringify({
            category: category,
            audience: draft.audience,
            sizes: draft.sizes,
            colors: draft.colors,
            brands: draft.brands,
            priceBand: draft.priceBand,
            season: draft.season,
            fit: draft.fit,
            concentration: draft.concentration,
            available: {
                audience: facets.audience,
                sizes: facets.sizes,
                colors: facets.colors,
                brands: facets.brands,
                priceBands: facets.priceBands,
                seasons: facets.seasons,
                fits: facets.fits,
                concentrations: facets.concentrations
            }
        });
        const existing = body.querySelector('[data-dz-facet-group]');
        if (existing && body.dataset.dzFacetSignature === signature)
            return;
        body.querySelectorAll('[data-dz-facet-group]').forEach(function (node) { node.remove(); });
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
            sections.push(createSingleFacetGroup(category, 'priceBand', 'Цена', facets.priceBands, draft.priceBand, 'Любая цена'));
        if (fields.includes('season'))
            sections.push(createSingleFacetGroup(category, 'season', 'Сезон', facets.seasons, draft.season, 'Все'));
        if (fields.includes('fit')) {
            const fitOptions = facets.fits.map(function (value) { return { value: value, label: labelFit(value) }; });
            sections.push(createSingleFacetGroup(category, 'fit', 'Посадка', fitOptions, draft.fit, 'Все'));
        }
        if (fields.includes('concentration'))
            sections.push(createSingleFacetGroup(category, 'concentration', 'Концентрация', facets.concentrations, draft.concentration, 'Все'));

        const useful = sections.filter(Boolean);
        if (!useful.length)
            return;
        const proposalAnchor = Array.from(body.querySelectorAll('.dz-plp-sheet-group')).find(function (group) {
            const heading = group.querySelector('h3');
            return heading && String(heading.textContent || '').trim() === 'Предложения';
        }) || null;
        useful.forEach(function (section) {
            body.insertBefore(section, proposalAnchor);
        });
    }

    function patchMarketplaceFacetHooks() {
        if (typeof window === 'undefined' || window.__DZ_PLP_FACET_HOOKS__)
            return;
        window.__DZ_PLP_FACET_HOOKS__ = true;

        if (typeof window.openPlpFilterSheet === 'function') {
            const originalOpen = window.openPlpFilterSheet;
            window.openPlpFilterSheet = function (category) {
                facetDrafts[String(category || '')] = clone(getAppliedFilters(category));
                return originalOpen.apply(this, arguments);
            };
        }
        if (typeof window.resetPlpDraft === 'function') {
            const originalReset = window.resetPlpDraft;
            window.resetPlpDraft = function () {
                const category = inferFilterSheetCategory();
                if (category)
                    facetDrafts[category] = createDefaultFilters(category);
                return originalReset.apply(this, arguments);
            };
        }
        if (typeof window.closePlpFilterSheet === 'function') {
            const originalClose = window.closePlpFilterSheet;
            window.closePlpFilterSheet = function () {
                const category = inferFilterSheetCategory();
                const result = originalClose.apply(this, arguments);
                if (category)
                    delete facetDrafts[category];
                return result;
            };
        }
        if (typeof window.applyPlpFilterSheet === 'function') {
            const originalApply = window.applyPlpFilterSheet;
            window.applyPlpFilterSheet = function () {
                const category = inferFilterSheetCategory();
                const result = originalApply.apply(this, arguments);
                if (category)
                    delete facetDrafts[category];
                return result;
            };
        }
    }

    function polishFilterSheetPresentation() {
        if (typeof document === 'undefined')
            return '';
        const body = document.getElementById('dzPlpFilterBody');
        const subtitle = document.getElementById('dzPlpFilterSubtitle');
        if (!body)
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
        document.documentElement.dataset.dzPlpSheetPolish = 'UI16C.2';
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
            observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
            schedulePolish();
        };
        if (document.readyState === 'loading')
            document.addEventListener('DOMContentLoaded', start, { once: true });
        else
            start();
    }

    mountFilterSheetPresentation();

    return {
        CATEGORY_SCHEMAS: CATEGORY_SCHEMAS,
        PRICE_BANDS: PRICE_BANDS,
        getCategorySchema: getCategorySchema,
        getCategoryPresentation: getCategoryPresentation,
        createDefaultFilters: createDefaultFilters,
        createDefaultState: createDefaultState,
        normalizeState: normalizeState,
        countActiveFilters: countActiveFilters,
        getActiveFilterEntries: getActiveFilterEntries,
        getFacetOptions: getFacetOptions,
        applyCatalogState: applyCatalogState,
        createStore: createStore,
        polishFilterSheetPresentation: polishFilterSheetPresentation,
        injectFacetGroups: injectFacetGroups,
        setFacetValue: setFacetValue,
        toggleFacetValue: toggleFacetValue
    };
});
