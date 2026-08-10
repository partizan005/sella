var __rest = (this && this.__rest) || function (s, e) {
    var t = {};
    for (var p in s) if (Object.prototype.hasOwnProperty.call(s, p) && e.indexOf(p) < 0)
        t[p] = s[p];
    if (s != null && typeof Object.getOwnPropertySymbols === "function")
        for (var i = 0, p = Object.getOwnPropertySymbols(s), n = p.length; i < n; i++) {
            if (e.indexOf(p[i]) < 0 && Object.prototype.propertyIsEnumerable.call(s, p[i]))
                t[p[i]] = s[p[i]];
        }
    return t;
};
/* Shared backend HTTP client for NEVO. Public browser code only. */
(function () {
    'use strict';
    const DEFAULT_TIMEOUT_MS = 15000;
    const API_ORIGIN = new URL(window.NEVO_CONFIG.API_URL).origin;
    const TELEGRAM_REQUIRED_PATHS = new Set(['/public-catalog', '/public/home']);
    class NevoApiError extends Error {
        constructor(message, details = {}) {
            var _a;
            super(message);
            this.name = 'NevoApiError';
            this.code = details.code || 'API_ERROR';
            this.status = details.status || 0;
            this.url = details.url || '';
            this.data = (_a = details.data) !== null && _a !== void 0 ? _a : null;
            this.cause = details.cause;
        }
    }
    function resolveApiUrl(path) {
        const raw = String(path !== null && path !== void 0 ? path : '').trim();
        if (!raw)
            throw new NevoApiError('Не указан адрес API', { code: 'INVALID_API_PATH' });
        const url = /^https?:\/\//i.test(raw)
            ? new URL(raw)
            : new URL(raw.startsWith('/') ? raw : `/${raw}`, `${API_ORIGIN}/`);
        if (url.origin !== API_ORIGIN) {
            throw new NevoApiError('Запрос к постороннему API заблокирован', {
                code: 'FOREIGN_API_ORIGIN',
                url: url.href
            });
        }
        return url.href;
    }
    async function telegramInitDataForUrl(url) {
        let parsed;
        try { parsed = new URL(url); } catch (_) { return ''; }
        if (!TELEGRAM_REQUIRED_PATHS.has(parsed.pathname)) return '';
        let initData = typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
        if (!initData && typeof window.waitForTelegramSession === 'function') {
            try {
                initData = String(await window.waitForTelegramSession({ timeoutMs: 5000, intervalMs: 60 }) || '');
            } catch (_) {}
        }
        if (!initData) {
            throw new NevoApiError('NEVO доступен только внутри Telegram', {
                code: 'TELEGRAM_SESSION_REQUIRED',
                status: 403,
                url
            });
        }
        return initData;
    }
    async function apiFetch(path, options = {}) {
        var _a;
        const url = resolveApiUrl(path);
        const { timeoutMs = DEFAULT_TIMEOUT_MS, headers: customHeaders, signal: externalSignal } = options, fetchOptions = __rest(options, ["timeoutMs", "headers", "signal"]);
        const headers = new Headers(customHeaders || {});
        const verifiedInitData = await telegramInitDataForUrl(url);
        if (verifiedInitData && !headers.has('X-Telegram-Init-Data')) {
            headers.set('X-Telegram-Init-Data', verifiedInitData);
        }
        const controller = typeof AbortController === 'function' ? new AbortController() : null;
        let timeoutTriggered = false;
        let timeoutId = null;
        const abortFromExternalSignal = () => { if (controller)
            controller.abort(externalSignal === null || externalSignal === void 0 ? void 0 : externalSignal.reason); };
        if (externalSignal) {
            if (externalSignal.aborted)
                abortFromExternalSignal();
            else
                externalSignal.addEventListener('abort', abortFromExternalSignal, { once: true });
        }
        if (Number.isFinite(timeoutMs) && timeoutMs > 0) {
            timeoutId = window.setTimeout(() => {
                timeoutTriggered = true;
                if (controller)
                    controller.abort();
            }, timeoutMs);
        }
        const requestOptions = Object.assign(Object.assign({}, fetchOptions), { headers, signal: controller ? controller.signal : externalSignal, credentials: fetchOptions.credentials || 'omit', cache: fetchOptions.cache || 'no-store' });
        try {
            return await fetch(url, requestOptions);
        }
        catch (error) {
            if (timeoutTriggered) {
                throw new NevoApiError('Сервер не ответил вовремя', {
                    code: 'API_TIMEOUT',
                    url,
                    cause: error
                });
            }
            if ((error === null || error === void 0 ? void 0 : error.name) === 'AbortError') {
                throw new NevoApiError('Запрос отменён', {
                    code: 'API_ABORTED',
                    url,
                    cause: error
                });
            }
            if (error instanceof NevoApiError) throw error;
            throw new NevoApiError('Не удалось связаться с сервером', {
                code: 'API_NETWORK_ERROR',
                url,
                cause: error
            });
        }
        finally {
            if (timeoutId !== null)
                window.clearTimeout(timeoutId);
            (_a = externalSignal === null || externalSignal === void 0 ? void 0 : externalSignal.removeEventListener) === null || _a === void 0 ? void 0 : _a.call(externalSignal, 'abort', abortFromExternalSignal);
        }
    }
    async function apiJson(path, options = {}) {
        const { json, headers: customHeaders } = options, requestOptions = __rest(options, ["json", "headers"]);
        const headers = new Headers(customHeaders || {});
        if (json !== undefined) {
            if (!headers.has('Content-Type'))
                headers.set('Content-Type', 'application/json');
            requestOptions.body = JSON.stringify(json);
        }
        const response = await apiFetch(path, Object.assign(Object.assign({}, requestOptions), { headers }));
        const rawText = await response.text();
        let data = null;
        if (rawText) {
            try {
                data = JSON.parse(rawText);
            }
            catch (error) {
                throw new NevoApiError('Сервер вернул некорректный JSON', {
                    code: 'INVALID_API_JSON',
                    status: response.status,
                    url: response.url,
                    cause: error
                });
            }
        }
        return {
            response,
            data,
            ok: response.ok && (data === null || data === void 0 ? void 0 : data.ok) !== false
        };
    }
    window.NEVO_API = Object.freeze({
        fetch: apiFetch,
        json: apiJson,
        resolveUrl: resolveApiUrl,
        defaultTimeoutMs: DEFAULT_TIMEOUT_MS
    });
    window.NevoApiError = NevoApiError;
    window.apiFetch = apiFetch;
    window.apiJson = apiJson;
})();

/* Stage 16.2 compatibility entrypoint. */
(function () {
    'use strict';
    const path = String(window.location.pathname || '/').toLowerCase();
    if (!path.endsWith('/admin.html')) return;
    const params = new URLSearchParams(window.location.search);
    const allowedTabs = new Set(['dashboard', 'products', 'orders', 'stats', 'profile']);
    const requestedTab = String(params.get('tab') || 'dashboard').toLowerCase();
    const tab = allowedTabs.has(requestedTab) ? requestedTab : 'dashboard';
    const target = new URL('./index.html', window.location.href);
    target.searchParams.set('workspace', 'seller');
    target.searchParams.set('tab', tab);
    const sellerHint = String(params.get('seller_id') || '').trim();
    if (sellerHint) target.searchParams.set('seller_id', sellerHint);
    target.searchParams.set('v', '16.2.0');
    window.location.replace(target.href);
})();

/* Stage 16.2F Telegram-only browser boundary and navigation owner. */
(function () {
    'use strict';
    const path = String(window.location.pathname || '/').toLowerCase();
    const isMarketplace = path === '/' || path.endsWith('/index.html');
    if (!isMarketplace || document.querySelector('script[data-nevo-telegram-only-runtime]')) return;
    const script = document.createElement('script');
    script.src = './js/telegram-only-runtime.js?v=16.2F.0';
    script.async = false;
    script.dataset.nevoTelegramOnlyRuntime = '16.2F.0';
    document.head.appendChild(script);
})();

/* Stage 16.1 shared feature bootstrap. */
(function () {
    'use strict';
    const path = String(window.location.pathname || '/').toLowerCase();
    const isMarketplace = path === '/' || path.endsWith('/index.html');
    const isControlCenter = path.endsWith('/superadmin.html');
    if (!isMarketplace && !isControlCenter) return;
    if (document.querySelector('script[data-nevo-control-plane-runtime]')) return;
    const script = document.createElement('script');
    script.src = './js/control-plane-runtime.js?v=16.1.0';
    script.async = true;
    script.dataset.nevoControlPlaneRuntime = '16.1.0';
    document.head.appendChild(script);
})();

/* Stage 16.2 unified seller workspace bootstrap. */
(function () {
    'use strict';
    const path = String(window.location.pathname || '/').toLowerCase();
    const isMarketplace = path === '/' || path.endsWith('/index.html');
    if (!isMarketplace) return;
    if (!document.querySelector('script[data-nevo-seller-workspace-runtime]')) {
        const runtime = document.createElement('script');
        runtime.src = './js/seller-workspace-runtime.js?v=16.2.0';
        runtime.async = true;
        runtime.dataset.nevoSellerWorkspaceRuntime = '16.2.0';
        document.head.appendChild(runtime);
    }
    if (!document.querySelector('script[data-nevo-seller-products-runtime]')) {
        const products = document.createElement('script');
        products.src = './js/seller-workspace-products.js?v=16.2.0';
        products.async = true;
        products.dataset.nevoSellerProductsRuntime = '16.2.0';
        document.head.appendChild(products);
    }
    if (!document.querySelector('script[data-nevo-seller-profile-runtime]')) {
        const profile = document.createElement('script');
        profile.src = './js/seller-workspace-profile.js?v=16.2.0';
        profile.async = true;
        profile.dataset.nevoSellerProfileRuntime = '16.2.0';
        document.head.appendChild(profile);
    }

    function loadSellerPolish() {
        if (document.querySelector('script[data-nevo-seller-polish-runtime]')) return;
        const polish = document.createElement('script');
        polish.src = './js/seller-workspace-polish-safe.js?v=16.2F.0';
        polish.async = true;
        polish.dataset.nevoSellerPolishRuntime = '16.2F.0';
        document.head.appendChild(polish);
    }

    /* Guard the legacy 16.2D visibility observer while it installs. The 16.2F
     * polish no longer watches seller navigation state, so there is no second
     * observer competing for this one-shot guard. */
    const existingNativeRuntime = document.querySelector('script[data-nevo-seller-telegram-runtime]');
    if (!existingNativeRuntime) {
        const NativeMutationObserver = window.MutationObserver;
        let sellerObserverGuardArmed = typeof NativeMutationObserver === 'function';
        if (sellerObserverGuardArmed) {
            window.MutationObserver = function NevoGuardedMutationObserver(callback) {
                const observer = new NativeMutationObserver(callback);
                const nativeObserve = observer.observe.bind(observer);
                observer.observe = function (target, options) {
                    let safeOptions = options;
                    if (
                        sellerObserverGuardArmed &&
                        target && target.id === 'sellerWorkspacePage' &&
                        options && Array.isArray(options.attributeFilter) &&
                        options.attributeFilter.includes('data-seller-workspace-view')
                    ) {
                        sellerObserverGuardArmed = false;
                        safeOptions = Object.assign({}, options, {
                            attributeFilter: options.attributeFilter.filter(name => name !== 'data-seller-workspace-view')
                        });
                    }
                    return nativeObserve(target, safeOptions);
                };
                return observer;
            };
            window.MutationObserver.prototype = NativeMutationObserver.prototype;
        }
        const restoreObserver = () => {
            if (typeof NativeMutationObserver === 'function' && window.MutationObserver !== NativeMutationObserver) {
                window.MutationObserver = NativeMutationObserver;
            }
        };
        const nativeRuntime = document.createElement('script');
        nativeRuntime.src = './js/seller-workspace-telegram.js?v=16.2D.2';
        nativeRuntime.async = false;
        nativeRuntime.dataset.nevoSellerTelegramRuntime = '16.2D.2';
        nativeRuntime.addEventListener('load', () => {
            restoreObserver();
            loadSellerPolish();
        }, { once: true });
        nativeRuntime.addEventListener('error', restoreObserver, { once: true });
        document.head.appendChild(nativeRuntime);
    } else if (window.NEVO_SELLER_TELEGRAM) {
        loadSellerPolish();
    } else {
        existingNativeRuntime.addEventListener('load', loadSellerPolish, { once: true });
    }
})();
