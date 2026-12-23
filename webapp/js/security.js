/* Shared browser-side XSS and URL safety helpers for NEVO. */
(function () {
    'use strict';
    function escHtml(value) {
        return String(value !== null && value !== void 0 ? value : '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }
    function inlineJsArg(value) {
        const json = JSON.stringify(String(value !== null && value !== void 0 ? value : ''))
            .replace(/</g, '\u003c')
            .replace(/>/g, '\u003e')
            .replace(/&/g, '\u0026')
            .replace(/\u2028/g, '\u2028')
            .replace(/\u2029/g, '\u2029');
        return escHtml(json);
    }
    function escJs(value) {
        return String(value !== null && value !== void 0 ? value : '')
            .replace(/\\/g, '\\\\')
            .replace(/'/g, "\\'")
            .replace(/"/g, '&quot;')
            .replace(/</g, '\x3C')
            .replace(/>/g, '\x3E')
            .replace(/\r?\n/g, ' ');
    }
    function escUrlPart(value) {
        return encodeURIComponent(String(value !== null && value !== void 0 ? value : ''));
    }
    function safeHttpsUrl(value) {
        if (!value)
            return '';
        try {
            const raw = String(value);
            if (window.__DZ_VISUAL_PREVIEW__ === true && raw.charAt(0) === '/' && raw.charAt(1) !== '/') {
                return window.location.origin + raw;
            }
            const url = new URL(raw, window.location.origin);
            return url.protocol === 'https:' ? url.href : '';
        }
        catch (_) {
            return '';
        }
    }
    function safeTelegramUsername(value) {
        const username = String(value !== null && value !== void 0 ? value : '').replace(/^@/, '');
        return /^[A-Za-z0-9_]{5,32}$/.test(username) ? username : '';
    }
    Object.assign(window, {
        escHtml,
        inlineJsArg,
        escJs,
        escUrlPart,
        safeHttpsUrl,
        safeTelegramUsername
    });
})();
