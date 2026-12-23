(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        root.DZ_CATALOG_HUB_V2 = api;
        api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'SUPERADMIN2B.0';
    const CATEGORY_ORDER = Object.freeze(['clothes', 'shoes', 'beauty', 'accessories', 'perfume']);
    const CATEGORY_PAGE_IDS = Object.freeze([
        'clothesPage', 'shoesPage', 'beautyPage', 'accessoriesPage', 'perfumePage', 'dynamicCategoryPage'
    ]);
    const PREVIEW = !!(root && root.__DZ_VISUAL_PREVIEW__ === true);
    const CATEGORY_META = Object.freeze({
        clothes: Object.freeze({
            label: 'Одежда',
            image: PREVIEW ? '/assets/categories/clothes.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2'
        }),
        shoes: Object.freeze({
            label: 'Обувь',
            image: PREVIEW ? '/assets/categories/shoes.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2'
        }),
        beauty: Object.freeze({
            label: 'Косметика',
            image: PREVIEW ? '/assets/categories/beauty.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2'
        }),
        accessories: Object.freeze({
            label: 'Аксессуары',
            image: PREVIEW ? '/assets/categories/accessories.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2'
        }),
        perfume: Object.freeze({
            label: 'Парфюм',
            image: PREVIEW ? '/assets/categories/perfume.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2'
        })
    });
    const OUT_OF_STOCK = new Set(['out_of_stock', 'out_stock', 'sold_out', 'none']);
    const MAX_DIRECT_SUBCATEGORIES = 4;

    const state = {
        installed: false,
        catalogListenerInstalled: false,
        taxonomyListenerInstalled: false,
        wrappedOpenCatalog: false,
        wrappedOpenCategory: false,
        wrappedNavigateToCategory: false,
        wrappedGoBack: false,
        catalogNavigationActive: false,
        categoryOrigin: null
    };

    function registry() {
        return root && root.DZ_TAXONOMY_REGISTRY || null;
    }

    function taxonomyRows() {
        const owner = registry();
        const rows = owner && typeof owner.getAll === 'function' ? owner.getAll() : [];
        return Array.isArray(rows) && rows.length ? rows : CATEGORY_ORDER.map(function (code) {
            return {
                code: code,
                title: CATEGORY_META[code].label,
                image_url: CATEGORY_META[code].image,
                position: CATEGORY_ORDER.indexOf(code) * 10 + 10,
                subcategories: []
            };
        });
    }

    function taxonomyRow(code) {
        const key = String(code || '').trim().toLowerCase();
        const owner = registry();
        if (owner && typeof owner.get === 'function') {
            const row = owner.get(key);
            if (row) return row;
        }
        return Object.prototype.hasOwnProperty.call(CATEGORY_META, key)
            ? {
                code: key,
                title: CATEGORY_META[key].label,
                image_url: CATEGORY_META[key].image,
                position: CATEGORY_ORDER.indexOf(key) * 10 + 10,
                subcategories: []
            }
            : null;
    }

    function normalizeCategory(value) {
        const key = String(value || '').trim().toLowerCase();
        return taxonomyRow(key) ? key : '';
    }

    function cleanSubcategory(value) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim();
    }

    function hasPositiveStock(product) {
        const variants = Array.isArray(product && product.variants) ? product.variants : [];
        if (variants.length) {
            return variants.some(function (variant) {
                return Number(variant && variant.stock) > 0;
            });
        }
        const sizeStock = product && product.size_stock && typeof product.size_stock === 'object'
            ? Object.values(product.size_stock)
            : [];
        if (sizeStock.length && sizeStock.some(function (value) { return Number(value) > 0; })) {
            return true;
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

    function deriveCatalogModel(products) {
        const source = Array.isArray(products) ? products : [];
        return taxonomyRows()
            .slice()
            .sort(function (a, b) {
                return Number(a.position || 0) - Number(b.position || 0)
                    || String(a.code || '').localeCompare(String(b.code || ''));
            })
            .map(function (taxonomy) {
                const key = String(taxonomy.code || '');
                const items = source.filter(function (product) {
                    return normalizeCategory(product && product.category) === key && isEligibleProduct(product);
                });
                if (!items.length) return null;

                const canonicalSubs = Array.isArray(taxonomy.subcategories)
                    ? taxonomy.subcategories.map(function (row) { return cleanSubcategory(row && row.title); }).filter(Boolean)
                    : [];
                const availableFromProducts = [];
                const seen = new Set();
                items.forEach(function (product) {
                    const value = cleanSubcategory(product && product.subcategory);
                    if (!value) return;
                    const dedupeKey = value.toLocaleLowerCase('ru-RU');
                    if (seen.has(dedupeKey)) return;
                    seen.add(dedupeKey);
                    availableFromProducts.push(value);
                });
                const orderedSubs = canonicalSubs.length
                    ? canonicalSubs.filter(function (value) {
                        return availableFromProducts.some(function (candidate) {
                            return candidate.toLocaleLowerCase('ru-RU') === value.toLocaleLowerCase('ru-RU');
                        });
                    })
                    : availableFromProducts;
                const subcategories = orderedSubs.slice(0, MAX_DIRECT_SUBCATEGORIES);
                return {
                    key: key,
                    label: String(taxonomy.title || key),
                    image: String(taxonomy.image_url || ''),
                    count: items.length,
                    subcategories: subcategories,
                    moreCount: Math.max(0, orderedSubs.length - subcategories.length)
                };
            })
            .filter(Boolean);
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

    function node(documentRef, tag, className, text) {
        const element = documentRef.createElement(tag);
        if (className) element.className = className;
        if (text != null) element.textContent = String(text);
        return element;
    }

    function renderIcons(rootRef) {
        try {
            if (rootRef && rootRef.DZ_ICONS && typeof rootRef.DZ_ICONS.render === 'function') {
                rootRef.DZ_ICONS.render(rootRef.document || document);
            }
        } catch (_) {}
    }

    function getVisibleCatalogCategoryPage(rootRef) {
        if (!rootRef || !rootRef.document) return '';
        for (const pageId of CATEGORY_PAGE_IDS) {
            const page = rootRef.document.getElementById(pageId);
            if (!page || page.hidden === true) continue;
            if (page.style && page.style.display === 'none') continue;
            if (typeof page.getAttribute === 'function' && page.getAttribute('aria-hidden') === 'true') continue;
            return pageId;
        }
        return '';
    }

    function withCatalogNavigation(callback) {
        state.categoryOrigin = 'catalog';
        state.catalogNavigationActive = true;
        try {
            return callback();
        } finally {
            state.catalogNavigationActive = false;
        }
    }

    function openCatalogCategory(rootRef, category) {
        const key = normalizeCategory(category);
        if (!key || !rootRef) return false;
        if (typeof rootRef.navigateToCategory === 'function') {
            withCatalogNavigation(function () {
                rootRef.navigateToCategory(key, {
                    subcategory: '',
                    presetKey: '',
                    presetLabel: ''
                });
            });
            return true;
        }
        if (typeof rootRef.openCategory === 'function') {
            withCatalogNavigation(function () {
                rootRef.openCategory(key);
            });
            return true;
        }
        return false;
    }

    function openCatalogSubcategory(rootRef, category, subcategory) {
        const key = normalizeCategory(category);
        const value = cleanSubcategory(subcategory);
        if (!rootRef || !key || !value || typeof rootRef.navigateToCategory !== 'function') return false;
        withCatalogNavigation(function () {
            rootRef.navigateToCategory(key, { subcategory: value });
        });
        return true;
    }

    function removeLegacySections(hub) {
        Array.from(hub.children || []).forEach(function (child) {
            if (!child || !child.classList) return;
            if (child.classList.contains('nv-catalog-hub-section') || child.classList.contains('dz-catalog-v2-section')) {
                child.remove();
            }
        });
    }

    function createCard(rootRef, category) {
        const documentRef = rootRef.document;
        const card = node(documentRef, 'article', 'dz-catalog-v2-card');
        card.dataset.category = category.key;

        const main = node(documentRef, 'button', 'dz-catalog-v2-main');
        main.type = 'button';
        main.setAttribute('aria-label', category.label + ', ' + formatProductCount(category.count));

        const media = node(documentRef, 'span', 'dz-catalog-v2-media');
        if (category.image) {
            const image = node(documentRef, 'img');
            image.src = category.image;
            image.alt = '';
            image.loading = 'lazy';
            media.appendChild(image);
        } else {
            const icon = node(documentRef, 'i');
            icon.setAttribute('data-dz-icon', 'shopping-bag');
            media.appendChild(icon);
        }

        const heading = node(documentRef, 'span', 'dz-catalog-v2-heading');
        heading.appendChild(node(documentRef, 'strong', '', category.label));
        heading.appendChild(node(documentRef, 'small', '', formatProductCount(category.count)));

        const chevron = node(documentRef, 'span', 'dz-catalog-v2-chevron', '›');
        chevron.setAttribute('aria-hidden', 'true');
        main.append(media, heading, chevron);
        main.addEventListener('click', function () {
            openCatalogCategory(rootRef, category.key);
        });
        card.appendChild(main);

        if (category.subcategories.length || category.moreCount > 0) {
            const chips = node(documentRef, 'div', 'dz-catalog-v2-chips');
            category.subcategories.forEach(function (subcategory) {
                const chip = node(documentRef, 'button', 'dz-catalog-v2-chip', subcategory);
                chip.type = 'button';
                chip.addEventListener('click', function (event) {
                    event.stopPropagation();
                    openCatalogSubcategory(rootRef, category.key, subcategory);
                });
                chips.appendChild(chip);
            });
            if (category.moreCount > 0) {
                const more = node(documentRef, 'button', 'dz-catalog-v2-more', 'Ещё ' + category.moreCount);
                more.type = 'button';
                more.addEventListener('click', function (event) {
                    event.stopPropagation();
                    openCatalogCategory(rootRef, category.key);
                });
                chips.appendChild(more);
            }
            card.appendChild(chips);
        }
        return card;
    }

    function renderCatalog(rootRef, products) {
        if (!rootRef || !rootRef.document) return null;
        const hub = rootRef.document.getElementById('catalogHubPage');
        if (!hub) return null;
        const model = deriveCatalogModel(products);
        removeLegacySections(hub);

        const section = node(rootRef.document, 'section', 'nv-catalog-hub-section dz-catalog-v2-section');
        section.setAttribute('aria-labelledby', 'dzCatalogV2Title');
        const head = node(rootRef.document, 'div', 'nv-catalog-hub-section-head dz-catalog-v2-head');
        const title = node(rootRef.document, 'h2', '', 'Категории');
        title.id = 'dzCatalogV2Title';
        head.appendChild(title);
        section.appendChild(head);

        const list = node(rootRef.document, 'div', 'dz-catalog-v2-list');
        if (model.length) {
            model.forEach(function (category) {
                list.appendChild(createCard(rootRef, category));
            });
        } else {
            const empty = node(rootRef.document, 'div', 'dz-catalog-v2-empty');
            empty.appendChild(node(rootRef.document, 'strong', '', 'Пока нет доступных товаров'));
            empty.appendChild(node(rootRef.document, 'span', '', 'Категории появятся здесь вместе с товарами.'));
            list.appendChild(empty);
        }
        section.appendChild(list);
        hub.appendChild(section);
        hub.dataset.catalogV2 = BUILD;
        rootRef.document.documentElement.dataset.dzCatalogHubV2 = BUILD;
        renderIcons(rootRef);
        return model;
    }

    function render(options) {
        if (!root) return null;
        const products = options && Array.isArray(options.products)
            ? options.products
            : (Array.isArray(root._catalog) ? root._catalog : []);
        return renderCatalog(root, products);
    }

    function attachCatalogListener() {
        if (!root || state.catalogListenerInstalled || typeof root.addEventListener !== 'function') return false;
        root.addEventListener('dz:catalog-loaded', function (event) {
            const detail = event && event.detail && typeof event.detail === 'object' ? event.detail : {};
            const products = Array.isArray(detail.products)
                ? detail.products
                : (Array.isArray(root._catalog) ? root._catalog : []);
            try { render({ products: products }); }
            catch (error) { console.warn('[catalog-v2] render after catalog update failed', error); }
        });
        state.catalogListenerInstalled = true;
        return true;
    }

    function attachTaxonomyListener() {
        if (!root || state.taxonomyListenerInstalled || typeof root.addEventListener !== 'function') return false;
        root.addEventListener('dz:taxonomy-loaded', function () {
            try { render({ products: Array.isArray(root._catalog) ? root._catalog : [] }); }
            catch (error) { console.warn('[catalog-v2] render after taxonomy update failed', error); }
        });
        state.taxonomyListenerInstalled = true;
        return true;
    }

    function wrapOpenCatalog() {
        if (!root || state.wrappedOpenCatalog || typeof root.openCatalog !== 'function') return false;
        const original = root.openCatalog;
        root.openCatalog = function () {
            state.categoryOrigin = null;
            try {
                render({ products: Array.isArray(root._catalog) ? root._catalog : [] });
            } catch (error) {
                console.warn('[catalog-v2] pre-open render failed', error);
            }
            return original.apply(this, arguments);
        };
        state.wrappedOpenCatalog = true;
        return true;
    }

    function wrapOpenCategory() {
        if (!root || state.wrappedOpenCategory || typeof root.openCategory !== 'function') return false;
        const original = root.openCategory;
        root.openCategory = function () {
            if (!state.catalogNavigationActive) state.categoryOrigin = null;
            return original.apply(this, arguments);
        };
        state.wrappedOpenCategory = true;
        return true;
    }

    function wrapNavigateToCategory() {
        if (!root || state.wrappedNavigateToCategory || typeof root.navigateToCategory !== 'function') return false;
        const original = root.navigateToCategory;
        root.navigateToCategory = function () {
            if (!state.catalogNavigationActive) state.categoryOrigin = null;
            return original.apply(this, arguments);
        };
        state.wrappedNavigateToCategory = true;
        return true;
    }

    function wrapGoBack() {
        if (!root || state.wrappedGoBack || typeof root.goBack !== 'function') return false;
        const original = root.goBack;
        root.goBack = function () {
            const visibleCategoryPage = getVisibleCatalogCategoryPage(root);
            if (state.categoryOrigin === 'catalog' && visibleCategoryPage && typeof root.openCatalog === 'function') {
                state.categoryOrigin = null;
                root.openCatalog();
                return;
            }
            return original.apply(this, arguments);
        };
        state.wrappedGoBack = true;
        return true;
    }

    function attachHooks() {
        const catalog = attachCatalogListener();
        const taxonomy = attachTaxonomyListener();
        const open = wrapOpenCatalog();
        const openCategory = wrapOpenCategory();
        const navigate = wrapNavigateToCategory();
        const back = wrapGoBack();
        if (Array.isArray(root && root._catalog)) {
            try { render({ products: root._catalog }); }
            catch (error) { console.warn('[catalog-v2] initial render failed', error); }
        }
        return catalog || taxonomy || open || openCategory || navigate || back;
    }

    function install() {
        if (!root || !root.document || state.installed) return;
        state.installed = true;
        const attempt = function () { attachHooks(); };
        attempt();
        root.setTimeout(attempt, 0);
        root.setTimeout(attempt, 100);
        root.setTimeout(attempt, 600);
        if (root.document.readyState === 'loading') {
            root.document.addEventListener('DOMContentLoaded', attempt, { once: true });
        } else {
            attempt();
        }
    }

    return Object.freeze({
        BUILD,
        CATEGORY_ORDER,
        CATEGORY_META,
        CATEGORY_PAGE_IDS,
        MAX_DIRECT_SUBCATEGORIES,
        normalizeCategory,
        cleanSubcategory,
        hasPositiveStock,
        isEligibleProduct,
        deriveCatalogModel,
        formatProductCount,
        getVisibleCatalogCategoryPage,
        openCatalogCategory,
        openCatalogSubcategory,
        renderCatalog,
        render,
        install
    });
});
