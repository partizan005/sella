(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) {
        root.DZ_TAXONOMY_REGISTRY = api;
        if (root.document) api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'LAUNCH3A2.0';
    const SAFE_CODE = /^[a-z0-9][a-z0-9_-]{1,39}$/;
    const FALLBACK = Object.freeze([
        Object.freeze({
            code: 'clothes', title: 'Одежда', summary: 'Мужская · Женская · Верхняя',
            image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2',
            position: 10, is_featured: false, version: 1
        }),
        Object.freeze({
            code: 'shoes', title: 'Обувь', summary: 'Кроссовки · Ботинки · Сандалии',
            image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2',
            position: 20, is_featured: false, version: 1
        }),
        Object.freeze({
            code: 'beauty', title: 'Косметика', summary: 'Уход · Макияж · Для волос',
            image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2',
            position: 30, is_featured: false, version: 1
        }),
        Object.freeze({
            code: 'accessories', title: 'Аксессуары', summary: 'Сумки · Часы · Украшения',
            image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2',
            position: 40, is_featured: false, version: 1
        }),
        Object.freeze({
            code: 'perfume', title: 'Парфюм', summary: 'Женские · Мужские · Унисекс',
            image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2',
            position: 50, is_featured: false, version: 1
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
            const url = new URL(String(value || ''), 'https://dz.invalid/');
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) {
            return '';
        }
    }

    function normalizeRow(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const code = String(raw.code || '').trim().toLowerCase();
        const title = cleanText(raw.title, 80);
        const image = safeHttpsUrl(raw.image_url);
        if (!SAFE_CODE.test(code) || !title || !image) return null;
        const position = Number(raw.position);
        const version = Number(raw.version);
        return Object.freeze({
            code: code,
            title: title,
            summary: cleanText(raw.summary, 180),
            image_url: image,
            position: Number.isFinite(position) ? position : 0,
            is_featured: raw.is_featured === true,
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
        const normalized = normalizeRows(rows);
        state.categories = normalized;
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
        snapshot: snapshot,
        FALLBACK: FALLBACK
    });

    return api;
});