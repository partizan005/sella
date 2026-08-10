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
    const TELEGRAM_SESSION_TIMEOUT_MS = 8000;
    const API_ORIGIN = new URL(window.NEVO_CONFIG.API_URL).origin;
    const TELEGRAM_ONLY_API_PATHS = new Set(['/public-catalog', '/public/home']);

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

    function currentTelegramInitData() {
        try {
            if (typeof window.getTelegramInitData === 'function') {
                const value = String(window.getTelegramInitData() || '').trim();
                if (value) return value;
            }
            const tg = window.Telegram && window.Telegram.WebApp;
            return String(tg && tg.initData ? tg.initData : '').trim();
        } catch (_) {
            return '';
        }
    }

    async function waitForRequiredTelegramSession() {
        let initData = currentTelegramInitData();
        if (initData) return initData;
        if (typeof window.waitForTelegramSession === 'function') {
            try {
                initData = String(await window.waitForTelegramSession({
                    timeoutMs: TELEGRAM_SESSION_TIMEOUT_MS,
                    intervalMs: 60
                }) || '').trim();
            } catch (_) {}
        }
        return initData || currentTelegramInitData();
    }

    async function attachTelegramOnlyHeader(url, headers) {
        const pathname = new URL(url).pathname;
        if (!TELEGRAM_ONLY_API_PATHS.has(pathname)) return;
        const initData = await waitForRequiredTelegramSession();
        if (!initData) {
            throw new NevoApiError('NEVO доступен только внутри Telegram', {
                code: 'TELEGRAM_ONLY_REQUIRED',
                status: 403,
                url
            });
        }
        headers.set('X-Telegram-Init-Data', initData);
    }

    async function apiFetch(path, options = {}) {
        var _a;
        const url = resolveApiUrl(path);
        const { timeoutMs = DEFAULT_TIMEOUT_MS, headers: customHeaders, signal: externalSignal } = options, fetchOptions = __rest(options, ["timeoutMs", "headers", "signal"]);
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
        const headers = new Headers(customHeaders || {});
        await attachTelegramOnlyHeader(url, headers);
        const requestOptions = Object.assign(Object.assign({}, fetchOptions), { headers, signal: controller ? controller.signal : externalSignal, credentials: fetchOptions.credentials || 'omit', cache: fetchOptions.cache || 'no-store' });
        try {
            return await fetch(url, requestOptions);
        }
        catch (error) {
            if (error && error.code === 'TELEGRAM_ONLY_REQUIRED') throw error;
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

/* Stage 16.2E.3 — fail-closed marketplace shell outside Telegram. */
(function () {
    'use strict';
    const path = String(window.location.pathname || '/').toLowerCase();
    const isMarketplace = path === '/' || path.endsWith('/index.html');
    if (!isMarketplace) return;

    const root = document.documentElement;
    root.classList.add('nevo-telegram-only-pending');

    const style = document.createElement('style');
    style.id = 'nevoTelegramOnlyGateStyle';
    style.textContent = `
        html.nevo-telegram-only-pending #app,
        html.nevo-telegram-only-pending #bottomNav,
        html.nevo-telegram-only-pending .bottom-nav { visibility: hidden !important; pointer-events: none !important; }
        #nevoTelegramOnlyGate {
            position: fixed; inset: 0; z-index: 2147483600; display: grid; place-items: center;
            padding: 28px; background: var(--nv-bg, #f4f6fb); color: var(--nv-text, #111318);
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
        }
        #nevoTelegramOnlyGate[hidden] { display: none !important; }
        .nevo-telegram-only-card { width: min(100%, 360px); text-align: center; }
        .nevo-telegram-only-mark {
            width: 76px; height: 76px; margin: 0 auto 18px; border-radius: 24px; display: grid; place-items: center;
            background: #2AABEE; color: #fff; font-size: 34px; box-shadow: 0 16px 34px rgba(42,171,238,.22);
        }
        .nevo-telegram-only-card h1 { margin: 0; font-size: 24px; line-height: 1.15; font-weight: 800; letter-spacing: -.35px; }
        .nevo-telegram-only-card p { margin: 10px 0 0; color: #8e8e93; font-size: 16px; line-height: 1.4; }
        .nevo-telegram-only-state { margin-top: 16px; font-size: 13px; color: #8e8e93; }
    `;
    document.head.appendChild(style);

    const gate = document.createElement('div');
    gate.id = 'nevoTelegramOnlyGate';
    gate.innerHTML = '<div class="nevo-telegram-only-card"><div class="nevo-telegram-only-mark">➤</div><h1>Открываем NEVO в Telegram</h1><p>Маркетплейс работает только внутри Telegram Mini App.</p><div class="nevo-telegram-only-state">Проверяем защищённую сессию…</div></div>';

    const mount = () => {
        if (!gate.isConnected && document.body) document.body.appendChild(gate);
    };
    if (document.body) mount();
    else document.addEventListener('DOMContentLoaded', mount, { once: true });

    (async () => {
        let initData = '';
        try {
            if (typeof window.waitForTelegramSession === 'function') {
                initData = String(await window.waitForTelegramSession({ timeoutMs: 8000, intervalMs: 60 }) || '').trim();
            }
            if (!initData && typeof window.getTelegramInitData === 'function') {
                initData = String(window.getTelegramInitData() || '').trim();
            }
        } catch (_) {}

        if (initData) {
            root.classList.remove('nevo-telegram-only-pending');
            root.classList.add('nevo-telegram-only-session');
            gate.remove();
            return;
        }

        root.classList.remove('nevo-telegram-only-pending');
        root.classList.add('nevo-telegram-only-blocked');
        mount();
        const state = gate.querySelector('.nevo-telegram-only-state');
        if (state) state.textContent = 'Откройте NEVO из бота Telegram.';
        window.NEVO_TELEGRAM_ONLY_BLOCKED = true;
    })();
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

    function loadSellerNavigationStability() {
        if (document.querySelector('script[data-nevo-seller-navigation-stability]')) return;
        const stability = document.createElement('script');
        stability.src = './js/seller-navigation-stability.js?v=16.2E.3';
        stability.async = false;
        stability.dataset.nevoSellerNavigationStability = '16.2E.3';
        document.head.appendChild(stability);
    }

    function loadSellerPolish() {
        const existing = document.querySelector('script[data-nevo-seller-polish-runtime]');
        if (existing) {
            loadSellerNavigationStability();
            return;
        }
        const polish = document.createElement('script');
        polish.src = './js/seller-workspace-polish.js?v=16.2E.1';
        polish.async = true;
        polish.dataset.nevoSellerPolishRuntime = '16.2E.1';
        polish.addEventListener('load', loadSellerNavigationStability, { once: true });
        polish.addEventListener('error', loadSellerNavigationStability, { once: true });
        document.head.appendChild(polish);
    }

    /* Stage 16.2E.2 freeze hotfix.
     * The D.2 observer guard is intentionally active only while the native
     * runtime installs. The polish runtime also watches sellerWorkspacePage;
     * loading both scripts independently with async made execution order
     * nondeterministic on WebKit, so polish could consume the one-shot guard
     * first and re-enable the original render loop. Serialize them: native
     * installs and restores MutationObserver first, then polish may start.
     */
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
        nativeRuntime.addEventListener('error', () => {
            restoreObserver();
            loadSellerNavigationStability();
        }, { once: true });
        document.head.appendChild(nativeRuntime);
    } else if (window.NEVO_SELLER_TELEGRAM) {
        loadSellerPolish();
    } else {
        existingNativeRuntime.addEventListener('load', loadSellerPolish, { once: true });
    }
})();
