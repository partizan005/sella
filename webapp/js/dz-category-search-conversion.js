/* Stage P2.12B — DZ category & search conversion polish.
 * Presentation-only layer over the trusted catalog/filter runtime.
 * No database access, privileged identity, or business mutations live here.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12B.0';
    const CATEGORIES = Object.freeze({
        clothes: { page: 'clothesPage', label: 'Одежда' },
        shoes: { page: 'shoesPage', label: 'Обувь' },
        beauty: { page: 'beautyPage', label: 'Косметика' },
        accessories: { page: 'accessoriesPage', label: 'Аксессуары' },
        perfume: { page: 'perfumePage', label: 'Парфюм' }
    });
    const SORTS = Object.freeze([
        ['newest', 'Сначала новые'],
        ['price_asc', 'Сначала дешевле'],
        ['price_desc', 'Сначала дороже'],
        ['discount', 'По размеру скидки']
    ]);

    const extendedFilters = Object.create(null);
    let legacy = defaultLegacy();
    let draft = null;
    let searchContext = emptySearchContext();

    function defaultLegacy() {
        return {
            subcategory: '', presetKey: '', presetLabel: '', sortBy: 'newest',
            halalOnly: false, pickupOnly: false, pickupCity: '', onlyDiscount: false, inStock: false
        };
    }
    function defaultExtended() { return { brands: [], sizes: [], colors: [], minPrice: '', maxPrice: '' }; }
    function emptySearchContext() { return { originCategory: '', scopeCategory: '', returnScrollY: 0 }; }
    function getExtended(category) {
        if (!extendedFilters[category]) extendedFilters[category] = defaultExtended();
        return extendedFilters[category];
    }
    function copyExtended(source) {
        source = source || {};
        return {
            brands: Array.isArray(source.brands) ? source.brands.slice() : [],
            sizes: Array.isArray(source.sizes) ? source.sizes.slice() : [],
            colors: Array.isArray(source.colors) ? source.colors.slice() : [],
            minPrice: source.minPrice === '' || source.minPrice == null ? '' : Number(source.minPrice),
            maxPrice: source.maxPrice === '' || source.maxPrice == null ? '' : Number(source.maxPrice)
        };
    }
    function clean(value, maxLength) {
        return String(value == null ? '' : value).replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, maxLength || 240);
    }
    function esc(value) {
        if (typeof window.escHtml === 'function') return window.escHtml(value);
        return clean(value, 500).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }
    function normalize(value) { return clean(value, 1200).toLocaleLowerCase('ru-RU').replace(/ё/g, 'е'); }
    function splitValues(value) { return String(value || '').split(',').map(function (item) { return clean(item, 80); }).filter(Boolean); }
    function unique(values) { return Array.from(new Set(values.filter(Boolean))).sort(function (a, b) { return String(a).localeCompare(String(b), 'ru'); }); }
    function haptic() {
        try {
            if (typeof window.hapticSelection === 'function') window.hapticSelection();
            else if (window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback) window.Telegram.WebApp.HapticFeedback.selectionChanged();
        } catch (_) {}
    }
    function icons() {
        try { if (window.lucide && typeof window.lucide.createIcons === 'function') window.lucide.createIcons({ attrs: { 'stroke-width': 1.8 } }); } catch (_) {}
    }
    function visibleCategory() {
        return Object.keys(CATEGORIES).find(function (key) {
            const node = document.getElementById(CATEGORIES[key].page);
            return node && !node.hidden && node.style.display !== 'none';
        }) || '';
    }
    function visiblePage() {
        return ['homePage', 'catalogHubPage', 'searchPage', 'productPage', 'favoritesPage'].concat(Object.values(CATEGORIES).map(function (item) { return item.page; })).find(function (id) {
            const node = document.getElementById(id);
            return node && !node.hidden && node.style.display !== 'none';
        }) || '';
    }
    function productWord(count) {
        const n10 = count % 10, n100 = count % 100;
        if (n100 >= 11 && n100 <= 14) return 'товаров';
        if (n10 === 1) return 'товар';
        if (n10 >= 2 && n10 <= 4) return 'товара';
        return 'товаров';
    }
    function sortLabel(value) {
        const found = SORTS.find(function (entry) { return entry[0] === value; });
        return found ? found[1] : SORTS[0][1];
    }

    function hasStock(item) {
        if (!item || String(item.stock_status || '').toLowerCase() === 'out_stock') return false;
        if (typeof window.totalStock !== 'function') return true;
        try {
            const total = Number(window.totalStock(item));
            if (!Number.isFinite(total)) return true;
            if (item._variantsLoaded) return total > 0;
            const explicit = item.stock !== null && item.stock !== undefined;
            const sized = item.size_stock && Object.keys(item.size_stock).length;
            return total > 0 || (!explicit && !sized);
        } catch (_) { return true; }
    }
    function facetData(items) {
        const prices = items.map(function (item) { return Number(item.price); }).filter(Number.isFinite);
        const discounted = items.filter(function (item) { return Number(item.previous_price || 0) > Number(item.price || 0); }).length;
        const stocked = items.filter(hasStock).length;
        const halal = items.filter(function (item) { return item && item.is_halal === true; }).length;
        const minPrice = prices.length ? Math.min.apply(Math, prices) : 0;
        const maxPrice = prices.length ? Math.max.apply(Math, prices) : 0;
        return {
            brands: unique(items.map(function (item) { return clean(item.brand, 80); })),
            sizes: unique(items.flatMap(function (item) { return splitValues(item.sizes); })),
            colors: unique(items.flatMap(function (item) { return splitValues(item.colors); })),
            cities: unique(items.map(function (item) { return clean(item.pickup_city, 80); })),
            minPrice: minPrice, maxPrice: maxPrice,
            priceUseful: prices.length > 1 && minPrice < maxPrice,
            discountUseful: discounted > 0 && discounted < items.length,
            stockUseful: stocked > 0 && stocked < items.length,
            halalUseful: halal > 0 && halal < items.length
        };
    }
    function itemHasAny(item, field, selected) {
        if (!selected.length) return true;
        const available = splitValues(item && item[field]);
        return selected.some(function (value) { return available.includes(value); });
    }
    function applyExtended(items, category) {
        const state = getExtended(category);
        return items.filter(function (item) {
            if (state.brands.length && !state.brands.includes(clean(item.brand, 80))) return false;
            if (!itemHasAny(item, 'sizes', state.sizes) || !itemHasAny(item, 'colors', state.colors)) return false;
            const price = Number(item.price || 0);
            if (state.minPrice !== '' && price < Number(state.minPrice)) return false;
            if (state.maxPrice !== '' && price > Number(state.maxPrice)) return false;
            return true;
        });
    }

    function filterCount(category) {
        let count = 0;
        if (legacy.subcategory || legacy.presetKey) count += 1;
        if (legacy.halalOnly) count += 1;
        if (legacy.pickupCity) count += 1;
        if (legacy.onlyDiscount) count += 1;
        if (legacy.inStock) count += 1;
        const ext = getExtended(category);
        count += ext.brands.length + ext.sizes.length + ext.colors.length;
        if (ext.minPrice !== '' || ext.maxPrice !== '') count += 1;
        return count;
    }
    function descriptors(category) {
        const list = [];
        if (legacy.presetKey) list.push(['preset', legacy.presetLabel || 'Подборка']);
        else if (legacy.subcategory) list.push(['subcategory', legacy.subcategory]);
        if (legacy.onlyDiscount) list.push(['discount', 'Со скидкой']);
        if (legacy.inStock) list.push(['stock', 'В наличии']);
        if (legacy.halalOnly) list.push(['halal', 'Халяль']);
        if (legacy.pickupCity) list.push(['city', legacy.pickupCity]);
        const ext = getExtended(category);
        ext.brands.forEach(function (value) { list.push(['brand:' + value, value]); });
        ext.sizes.forEach(function (value) { list.push(['size:' + value, 'Размер ' + value]); });
        ext.colors.forEach(function (value) { list.push(['color:' + value, value]); });
        if (ext.minPrice !== '' || ext.maxPrice !== '') {
            const from = ext.minPrice !== '' ? Number(ext.minPrice).toLocaleString('ru-RU') + ' ₽' : '0 ₽';
            const to = ext.maxPrice !== '' ? Number(ext.maxPrice).toLocaleString('ru-RU') + ' ₽' : '∞';
            list.push(['price', from + ' — ' + to]);
        }
        return list;
    }
    function removeApplied(category, key) {
        const legacyMap = { discount: ['onlyDiscount', false], stock: ['inStock', false], halal: ['halalOnly', false], city: ['pickupCity', ''] };
        if (key === 'preset' && typeof window.resetCategoryPresetFilter === 'function') return window.resetCategoryPresetFilter();
        if (key === 'subcategory' && typeof window.setFilter === 'function') return window.setFilter('subcategory', '');
        if (legacyMap[key] && typeof window.setFilter === 'function') return window.setFilter(legacyMap[key][0], legacyMap[key][1]);
        const ext = getExtended(category);
        if (key === 'price') { ext.minPrice = ''; ext.maxPrice = ''; }
        else if (key.startsWith('brand:')) ext.brands = ext.brands.filter(function (v) { return v !== key.slice(6); });
        else if (key.startsWith('size:')) ext.sizes = ext.sizes.filter(function (v) { return v !== key.slice(5); });
        else if (key.startsWith('color:')) ext.colors = ext.colors.filter(function (v) { return v !== key.slice(6); });
        haptic();
        if (typeof window.loadProducts === 'function') window.loadProducts(category);
    }
    function appliedHtml(category) {
        const items = descriptors(category);
        if (!items.length) return '';
        return '<div class="dz-applied-filters" aria-label="Применённые фильтры">' + items.map(function (entry) {
            return '<button type="button" class="dz-applied-chip" data-dz-remove="' + esc(entry[0]) + '"><span>' + esc(entry[1]) + '</span><i data-lucide="x"></i></button>';
        }).join('') + '</div>';
    }
    function upgradeCategoryBar(category, allItems, filteredCount) {
        const bar = document.getElementById(category + 'Filters');
        if (!bar) return;
        const legacySort = bar.querySelector('select.filter-sort');
        if (legacySort && SORTS.some(function (entry) { return entry[0] === legacySort.value; })) legacy.sortBy = legacySort.value;
        const oldRow = bar.querySelector('.filter-row');
        const oldMeta = bar.querySelector('.filter-meta');
        if (oldRow) oldRow.classList.add('dz-legacy-filter-row');
        if (oldMeta) oldMeta.classList.add('dz-legacy-filter-meta');
        bar.querySelectorAll('.dz-category-tools,.dz-applied-filters,.dz-category-result-meta').forEach(function (node) { node.remove(); });
        const count = filterCount(category);
        const tools = document.createElement('div');
        tools.className = 'dz-category-tools';
        tools.innerHTML = '<button type="button" class="dz-category-tool" data-dz-open-filter><i data-lucide="sliders-horizontal"></i><span>Фильтры</span>' + (count ? '<em>' + count + '</em>' : '') + '</button>' +
            '<button type="button" class="dz-category-tool" data-dz-open-sort><i data-lucide="arrow-up-down"></i><span>' + esc(sortLabel(legacy.sortBy)) + '</span></button>';
        const appliedWrap = document.createElement('div');
        appliedWrap.innerHTML = appliedHtml(category);
        const applied = appliedWrap.firstElementChild;
        const meta = document.createElement('div');
        meta.className = 'dz-category-result-meta';
        meta.innerHTML = '<span>' + Number(filteredCount || 0) + ' ' + productWord(Number(filteredCount || 0)) + '</span>' + (count ? '<button type="button" data-dz-reset-all>Сбросить всё</button>' : '');
        if (oldMeta) bar.insertBefore(tools, oldMeta); else bar.appendChild(tools);
        if (applied) bar.appendChild(applied);
        bar.appendChild(meta);
        tools.querySelector('[data-dz-open-filter]').addEventListener('click', function () { openFilterSheet(category, allItems); });
        tools.querySelector('[data-dz-open-sort]').addEventListener('click', function () { openSortSheet(category); });
        bar.querySelectorAll('[data-dz-remove]').forEach(function (button) { button.addEventListener('click', function () { removeApplied(category, button.dataset.dzRemove || ''); }); });
        const reset = meta.querySelector('[data-dz-reset-all]');
        if (reset) reset.addEventListener('click', function () { resetAll(category); });
        icons();
    }

    function ensureOverlays() {
        if (!document.getElementById('dzCategoryFilterOverlay')) {
            const overlay = document.createElement('div');
            overlay.id = 'dzCategoryFilterOverlay';
            overlay.className = 'dz-conversion-overlay';
            overlay.setAttribute('aria-hidden', 'true');
            overlay.innerHTML = '<section class="dz-conversion-sheet dz-filter-sheet" role="dialog" aria-modal="true" aria-labelledby="dzFilterTitle"><div class="dz-sheet-handle"></div><header><h2 id="dzFilterTitle">Фильтры</h2><button type="button" class="dz-sheet-close" data-close aria-label="Закрыть"><i data-lucide="x"></i></button></header><div class="dz-filter-sheet-body" id="dzFilterBody"></div><footer><button type="button" class="dz-filter-reset-button" data-reset>Сбросить</button><button type="button" class="dz-filter-apply-button" data-apply>Показать товары</button></footer></section>';
            overlay.addEventListener('click', function (event) { if (event.target === overlay) closeFilterSheet(); });
            document.body.appendChild(overlay);
            overlay.querySelector('[data-close]').addEventListener('click', closeFilterSheet);
            overlay.querySelector('[data-reset]').addEventListener('click', resetDraft);
            overlay.querySelector('[data-apply]').addEventListener('click', applyDraft);
        }
        if (!document.getElementById('dzCategorySortOverlay')) {
            const overlay = document.createElement('div');
            overlay.id = 'dzCategorySortOverlay';
            overlay.className = 'dz-conversion-overlay';
            overlay.setAttribute('aria-hidden', 'true');
            overlay.innerHTML = '<section class="dz-conversion-sheet dz-sort-sheet" role="dialog" aria-modal="true" aria-labelledby="dzSortTitle"><div class="dz-sheet-handle"></div><header><h2 id="dzSortTitle">Сортировка</h2><button type="button" class="dz-sheet-close" data-close aria-label="Закрыть"><i data-lucide="x"></i></button></header><div class="dz-sort-options" id="dzSortOptions"></div></section>';
            overlay.addEventListener('click', function (event) { if (event.target === overlay) closeSortSheet(); });
            document.body.appendChild(overlay);
            overlay.querySelector('[data-close]').addEventListener('click', closeSortSheet);
        }
        icons();
    }
    function optionGroup(title, key, values, selected, icon) {
        if (values.length < 2) return '';
        return '<section class="dz-filter-group"><div class="dz-filter-group-title"><i data-lucide="' + esc(icon) + '"></i><span>' + esc(title) + '</span></div><div class="dz-filter-option-grid">' + values.map(function (value) {
            return '<button type="button" class="dz-filter-option' + (selected.includes(value) ? ' is-active' : '') + '" data-list="' + esc(key) + '" data-value="' + esc(value) + '">' + esc(value) + '</button>';
        }).join('') + '</div></section>';
    }
    function toggleRow(label, key, checked, icon) {
        return '<button type="button" class="dz-filter-toggle' + (checked ? ' is-active' : '') + '" data-toggle="' + esc(key) + '"><span class="dz-filter-toggle-icon"><i data-lucide="' + esc(icon) + '"></i></span><span>' + esc(label) + '</span><i data-lucide="check" class="dz-filter-toggle-check"></i></button>';
    }
    function renderDraft() {
        if (!draft) return;
        const body = document.getElementById('dzFilterBody');
        const facets = facetData(draft.items);
        const ext = draft.extended;
        let html = optionGroup('Бренд', 'brands', facets.brands, ext.brands, 'badge') + optionGroup('Размер', 'sizes', facets.sizes, ext.sizes, 'ruler') + optionGroup('Цвет', 'colors', facets.colors, ext.colors, 'palette');
        if (facets.priceUseful) html += '<section class="dz-filter-group"><div class="dz-filter-group-title"><i data-lucide="banknote"></i><span>Цена</span></div><div class="dz-price-fields"><label><span>От</span><input id="dzPriceMin" type="number" inputmode="numeric" min="0" placeholder="' + facets.minPrice + '" value="' + esc(ext.minPrice) + '"></label><label><span>До</span><input id="dzPriceMax" type="number" inputmode="numeric" min="0" placeholder="' + facets.maxPrice + '" value="' + esc(ext.maxPrice) + '"></label></div></section>';
        const quick = [];
        if (facets.discountUseful) quick.push(toggleRow('Со скидкой', 'onlyDiscount', draft.legacy.onlyDiscount, 'badge-percent'));
        if (facets.stockUseful) quick.push(toggleRow('В наличии', 'inStock', draft.legacy.inStock, 'package-check'));
        if (facets.halalUseful && (draft.category === 'beauty' || draft.category === 'perfume')) quick.push(toggleRow('Халяль', 'halalOnly', draft.legacy.halalOnly, 'shield-check'));
        if (quick.length) html += '<section class="dz-filter-group"><div class="dz-filter-group-title"><i data-lucide="sparkles"></i><span>Быстрый выбор</span></div><div class="dz-filter-toggle-list">' + quick.join('') + '</div></section>';
        if (facets.cities.length >= 2) html += '<section class="dz-filter-group"><div class="dz-filter-group-title"><i data-lucide="map-pin"></i><span>Самовывоз</span></div><div class="dz-filter-option-grid">' + [''].concat(facets.cities).map(function (city) { return '<button type="button" class="dz-filter-option' + (draft.legacy.pickupCity === city ? ' is-active' : '') + '" data-city="' + esc(city) + '">' + esc(city || 'Любой город') + '</button>'; }).join('') + '</div></section>';
        if (!html) html = '<div class="dz-filter-empty"><i data-lucide="sliders-horizontal"></i><strong>Дополнительные фильтры пока не нужны</strong><span>В этой категории мало вариантов — показываем только полезные настройки.</span></div>';
        body.innerHTML = html;
        body.querySelectorAll('[data-list]').forEach(function (button) { button.addEventListener('click', function () { const key = button.dataset.list; const value = button.dataset.value || ''; const list = draft.extended[key] || []; draft.extended[key] = list.includes(value) ? list.filter(function (item) { return item !== value; }) : list.concat([value]); haptic(); renderDraft(); }); });
        body.querySelectorAll('[data-toggle]').forEach(function (button) { button.addEventListener('click', function () { const key = button.dataset.toggle; draft.legacy[key] = !draft.legacy[key]; haptic(); renderDraft(); }); });
        body.querySelectorAll('[data-city]').forEach(function (button) { button.addEventListener('click', function () { draft.legacy.pickupCity = button.dataset.city || ''; haptic(); renderDraft(); }); });
        icons();
    }
    function openFilterSheet(category, items) {
        ensureOverlays();
        draft = { category: category, items: items.slice(), legacy: Object.assign(defaultLegacy(), legacy), extended: copyExtended(getExtended(category)) };
        document.getElementById('dzFilterTitle').textContent = 'Фильтры · ' + CATEGORIES[category].label;
        renderDraft();
        const overlay = document.getElementById('dzCategoryFilterOverlay');
        overlay.classList.add('is-open'); overlay.setAttribute('aria-hidden', 'false'); document.body.classList.add('dz-conversion-sheet-open'); haptic();
    }
    function syncDraftPrices() {
        if (!draft) return;
        const min = document.getElementById('dzPriceMin'), max = document.getElementById('dzPriceMax');
        if (min) draft.extended.minPrice = min.value === '' ? '' : Math.max(0, Number(min.value) || 0);
        if (max) draft.extended.maxPrice = max.value === '' ? '' : Math.max(0, Number(max.value) || 0);
        if (draft.extended.minPrice !== '' && draft.extended.maxPrice !== '' && Number(draft.extended.minPrice) > Number(draft.extended.maxPrice)) {
            const temp = draft.extended.minPrice; draft.extended.minPrice = draft.extended.maxPrice; draft.extended.maxPrice = temp;
        }
    }
    function applyDraft() {
        if (!draft) return;
        syncDraftPrices();
        const category = draft.category;
        const nextLegacy = Object.assign({}, draft.legacy);
        extendedFilters[category] = copyExtended(draft.extended);
        closeFilterSheet();
        if (typeof window.navigateToCategory === 'function') window.navigateToCategory(category, nextLegacy);
    }
    function resetDraft() { if (!draft) return; draft.legacy = defaultLegacy(); draft.extended = defaultExtended(); haptic(); renderDraft(); }
    function closeFilterSheet() { const overlay = document.getElementById('dzCategoryFilterOverlay'); if (overlay) { overlay.classList.remove('is-open'); overlay.setAttribute('aria-hidden', 'true'); } document.body.classList.remove('dz-conversion-sheet-open'); draft = null; }
    function openSortSheet(category) {
        ensureOverlays();
        document.getElementById('dzSortTitle').textContent = 'Сортировка · ' + CATEGORIES[category].label;
        const body = document.getElementById('dzSortOptions');
        body.innerHTML = SORTS.map(function (entry) { return '<button type="button" class="dz-sort-option' + (legacy.sortBy === entry[0] ? ' is-active' : '') + '" data-sort="' + entry[0] + '"><span>' + esc(entry[1]) + '</span><i data-lucide="check"></i></button>'; }).join('');
        body.querySelectorAll('[data-sort]').forEach(function (button) { button.addEventListener('click', function () { const value = button.dataset.sort || 'newest'; closeSortSheet(); if (typeof window.setFilter === 'function') window.setFilter('sortBy', value); haptic(); }); });
        const overlay = document.getElementById('dzCategorySortOverlay'); overlay.classList.add('is-open'); overlay.setAttribute('aria-hidden', 'false'); document.body.classList.add('dz-conversion-sheet-open'); icons(); haptic();
    }
    function closeSortSheet() { const overlay = document.getElementById('dzCategorySortOverlay'); if (overlay) { overlay.classList.remove('is-open'); overlay.setAttribute('aria-hidden', 'true'); } document.body.classList.remove('dz-conversion-sheet-open'); }
    function resetAll(category) { extendedFilters[category] = defaultExtended(); legacy = defaultLegacy(); haptic(); if (typeof window.navigateToCategory === 'function') window.navigateToCategory(category, Object.assign({}, legacy)); }

    const CATEGORY_QUERY = Object.freeze({
        'обувь': 'shoes', 'обув': 'shoes', 'одежда': 'clothes', 'одежд': 'clothes',
        'косметика': 'beauty', 'косметик': 'beauty', 'аксессуары': 'accessories', 'аксессуар': 'accessories',
        'парфюм': 'perfume', 'парфюмерия': 'perfume', 'духи': 'perfume'
    });
    function scoreItem(item, query, categoryWord) {
        const q = normalize(query), name = normalize(item.name), brand = normalize(item.brand), article = normalize(item.article), sub = normalize(item.subcategory), colors = normalize(item.colors), sizes = normalize(item.sizes), description = normalize(item.description), shop = normalize(item.sellers && item.sellers.shop_name);
        let score = 0;
        if (name === q) score += 120; else if (name.startsWith(q)) score += 80; else if (name.includes(q)) score += 55;
        if (brand === q) score += 70; else if (brand.startsWith(q)) score += 45; else if (brand.includes(q)) score += 30;
        if (article === q) score += 90; else if (article.includes(q)) score += 40;
        if (sub === q) score += 40; else if (sub.includes(q)) score += 22;
        if (shop === q) score += 35; else if (shop.includes(q)) score += 18;
        if (colors.includes(q)) score += 12; if (sizes.includes(q)) score += 10; if (description.includes(q)) score += 5;
        if (categoryWord && item.category === categoryWord) score += 65;
        const tokens = q.split(/\s+/).filter(function (token) { return token.length >= 2; });
        if (tokens.length > 1) { const haystack = [name, brand, article, sub, colors, sizes, shop].join(' '); const matched = tokens.filter(function (token) { return haystack.includes(token); }).length; score += matched === tokens.length ? 35 : matched * 6; }
        return score;
    }
    function searchMatches(query) {
        const q = normalize(query); if (!q) return [];
        const categoryWord = CATEGORY_QUERY[q] || '';
        let items = Array.isArray(window._catalog) ? window._catalog.slice() : [];
        if (searchContext.scopeCategory) items = items.filter(function (item) { return item.category === searchContext.scopeCategory; });
        else if (categoryWord) items = items.filter(function (item) { return item.category === categoryWord; });
        return items.map(function (item) { return { item: item, score: scoreItem(item, q, categoryWord) }; }).filter(function (row) { return row.score > 0; }).sort(function (a, b) { return b.score - a.score || String(b.item.created_at || '').localeCompare(String(a.item.created_at || '')); }).map(function (row) { return row.item; });
    }
    function pruneSearchSuggestions() {
        const counts = Object.create(null);
        Object.keys(CATEGORIES).forEach(function (key) { counts[key] = 0; });
        (Array.isArray(window._catalog) ? window._catalog : []).forEach(function (item) { if (counts[item.category] !== undefined) counts[item.category] += 1; });
        document.querySelectorAll('#searchResults .search-suggestion-chip').forEach(function (button) {
            const category = CATEGORY_QUERY[normalize(button.textContent)] || '';
            if (category && counts[category] === 0) button.remove();
        });
    }
    function renderSearchScope() {
        const results = document.getElementById('searchResults'); if (!results) return;
        let bar = document.getElementById('dzSearchScope');
        if (!searchContext.scopeCategory) { if (bar) bar.remove(); const input = document.getElementById('searchInput'); if (input) input.placeholder = 'Товары, бренды и категории'; return; }
        if (!bar) { bar = document.createElement('div'); bar.id = 'dzSearchScope'; bar.className = 'dz-search-scope'; results.parentNode.insertBefore(bar, results); }
        const label = CATEGORIES[searchContext.scopeCategory].label;
        bar.innerHTML = '<span><i data-lucide="layers-3"></i>Ищем в категории <strong>' + esc(label) + '</strong></span><button type="button" data-everywhere>По всему DZ</button>';
        bar.querySelector('[data-everywhere]').addEventListener('click', function () { searchContext.scopeCategory = ''; renderSearchScope(); const input = document.getElementById('searchInput'); if (typeof window.runSearch === 'function') window.runSearch(input ? input.value : ''); haptic(); });
        const input = document.getElementById('searchInput'); if (input) input.placeholder = 'Поиск в категории «' + label + '»'; icons();
    }
    function ensureSearchSubmit() {
        const header = document.querySelector('#searchPage .native-search-header'), input = document.getElementById('searchInput'); if (!header || !input) return;
        let button = document.getElementById('dzSearchSubmit');
        if (!button) { button = document.createElement('button'); button.id = 'dzSearchSubmit'; button.className = 'dz-search-submit'; button.type = 'button'; button.setAttribute('aria-label', 'Найти'); button.innerHTML = '<i data-lucide="search"></i>'; header.appendChild(button); button.addEventListener('click', submitSearch); }
        if (!input.dataset.dzSubmitBound) { input.dataset.dzSubmitBound = 'true'; input.addEventListener('keydown', function (event) { if (event.key === 'Enter') { event.preventDefault(); submitSearch(); } }); }
        icons();
    }
    function submitSearch() { const input = document.getElementById('searchInput'); if (!input) return; if (typeof window.runSearch === 'function') window.runSearch(input.value); input.blur(); haptic(); }
    function restoreSearchOrigin() {
        const category = searchContext.originCategory; if (!category || !CATEGORIES[category]) return false;
        const savedLegacy = Object.assign({}, legacy), scroll = searchContext.returnScrollY; searchContext = emptySearchContext();
        if (typeof window.navigateToCategory !== 'function') return false;
        window.navigateToCategory(category, savedLegacy);
        requestAnimationFrame(function () { requestAnimationFrame(function () { window.scrollTo({ top: scroll, left: 0, behavior: 'auto' }); }); });
        return true;
    }

    function installFilterWrappers() {
        if (typeof window.applyCategoryFilters === 'function' && !window.applyCategoryFilters.__dzP212B) {
            const original = window.applyCategoryFilters;
            const wrapped = function (items) { const base = original.apply(this, arguments), category = (items && items[0] && items[0].category) || visibleCategory(); return CATEGORIES[category] ? applyExtended(base, category) : base; };
            wrapped.__dzP212B = true; window.applyCategoryFilters = wrapped;
        }
        if (typeof window.renderCategoryFilters === 'function' && !window.renderCategoryFilters.__dzP212B) {
            const original = window.renderCategoryFilters;
            const wrapped = function (category, allItems, filteredCount) { const result = original.apply(this, arguments); if (CATEGORIES[category]) upgradeCategoryBar(category, Array.isArray(allItems) ? allItems : [], filteredCount); return result; };
            wrapped.__dzP212B = true; window.renderCategoryFilters = wrapped;
        }
        if (typeof window.setFilter === 'function' && !window.setFilter.__dzP212B) {
            const original = window.setFilter;
            const wrapped = function (key, value) { legacy[key] = value; if (key === 'subcategory') { legacy.presetKey = ''; legacy.presetLabel = ''; } return original.apply(this, arguments); };
            wrapped.__dzP212B = true; window.setFilter = wrapped;
        }
        if (typeof window.resetFilters === 'function' && !window.resetFilters.__dzP212B) {
            const original = window.resetFilters;
            const wrapped = function () { const category = visibleCategory(); legacy = defaultLegacy(); if (category) extendedFilters[category] = defaultExtended(); return original.apply(this, arguments); };
            wrapped.__dzP212B = true; window.resetFilters = wrapped;
        }
        if (typeof window.resetCategoryPresetFilter === 'function' && !window.resetCategoryPresetFilter.__dzP212B) {
            const original = window.resetCategoryPresetFilter;
            const wrapped = function () { legacy.presetKey = ''; legacy.presetLabel = ''; return original.apply(this, arguments); };
            wrapped.__dzP212B = true; window.resetCategoryPresetFilter = wrapped;
        }
        if (typeof window.navigateToCategory === 'function' && !window.navigateToCategory.__dzP212B) {
            const original = window.navigateToCategory;
            const wrapped = function (category, options) {
                const source = options || {};
                legacy = Object.assign(defaultLegacy(), { subcategory: source.subcategory || '', presetKey: source.presetKey || '', presetLabel: source.presetLabel || '', sortBy: source.sortBy || legacy.sortBy || 'newest', halalOnly: Boolean(source.halalOnly), pickupOnly: Boolean(source.pickupOnly), pickupCity: source.pickupCity || '', onlyDiscount: Boolean(source.onlyDiscount), inStock: Boolean(source.inStock) });
                return original.apply(this, arguments);
            };
            wrapped.__dzP212B = true; window.navigateToCategory = wrapped;
        }
    }
    function installSearchWrappers() {
        if (typeof window.openSearch !== 'function' || window.openSearch.__dzP212B) return;
        const originalOpen = window.openSearch, originalClose = window.closeSearch, originalRender = window.renderSearchResults;
        const open = function () {
            const page = visiblePage(), category = visibleCategory();
            if (category) searchContext = { originCategory: category, scopeCategory: category, returnScrollY: Math.max(0, Math.round(window.scrollY || 0)) };
            else if (page !== 'productPage' || !searchContext.originCategory) searchContext = emptySearchContext();
            const result = originalOpen.apply(this, arguments); renderSearchScope(); ensureSearchSubmit(); return result;
        };
        open.__dzP212B = true; window.openSearch = open;
        const close = function () { const input = document.getElementById('searchInput'); if (input) input.blur(); document.body.classList.remove('search-mode'); if (searchContext.originCategory && restoreSearchOrigin()) return; searchContext = emptySearchContext(); return originalClose.apply(this, arguments); };
        close.__dzP212B = true; window.closeSearch = close;
        const matches = function (query) { return searchMatches(query); }; matches.__dzP212B = true; window.getSearchMatches = matches;
        if (typeof originalRender === 'function') {
            const render = function () { const result = originalRender.apply(this, arguments); pruneSearchSuggestions(); renderSearchScope(); return result; };
            render.__dzP212B = true; window.renderSearchResults = render;
        }
    }

    function boot() {
        if (window.DZ_CATEGORY_SEARCH_CONVERSION) return;
        installFilterWrappers(); installSearchWrappers(); ensureOverlays(); ensureSearchSubmit();
        window.DZ_CATEGORY_SEARCH_CONVERSION = Object.freeze({ build: BUILD, mode: 'presentation-only', scopedSearch: true, dynamicFacets: true });
        document.documentElement.dataset.dzCategorySearchConversion = BUILD;
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true }); else boot();
})();
