/* NEVO shared Mini App runtime stability layer.
 * Internal runtime name is retained for compatibility while DZ is the external brand.
 * Keeps the launch screen visible until Telegram context is available,
 * prevents accidental vertical collapse where supported, and reapplies
 * viewport/theme state after iOS WebView lifecycle changes.
 */
(function () {
    'use strict';
    const root = document.documentElement;
    const startedAt = Date.now();
    const DZ_LAUNCH_RAMP_DURATION_MS = 1220;
    const DZ_LAUNCH_PULSE_STEPS = Object.freeze([
        { delay: 0, style: 'soft' },
        { delay: 300, style: 'soft' },
        { delay: 540, style: 'soft' },
        { delay: 730, style: 'light' },
        { delay: 880, style: 'light' },
        { delay: 1000, style: 'light' },
        { delay: 1100, style: 'medium' }
    ]);
    let splashClosed = false;
    let launchPulsePlayed = false;
    let bootPromise = null;
    let hardBootTimer = null;

    function dzMarkSvg() {
        return '<svg viewBox="0 0 64 64" fill="none" aria-hidden="true"><text x="32" y="40" text-anchor="middle" fill="currentColor" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif" font-size="27" font-weight="850" letter-spacing="-1">DZ</text></svg>';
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
            mark.innerHTML = dzMarkSvg();
    }

    function sleep(ms) {
        return new Promise(resolve => window.setTimeout(resolve, ms));
    }

    function isMarketplaceSurface() {
        const pathname = String(window.location && window.location.pathname || '').toLowerCase();
        return pathname === '/' || pathname.endsWith('/index.html');
    }

    function playLaunchPulse() {
        if (launchPulsePlayed || !isMarketplaceSurface() || document.visibilityState === 'hidden')
            return false;
        launchPulsePlayed = true;
        if (typeof window.hapticImpact !== 'function')
            return false;
        DZ_LAUNCH_PULSE_STEPS.forEach(step => {
            const emit = () => {
                if (document.visibilityState !== 'hidden' && typeof window.hapticImpact === 'function')
                    window.hapticImpact(step.style);
            };
            if (step.delay === 0)
                emit();
            else
                window.setTimeout(emit, step.delay);
        });
        return true;
    }

    root.classList.add('nevo-runtime-booting');
    applyDzBootstrapBrand();

    function waitForDom() {
        if (document.readyState !== 'loading')
            return Promise.resolve();
        return new Promise(resolve => {
            document.addEventListener('DOMContentLoaded', resolve, { once: true });
        });
    }
    function ensureSplash() {
        let splash = document.getElementById('nevoBootSplash');
        if (splash) {
            applyDzBootstrapBrand();
            return splash;
        }
        splash = document.createElement('div');
        splash.id = 'nevoBootSplash';
        splash.setAttribute('role', 'status');
        splash.setAttribute('aria-live', 'polite');
        splash.setAttribute('aria-label', 'DZ загружается');
        splash.innerHTML = `
            <div class="nevo-runtime-splash-card">
                <div class="nevo-runtime-splash-mark" aria-hidden="true">
                    ${dzMarkSvg()}
                </div>
                <strong>DZ</strong>
                <span id="nevoBootStatus">ПОДКЛЮЧАЕМ TELEGRAM</span>
                <div class="nevo-runtime-splash-loader"><i></i></div>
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
        if (splashClosed)
            return;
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
            playLaunchPulse();
            if (!splash)
                return;
            splash.classList.add('nevo-splash-hide');
            window.setTimeout(() => splash.remove(), 360);
        }, delay);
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
        const maxTaskWaitMs = Math.max(1000, Number(options.maxTaskWaitMs || 9000));
        const hardBootTimeoutMs = Math.max(maxTaskWaitMs + 1000, Number(options.hardBootTimeoutMs || 12000));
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
        setStatus,
        applySuperadminTheme
    });
})();
