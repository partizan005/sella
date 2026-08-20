/* DZ P2.17A.1 — generic buyer category routing.
 *
 * Navigation/presentation adapter only. The trusted catalog remains owned by
 * marketplace-app.js and P2.17A keeps category creation disabled. This layer
 * collapses five duplicated runtime category pages into one reusable shell and
 * removes page-id routing as a prerequisite for a future taxonomy expansion.
 */
(function () {
    'use strict';

    const BUILD = 'P2.17A.1';
    const SAFE_CODE = /^[a-z0-9][a-z0-9_-]{1,39}$/;
    const LEGACY_CODES = Object.freeze(['clothes', 'shoes', 'beauty', 'accessories', 'perfume']);
    const LEGACY_SET = new Set(LEGACY_CODES);
    const LEGACY_PAGE_IDS = Object.freeze({
        clothes: 'clothesPage',
        shoes: 'shoesPage',
        beauty: 'beautyPage',
        accessories: 'accessoriesPage',
        perfume: 'perfumePage'
    });
    const LEGACY_GRID_IDS = Object.freeze({
        clothes: 'clothesGrid',
        shoes: 'shoesGrid',
        beauty: 'beautyGrid',
        accessories: 'accessoriesGrid',
        perfume: 'perfumeGrid'
    });
    const LOGICAL_PAGE_ID = 'categoryPage';
    const LOGICAL_GRID_ID = 'categoryGrid';
    const pathname = String(window.location && window.location.pathname || '').toLowerCase();
    const isMarketplace = pathname === '/' || pathname.endsWith('/index.html');

    let shell = null;
    let grid = null;
    let installed = false;
    const original = Object.create(null);

    function clean(value, maximum) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maximum || 200);
    }

    function normalizeCode(value) {
        const code = clean(value, 40).toLowerCase();
        return SAFE_CODE.test(code) ? code : '';
    }

    function taxonomyRows() {
        const source = window.DZ_CATEGORY_TAXONOMY;
        return source && Array.isArray(source.categories) ? source.categories : [];
    }

    function legacyMeta(code) {
        try {
            if (typeof HOME_CATEGORY_CONFIG !== 'undefined' && HOME_CATEGORY_CONFIG && HOME_CATEGORY_CONFIG[code]) {
                const row = HOME_CATEGORY_CONFIG[code];
                return {
                    code,
                    title: clean(row.label || code, 80),
                    summary: clean(row.summary || '', 180),
                    image_url: clean(row.image || '', 1000)
                };
            }
        } catch (_) {}
        return { code, title: code, summary: '', image_url: '' };
    }

    function metadataFor(value) {
        const code = normalizeCode(value);
        if (!code) return null;
        const remote = taxonomyRows().find(function (row) {
            return normalizeCode(row && row.code) === code;
        });
        if (remote) {
            return {
                code,
                title: clean(remote.title || code, 80),
                summary: clean(remote.summary || '', 180),
                image_url: clean(remote.image_url || '', 1000)
            };
        }
        return legacyMeta(code);
    }

    function categoryExists(value) {
        const code = normalizeCode(value);
        if (!code) return false;
        if (LEGACY_SET.has(code)) return true;
        if (taxonomyRows().some(function (row) { return normalizeCode(row && row.code) === code; })) return true;
        return (Array.isArray(window._catalog) ? window._catalog : []).some(function (item) {
            return normalizeCode(item && item.category) === code;
        });
    }

    function renderIcons() {
        try {
            if (typeof window.renderLucide === 'function') window.renderLucide();
            else if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.8 } });
            }
        } catch (_) {}
    }

    function findShell() {
        return shell || document.querySelector('[data-dz-generic-category-page="true"]');
    }

    function findGrid() {
        return grid || (findShell() && findShell().querySelector('[data-dz-generic-category-grid="true"]'));
    }

    function activeCode() {
        const page = findShell();
        return normalizeCode(page && page.dataset ? page.dataset.catalogCategory : '');
    }

    function shellVisible() {
        const page = findShell();
        return Boolean(page && !page.hidden && page.style.display !== 'none');
    }

    function ensureShell() {
        if (shell && shell.isConnected) return shell;
        const template = document.getElementById('clothesPage');
        if (!template) return null;

        LEGACY_CODES.slice(1).forEach(function (code) {
            const duplicate = document.getElementById(LEGACY_PAGE_IDS[code]);
            if (duplicate && duplicate !== template) duplicate.remove();
        });

        shell = template;
        shell.dataset.dzGenericCategoryPage = 'true';
        shell.dataset.catalogCategory = 'clothes';
        shell.dataset.dzGenericCategoryBuild = BUILD;

        grid = shell.querySelector('.native-products-grid, .products-grid');
        if (grid) grid.dataset.dzGenericCategoryGrid = 'true';
        return shell;
    }

    function syncCompatibilityIds(code) {
        const page = ensureShell();
        const productGrid = findGrid();
        if (!page) return;
        /* While P2.17A authority is intentionally frozen to five codes, keep the
         * active legacy id as a compatibility signal for P2.12B scoped search.
         * New codes already use the generic logical id and will become reachable
         * only after P2.17A.2 enables end-to-end taxonomy creation. */
        page.id = LEGACY_PAGE_IDS[code] || LOGICAL_PAGE_ID;
        if (productGrid) productGrid.id = LEGACY_GRID_IDS[code] || LOGICAL_GRID_ID;
    }

    function syncShell(value) {
        const code = normalizeCode(value);
        const page = ensureShell();
        if (!code || !page) return false;
        syncCompatibilityIds(code);
        const meta = metadataFor(code) || { code, title: code, summary: '', image_url: '' };
        page.dataset.catalogCategory = code;
        page.dataset.dzCategoryCode = code;

        const title = page.querySelector('.dz-category-head h1, .native-catalog-header h1');
        const summary = page.querySelector('.dz-category-head p, .native-catalog-header p');
        const image = page.querySelector('.dz-category-head-media img, .native-catalog-header-image img, .native-catalog-header img');
        const search = page.querySelector('.dz-category-search-entry, .native-catalog-search');
        const placeholder = search && search.querySelector('.ts-placeholder');
        if (title) title.textContent = meta.title || code;
        if (summary) summary.textContent = meta.summary || 'Товары категории DZ';
        if (image && meta.image_url) image.src = meta.image_url;
        if (search) search.setAttribute('aria-label', 'Искать в категории «' + (meta.title || code) + '»');
        if (placeholder) placeholder.textContent = 'Искать в ' + String(meta.title || code).toLocaleLowerCase('ru-RU');

        page.querySelectorAll('.category-filters').forEach(function (node) { node.remove(); });
        if (grid) grid.innerHTML = '<div class="loading">Загрузка...</div>';
        renderIcons();
        return true;
    }

    function showGenericPage() {
        const page = ensureShell();
        if (!page) return;
        const hub = document.getElementById('catalogHubPage');
        if (hub) {
            hub.hidden = true;
            hub.setAttribute('aria-hidden', 'true');
            hub.style.display = 'none';
        }
        page.hidden = false;
        page.setAttribute('aria-hidden', 'false');
        page.style.display = 'block';
        if (typeof window.syncBottomNavState === 'function') window.syncBottomNavState('catalogHubPage');
        if (typeof window.updateTelegramBackButton === 'function') window.updateTelegramBackButton('clothesPage');
        if (typeof window.updateProductActionBar === 'function') window.updateProductActionBar(false);
        document.body.classList.remove('search-mode');
        requestAnimationFrame(function () { window.scrollTo({ top: 0, left: 0, behavior: 'auto' }); });
    }

    function hideGenericPage() {
        const page = findShell();
        if (!page) return;
        page.hidden = true;
        page.setAttribute('aria-hidden', 'true');
        page.style.display = 'none';
    }

    function installNormalizeAdapter() {
        if (typeof window.normalizeCategory !== 'function' || window.normalizeCategory.__dzP217a1) return;
        original.normalizeCategory = window.normalizeCategory;
        const wrapped = function (value) {
            const raw = clean(value, 40).toLowerCase();
            const legacyAliases = {
                'одежда': 'clothes', wear: 'clothes', fashion: 'clothes',
                'косметика': 'beauty', cosmetics: 'beauty', makeup: 'beauty',
                'обувь': 'shoes', footwear: 'shoes',
                'аксессуары': 'accessories', accessory: 'accessories',
                'парфюм': 'perfume', fragrance: 'perfume'
            };
            if (Object.prototype.hasOwnProperty.call(legacyAliases, raw)) return legacyAliases[raw];
            if (SAFE_CODE.test(raw)) return raw;
            return original.normalizeCategory.apply(this, arguments);
        };
        wrapped.__dzP217a1 = true;
        window.normalizeCategory = wrapped;
    }

    function installPageAdapter() {
        if (typeof window.updatePage !== 'function' || window.updatePage.__dzP217a1) return;
        original.updatePage = window.updatePage;
        const wrapped = function (pageId) {
            if (pageId === LOGICAL_PAGE_ID) {
                original.updatePage.call(this, 'catalogHubPage');
                showGenericPage();
                return;
            }
            const page = findShell();
            if (page && pageId === page.id) {
                original.updatePage.apply(this, arguments);
                showGenericPage();
                return;
            }
            hideGenericPage();
            return original.updatePage.apply(this, arguments);
        };
        wrapped.__dzP217a1 = true;
        window.updatePage = wrapped;
    }

    function installVisiblePageAdapter() {
        if (typeof window.getVisibleBuyerPageId !== 'function' || window.getVisibleBuyerPageId.__dzP217a1) return;
        original.getVisibleBuyerPageId = window.getVisibleBuyerPageId;
        const wrapped = function () {
            if (shellVisible()) return LOGICAL_PAGE_ID;
            return original.getVisibleBuyerPageId.apply(this, arguments);
        };
        wrapped.__dzP217a1 = true;
        window.getVisibleBuyerPageId = wrapped;
    }

    function genericRenderCategoryFilters(category, allItems, filteredCount) {
        const pageEl = findShell();
        const productGrid = findGrid();
        if (!pageEl || !productGrid) return;
        let bar = pageEl.querySelector('.category-filters');
        if (!bar) {
            bar = document.createElement('div');
            bar.className = 'category-filters';
            productGrid.parentNode.insertBefore(bar, productGrid);
        }
        bar.id = normalizeCode(category) + 'Filters';
        const subs = [...new Set((allItems || []).map(function (item) { return item.subcategory; }).filter(Boolean))].sort();
        const cities = [...new Set((allItems || []).map(function (item) { return item.pickup_city; }).filter(Boolean))].sort();
        const isBeautyOrPerfume = category === 'beauty' || category === 'perfume';
        const activeCount = typeof window.countActiveFilters === 'function' ? window.countActiveFilters() : 0;
        const escapeHtml = typeof window.escHtml === 'function' ? window.escHtml : function (value) { return clean(value, 200); };
        const jsArg = typeof window.inlineJsArg === 'function' ? window.inlineJsArg : function (value) { return JSON.stringify(String(value || '')); };
        const subChips = subs.length > 0
            ? '<div class="filter-chips">' +
              ((typeof activeFilters !== 'undefined' && activeFilters.presetKey)
                ? '<button class="filter-chip active" onclick="resetCategoryPresetFilter()">' + escapeHtml(activeFilters.presetLabel) + ' · Сбросить</button>'
                : '<button class="filter-chip ' + ((typeof activeFilters === 'undefined' || !activeFilters.subcategory) ? 'active' : '') + '" onclick="setFilter(\'subcategory\',\'\')">Все</button>') +
              subs.map(function (subcategory) {
                  const active = typeof activeFilters !== 'undefined' && activeFilters.subcategory === subcategory;
                  return '<button class="filter-chip ' + (active ? 'active' : '') + '" onclick="setFilter(\'subcategory\',' + jsArg(subcategory) + ')">' + escapeHtml(subcategory) + '</button>';
              }).join('') + '</div>'
            : '';
        const filters = typeof activeFilters !== 'undefined' ? activeFilters : {};
        bar.innerHTML = subChips +
            '<div class="filter-row">' +
                '<select class="filter-sort" onchange="setFilter(\'sortBy\', this.value)">' +
                    '<option value="newest" ' + (filters.sortBy === 'newest' ? 'selected' : '') + '>Сначала новые</option>' +
                    '<option value="price_asc" ' + (filters.sortBy === 'price_asc' ? 'selected' : '') + '>Цена ↑</option>' +
                    '<option value="price_desc" ' + (filters.sortBy === 'price_desc' ? 'selected' : '') + '>Цена ↓</option>' +
                    '<option value="discount" ' + (filters.sortBy === 'discount' ? 'selected' : '') + '>Скидка ↓</option>' +
                '</select>' +
                '<button class="filter-toggle ' + (filters.onlyDiscount ? 'active' : '') + '" onclick="setFilter(\'onlyDiscount\', ' + (!filters.onlyDiscount) + ')">% Скидки</button>' +
                '<button class="filter-toggle ' + (filters.inStock ? 'active' : '') + '" onclick="setFilter(\'inStock\', ' + (!filters.inStock) + ')">В наличии</button>' +
                (isBeautyOrPerfume ? '<button class="filter-toggle ' + (filters.halalOnly ? 'active' : '') + '" onclick="setFilter(\'halalOnly\', ' + (!filters.halalOnly) + ')">Халяль</button>' : '') +
                (cities.length ? '<select class="filter-sort" onchange="setFilter(\'pickupCity\', this.value)"><option value="">Любой город</option>' + cities.map(function (city) { return '<option value="' + escapeHtml(city) + '" ' + (filters.pickupCity === city ? 'selected' : '') + '>' + escapeHtml(city) + '</option>'; }).join('') + '</select>' : '') +
            '</div>' +
            '<div class="filter-meta"><span>Найдено: ' + Number(filteredCount || 0) + '</span>' +
                (activeCount > 0 ? '<button class="filter-reset" onclick="resetFilters();loadProducts(' + jsArg(category) + ');">Сбросить фильтры (' + activeCount + ')</button>' : '') +
            '</div>';
    }

    function installFilterRenderer() {
        if (typeof window.renderCategoryFilters !== 'function' || window.renderCategoryFilters.__dzP217a1) return;
        original.renderCategoryFilters = window.renderCategoryFilters;
        genericRenderCategoryFilters.__dzP217a1 = true;
        window.renderCategoryFilters = genericRenderCategoryFilters;
    }

    async function genericLoadProducts(value) {
        const code = normalizeCode(value);
        const productGrid = findGrid();
        if (!code || !productGrid) return;
        const catalog = Array.isArray(window._catalog)
            ? window._catalog
            : (typeof window.loadCatalog === 'function' ? await window.loadCatalog() : []);
        const allInCategory = (catalog || []).filter(function (item) {
            return normalizeCode(item && item.category) === code;
        });
        if (!allInCategory.length) {
            productGrid.innerHTML = '<div class="nv-catalog-empty"><span class="nv-catalog-empty-icon"><i data-lucide="package-search"></i></span><strong>Товаров пока нет</strong><span>Вернитесь позже или откройте другую категорию.</span></div>';
            const oldBar = findShell() && findShell().querySelector('.category-filters');
            if (oldBar) oldBar.remove();
            renderIcons();
            return;
        }
        const filtered = typeof window.applyCategoryFilters === 'function'
            ? window.applyCategoryFilters(allInCategory)
            : allInCategory.slice();
        window._products = window._products || {};
        window._products[code] = filtered;
        if (typeof window.renderCategoryFilters === 'function') {
            window.renderCategoryFilters(code, allInCategory, filtered.length);
        }
        if (typeof window.renderProductsGrid === 'function') {
            window.renderProductsGrid(productGrid, filtered, code);
        }
    }

    function installProductsAdapter() {
        if (typeof window.loadProducts === 'function' && !window.loadProducts.__dzP217a1) {
            original.loadProducts = window.loadProducts;
            genericLoadProducts.__dzP217a1 = true;
            window.loadProducts = genericLoadProducts;
        }
        if (typeof window.openProductById === 'function' && !window.openProductById.__dzP217a1) {
            original.openProductById = window.openProductById;
            const wrappedOpen = function (category, index) {
                const code = normalizeCode(category);
                const item = window._products && window._products[code] ? window._products[code][index] : null;
                if (!item) return;
                if (typeof window.captureProductReturnState === 'function') {
                    window.captureProductReturnState(LOGICAL_PAGE_ID, code);
                }
                if (typeof window.openProductDetail === 'function') window.openProductDetail(item);
            };
            wrappedOpen.__dzP217a1 = true;
            window.openProductById = wrappedOpen;
        }
    }

    function installFilterReloadAdapters() {
        if (typeof window.setFilter === 'function' && !window.setFilter.__dzP217a1) {
            original.setFilter = window.setFilter;
            const wrappedSet = function () {
                const code = normalizeCode(typeof currentCategory !== 'undefined' ? currentCategory : '');
                const result = original.setFilter.apply(this, arguments);
                if (code && !LEGACY_SET.has(code)) Promise.resolve(window.loadProducts(code));
                return result;
            };
            wrappedSet.__dzP217a1 = true;
            window.setFilter = wrappedSet;
        }
        if (typeof window.resetCategoryPresetFilter === 'function' && !window.resetCategoryPresetFilter.__dzP217a1) {
            original.resetCategoryPresetFilter = window.resetCategoryPresetFilter;
            const wrappedReset = function () {
                const code = normalizeCode(typeof currentCategory !== 'undefined' ? currentCategory : '');
                const result = original.resetCategoryPresetFilter.apply(this, arguments);
                if (code && !LEGACY_SET.has(code)) Promise.resolve(window.loadProducts(code));
                return result;
            };
            wrappedReset.__dzP217a1 = true;
            window.resetCategoryPresetFilter = wrappedReset;
        }
    }

    function installNavigationAdapter() {
        if (typeof window.navigateToCategory === 'function' && !window.navigateToCategory.__dzP217a1) {
            original.navigateToCategory = window.navigateToCategory;
            const wrapped = function (value, options) {
                const code = normalizeCode(value);
                if (!code || !categoryExists(code)) return false;
                const next = options || {};
                if (typeof currentCategory !== 'undefined') currentCategory = code;
                if (typeof currentProduct !== 'undefined') currentProduct = null;
                if (typeof activeFilters !== 'undefined') {
                    activeFilters.subcategory = next.subcategory || '';
                    activeFilters.presetKey = next.presetKey || '';
                    activeFilters.presetLabel = next.presetLabel || '';
                    activeFilters.sortBy = next.sortBy || activeFilters.sortBy || 'newest';
                    activeFilters.halalOnly = Boolean(next.halalOnly);
                    activeFilters.pickupOnly = Boolean(next.pickupOnly);
                    activeFilters.pickupCity = next.pickupCity || '';
                    activeFilters.onlyDiscount = Boolean(next.onlyDiscount);
                    activeFilters.inStock = Boolean(next.inStock);
                }
                if (!syncShell(code)) return false;
                if (typeof window.closeAllCategoriesSheet === 'function') window.closeAllCategoriesSheet();
                window.updatePage(LOGICAL_PAGE_ID);
                Promise.resolve(window.loadProducts(code));
                return true;
            };
            wrapped.__dzP217a1 = true;
            window.navigateToCategory = wrapped;
            window.openCategory = function (value) { return window.navigateToCategory(value); };
        }
    }

    function installBackAdapter() {
        if (typeof window.goBack !== 'function' || window.goBack.__dzP217a1) return;
        original.goBack = window.goBack;
        const wrapped = function () {
            const code = normalizeCode(typeof currentCategory !== 'undefined' ? currentCategory : '');
            if (code && typeof currentProduct !== 'undefined' && currentProduct) {
                currentProduct = null;
                window.updatePage(LOGICAL_PAGE_ID);
                if (typeof window.restoreProductReturnPosition === 'function') {
                    window.restoreProductReturnPosition(LOGICAL_PAGE_ID);
                }
                return;
            }
            if (code && shellVisible()) {
                if (typeof currentCategory !== 'undefined') currentCategory = null;
                if (typeof window.openCatalog === 'function') return window.openCatalog();
                if (typeof window.openHomePage === 'function') return window.openHomePage();
            }
            return original.goBack.apply(this, arguments);
        };
        wrapped.__dzP217a1 = true;
        window.goBack = wrapped;
    }

    function refresh() {
        const code = activeCode();
        if (!code) return false;
        return syncShell(code);
    }

    function install() {
        if (!isMarketplace || installed) return;
        const page = ensureShell();
        if (!page) return;
        installNormalizeAdapter();
        installPageAdapter();
        installVisiblePageAdapter();
        installFilterRenderer();
        installProductsAdapter();
        installFilterReloadAdapters();
        installNavigationAdapter();
        installBackAdapter();
        installed = true;
        window.DZ_GENERIC_CATEGORY_ROUTING = Object.freeze({
            build: BUILD,
            logicalPageId: LOGICAL_PAGE_ID,
            isSafeCode: function (value) { return Boolean(normalizeCode(value)); },
            exists: categoryExists,
            metadataFor,
            activeCode,
            refresh
        });
        document.documentElement.dataset.dzGenericCategoryRouting = BUILD;
    }

    if (isMarketplace) {
        if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
        else install();
    }
})();
