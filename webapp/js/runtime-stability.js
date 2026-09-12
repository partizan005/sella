/* NEVO shared Mini App runtime stability layer.
 * Internal runtime name is retained for compatibility while DZ is the external brand.
 * Keeps the launch lifecycle bounded independently of Telegram context,
 * prevents accidental vertical collapse where supported, and reapplies
 * viewport/theme state after iOS WebView lifecycle changes.
 */
(function () {
    'use strict';
    const LAUNCH_SESSION_KEY = 'dz-launch-seen-v1';
    const HARD_BOOT_LIMIT_MS = 1600;
    const root = document.documentElement;
    const launchState = window.__DZ_LAUNCH_STATE__ || {
        startedAt: Date.now(),
        closing: false,
        revealed: root.classList.contains('nevo-runtime-ready'),
        hardTimer: null
    };
    window.__DZ_LAUNCH_STATE__ = launchState;
    const startedAt = Number.isFinite(Number(launchState.startedAt))
        ? Number(launchState.startedAt)
        : Date.now();
    let bootPromise = null;
    let hardBootTimer = null;
    let adaptiveTopbarHome = null;
    let adaptiveTopbar = null;
    let adaptiveTopbarCompact = false;
    let adaptiveTopbarFrame = null;
    let adaptiveTopbarBound = false;

    function launchPolicy() {
        let reducedMotion = false;
        let launchSeen = false;
        try {
            reducedMotion = Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
        }
        catch (_) { }
        try {
            launchSeen = window.sessionStorage.getItem(LAUNCH_SESSION_KEY) === '1';
        }
        catch (_) { }
        return reducedMotion || launchSeen
            ? { minVisibleMs: 0, exitMs: 160 }
            : { minVisibleMs: 660, exitMs: 300 };
    }

    function markLaunchSeen() {
        try {
            window.sessionStorage.setItem(LAUNCH_SESSION_KEY, '1');
        }
        catch (_) { }
    }

    function applyDzBootstrapBrand() {
        if (/\bNEVO\b|\bNevo\b|NEVŌ/i.test(document.title || '')) {
            document.title = String(document.title || '').replace(/NEVŌ/gi, 'DZ').replace(/\bNEVO\b/gi, 'DZ');
        }
        const splash = document.getElementById('nevoBootSplash');
        if (!splash)
            return;
        splash.setAttribute('aria-label', 'DZ загружается');
        const name = splash.querySelector('.nevo-splash-name, .nevo-runtime-splash-card strong');
        if (name)
            name.textContent = 'DZ';
        const mark = splash.querySelector('.nevo-splash-mark, .nevo-runtime-splash-mark');
        if (mark)
            mark.textContent = 'DZ';
    }

    function sleep(ms) {
        return new Promise(resolve => window.setTimeout(resolve, ms));
    }
    if (launchState.revealed || root.classList.contains('nevo-runtime-ready'))
        root.classList.remove('nevo-runtime-booting');
    else
        root.classList.add('nevo-runtime-booting');
    applyDzBootstrapBrand();

    function waitForDom() {
        if (document.readyState !== 'loading')
            return Promise.resolve();
        return new Promise(resolve => {
            document.addEventListener('DOMContentLoaded', resolve, { once: true });
        });
    }
    function cacheAdaptiveTopbar() {
        adaptiveTopbarHome = document.getElementById('homePage');
        adaptiveTopbar = adaptiveTopbarHome && adaptiveTopbarHome.querySelector('.buyer-topbar');
    }
    function syncAdaptiveTopbar() {
        if ((!adaptiveTopbarHome || !adaptiveTopbar) && document.readyState !== 'loading')
            cacheAdaptiveTopbar();
        if (!adaptiveTopbarHome || !adaptiveTopbar)
            return false;
        const homeHidden = adaptiveTopbarHome.hidden
            || adaptiveTopbarHome.getAttribute('aria-hidden') === 'true';
        if (homeHidden) {
            adaptiveTopbarCompact = false;
        }
        else {
            const scrollY = Math.max(0, Number(window.scrollY) || 0);
            if (scrollY >= 28)
                adaptiveTopbarCompact = true;
            else if (scrollY <= 8)
                adaptiveTopbarCompact = false;
        }
        adaptiveTopbar.classList.toggle('is-compact', adaptiveTopbarCompact);
        return adaptiveTopbarCompact;
    }
    function scheduleAdaptiveTopbarSync() {
        if (adaptiveTopbarFrame !== null)
            return;
        if (typeof window.requestAnimationFrame === 'function') {
            adaptiveTopbarFrame = window.requestAnimationFrame(() => {
                adaptiveTopbarFrame = null;
                syncAdaptiveTopbar();
            });
            return;
        }
        adaptiveTopbarFrame = window.setTimeout(() => {
            adaptiveTopbarFrame = null;
            syncAdaptiveTopbar();
        }, 16);
    }
    function initializeAdaptiveTopbar() {
        if (adaptiveTopbarBound)
            return;
        cacheAdaptiveTopbar();
        if (!adaptiveTopbarHome || !adaptiveTopbar)
            return;
        adaptiveTopbarBound = true;
        syncAdaptiveTopbar();
        window.addEventListener('scroll', scheduleAdaptiveTopbarSync, { passive: true });
    }
    if (document.readyState === 'loading')
        document.addEventListener('DOMContentLoaded', initializeAdaptiveTopbar, { once: true });
    else
        initializeAdaptiveTopbar();
    function ensureSplash() {
        let splash = document.getElementById('nevoBootSplash');
        if (splash) {
            applyDzBootstrapBrand();
            return splash;
        }
        if (launchState.revealed || root.classList.contains('nevo-runtime-ready'))
            return null;
        splash = document.createElement('div');
        splash.id = 'nevoBootSplash';
        splash.setAttribute('role', 'status');
        splash.setAttribute('aria-live', 'polite');
        splash.setAttribute('aria-label', 'DZ загружается');
        splash.innerHTML = `
            <div class="nevo-splash-card">
                <div class="nevo-splash-mark" aria-hidden="true">DZ</div>
            </div>`;
        document.body.prepend(splash);
        return splash;
    }
    function setStatus(text) {
        const status = document.getElementById('nevoBootStatus');
        if (status && text)
            status.textContent = String(text);
    }
    function closeSplash(options = {}) {
        if (launchState.closing || launchState.revealed)
            return;
        if (hardBootTimer !== null) {
            window.clearTimeout(hardBootTimer);
            hardBootTimer = null;
        }
        launchState.closing = true;
        const policy = launchPolicy();
        const requestedExitMs = options.exitMs === undefined ? policy.exitMs : Number(options.exitMs);
        const elapsedMs = Math.max(0, Date.now() - startedAt);
        const remainingMs = Math.max(0, HARD_BOOT_LIMIT_MS - elapsedMs);
        const shortLaunch = policy.minVisibleMs === 0;
        const maxExitMs = shortLaunch ? Math.min(remainingMs, policy.exitMs) : remainingMs;
        const exitMs = Math.max(0, Math.min(maxExitMs, Number.isFinite(requestedExitMs) ? requestedExitMs : policy.exitMs));
        const requestedMinVisibleMs = options.minVisibleMs === undefined ? policy.minVisibleMs : Number(options.minVisibleMs);
        const maxMinVisibleMs = shortLaunch ? policy.minVisibleMs : HARD_BOOT_LIMIT_MS - exitMs;
        const minVisibleMs = Math.max(0, Math.min(maxMinVisibleMs, Number.isFinite(requestedMinVisibleMs) ? requestedMinVisibleMs : policy.minVisibleMs));
        const delay = Math.max(0, minVisibleMs - elapsedMs);
        window.setTimeout(() => {
            const splash = document.getElementById('nevoBootSplash');
            markLaunchSeen();
            root.style.setProperty('--dz-launch-exit-ms', `${exitMs}ms`);
            root.classList.remove('nevo-runtime-booting');
            root.classList.add('nevo-runtime-ready');
            launchState.revealed = true;
            if (!splash)
                return;
            splash.style.setProperty('--dz-launch-exit-ms', `${exitMs}ms`);
            splash.classList.add('nevo-splash-hide');
            window.setTimeout(() => splash.remove(), exitMs);
        }, delay);
    }
    function armHardBootTimer(options = {}) {
        if (hardBootTimer !== null || launchState.closing || launchState.revealed)
            return;
        const requestedMs = Number(options.hardBootTimeoutMs);
        const timeoutMs = Number.isFinite(requestedMs)
            ? Math.max(0, Math.min(HARD_BOOT_LIMIT_MS, requestedMs))
            : HARD_BOOT_LIMIT_MS;
        const remainingMs = Math.max(0, timeoutMs - (Date.now() - startedAt));
        hardBootTimer = window.setTimeout(() => {
            console.error('[runtime] hard boot timeout; revealing application');
            closeSplash({ minVisibleMs: 0, exitMs: 0 });
        }, remainingMs);
    }
    function applySuperadminTheme() {
        var _a, _b, _c, _d, _e, _f;
        const body = document.body;
        if (!body || !body.classList.contains('superadmin-app'))
            return;
        const tg = ((_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.webApp) || ((_b = window.Telegram) === null || _b === void 0 ? void 0 : _b.WebApp);
        const scheme = String((tg === null || tg === void 0 ? void 0 : tg.colorScheme) || '').toLowerCase()
            || (((_c = window.matchMedia) === null || _c === void 0 ? void 0 : _c.call(window, '(prefers-color-scheme: dark)').matches) ? 'dark' : 'light');
        const isDark = scheme === 'dark';
        body.classList.toggle('superadmin-theme-dark', isDark);
        body.classList.toggle('superadmin-theme-light', !isDark);
        root.style.colorScheme = isDark ? 'dark' : 'light';
        try {
            (_d = tg === null || tg === void 0 ? void 0 : tg.setHeaderColor) === null || _d === void 0 ? void 0 : _d.call(tg, isDark ? '#151925' : '#FFFFFF');
            (_e = tg === null || tg === void 0 ? void 0 : tg.setBackgroundColor) === null || _e === void 0 ? void 0 : _e.call(tg, isDark ? '#10131C' : '#F5F6FA');
            (_f = tg === null || tg === void 0 ? void 0 : tg.setBottomBarColor) === null || _f === void 0 ? void 0 : _f.call(tg, isDark ? '#191E2A' : '#FFFFFF');
        }
        catch (_) { }
    }
    async function begin(options = {}) {
        if (bootPromise)
            return bootPromise;
        armHardBootTimer(options);
        bootPromise = (async () => {
            var _a, _b, _c;
            await waitForDom();
            ensureSplash();
            applyDzBootstrapBrand();
            applySuperadminTheme();
            const telegram = window.NEVO_TELEGRAM;
            (_a = telegram === null || telegram === void 0 ? void 0 : telegram.init) === null || _a === void 0 ? void 0 : _a.call(telegram, {
                ready: true,
                expand: true,
                disableVerticalSwipes: true,
                hideBackButton: Boolean(options.hideBackButton)
            });
            (_b = telegram === null || telegram === void 0 ? void 0 : telegram.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(telegram);
            setStatus('ПРОВЕРЯЕМ СЕССИЮ');
            const initData = await (((_c = telegram === null || telegram === void 0 ? void 0 : telegram.waitForSession) === null || _c === void 0 ? void 0 : _c.call(telegram, {
                timeoutMs: Number(options.sessionTimeoutMs || 5000),
                intervalMs: 60
            })) || Promise.resolve(''));
            setStatus(initData ? 'ЗАГРУЖАЕМ ДАННЫЕ' : 'ОТКРЫВАЕМ ПРИЛОЖЕНИЕ');
            return { initData, hasSession: Boolean(initData) };
        })();
        return bootPromise;
    }
    async function finishAfter(task, options = {}) {
        const requestedTaskWaitMs = Number(options.maxTaskWaitMs);
        const maxTaskWaitMs = Number.isFinite(requestedTaskWaitMs)
            ? Math.max(0, Math.min(HARD_BOOT_LIMIT_MS, requestedTaskWaitMs))
            : HARD_BOOT_LIMIT_MS;
        armHardBootTimer(options);
        try {
            await begin(options);
            if (task) {
                await Promise.race([
                    Promise.resolve(task),
                    sleep(maxTaskWaitMs)
                ]);
            }
        }
        finally {
            closeSplash(options);
        }
    }
    document.addEventListener('visibilitychange', () => {
        var _a, _b;
        if (document.visibilityState === 'visible') {
            (_b = (_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(_a);
            applyDzBootstrapBrand();
            applySuperadminTheme();
        }
    });
    window.addEventListener('focus', () => {
        var _a, _b;
        (_b = (_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(_a);
        applyDzBootstrapBrand();
        applySuperadminTheme();
    });
    window.NEVO_RUNTIME = Object.freeze({
        begin,
        finishAfter,
        closeSplash,
        launchPolicy,
        syncAdaptiveTopbar,
        setStatus,
        applySuperadminTheme
    });
})();
