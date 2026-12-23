(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) {
        root.DZ_TAXONOMY_REGISTRY = api;
        if (root.document) api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'SUPERADMIN2B.0';
    const SAFE_CODE = /^[a-z0-9][a-z0-9_-]{1,39}$/;
    const PRODUCT_TYPES = new Set(['generic', 'clothes', 'shoes', 'accessories', 'beauty', 'perfume']);
    const PREVIEW = !!(root && root.__DZ_VISUAL_PREVIEW__ === true);
    const FALLBACK = Object.freeze([
        Object.freeze({
            code: 'clothes', title: 'Одежда', summary: 'Мужская · Женская · Верхняя',
            image_url: PREVIEW ? '/assets/categories/clothes.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2',
            position: 10, is_featured: false, product_type: 'clothes', available_product_count: 0,
            subcategories: Object.freeze([]), version: 1
        }),
        Object.freeze({
            code: 'shoes', title: 'Обувь', summary: 'Кроссовки · Ботинки · Сандалии',
            image_url: PREVIEW ? '/assets/categories/shoes.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2',
            position: 20, is_featured: false, product_type: 'shoes', available_product_count: 0,
            subcategories: Object.freeze([]), version: 1
        }),
        Object.freeze({
            code: 'beauty', title: 'Косметика', summary: 'Уход · Макияж · Для волос',
            image_url: PREVIEW ? '/assets/categories/beauty.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2',
            position: 30, is_featured: false, product_type: 'beauty', available_product_count: 0,
            subcategories: Object.freeze([]), version: 1
        }),
        Object.freeze({
            code: 'accessories', title: 'Аксессуары', summary: 'Сумки · Часы · Украшения',
            image_url: PREVIEW ? '/assets/categories/accessories.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2',
            position: 40, is_featured: false, product_type: 'accessories', available_product_count: 0,
            subcategories: Object.freeze([]), version: 1
        }),
        Object.freeze({
            code: 'perfume', title: 'Парфюм', summary: 'Женские · Мужские · Унисекс',
            image_url: PREVIEW ? '/assets/categories/perfume.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2',
            position: 50, is_featured: false, product_type: 'perfume', available_product_count: 0,
            subcategories: Object.freeze([]), version: 1
        })
    ]);

    const state = {
        installed: false,
        loaded: false,
        source: 'fallback',
        fallback: true,
        categories: FALLBACK.map(function (row) { return Object.freeze({ ...row }); }),
        loadPromise: null
    };

    function cleanText(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength);
    }

    function safeHttpsUrl(value) {
        try {
            const raw = String(value || '');
            if (window.__DZ_VISUAL_PREVIEW__ === true && raw.charAt(0) === '/' && raw.charAt(1) !== '/') {
                return window.location.origin + raw;
            }
            const url = new URL(raw, 'https://dz.invalid/');
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) {
            return '';
        }
    }

    function normalizeSubcategory(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const title = cleanText(raw.title, 50);
        if (!title) return null;
        const position = Number(raw.position);
        const count = Number(raw.available_product_count);
        return Object.freeze({
            title: title,
            position: Number.isFinite(position) ? position : 1000,
            available_product_count: Number.isFinite(count) && count > 0 ? Math.floor(count) : 0
        });
    }

    function normalizeRow(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const code = String(raw.code || '').trim().toLowerCase();
        const title = cleanText(raw.title, 80);
        const image = safeHttpsUrl(raw.image_url);
        if (!SAFE_CODE.test(code) || !title || !image) return null;
        const position = Number(raw.position);
        const version = Number(raw.version);
        const count = Number(raw.available_product_count);
        const productType = cleanText(raw.product_type, 20).toLowerCase();
        const subSeen = new Set();
        const subcategories = (Array.isArray(raw.subcategories) ? raw.subcategories : [])
            .map(normalizeSubcategory)
            .filter(function (row) {
                if (!row) return false;
                const key = row.title.toLocaleLowerCase('ru-RU');
                if (subSeen.has(key)) return false;
                subSeen.add(key);
                return true;
            })
            .sort(function (a, b) {
                return a.position - b.position || a.title.localeCompare(b.title, 'ru');
            });
        return Object.freeze({
            code: code,
            title: title,
            summary: cleanText(raw.summary, 180),
            image_url: image,
            position: Number.isFinite(position) ? position : 0,
            is_featured: raw.is_featured === true,
            product_type: PRODUCT_TYPES.has(productType) ? productType : 'generic',
            available_product_count: Number.isFinite(count) && count > 0 ? Math.floor(count) : 0,
            subcategories: Object.freeze(subcategories),
            version: Number.isFinite(version) && version > 0 ? Math.floor(version) : 1
        });
    }

    function normalizeRows(rows) {
        const seen = new Set();
        return (Array.isArray(rows) ? rows : [])
            .map(normalizeRow)
            .filter(function (row) {
                if (!row || seen.has(row.code)) return false;
                seen.add(row.code);
                return true;
            })
            .sort(function (a, b) {
                return a.position - b.position || a.code.localeCompare(b.code);
            });
    }

    function emit() {
        if (!root || typeof root.dispatchEvent !== 'function') return;
        try {
            const detail = snapshot();
            const event = typeof root.CustomEvent === 'function'
                ? new root.CustomEvent('dz:taxonomy-loaded', { detail: detail })
                : null;
            if (event) root.dispatchEvent(event);
        } catch (_) {}
    }

    function apply(rows, options) {
        state.categories = normalizeRows(rows);
        state.loaded = true;
        state.fallback = Boolean(options && options.fallback);
        state.source = state.fallback ? 'server-fallback' : 'live';
        emit();
        return getAll();
    }

    function restoreFallback() {
        state.categories = FALLBACK.map(function (row) { return Object.freeze({ ...row }); });
        state.loaded = false;
        state.fallback = true;
        state.source = 'fallback';
        emit();
        return getAll();
    }

    function getAll() {
        return state.categories.slice();
    }

    function get(code) {
        const key = String(code || '').trim().toLowerCase();
        return state.categories.find(function (row) { return row.code === key; }) || null;
    }

    function has(code) {
        return Boolean(get(code));
    }

    function codes() {
        return state.categories.map(function (row) { return row.code; });
    }

    function productType(code) {
        const row = get(code);
        return row ? row.product_type : 'generic';
    }

    function subcategories(code) {
        const row = get(code);
        return row ? row.subcategories.slice() : [];
    }

    function snapshot() {
        return Object.freeze({
            build: BUILD,
            loaded: state.loaded,
            fallback: state.fallback,
            source: state.source,
            categories: getAll()
        });
    }

    async function load(force) {
        if (state.loadPromise && !force) return state.loadPromise;
        if (!root || typeof root.apiJson !== 'function') return snapshot();
        state.loadPromise = (async function () {
            try {
                const result = await root.apiJson('/public/categories', {
                    method: 'GET',
                    timeoutMs: 6000
                });
                const payload = result && result.data;
                if (!result || !result.ok || !payload || !Array.isArray(payload.categories)) {
                    throw new Error((payload && payload.error) || 'taxonomy unavailable');
                }
                apply(payload.categories, { fallback: payload.fallback === true });
            } catch (error) {
                console.warn('[dz-taxonomy] frontend fallback active', error);
                restoreFallback();
            }
            return snapshot();
        })().finally(function () {
            state.loadPromise = null;
        });
        return state.loadPromise;
    }

    function install() {
        if (state.installed) return api;
        state.installed = true;
        if (!root || !root.document) return api;
        const start = function () { load(false); };
        if (root.document.readyState === 'loading') {
            root.document.addEventListener('DOMContentLoaded', start, { once: true });
        } else {
            start();
        }
        return api;
    }

    const api = Object.freeze({
        build: BUILD,
        install: install,
        load: load,
        apply: apply,
        restoreFallback: restoreFallback,
        getAll: getAll,
        get: get,
        has: has,
        codes: codes,
        productType: productType,
        subcategories: subcategories,
        snapshot: snapshot,
        FALLBACK: FALLBACK
    });

    return api;
});
