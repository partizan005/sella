/* Shared backend HTTP client for NEVO. Public browser code only. */
(function () {
    'use strict';

    const DEFAULT_TIMEOUT_MS = 15000;
    const API_ORIGIN = new URL(window.NEVO_CONFIG.API_URL).origin;

    class NevoApiError extends Error {
        constructor(message, details = {}) {
            super(message);
            this.name = 'NevoApiError';
            this.code = details.code || 'API_ERROR';
            this.status = details.status || 0;
            this.url = details.url || '';
            this.data = details.data ?? null;
            this.cause = details.cause;
        }
    }

    function resolveApiUrl(path) {
        const raw = String(path ?? '').trim();
        if (!raw) throw new NevoApiError('Не указан адрес API', { code: 'INVALID_API_PATH' });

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

    async function apiFetch(path, options = {}) {
        const url = resolveApiUrl(path);
        const {
            timeoutMs = DEFAULT_TIMEOUT_MS,
            headers: customHeaders,
            signal: externalSignal,
            ...fetchOptions
        } = options;

        const controller = new AbortController();
        let timeoutTriggered = false;
        let timeoutId = null;

        const abortFromExternalSignal = () => controller.abort(externalSignal?.reason);
        if (externalSignal) {
            if (externalSignal.aborted) abortFromExternalSignal();
            else externalSignal.addEventListener('abort', abortFromExternalSignal, { once: true });
        }

        if (Number.isFinite(timeoutMs) && timeoutMs > 0) {
            timeoutId = window.setTimeout(() => {
                timeoutTriggered = true;
                controller.abort();
            }, timeoutMs);
        }

        const headers = new Headers(customHeaders || {});
        const requestOptions = {
            ...fetchOptions,
            headers,
            signal: controller.signal,
            credentials: fetchOptions.credentials || 'omit',
            cache: fetchOptions.cache || 'no-store'
        };

        try {
            return await fetch(url, requestOptions);
        } catch (error) {
            if (timeoutTriggered) {
                throw new NevoApiError('Сервер не ответил вовремя', {
                    code: 'API_TIMEOUT',
                    url,
                    cause: error
                });
            }
            if (error?.name === 'AbortError') {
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
        } finally {
            if (timeoutId !== null) window.clearTimeout(timeoutId);
            externalSignal?.removeEventListener?.('abort', abortFromExternalSignal);
        }
    }

    async function apiJson(path, options = {}) {
        const { json, headers: customHeaders, ...requestOptions } = options;
        const headers = new Headers(customHeaders || {});

        if (json !== undefined) {
            if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
            requestOptions.body = JSON.stringify(json);
        }

        const response = await apiFetch(path, { ...requestOptions, headers });
        const rawText = await response.text();
        let data = null;

        if (rawText) {
            try {
                data = JSON.parse(rawText);
            } catch (error) {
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
            ok: response.ok && data?.ok !== false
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
