/* Stage P2.12A — DZ buyer discovery and merchandising.
 * Presentation-only: trusted /public-catalog remains product/inventory authority.
 * P2.16B extends this existing discovery owner with the Catalog navigation shell.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12A.0';
    const DZ_CATALOG_REBUILD_BUILD = 'P2.16B.0';
    const ENDPOINT = '/public/merchandising';
    const MAX_VISIBLE = 4;
    const MAX_PER_CATEGORY = 2;
    const SUPABASE_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';
    const CATEGORY_KEYS = new Set(['clothes', 'shoes', 'beauty', 'accessories', 'perfume']);

    function clean(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 200);
    }

    function safeImage(value) {
        try {
            const url = new URL(String(value || ''));
            if (url.protocol !== 'https:' || url.hostname !== SUPABASE_HOST) return '';
            return url.href;
        } catch (_) {
            return '';
        }
    }

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function money(value) {
        const number = Number(value || 0);
        if (!Number.isFinite(number)) return '';
        return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(number) + ' ₽';
    }

    function productImage(product) {
        const direct = safeImage(product && product.photo);
        if (direct) return direct;
        const photos = product && Array.isArray(product.photos) ? product.photos : [];
        for (const item of photos) {
            const candidate = safeImage(item);
            if (candidate) return candidate;
        }
        return '';
    }

    function categoryKey(product) {
        const key = clean(product && product.category, 40).toLowerCase();
        return CATEGORY_KEYS.has(key) ? key : '';
    }

    function catalog() {
        return Array.isArray(window._catalog)
            ? window._catalog.filter(function (item) { return item && item.id != null; })
            : [];
    }

    function explicitUnavailable(product) {
        const status = clean(product && product.stock_status, 80).toLowerCase();
        if (status && (status.includes('нет') || status.includes('out'))) return true;
        const totalResolvers = [
            window.getProductTotalStock,
            window.productTotalStock,
            window.totalStock
        ];
        for (const resolver of totalResolvers) {
            if (typeof resolver !== 'function') continue;
            try {
                const total = Number(resolver(product));
                if (Number.isFinite(total)) return total <= 0;
            } catch (_) {}
        }
        return false;
    }

    function categoryCounts(items) {
        const counts = Object.create(null);
        CATEGORY_KEYS.forEach(function (key) { counts[key] = 0; });
        items.forEach(function (product) {
            const key = categoryKey(product);
            if (key) counts[key] += 1;
        });
        return counts;
    }

    function categoryFromOnclick(node) {
        const source = String(node && node.getAttribute && node.getAttribute('onclick') || '');
        const match = source.match(/(?:openCategory|navigateToCategory)\(['\"]([a-z0-9_-]+)['\"]\)/i);
        return match ? String(match[1]).toLowerCase() : '';
    }

    function applyEmptyCategoryVisibility(counts, root) {
        const scope = root || document;
        scope.querySelectorAll('.home-category-item[data-category]').forEach(function (item) {
            const key = clean(item.dataset.category, 40).toLowerCase();
            const empty = CATEGORY_KEYS.has(key) && Number(counts[key] || 0) === 0;
            item.hidden = empty;
            item.style.display = empty ? 'none' : '';
            item.setAttribute('aria-hidden', empty ? 'true' : 'false');
        });

        scope.querySelectorAll('button[onclick*="openCategory("], button[onclick*="navigateToCategory("]').forEach(function (button) {
            const key = categoryFromOnclick(button);
            if (!CATEGORY_KEYS.has(key)) return;
            const empty = Number(counts[key] || 0) === 0;
            button.hidden = empty;
            button.style.display = empty ? 'none' : '';
            button.setAttribute('aria-hidden', empty ? 'true' : 'false');
        });
    }

    function makeProductCard(product) {
        const card = element('button', 'dz-merch-card');
        card.type = 'button';
        card.setAttribute('aria-label', 'Открыть ' + (clean(product.name, 120) || 'товар'));

        const media = element('span', 'dz-merch-card-media');
        const imageUrl = productImage(product);
        if (imageUrl) {
            const image = document.createElement('img');
            image.src = imageUrl;
            image.alt = '';
            image.loading = 'lazy';
            image.decoding = 'async';
            media.appendChild(image);
        } else {
            const fallback = element('span', 'dz-merch-card-placeholder');
            const icon = document.createElement('i');
            icon.setAttribute('data-lucide', 'shopping-bag');
            fallback.appendChild(icon);
            media.appendChild(fallback);
        }

        const copy = element('span', 'dz-merch-card-copy');
        const brand = clean(product.brand, 80);
        if (brand) copy.appendChild(element('span', 'dz-merch-card-brand', brand));
        copy.appendChild(element('strong', 'dz-merch-card-name', clean(product.name, 120) || 'Товар'));

        const priceRow = element('span', 'dz-merch-card-price-row');
        priceRow.appendChild(element('strong', 'dz-merch-card-price', money(product.price)));
        const previous = Number(product.previous_price || 0);
        const current = Number(product.price || 0);
        if (Number.isFinite(previous) && Number.isFinite(current) && previous > current && current > 0) {
            priceRow.appendChild(element('span', 'dz-merch-card-old-price', money(previous)));
        }
        copy.appendChild(priceRow);

        card.append(media, copy);
        card.addEventListener('click', function () {
            try {
                if (typeof window.hapticSelection === 'function') window.hapticSelection();
                if (typeof window.openProductDirect === 'function') {
                    window.openProductDirect(String(product.id));
                    return;
                }
                if (typeof window.openProduct === 'function') window.openProduct(product);
            } catch (error) {
                console.warn('[dz-merchandising] product navigation failed', error);
            }
        });
        return card;
    }

    function chooseTrending(items, rankedIds) {
        const byId = new Map(items.map(function (item) { return [String(item.id), item]; }));
        const categoryUse = Object.create(null);
        const selected = [];

        for (const rawId of rankedIds) {
            const product = byId.get(String(rawId));
            if (!product || explicitUnavailable(product)) continue;
            const key = categoryKey(product) || 'other';
            if (Number(categoryUse[key] || 0) >= MAX_PER_CATEGORY) continue;
            selected.push(product);
            categoryUse[key] = Number(categoryUse[key] || 0) + 1;
            if (selected.length >= MAX_VISIBLE) break;
        }
        return selected;
    }

    function renderTrending(products) {
        if (products.length < 2) return false;
        const homePicks = document.getElementById('homePicks');
        const anchor = homePicks && homePicks.closest('.home-section');
        if (!anchor || document.getElementById('dzMerchandisingSection')) return false;

        const section = element('section', 'home-section dz-merchandising-section');
        section.id = 'dzMerchandisingSection';
        section.dataset.build = BUILD;

        const head = element('div', 'home-section-head dz-merchandising-head');
        const copy = element('div');
        copy.appendChild(element('div', 'home-section-title', 'Сейчас выбирают'));
        copy.appendChild(element('div', 'home-section-subtitle', 'Товары с живым интересом покупателей DZ.'));
        head.appendChild(copy);

        const grid = element('div', 'dz-merchandising-grid');
        products.forEach(function (product) { grid.appendChild(makeProductCard(product)); });
        section.append(head, grid);
        anchor.parentNode.insertBefore(section, anchor);

        try {
            if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
            }
        } catch (_) {}
        return true;
    }

    async function fetchRanking() {
        if (typeof window.apiJson !== 'function') return [];
        try {
            const result = await window.apiJson(ENDPOINT, {
                method: 'GET',
                timeoutMs: 6000
            });
            const data = result && result.data ? result.data : {};
            if (!result || !result.ok || data.ok === false) return [];
            const ids = Array.isArray(data.trending_product_ids) ? data.trending_product_ids : [];
            return ids.map(function (value) { return clean(value, 128); }).filter(Boolean).slice(0, 16);
        } catch (error) {
            console.warn('[dz-merchandising] ranking fallback active', error);
            return [];
        }
    }

    function wrapAllCategories(counts) {
        if (typeof window.openAllCategoriesSheet !== 'function') return;
        if (window.openAllCategoriesSheet.__dzMerchandisingWrapped) return;
        const original = window.openAllCategoriesSheet;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            Promise.resolve().then(function () {
                applyEmptyCategoryVisibility(categoryCounts(catalog()), document);
            });
            return result;
        };
        wrapped.__dzMerchandisingWrapped = true;
        window.openAllCategoriesSheet = wrapped;
    }

    /* P2.16B — Catalog / Categories Rebuild. The existing trusted catalog and
       P2.12B filter/search runtime stay authoritative; this is presentation only. */
    function catalogConfig(category) {
        try {
            if (typeof HOME_CATEGORY_CONFIG !== 'undefined' && HOME_CATEGORY_CONFIG && HOME_CATEGORY_CONFIG[category]) {
                return HOME_CATEGORY_CONFIG[category];
            }
        } catch (_) {}
        return { label: category, summary: '', image: '' };
    }

    function catalogSummary(category, config) {
        try {
            if (typeof getHomeCategorySubcategories === 'function') {
                const actual = getHomeCategorySubcategories(category);
                if (actual.length) return actual.slice(0, 3).map(function (entry) { return clean(entry.value, 60); }).filter(Boolean).join(' · ');
            }
            if (typeof getHomeCategorySummary === 'function') {
                const summary = clean(getHomeCategorySummary(category), 160);
                if (summary) return summary;
            }
        } catch (_) {}
        return clean(config && config.summary, 160);
    }

    function productCountLabel(count) {
        const value = Math.max(0, Number(count) || 0);
        const mod10 = value % 10;
        const mod100 = value % 100;
        let word = 'товаров';
        if (!(mod100 >= 11 && mod100 <= 14)) {
            if (mod10 === 1) word = 'товар';
            else if (mod10 >= 2 && mod10 <= 4) word = 'товара';
        }
        return value + ' ' + word;
    }

    function appendLucide(parent, name, className) {
        const icon = document.createElement('i');
        icon.setAttribute('data-lucide', name);
        if (className) icon.className = className;
        parent.appendChild(icon);
        return icon;
    }

    function renderCatalogCategoryRow(category, count) {
        const config = catalogConfig(category);
        const row = element('button', 'dz-catalog-category-row');
        row.type = 'button';
        row.dataset.category = category;
        row.setAttribute('aria-label', 'Открыть категорию ' + clean(config.label, 80));

        const media = element('span', 'dz-catalog-category-media');
        const imageUrl = safeImage(config.image);
        if (imageUrl) {
            const image = document.createElement('img');
            image.src = imageUrl;
            image.alt = '';
            image.loading = 'eager';
            image.decoding = 'async';
            media.appendChild(image);
        } else {
            const fallback = element('span', 'dz-catalog-category-fallback', clean(config.label, 1).toUpperCase());
            media.appendChild(fallback);
        }

        const copy = element('span', 'dz-catalog-category-copy');
        copy.appendChild(element('strong', '', clean(config.label, 80)));
        const summary = catalogSummary(category, config);
        if (summary) copy.appendChild(element('small', '', summary));

        const trailing = element('span', 'dz-catalog-category-trailing');
        trailing.appendChild(element('span', 'dz-catalog-category-count', productCountLabel(count)));
        appendLucide(trailing, 'chevron-right');

        row.append(media, copy, trailing);
        row.addEventListener('click', function () {
            if (typeof window.hapticSelection === 'function') window.hapticSelection();
            if (typeof window.navigateToCategory === 'function') window.navigateToCategory(category);
            else if (typeof window.openCategory === 'function') window.openCategory(category);
        });
        return row;
    }

    function renderCatalogHub() {
        const page = document.getElementById('catalogHubPage');
        if (!page || window._shopSlug) return false;
        const items = catalog();
        const counts = categoryCounts(items);
        const visibleCategories = Array.from(CATEGORY_KEYS).filter(function (key) { return Number(counts[key] || 0) > 0; });

        page.classList.add('dz-catalog-hub-page');
        page.dataset.dzCatalogBuild = DZ_CATALOG_REBUILD_BUILD;

        const header = element('header', 'dz-catalog-hub-head');
        header.appendChild(element('h1', '', 'Каталог'));
        header.appendChild(element('p', '', 'Выберите раздел или найдите нужный товар.'));

        const search = element('button', 'dz-catalog-search-entry');
        search.type = 'button';
        search.setAttribute('aria-label', 'Поиск по каталогу');
        appendLucide(search, 'search');
        search.appendChild(element('span', '', 'Поиск товаров, брендов и магазинов'));
        search.addEventListener('click', function () {
            if (typeof window.openSearch === 'function') window.openSearch();
        });

        const section = element('section', 'dz-catalog-section');
        const sectionHead = element('div', 'dz-catalog-section-head');
        sectionHead.appendChild(element('h2', '', 'Категории'));
        sectionHead.appendChild(element('span', '', productCountLabel(items.length)));
        section.appendChild(sectionHead);

        if (visibleCategories.length) {
            const list = element('div', 'dz-catalog-category-list');
            list.setAttribute('role', 'list');
            visibleCategories.forEach(function (category) {
                const row = renderCatalogCategoryRow(category, counts[category]);
                row.setAttribute('role', 'listitem');
                list.appendChild(row);
            });
            section.appendChild(list);
        } else {
            const empty = element('div', 'dz-catalog-empty');
            appendLucide(empty, 'package-search');
            empty.appendChild(element('strong', '', 'Каталог пока пуст'));
            empty.appendChild(element('span', '', 'Новые товары появятся здесь после публикации продавцами.'));
            section.appendChild(empty);
        }

        page.replaceChildren(header, search, section);
        try {
            if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.8 } });
            }
        } catch (_) {}
        return true;
    }

    function upgradeCategoryPages() {
        const counts = categoryCounts(catalog());
        CATEGORY_KEYS.forEach(function (category) {
            const config = catalogConfig(category);
            const pageId = category === 'clothes' ? 'clothesPage'
                : category === 'shoes' ? 'shoesPage'
                : category === 'beauty' ? 'beautyPage'
                : category === 'accessories' ? 'accessoriesPage'
                : 'perfumePage';
            const page = document.getElementById(pageId);
            if (!page) return;
            page.classList.add('dz-category-page');

            const header = page.querySelector('.native-catalog-header, .dz-category-head');
            if (header) {
                header.className = 'dz-category-head';
                header.dataset.category = category;
                const copy = element('div', 'dz-category-head-copy');
                copy.appendChild(element('h1', '', clean(config.label, 80)));
                const summary = catalogSummary(category, config);
                if (summary) copy.appendChild(element('p', '', summary));
                copy.appendChild(element('span', 'dz-category-head-count', productCountLabel(counts[category])));

                const media = element('span', 'dz-category-head-media');
                const imageUrl = safeImage(config.image);
                if (imageUrl) {
                    const image = document.createElement('img');
                    image.src = imageUrl;
                    image.alt = '';
                    image.loading = 'eager';
                    image.decoding = 'async';
                    media.appendChild(image);
                } else {
                    media.appendChild(element('span', 'dz-catalog-category-fallback', clean(config.label, 1).toUpperCase()));
                }
                header.replaceChildren(copy, media);
            }

            const search = page.querySelector('.native-catalog-search, .dz-category-search-entry');
            if (search) {
                search.className = 'dz-category-search-entry';
                search.setAttribute('aria-label', 'Поиск в категории ' + clean(config.label, 80));
                search.replaceChildren();
                appendLucide(search, 'search');
                search.appendChild(element('span', '', 'Поиск в категории'));
                appendLucide(search, 'chevron-right', 'dz-category-search-chevron');
            }
        });
        try {
            if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.8 } });
            }
        } catch (_) {}
    }

    function refreshCatalogShell() {
        if (window._shopSlug) return;
        renderCatalogHub();
        upgradeCategoryPages();
    }

    function wrapCatalogEntry() {
        if (typeof window.openCatalog !== 'function' || window.openCatalog.__dzP216B) return;
        const original = window.openCatalog;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            refreshCatalogShell();
            return result;
        };
        wrapped.__dzP216B = true;
        window.openCatalog = wrapped;
    }

    async function boot() {
        if (window.DZ_BUYER_MERCHANDISING) return;
        if (window._shopSlug) return;

        try {
            if (window.NEVO_MARKETPLACE_BOOT && typeof window.NEVO_MARKETPLACE_BOOT.then === 'function') {
                await window.NEVO_MARKETPLACE_BOOT;
            }
        } catch (_) {}

        const items = catalog();
        if (!items.length || window._shopSlug) {
            refreshCatalogShell();
            return;
        }
        const counts = categoryCounts(items);
        applyEmptyCategoryVisibility(counts, document);
        wrapAllCategories(counts);
        wrapCatalogEntry();
        refreshCatalogShell();

        const rankedIds = await fetchRanking();
        const chosen = chooseTrending(items, rankedIds);
        renderTrending(chosen);

        window.DZ_BUYER_MERCHANDISING = Object.freeze({
            build: BUILD,
            catalogBuild: DZ_CATALOG_REBUILD_BUILD,
            categoryCounts: Object.freeze({ ...counts }),
            trendingProductIds: Object.freeze(chosen.map(function (item) { return String(item.id); }))
        });
        document.documentElement.dataset.dzBuyerMerchandising = BUILD;
        document.documentElement.dataset.dzCatalogRebuild = DZ_CATALOG_REBUILD_BUILD;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { boot(); }, { once: true });
    } else {
        boot();
    }
})();