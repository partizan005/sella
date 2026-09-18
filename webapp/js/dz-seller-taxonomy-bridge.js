(function () {
    'use strict';

    const BUILD = 'SUPERADMIN2B.0';
    const PRODUCT_TYPES = new Set(['generic', 'clothes', 'shoes', 'accessories', 'beauty', 'perfume']);
    const state = {
        loaded: false,
        loading: null,
        categories: []
    };

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 200);
    }

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }

    function sellerId() {
        const seller = window._currentSellerProfile || null;
        return seller && seller.id != null ? String(seller.id) : '';
    }

    async function post(path, payload, timeoutMs) {
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 12000,
            json: { init_data: initData(), seller_id: sellerId(), ...(payload || {}) }
        });
        if (!result.ok) {
            throw new Error(clean(result.data && result.data.error, 240) || 'Taxonomy unavailable');
        }
        return result.data || {};
    }

    function normalizeSubcategory(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const title = clean(raw.title, 50);
        if (!title) return null;
        return Object.freeze({
            title: title,
            position: Number.isFinite(Number(raw.position)) ? Number(raw.position) : 1000
        });
    }

    function normalizeCategory(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const code = clean(raw.code, 40).toLowerCase();
        const title = clean(raw.title, 80);
        if (!/^[a-z0-9][a-z0-9_-]{1,39}$/.test(code) || !title) return null;
        const productType = clean(raw.product_type, 20).toLowerCase();
        const subcategories = (Array.isArray(raw.subcategories) ? raw.subcategories : [])
            .map(normalizeSubcategory)
            .filter(Boolean)
            .sort(function (a, b) {
                return a.position - b.position || a.title.localeCompare(b.title, 'ru');
            });
        return Object.freeze({
            code: code,
            title: title,
            product_type: PRODUCT_TYPES.has(productType) ? productType : 'generic',
            position: Number.isFinite(Number(raw.position)) ? Number(raw.position) : 1000,
            subcategories: Object.freeze(subcategories)
        });
    }

    function apply(rows) {
        const seen = new Set();
        state.categories = (Array.isArray(rows) ? rows : [])
            .map(normalizeCategory)
            .filter(function (row) {
                if (!row || seen.has(row.code)) return false;
                seen.add(row.code);
                return true;
            })
            .sort(function (a, b) {
                return a.position - b.position || a.code.localeCompare(b.code);
            });
        state.loaded = true;
        window.dispatchEvent(new CustomEvent('dz:seller-taxonomy-loaded', {
            detail: { categories: state.categories.slice(), build: BUILD }
        }));
        return snapshot();
    }

    async function load(force) {
        if (state.loading && !force) return state.loading;
        state.loading = (async function () {
            const data = await post('/seller/taxonomy', {}, 12000);
            if (!Array.isArray(data.categories)) throw new Error('Taxonomy unavailable');
            return apply(data.categories);
        })().finally(function () {
            state.loading = null;
        });
        return state.loading;
    }

    function getAll() {
        return state.categories.slice();
    }

    function get(code) {
        const key = clean(code, 40).toLowerCase();
        return state.categories.find(function (row) { return row.code === key; }) || null;
    }

    function subcategories(code) {
        const row = get(code);
        return row ? row.subcategories.map(function (item) { return item.title; }) : [];
    }

    function productType(code) {
        const row = get(code);
        return row ? row.product_type : 'generic';
    }

    function snapshot() {
        return Object.freeze({
            build: BUILD,
            loaded: state.loaded,
            categories: getAll()
        });
    }

    function fieldSelect(labelText) {
        const editor = document.querySelector('.swp-editor-overlay');
        if (!editor) return null;
        const fields = editor.querySelectorAll('.swp-field');
        for (const field of fields) {
            const label = field.firstElementChild;
            if (!label || !clean(label.textContent, 100).startsWith(labelText)) continue;
            const select = field.querySelector('select');
            if (select) return select;
        }
        return null;
    }

    function editorIsExistingProduct() {
        const title = document.querySelector('.swp-editor-overlay [data-swp-editor-title]');
        return Boolean(title && clean(title.textContent, 100).includes('Редактировать'));
    }

    function addOption(select, value, label, hidden) {
        const option = document.createElement('option');
        option.value = value;
        option.textContent = label;
        if (hidden) option.dataset.dzHiddenTaxonomy = '1';
        select.appendChild(option);
    }

    function syncSelectors() {
        const categorySelect = fieldSelect('Категория');
        const subcategorySelect = fieldSelect('Подкатегория');
        if (!categorySelect || !subcategorySelect || !state.loaded) return false;

        const existing = editorIsExistingProduct();
        const pendingCategory = clean(
            categorySelect.dataset.dzPendingCategory || categorySelect.value,
            40
        ).toLowerCase();
        const pendingSubcategory = clean(
            subcategorySelect.dataset.dzPendingSubcategory || subcategorySelect.value,
            50
        );

        categorySelect.replaceChildren();
        state.categories.forEach(function (category) {
            addOption(categorySelect, category.code, category.title, false);
        });

        const categoryVisible = state.categories.some(function (row) {
            return row.code === pendingCategory;
        });
        if (pendingCategory && !categoryVisible && existing) {
            addOption(
                categorySelect,
                pendingCategory,
                pendingCategory + ' · скрыта администратором',
                true
            );
        }
        if (pendingCategory && Array.from(categorySelect.options).some(function (o) { return o.value === pendingCategory; })) {
            categorySelect.value = pendingCategory;
        } else if (state.categories.length) {
            categorySelect.value = state.categories[0].code;
        }

        const selectedCategory = categorySelect.value;
        const visibleSubcategories = subcategories(selectedCategory);
        subcategorySelect.replaceChildren();
        addOption(subcategorySelect, '', '— Не выбрано —', false);
        visibleSubcategories.forEach(function (title) {
            addOption(subcategorySelect, title, title, false);
        });
        if (
            pendingSubcategory &&
            !visibleSubcategories.includes(pendingSubcategory) &&
            existing &&
            selectedCategory === pendingCategory
        ) {
            addOption(
                subcategorySelect,
                pendingSubcategory,
                pendingSubcategory + ' · скрыта администратором',
                true
            );
        }
        if (Array.from(subcategorySelect.options).some(function (o) { return o.value === pendingSubcategory; })) {
            subcategorySelect.value = pendingSubcategory;
        } else {
            subcategorySelect.value = '';
        }

        delete categorySelect.dataset.dzPendingCategory;
        delete subcategorySelect.dataset.dzPendingSubcategory;
        categorySelect.dataset.dzTaxonomy = BUILD;
        subcategorySelect.dataset.dzTaxonomy = BUILD;
        categorySelect.dispatchEvent(new CustomEvent('dz:seller-taxonomy-sync', { bubbles: true }));
        return true;
    }

    function onEditorOpen() {
        load(false)
            .then(function () {
                window.setTimeout(syncSelectors, 0);
                window.setTimeout(syncSelectors, 40);
            })
            .catch(function (error) {
                console.warn('[dz-seller-taxonomy] load failed', error);
            });
    }

    document.addEventListener('nevo:seller-product-editor-open', onEditorOpen);
    window.addEventListener('dz:seller-taxonomy-loaded', function () {
        const editor = document.querySelector('.swp-editor-overlay');
        if (editor && editor.getAttribute('aria-hidden') === 'false') syncSelectors();
    });

    document.addEventListener('DOMContentLoaded', function () {
        load(false).catch(function () {});
    }, { once: true });

    window.DZ_SELLER_TAXONOMY_BRIDGE = Object.freeze({
        build: BUILD,
        load: load,
        sync: syncSelectors,
        getAll: getAll,
        get: get,
        subcategories: subcategories,
        productType: productType,
        snapshot: snapshot
    });
})();
