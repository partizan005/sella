/* NEVO shared Mini App runtime stability layer.
 * Keeps the launch screen visible until Telegram context is available,
 * prevents accidental vertical collapse where supported, and reapplies
 * viewport/theme state after iOS WebView lifecycle changes.
 */
(function () {
    'use strict';

    const root = document.documentElement;
    const startedAt = Date.now();
    let splashClosed = false;
    let bootPromise = null;
    let hardBootTimer = null;

    function sleep(ms) {
        return new Promise(resolve => window.setTimeout(resolve, ms));
    }

    root.classList.add('nevo-runtime-booting');

    function waitForDom() {
        if (document.readyState !== 'loading') return Promise.resolve();
        return new Promise(resolve => {
            document.addEventListener('DOMContentLoaded', resolve, { once: true });
        });
    }

    function ensureSplash() {
        let splash = document.getElementById('nevoBootSplash');
        if (splash) return splash;

        splash = document.createElement('div');
        splash.id = 'nevoBootSplash';
        splash.setAttribute('role', 'status');
        splash.setAttribute('aria-live', 'polite');
        splash.setAttribute('aria-label', 'NEVO загружается');
        splash.innerHTML = `
            <div class="nevo-runtime-splash-card">
                <div class="nevo-runtime-splash-mark" aria-hidden="true">
                    <svg viewBox="0 0 64 64" fill="none">
                        <path d="M17 47V17l30 30V17" stroke="currentColor" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"></path>
                    </svg>
                </div>
                <strong>NEVŌ</strong>
                <span id="nevoBootStatus">ПОДКЛЮЧАЕМ TELEGRAM</span>
                <div class="nevo-runtime-splash-loader"><i></i></div>
            </div>`;
        document.body.prepend(splash);
        return splash;
    }

    function setStatus(text) {
        const status = document.getElementById('nevoBootStatus');
        if (status && text) status.textContent = String(text);
    }

    function closeSplash(options = {}) {
        if (splashClosed) return;
        if (hardBootTimer !== null) {
            window.clearTimeout(hardBootTimer);
            hardBootTimer = null;
        }
        splashClosed = true;
        const minVisibleMs = Number(options.minVisibleMs || 650);
        const delay = Math.max(0, minVisibleMs - (Date.now() - startedAt));
        window.setTimeout(() => {
            const splash = document.getElementById('nevoBootSplash');
            root.classList.remove('nevo-runtime-booting');
            root.classList.add('nevo-runtime-ready');
            if (!splash) return;
            splash.classList.add('nevo-splash-hide');
            window.setTimeout(() => splash.remove(), 360);
        }, delay);
    }

    function applySuperadminTheme() {
        const body = document.body;
        if (!body || !body.classList.contains('superadmin-app')) return;
        const tg = window.NEVO_TELEGRAM?.webApp || window.Telegram?.WebApp;
        const scheme = String(tg?.colorScheme || '').toLowerCase()
            || (window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
        const isDark = scheme === 'dark';
        body.classList.toggle('superadmin-theme-dark', isDark);
        body.classList.toggle('superadmin-theme-light', !isDark);
        root.style.colorScheme = isDark ? 'dark' : 'light';
        try {
            tg?.setHeaderColor?.(isDark ? '#151925' : '#FFFFFF');
            tg?.setBackgroundColor?.(isDark ? '#10131C' : '#F5F6FA');
            tg?.setBottomBarColor?.(isDark ? '#191E2A' : '#FFFFFF');
        } catch (_) {}
    }

    async function begin(options = {}) {
        if (bootPromise) return bootPromise;
        bootPromise = (async () => {
            await waitForDom();
            ensureSplash();
            applySuperadminTheme();

            const telegram = window.NEVO_TELEGRAM;
            telegram?.init?.({
                ready: true,
                expand: true,
                disableVerticalSwipes: true,
                hideBackButton: Boolean(options.hideBackButton)
            });
            telegram?.stabilizeViewport?.();

            setStatus('ПРОВЕРЯЕМ СЕССИЮ');
            const initData = await (telegram?.waitForSession?.({
                timeoutMs: Number(options.sessionTimeoutMs || 5000),
                intervalMs: 60
            }) || Promise.resolve(''));

            setStatus(initData ? 'ЗАГРУЖАЕМ ДАННЫЕ' : 'ОТКРЫВАЕМ ПРИЛОЖЕНИЕ');
            return { initData, hasSession: Boolean(initData) };
        })();
        return bootPromise;
    }

    async function finishAfter(task, options = {}) {
        const maxTaskWaitMs = Math.max(1000, Number(options.maxTaskWaitMs || 9000));
        const hardBootTimeoutMs = Math.max(
            maxTaskWaitMs + 1000,
            Number(options.hardBootTimeoutMs || 12000)
        );

        if (hardBootTimer === null) {
            hardBootTimer = window.setTimeout(() => {
                console.error('[runtime] hard boot timeout; revealing application');
                closeSplash({ minVisibleMs: 0 });
            }, hardBootTimeoutMs);
        }

        try {
            await begin(options);
            if (task) {
                await Promise.race([
                    Promise.resolve(task),
                    sleep(maxTaskWaitMs)
                ]);
            }
        } finally {
            closeSplash(options);
        }
    }

    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') {
            window.NEVO_TELEGRAM?.stabilizeViewport?.();
            applySuperadminTheme();
        }
    });
    window.addEventListener('focus', () => {
        window.NEVO_TELEGRAM?.stabilizeViewport?.();
        applySuperadminTheme();
    });

    window.NEVO_RUNTIME = Object.freeze({
        begin,
        finishAfter,
        closeSplash,
        setStatus,
        applySuperadminTheme
    });
})();
