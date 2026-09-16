(function () {
    'use strict';

    const BUILD = 'LAUNCH3A2.0';
    const originalOptions = new WeakMap();

    function registry() {
        return window.DZ_TAXONOMY_REGISTRY || null;
    }

    function categorySelect() {
        const editor = document.querySelector('.swp-editor-overlay');
        if (!editor) return null;
        const fields = editor.querySelectorAll('.swp-field');
        for (const field of fields) {
            if (!String(field.textContent || '').includes('Категория')) continue;
            const select = field.querySelector('select');
            if (select) return select;
        }
        return null;
    }

    function remember(select) {
        if (originalOptions.has(select)) return originalOptions.get(select);
        const map = new Map();
        Array.from(select.options || []).forEach(function (option) {
            const value = String(option.value || '').trim();
            if (value) map.set(value, String(option.textContent || value).trim());
        });
        originalOptions.set(select, map);
        return map;
    }

    function editorIsExistingProduct() {
        const title = document.querySelector('.swp-editor-overlay [data-swp-editor-title]');
        return Boolean(title && String(title.textContent || '').includes('Редактировать'));
    }

    function syncSelector() {
        const select = categorySelect();
        const owner = registry();
        if (!select || !owner || typeof owner.getAll !== 'function') return false;

        const supported = remember(select);
        const current = String(select.value || '').trim();
        const existing = editorIsExistingProduct();
        const visible = owner.getAll().filter(function (category) {
            return supported.has(String(category.code || ''));
        });

        select.replaceChildren();
        visible.forEach(function (category) {
            const code = String(category.code || '');
            const option = document.createElement('option');
            option.value = code;
            option.textContent = String(category.title || supported.get(code) || code);
            select.appendChild(option);
        });

        const currentVisible = visible.some(function (category) {
            return String(category.code || '') === current;
        });
        if (current && !currentVisible && supported.has(current) && existing) {
            const hidden = document.createElement('option');
            hidden.value = current;
            hidden.textContent = supported.get(current) + ' · скрыта администратором';
            hidden.dataset.dzHiddenCategory = '1';
            select.prepend(hidden);
            select.value = current;
        } else if (currentVisible) {
            select.value = current;
        } else if (visible.length) {
            select.value = String(visible[0].code || '');
            select.dispatchEvent(new Event('change', { bubbles: true }));
        }

        select.dataset.dzTaxonomy = BUILD;
        return true;
    }

    function onEditorOpen() {
        window.setTimeout(syncSelector, 0);
        window.setTimeout(syncSelector, 60);
    }

    document.addEventListener('nevo:seller-product-editor-open', onEditorOpen);
    window.addEventListener('dz:taxonomy-loaded', function () {
        const editor = document.querySelector('.swp-editor-overlay');
        if (editor && editor.getAttribute('aria-hidden') === 'false') syncSelector();
    });

    document.addEventListener('DOMContentLoaded', function () {
        window.setTimeout(syncSelector, 700);
    }, { once: true });

    window.DZ_SELLER_TAXONOMY_BRIDGE = Object.freeze({
        build: BUILD,
        sync: syncSelector
    });
})();