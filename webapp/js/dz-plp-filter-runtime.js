/* DZ LAUNCH-4E.4 — Filter Authority Recovery
 * Restores the UI16C PLP sheet owner as a late-bound runtime.
 * DZ_PLP_FILTERS remains the schema/filtering authority; this file owns wiring.
 */
(function (root, factory) {
    'use strict';
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        root.DZ_PLP_FILTER_RUNTIME = api;
        api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'PILOT3.1.6';
    const filterApi = root && root.DZ_PLP_FILTERS;
    const filterStore = filterApi && typeof filterApi.createStore === 'function'
        ? filterApi.createStore()
        : null;

    let installed = false;
    let activeCategory = '';
    let sheetCategory = '';
    let sheetContext = null;
    const originals = {};

    function clean(value) {
        return String(value == null ? '' : value).trim();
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
                root.DZ_ICONS.render(root.document);
            } else if (typeof root.renderLucide === 'function') {
                root.renderLucide();
            }
        } catch (_) {}
    }

    function categoryPageId(category) {
        const key = clean(category);
        if (!key || key === 'discounts') return '';
        if (typeof root.buyerCategoryPageId === 'function') {
            return clean(root.buyerCategoryPageId(key));
        }
        const fixed = {
            clothes: 'clothesPage',
            beauty: 'beautyPage',
            shoes: 'shoesPage',
            accessories: 'accessoriesPage',
            perfume: 'perfumePage'
        };
        return fixed[key] || '';
    }

    function categoryGridId(category) {
        const key = clean(category);
        if (typeof root.buyerCategoryGridId === 'function') {
            return clean(root.buyerCategoryGridId(key));
        }
        const fixed = {
            clothes: 'clothesGrid',
            beauty: 'beautyGrid',
            shoes: 'shoesGrid',
            accessories: 'accessoriesGrid',
            perfume: 'perfumeGrid'
        };
        return fixed[key] || '';
    }

    function categoryLabel(category) {
        const key = clean(category);
        const registry = root.DZ_TAXONOMY_REGISTRY;
        if (registry && typeof registry.get === 'function') {
            const row = registry.get(key);
            if (row && row.title) return clean(row.title);
        }
        return {
            clothes: 'Одежда',
            beauty: 'Косметика',
            shoes: 'Обувь',
            accessories: 'Аксессуары',
            perfume: 'Парфюмерия'
        }[key] || key || 'Каталог';
    }

    function isSupportedCategory(category) {
        const key = clean(category);
        if (!key || key === 'discounts' || !filterApi || !filterStore) return false;
        if (!categoryPageId(key)) return false;
        try {
            const schema = filterApi.getCategorySchema(key);
            return Boolean(schema && Array.isArray(schema.fields));
        } catch (_) {
            return false;
        }
    }

    function inferVisibleCategory() {
        if (isSupportedCategory(activeCategory)) return activeCategory;

        const dynamic = root.document.getElementById('dynamicCategoryPage');
        if (
            dynamic &&
            !dynamic.hidden &&
            dynamic.style.display !== 'none' &&
            isSupportedCategory(dynamic.dataset && dynamic.dataset.catalogCategory)
        ) {
            return clean(dynamic.dataset.catalogCategory);
        }

        const fixed = [
            ['clothes', 'clothesPage'],
            ['beauty', 'beautyPage'],
            ['shoes', 'shoesPage'],
            ['accessories', 'accessoriesPage'],
            ['perfume', 'perfumePage']
        ];
        const match = fixed.find(function (pair) {
            const page = root.document.getElementById(pair[1]);
            return page && !page.hidden && page.style.display !== 'none';
        });
        return match ? match[0] : '';
    }

    function getState(category) {
        const key = clean(category || inferVisibleCategory());
        if (!filterStore || !isSupportedCategory(key)) {
            return { category: key, query: '', filters: {}, sortBy: 'newest' };
        }
        return filterStore.get(key);
    }

    function catalog() {
        return Array.isArray(root._catalog) ? root._catalog : [];
    }

    function categoryItems(category) {
        const key = clean(category);
        return catalog().filter(function (item) {
            return clean(item && item.category) === key;
        });
    }

    function hasStock(item) {
        if (typeof root.totalStock === 'function') {
            const stock = Number(root.totalStock(item));
            if (item && item._variantsLoaded) return stock > 0;
            return stock > 0 || (item && item.stock == null && !item.size_stock);
        }
        const variants = Array.isArray(item && item.variants) ? item.variants : [];
        if (item && item._variantsLoaded && variants.length) {
            return variants.some(function (row) { return Number(row && row.stock) > 0; });
        }
        const stock = Number(item && item.stock);
        return (Number.isFinite(stock) && stock > 0) || (item && item.stock == null && !item.size_stock);
    }

    function matchesPreset(item, category, presetKey) {
        return typeof root.matchesHomeCategoryPreset === 'function'
            ? root.matchesHomeCategoryPreset(item, category, presetKey)
            : true;
    }

    function applyState(items, category, stateOverride) {
        const key = clean(category || inferVisibleCategory());
        if (!isSupportedCategory(key)) {
            return Array.isArray(items) ? items.slice() : [];
        }
        return filterApi.applyCatalogState(
            Array.isArray(items) ? items : [],
            stateOverride || getState(key),
            key,
            { hasStock: hasStock, matchesPreset: matchesPreset }
        );
    }

    function filterHostId(category) {
        return categoryPageId(category) === 'dynamicCategoryPage'
            ? 'dynamicCategoryFilters'
            : clean(category) + 'Filters';
    }

    function actionButton(label, iconName, onClick) {
        const button = node('button', 'dz-plp-action');
        button.type = 'button';
        button.append(icon(iconName), node('span', '', label));
        button.addEventListener('click', onClick);
        return button;
    }

    function renderCategoryControls(category, allItems, filteredCount) {
        const key = clean(category);
        if (!isSupportedCategory(key)) {
            if (typeof originals.renderCategoryFilters === 'function') {
                return originals.renderCategoryFilters.apply(this, arguments);
            }
            return;
        }

        const page = root.document.getElementById(categoryPageId(key));
        const grid = root.document.getElementById(categoryGridId(key));
        if (!page || !grid || !grid.parentNode) return;

        activeCategory = key;
        let bar = root.document.getElementById(filterHostId(key));
        if (!bar) {
            bar = node('div');
            bar.id = filterHostId(key);
            grid.parentNode.insertBefore(bar, grid);
        }
        bar.className = 'category-filters dz-plp-controls';
        bar.replaceChildren();

        const state = getState(key);
        const activeCount = filterApi.countActiveFilters(state);
        const sortLabels = {
            newest: 'Новые',
            price_asc: 'Дешевле',
            price_desc: 'Дороже',
            rating: 'Рейтинг',
            discount: 'Скидка'
        };
        const controlsApi = root.DZ_PRODUCT_LIST_CONTROLS || null;

        if (controlsApi && typeof controlsApi.createActions === 'function') {
            bar.appendChild(controlsApi.createActions({
                filterCount: activeCount,
                sortLabel: sortLabels[state.sortBy] || sortLabels.newest,
                onFilter: function () { openPlpFilterSheet(key); },
                onSort: function () { openPlpSortSheet(key); }
            }));
        } else {
            const actions = node('div', 'dz-plp-actions');
            const filters = actionButton('Фильтры', 'sliders-horizontal', function () { openPlpFilterSheet(key); });
            if (activeCount) filters.appendChild(node('span', 'dz-plp-action-count', activeCount));
            const sort = actionButton('Сортировка · ' + (sortLabels[state.sortBy] || sortLabels.newest), 'arrow-down-up', function () {
                openPlpSortSheet(key);
            });
            actions.append(filters, sort);
            bar.appendChild(actions);
        }

        const entries = filterApi.getActiveFilterEntries(state);
        if (controlsApi && typeof controlsApi.createChips === 'function') {
            const chips = controlsApi.createChips({
                entries: entries,
                onRemove: function (filterKey) { removePlpFilter(key, filterKey); }
            });
            if (!chips.hidden) bar.appendChild(chips);
        } else if (entries.length) {
            const chips = node('div', 'dz-plp-active-chips');
            entries.forEach(function (entry) {
                const chip = node('button', 'dz-plp-chip');
                chip.type = 'button';
                chip.append(node('span', '', entry.label), node('strong', '', '×'));
                chip.addEventListener('click', function () { removePlpFilter(key, entry.key); });
                chips.appendChild(chip);
            });
            bar.appendChild(chips);
        }

        bar.dataset.filteredCount = String(Math.max(0, Number(filteredCount) || 0));
        bar.dataset.dzPlpRuntime = BUILD;
        renderIcons();
    }

    function ensureSheets() {
        if (!root.document.getElementById('dzPlpFilterOverlay')) {
            const overlay = node('div', 'dz-plp-sheet-overlay');
            overlay.id = 'dzPlpFilterOverlay';
            overlay.setAttribute('aria-hidden', 'true');
            overlay.addEventListener('click', function (event) {
                if (event.target === event.currentTarget) closePlpFilterSheet();
            });

            const sheet = node('section', 'dz-plp-sheet');
            sheet.setAttribute('role', 'dialog');
            sheet.setAttribute('aria-modal', 'true');
            sheet.setAttribute('aria-labelledby', 'dzPlpFilterTitle');

            const top = node('div');
            top.appendChild(node('div', 'dz-plp-sheet-handle'));
            const header = node('header', 'dz-plp-sheet-header');
            const copy = node('div');
            const title = node('h2', '', 'Фильтры');
            title.id = 'dzPlpFilterTitle';
            const subtitle = node('p', '', 'Подберите товары');
            subtitle.id = 'dzPlpFilterSubtitle';
            copy.append(title, subtitle);
            const close = node('button', 'dz-plp-sheet-close', '×');
            close.type = 'button';
            close.setAttribute('aria-label', 'Закрыть');
            close.addEventListener('click', closePlpFilterSheet);
            header.append(copy, close);
            top.appendChild(header);

            const body = node('div', 'dz-plp-sheet-body');
            body.id = 'dzPlpFilterBody';

            const footer = node('footer', 'dz-plp-sheet-footer');
            const reset = node('button', 'dz-plp-sheet-reset', 'Сбросить');
            reset.id = 'dzPlpFilterReset';
            reset.type = 'button';
            reset.addEventListener('click', resetPlpDraft);
            const apply = node('button', 'dz-plp-sheet-apply', 'Показать товары');
            apply.id = 'dzPlpFilterApply';
            apply.type = 'button';
            apply.addEventListener('click', applyPlpDraft);
            footer.append(reset, apply);

            sheet.append(top, body, footer);
            overlay.appendChild(sheet);
            root.document.body.appendChild(overlay);
        }

        if (!root.document.getElementById('dzPlpSortOverlay')) {
            const overlay = node('div', 'dz-plp-sheet-overlay');
            overlay.id = 'dzPlpSortOverlay';
            overlay.setAttribute('aria-hidden', 'true');
            overlay.addEventListener('click', function (event) {
                if (event.target === event.currentTarget) closePlpSortSheet();
            });
            const sheet = node('section', 'dz-plp-sheet dz-plp-sort-sheet');
            sheet.setAttribute('role', 'dialog');
            sheet.setAttribute('aria-modal', 'true');

            const top = node('div');
            top.appendChild(node('div', 'dz-plp-sheet-handle'));
            const header = node('header', 'dz-plp-sheet-header');
            const copy = node('div');
            copy.append(node('h2', '', 'Сортировка'), node('p', '', 'Не влияет на количество фильтров'));
            const close = node('button', 'dz-plp-sheet-close', '×');
            close.type = 'button';
            close.setAttribute('aria-label', 'Закрыть');
            close.addEventListener('click', closePlpSortSheet);
            header.append(copy, close);
            top.appendChild(header);

            const body = node('div', 'dz-plp-sheet-body');
            body.id = 'dzPlpSortBody';
            sheet.append(top, body);
            overlay.appendChild(sheet);
            root.document.body.appendChild(overlay);
        }
    }

    function optionButton(label, selected, onClick) {
        const button = node('button', 'dz-plp-sheet-option');
        button.type = 'button';
        button.setAttribute('aria-pressed', String(Boolean(selected)));
        button.append(node('span', '', label), node('span', 'dz-plp-sheet-check', '✓'));
        button.addEventListener('click', onClick);
        return button;
    }

    function optionGroup(title) {
        const section = node('section', 'dz-plp-sheet-group');
        section.appendChild(node('h3', '', title));
        const options = node('div', 'dz-plp-sheet-options');
        section.appendChild(options);
        return { section: section, options: options };
    }

    function fieldTitle(field) {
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
            halalOnly: 'Особенности',
            pickupCity: 'Город самовывоза',
            onlyDiscount: 'Предложения',
            inStock: 'Наличие'
        }[field] || field;
    }

    function isMultiField(field) {
        return ['sizes', 'colors', 'brands'].includes(field);
    }

    function isBooleanField(field) {
        return ['halalOnly', 'onlyDiscount', 'inStock'].includes(field);
    }

    function booleanLabel(field) {
        return {
            halalOnly: 'Халяль',
            onlyDiscount: 'Только со скидкой',
            inStock: 'В наличии'
        }[field] || fieldTitle(field);
    }

    function facetOptions(field, facets) {
        const source = {
            subcategory: facets.subcategories,
            audience: facets.audience,
            sizes: facets.sizes,
            colors: facets.colors,
            brands: facets.brands,
            priceBand: facets.priceBands,
            season: facets.seasons,
            fit: facets.fits,
            concentration: facets.concentrations,
            pickupCity: facets.pickupCities
        }[field];
        return (Array.isArray(source) ? source : []).map(function (value) {
            if (value && typeof value === 'object') {
                return {
                    value: clean(value.value),
                    label: clean(value.label || value.value)
                };
            }
            return { value: clean(value), label: clean(value) };
        }).filter(function (item) { return item.value; });
    }

    function facetChip(label, selected, onClick) {
        const button = node('button', 'dz-plp-facet-chip', label);
        button.type = 'button';
        button.setAttribute('aria-pressed', String(Boolean(selected)));
        button.addEventListener('click', onClick);
        return button;
    }

    function appendSingleField(body, category, field, draft, facets) {
        const options = facetOptions(field, facets);
        if (!options.length) return;
        const group = node('section', 'dz-plp-sheet-group dz-plp-facet-group');
        group.dataset.dzFilterKey = field;
        group.appendChild(node('h3', '', fieldTitle(field)));
        const choices = node('div', 'dz-plp-facet-chip-grid');

        choices.appendChild(facetChip(
            field === 'subcategory' ? 'Все товары' : 'Все',
            !clean(draft[field]),
            function () { setPlpDraftFilter(category, field, ''); }
        ));
        options.forEach(function (option) {
            choices.appendChild(facetChip(
                option.label,
                clean(draft[field]) === option.value,
                function () {
                    setPlpDraftFilter(
                        category,
                        field,
                        clean(draft[field]) === option.value ? '' : option.value
                    );
                }
            ));
        });
        group.appendChild(choices);
        body.appendChild(group);
    }

    function appendMultiField(body, category, field, draft, facets) {
        const options = facetOptions(field, facets);
        if (!options.length) return;
        const group = node('section', 'dz-plp-sheet-group dz-plp-facet-group');
        group.dataset.dzFilterKey = field;
        group.appendChild(node('h3', '', fieldTitle(field)));
        const choices = node('div', 'dz-plp-facet-chip-grid');
        const selected = Array.isArray(draft[field]) ? draft[field] : [];

        options.forEach(function (option) {
            choices.appendChild(facetChip(
                option.label,
                selected.includes(option.value),
                function () {
                    const next = selected.slice();
                    const index = next.indexOf(option.value);
                    if (index >= 0) next.splice(index, 1);
                    else next.push(option.value);
                    setPlpDraftFilter(category, field, next);
                }
            ));
        });
        group.appendChild(choices);
        body.appendChild(group);
    }

    function appendBooleanField(body, category, field, draft) {
        const group = optionGroup(fieldTitle(field));
        group.section.dataset.dzFilterKey = field;
        group.options.appendChild(optionButton(
            booleanLabel(field),
            Boolean(draft[field]),
            function () { togglePlpDraftFilter(category, field); }
        ));
        body.appendChild(group.section);
    }

    function parsePriceRange(value) {
        const raw = clean(value);
        if (!raw.startsWith('range:')) return { min: '', max: '' };
        const parts = raw.split(':');
        return {
            min: clean(parts[1]).replace(/[^0-9]/g, ''),
            max: clean(parts[2]).replace(/[^0-9]/g, '')
        };
    }

    function appendPriceField(body, category, draft, facets) {
        const group = node('section', 'dz-plp-sheet-group dz-plp-price-group');
        group.dataset.dzFilterKey = 'priceBand';
        group.appendChild(node('h3', '', 'Цена'));

        const range = parsePriceRange(draft.priceBand);
        const fields = node('div', 'dz-plp-price-fields');
        const minWrap = node('label', 'dz-plp-price-field');
        const maxWrap = node('label', 'dz-plp-price-field');
        minWrap.appendChild(node('span', '', 'От'));
        maxWrap.appendChild(node('span', '', 'До'));

        const minInput = node('input', 'dz-plp-price-input');
        const maxInput = node('input', 'dz-plp-price-input');
        [minInput, maxInput].forEach(function (input) {
            input.type = 'text';
            input.inputMode = 'numeric';
            input.autocomplete = 'off';
        });
        minInput.value = range.min;
        maxInput.value = range.max;
        minInput.placeholder = '0 ₽';
        maxInput.placeholder = 'Любая';
        minWrap.appendChild(minInput);
        maxWrap.appendChild(maxInput);
        fields.append(minWrap, maxWrap);
        group.appendChild(fields);

        const error = node('div', 'dz-plp-price-error');
        error.hidden = true;
        group.appendChild(error);

        function commitRange() {
            const min = clean(minInput.value).replace(/[^0-9]/g, '');
            const max = clean(maxInput.value).replace(/[^0-9]/g, '');
            if (min && max && Number(min) > Number(max)) {
                fields.classList.add('is-invalid');
                error.hidden = false;
                error.textContent = 'Минимальная цена не может быть выше максимальной.';
                return;
            }
            fields.classList.remove('is-invalid');
            error.hidden = true;
            setPlpDraftFilter(category, 'priceBand', filterApi.encodePriceRange(min, max));
        }
        minInput.addEventListener('change', commitRange);
        maxInput.addEventListener('change', commitRange);

        const presets = facetOptions('priceBand', facets);
        if (presets.length) {
            const rail = node('div', 'dz-plp-price-presets');
            presets.forEach(function (preset) {
                const button = node('button', 'dz-plp-price-preset', preset.label);
                button.type = 'button';
                button.setAttribute('aria-pressed', String(clean(draft.priceBand) === preset.value));
                button.addEventListener('click', function () {
                    setPlpDraftFilter(
                        category,
                        'priceBand',
                        clean(draft.priceBand) === preset.value ? '' : preset.value
                    );
                });
                rail.appendChild(button);
            });
            group.appendChild(rail);
        }

        body.appendChild(group);
    }

    function draftResultCount(category, draft) {
        const state = getState(category);
        state.filters = draft;
        return applyState(catalog(), category, state).length;
    }

    function buildSheetContext(category, options) {
        const requested = clean(category);
        const source = options && options.source === 'home' ? 'home' : 'plp';
        const candidates = source === 'home' && Array.isArray(options && options.categories)
            ? options.categories : [requested];
        const categories = [];
        candidates.forEach(function (value) {
            const key = clean(value);
            if (isSupportedCategory(key) && !categories.includes(key)) categories.push(key);
        });
        if (isSupportedCategory(requested) && !categories.includes(requested)) categories.unshift(requested);
        const audience = source === 'home' && filterApi && typeof filterApi.normalizeBuyerAudience === 'function'
            ? filterApi.normalizeBuyerAudience(options && options.audience)
            : '';
        return {
            category: categories.includes(requested) ? requested : (categories[0] || ''),
            source: source,
            categories: categories,
            audience: audience,
            navigateOnApply: source === 'home' && Boolean(options && options.navigateOnApply)
        };
    }

    function renderHomeCategoryGroup(body) {
        if (!sheetContext || sheetContext.source !== 'home' || sheetContext.categories.length < 2) return;
        const group = optionGroup('Раздел каталога');
        sheetContext.categories.forEach(function (category) {
            group.options.appendChild(optionButton(
                categoryLabel(category),
                category === sheetCategory,
                function () { selectPlpSheetCategory(category); }
            ));
        });
        body.appendChild(group.section);
    }

    function renderPlpFilterSheet(category) {
        const key = clean(category || sheetCategory);
        if (!isSupportedCategory(key)) return false;
        ensureSheets();
        sheetCategory = key;
        activeCategory = key;

        const body = root.document.getElementById('dzPlpFilterBody');
        const subtitle = root.document.getElementById('dzPlpFilterSubtitle');
        const reset = root.document.getElementById('dzPlpFilterReset');
        const apply = root.document.getElementById('dzPlpFilterApply');
        if (!body || !subtitle || !reset || !apply) return false;
        body.dataset.dzFilterRuntimeOwner = BUILD;

        const draft = filterStore.getDraft(key);
        const items = categoryItems(key);
        const schema = filterApi.getCategorySchema(key);
        const facets = filterApi.getFacetOptions(key, items);
        facets.subcategories = Array.from(new Set(items.map(function (item) {
            return clean(item && item.subcategory);
        }).filter(Boolean))).sort(function (a, b) { return a.localeCompare(b, 'ru'); });
        facets.pickupCities = Array.from(new Set(items.map(function (item) {
            return clean(item && item.pickup_city);
        }).filter(Boolean))).sort(function (a, b) { return a.localeCompare(b, 'ru'); });

        body.replaceChildren();
        renderHomeCategoryGroup(body);

        const order = typeof filterApi.getFacetOrder === 'function'
            ? filterApi.getFacetOrder(key)
            : schema.fields.slice();

        order.forEach(function (field) {
            if (!schema.fields.includes(field)) return;
            if (isBooleanField(field)) {
                appendBooleanField(body, key, field, draft);
                return;
            }
            if (field === 'priceBand') {
                appendPriceField(body, key, draft, facets);
                return;
            }
            if (isMultiField(field)) {
                appendMultiField(body, key, field, draft, facets);
                return;
            }
            appendSingleField(body, key, field, draft, facets);
        });

        if (!body.childElementCount) {
            const empty = optionGroup('Фильтры');
            empty.options.appendChild(node('div', 'dz-plp-sheet-option', 'Для этой категории пока нет дополнительных фильтров.'));
            body.appendChild(empty.section);
        }

        subtitle.textContent = 'Фильтры · ' + categoryLabel(key);
        const defaults = filterApi.createDefaultFilters(key);
        reset.disabled = JSON.stringify(draft) === JSON.stringify(defaults);
        apply.textContent = filterApi.formatShowProductsLabel(draftResultCount(key, draft));
        renderIcons();
        return true;
    }

    function openPlpFilterSheet(category, options) {
        const context = buildSheetContext(category, options || {});
        if (!context.category) return false;
        ensureSheets();
        sheetContext = context;
        sheetCategory = context.category;
        activeCategory = context.category;
        const draft = filterStore.openDraft(sheetCategory);
        if (context.source === 'home' && context.audience) {
            const schema = filterApi.getCategorySchema(sheetCategory);
            if (schema.fields.includes('audience') && !clean(draft.audience)) draft.audience = context.audience;
        }
        renderPlpFilterSheet(sheetCategory);
        const overlay = root.document.getElementById('dzPlpFilterOverlay');
        overlay.classList.add('is-open');
        overlay.setAttribute('aria-hidden', 'false');
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function discardContextDrafts() {
        const categories = sheetContext && Array.isArray(sheetContext.categories)
            ? sheetContext.categories : [sheetCategory];
        categories.forEach(function (category) {
            if (category) filterStore.discardDraft(category);
        });
    }

    function closeFilterOverlay(discard) {
        const overlay = root.document.getElementById('dzPlpFilterOverlay');
        if (discard !== false) discardContextDrafts();
        if (overlay) {
            overlay.classList.remove('is-open');
            overlay.setAttribute('aria-hidden', 'true');
        }
        sheetCategory = '';
        sheetContext = null;
    }

    function closePlpFilterSheet() {
        closeFilterOverlay(true);
    }

    function selectPlpSheetCategory(category) {
        const key = clean(category);
        if (!sheetContext || !sheetContext.categories.includes(key)) return false;
        sheetCategory = key;
        activeCategory = key;
        const draft = filterStore.openDraft(key);
        if (sheetContext.source === 'home' && sheetContext.audience) {
            const schema = filterApi.getCategorySchema(key);
            if (schema.fields.includes('audience') && !clean(draft.audience)) draft.audience = sheetContext.audience;
        }
        return renderPlpFilterSheet(key);
    }

    function setPlpDraftFilter(category, key, value) {
        const categoryKey = clean(category);
        if (!filterStore || categoryKey !== sheetCategory) return false;
        const draft = filterStore.getDraft(categoryKey);
        draft[key] = Array.isArray(value) ? value.slice() : value;
        if (key === 'subcategory') {
            draft.presetKey = '';
            draft.presetLabel = '';
        }
        renderPlpFilterSheet(categoryKey);
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function togglePlpDraftFilter(category, key) {
        const categoryKey = clean(category);
        if (!filterStore || categoryKey !== sheetCategory) return false;
        const draft = filterStore.getDraft(categoryKey);
        draft[key] = !Boolean(draft[key]);
        renderPlpFilterSheet(categoryKey);
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function resetPlpDraft() {
        if (!sheetCategory) return false;
        filterStore.resetDraft(sheetCategory);
        renderPlpFilterSheet(sheetCategory);
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function applyPlpDraft() {
        if (!sheetCategory) return false;
        const category = sheetCategory;
        const context = sheetContext ? {
            source: sheetContext.source,
            navigateOnApply: sheetContext.navigateOnApply
        } : { source: 'plp', navigateOnApply: false };
        filterStore.applyDraft(category);
        closeFilterOverlay(false);

        if (context.source === 'home' && context.navigateOnApply && typeof root.navigateToCategory === 'function') {
            root.navigateToCategory(category, {});
        } else if (typeof root.loadProducts === 'function') {
            root.loadProducts(category);
        }
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function removePlpFilter(category, key) {
        const categoryKey = clean(category);
        if (!isSupportedCategory(categoryKey)) return false;
        filterStore.removeFilter(categoryKey, key);
        activeCategory = categoryKey;
        if (typeof root.loadProducts === 'function') root.loadProducts(categoryKey);
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function openPlpSortSheet(category) {
        const key = clean(category || inferVisibleCategory());
        if (!isSupportedCategory(key)) return false;
        ensureSheets();
        activeCategory = key;
        const body = root.document.getElementById('dzPlpSortBody');
        const overlay = root.document.getElementById('dzPlpSortOverlay');
        const state = getState(key);
        body.replaceChildren();

        [
            ['newest', 'Сначала новые'],
            ['price_asc', 'Сначала дешевле'],
            ['price_desc', 'Сначала дороже'],
            ['rating', 'По рейтингу'],
            ['discount', 'По размеру скидки']
        ].forEach(function (option) {
            const button = optionButton(option[1], state.sortBy === option[0], function () {
                setPlpSort(key, option[0]);
            });
            button.setAttribute('role', 'radio');
            button.setAttribute('aria-checked', String(state.sortBy === option[0]));
            body.appendChild(button);
        });

        overlay.dataset.category = key;
        overlay.classList.add('is-open');
        overlay.setAttribute('aria-hidden', 'false');
        renderIcons();
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function closePlpSortSheet() {
        const overlay = root.document.getElementById('dzPlpSortOverlay');
        if (overlay) {
            overlay.classList.remove('is-open');
            overlay.setAttribute('aria-hidden', 'true');
            delete overlay.dataset.category;
        }
    }

    function setPlpSort(category, sortBy) {
        const key = clean(category);
        if (!isSupportedCategory(key)) return false;
        filterStore.setSort(key, sortBy);
        activeCategory = key;
        closePlpSortSheet();
        if (typeof root.loadProducts === 'function') root.loadProducts(key);
        if (typeof root.hapticSelection === 'function') root.hapticSelection();
        return true;
    }

    function resetFilters(category) {
        const key = clean(category || inferVisibleCategory());
        if (!isSupportedCategory(key)) {
            return typeof originals.resetFilters === 'function'
                ? originals.resetFilters.apply(this, arguments)
                : undefined;
        }
        filterStore.resetFilters(key);
        return getState(key);
    }

    function setFilter(key, value) {
        const category = inferVisibleCategory();
        if (!isSupportedCategory(category)) {
            return typeof originals.setFilter === 'function'
                ? originals.setFilter.apply(this, arguments)
                : undefined;
        }
        if (key === 'sortBy') filterStore.setSort(category, value);
        else filterStore.applyFilters(category, { [key]: value });
        if (typeof root.loadProducts === 'function') root.loadProducts(category);
    }

    function resetCategoryPresetFilter() {
        const category = inferVisibleCategory();
        if (!isSupportedCategory(category)) {
            return typeof originals.resetCategoryPresetFilter === 'function'
                ? originals.resetCategoryPresetFilter.apply(this, arguments)
                : undefined;
        }
        filterStore.removeFilter(category, 'preset');
        if (typeof root.loadProducts === 'function') root.loadProducts(category);
    }

    function patchNavigationOptions(category, options) {
        const key = clean(category);
        if (!isSupportedCategory(key) || !options || typeof options !== 'object') return;
        const patch = {};
        [
            'subcategory', 'presetKey', 'presetLabel', 'audience', 'sizes', 'colors',
            'brands', 'priceBand', 'season', 'fit', 'concentration', 'halalOnly',
            'pickupCity', 'onlyDiscount', 'inStock'
        ].forEach(function (field) {
            if (Object.prototype.hasOwnProperty.call(options, field)) patch[field] = options[field];
        });
        if (Object.keys(patch).length) filterStore.applyFilters(key, patch);
        if (Object.prototype.hasOwnProperty.call(options, 'sortBy')) filterStore.setSort(key, options.sortBy);
    }

    function patchMarketplace() {
        if (installed || !root || !root.document || !filterStore) return false;

        [
            'countActiveFilters', 'resetFilters', 'setFilter', 'resetCategoryPresetFilter',
            'applyCategoryFilters', 'renderCategoryFilters', 'loadProducts', 'navigateToCategory'
        ].forEach(function (name) {
            originals[name] = typeof root[name] === 'function' ? root[name] : null;
        });

        root.countActiveFilters = function (category) {
            const key = clean(category || inferVisibleCategory());
            if (!isSupportedCategory(key)) {
                return typeof originals.countActiveFilters === 'function'
                    ? originals.countActiveFilters.apply(this, arguments)
                    : 0;
            }
            return filterApi.countActiveFilters(getState(key));
        };
        root.resetFilters = resetFilters;
        root.setFilter = setFilter;
        root.resetCategoryPresetFilter = resetCategoryPresetFilter;
        root.applyCategoryFilters = function (items, category, stateOverride) {
            const key = clean(category || activeCategory || inferVisibleCategory());
            if (!isSupportedCategory(key)) {
                return typeof originals.applyCategoryFilters === 'function'
                    ? originals.applyCategoryFilters.apply(this, arguments)
                    : (Array.isArray(items) ? items.slice() : []);
            }
            return applyState(items, key, stateOverride);
        };
        root.renderCategoryFilters = renderCategoryControls;

        if (typeof originals.loadProducts === 'function') {
            root.loadProducts = function (category) {
                const key = clean(category);
                if (isSupportedCategory(key)) activeCategory = key;
                return originals.loadProducts.apply(this, arguments);
            };
        }

        if (typeof originals.navigateToCategory === 'function') {
            root.navigateToCategory = function (category, options) {
                const key = clean(category);
                if (isSupportedCategory(key)) {
                    activeCategory = key;
                    patchNavigationOptions(key, options || {});
                }
                return originals.navigateToCategory.apply(this, arguments);
            };
        }

        installed = true;
        root.document.documentElement.dataset.dzPlpFilterRuntime = BUILD;
        return true;
    }

    function exposeGlobals() {
        root.getPlpState = getState;
        root.openPlpFilterSheet = openPlpFilterSheet;
        root.closePlpFilterSheet = closePlpFilterSheet;
        root.setPlpDraftFilter = setPlpDraftFilter;
        root.togglePlpDraftFilter = togglePlpDraftFilter;
        root.resetPlpDraft = resetPlpDraft;
        root.applyPlpDraft = applyPlpDraft;
        root.removePlpFilter = removePlpFilter;
        root.openPlpSortSheet = openPlpSortSheet;
        root.closePlpSortSheet = closePlpSortSheet;
        root.setPlpSort = setPlpSort;
        root.selectPlpSheetCategory = selectPlpSheetCategory;
    }

    function install() {
        if (!root || !root.document || !filterApi || !filterStore) return false;
        exposeGlobals();
        if (root.document.readyState === 'loading') {
            root.document.addEventListener('DOMContentLoaded', patchMarketplace, { once: true });
        } else {
            patchMarketplace();
        }
        return true;
    }

    return Object.freeze({
        BUILD: BUILD,
        install: install,
        getState: getState,
        isSupportedCategory: isSupportedCategory,
        inferVisibleCategory: inferVisibleCategory,
        applyState: applyState,
        renderCategoryControls: renderCategoryControls,
        openPlpFilterSheet: openPlpFilterSheet,
        closePlpFilterSheet: closePlpFilterSheet,
        openPlpSortSheet: openPlpSortSheet,
        getStateSnapshot: function () {
            return {
                installed: installed,
                activeCategory: activeCategory,
                sheetCategory: sheetCategory,
                sheetSource: sheetContext && sheetContext.source || ''
            };
        }
    });
});
