/* NEVO shared Mini App runtime stability layer.
 * Internal runtime name is retained for compatibility while DZ is the external brand.
 * Keeps the buyer launch lifecycle bounded independently of catalog/session latency,
 * prevents accidental vertical collapse where supported, and reapplies
 * viewport/theme state after iOS WebView lifecycle changes.
 */
(function () {
    'use strict';

    const LAUNCH_SESSION_KEY = 'dz-launch-seen-v3';
    const BUYER_HARD_BOOT_LIMIT_MS = 1600;
    const root = document.documentElement;

    function isMarketplaceSurface() {
        const pathname = String(window.location && window.location.pathname || '/index.html').toLowerCase();
        return pathname === '/' || pathname.endsWith('/index.html');
    }

    function navigationStartedAt() {
        try {
            const perf = window.performance;
            if (perf && Number.isFinite(Number(perf.timeOrigin)))
                return Number(perf.timeOrigin);
            if (perf && perf.timing && Number.isFinite(Number(perf.timing.navigationStart)))
                return Number(perf.timing.navigationStart);
        }
        catch (_) { }
        return Date.now();
    }

    const launchState = window.__DZ_LAUNCH_STATE__ || {
        startedAt: navigationStartedAt(),
        visibleAt: null,
        closing: false,
        revealed: root.classList.contains('nevo-runtime-ready'),
        hardTimer: null
    };
    window.__DZ_LAUNCH_STATE__ = launchState;
    const startedAt = Number.isFinite(Number(launchState.startedAt))
        ? Number(launchState.startedAt)
        : navigationStartedAt();

    let splashClosed = false;
    let bootPromise = null;
    let hardBootTimer = null;
    let buyerThemeObserver = null;
    let adaptiveTopbarHome = null;
    let adaptiveTopbar = null;
    let adaptiveTopbarCompact = false;
    let adaptiveTopbarFrame = null;
    let adaptiveTopbarBound = false;
    let adaptiveTopbarObserver = null;
    let launchHapticScheduled = false;

    function prefersReducedMotion() {
        try {
            return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
        }
        catch (_) {
            return false;
        }
    }

    function hasSeenLaunch() {
        try {
            return window.sessionStorage.getItem(LAUNCH_SESSION_KEY) === '1';
        }
        catch (_) {
            return false;
        }
    }

    function launchPolicy() {
        if (!isMarketplaceSurface())
            return { minVisibleMs: 650, exitMs: 420 };
        return prefersReducedMotion() || hasSeenLaunch()
            ? { minVisibleMs: 0, exitMs: 160 }
            : { minVisibleMs: 1100, exitMs: 300 };
    }

    function claimBuyerLaunchRuntime() {
        if (!isMarketplaceSurface() || launchState.revealed)
            return false;
        root.classList.add('dz-launch-runtime-owned');
        if (!Number.isFinite(launchState.visibleAt))
            launchState.visibleAt = Date.now();
        const splash = document.getElementById('nevoBootSplash');
        if (splash && splash.style && typeof splash.style.setProperty === 'function')
            splash.style.setProperty('animation', 'none');
        return true;
    }

    function markLaunchSeen() {
        if (!isMarketplaceSurface())
            return;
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
        const mark = splash.querySelector('.nevo-splash-mark, .nevo-runtime-splash-mark');
        if (mark) {
            if (isMarketplaceSurface())
                mark.textContent = 'DZ';
            else if (!mark.textContent || !String(mark.textContent).trim())
                mark.textContent = 'DZ';
        }
        if (!isMarketplaceSurface()) {
            const name = splash.querySelector('.nevo-splash-name, .nevo-runtime-splash-card strong');
            if (name)
                name.textContent = 'DZ';
            return;
        }
        if (typeof splash.querySelectorAll === 'function') {
            splash.querySelectorAll(
                '.nevo-splash-name, .nevo-splash-sub, .nevo-splash-loader, #nevoBootStatus, ' +
                '.nevo-runtime-splash-card > strong, .nevo-runtime-splash-card > span, .nevo-runtime-splash-loader'
            ).forEach(node => node.remove());
        }
    }

    function sleep(ms) {
        return new Promise(resolve => window.setTimeout(resolve, ms));
    }

    function waitForBuyerPaint() {
        return new Promise(resolve => {
            if (typeof window.requestAnimationFrame === 'function') {
                window.requestAnimationFrame(() => {
                    window.requestAnimationFrame(() => resolve());
                });
                return;
            }
            window.setTimeout(resolve, 32);
        });
    }

    function isBuyerHomeRouteActive() {
        const homePage = document.getElementById('homePage');
        if (!homePage)
            return false;
        if (homePage.hidden || homePage.getAttribute('aria-hidden') === 'true')
            return false;
        return !(homePage.style && homePage.style.display === 'none');
    }

    function isBuyerHomeReady() {
        if (!isBuyerHomeRouteActive())
            return true;
        const home = document.getElementById('dzHomeV2');
        const build = root.dataset && root.dataset.dzHomeV2;
        if (!home || home.hidden || !build || typeof home.querySelector !== 'function')
            return false;
        return Boolean(
            home.querySelector('.dz-home-audience')
            && home.querySelector('.dz-home-hero')
            && home.querySelector('.dz-home-trust')
        );
    }

    function waitForBuyerHomeReady(maxWaitMs) {
        const limit = Math.max(0, Number(maxWaitMs) || 0);
        if (!isBuyerHomeRouteActive() || isBuyerHomeReady())
            return Promise.resolve(true);
        const waitStartedAt = Date.now();
        return new Promise(resolve => {
            const check = () => {
                if (launchState.revealed || !isBuyerHomeRouteActive()) {
                    resolve(true);
                    return;
                }
                if (isBuyerHomeReady()) {
                    resolve(true);
                    return;
                }
                if (Date.now() - waitStartedAt >= limit) {
                    resolve(false);
                    return;
                }
                window.setTimeout(check, 16);
            };
            check();
        });
    }

    function readBuyerThemeToken(name, fallback) {
        const body = document.body;
        if (!body || typeof window.getComputedStyle !== 'function')
            return fallback;
        const value = window.getComputedStyle(body).getPropertyValue(name).trim();
        return value || fallback;
    }

    function getBuyerThemeChromePalette() {
        const dark = root.getAttribute && root.getAttribute('data-nevo-theme') === 'dark';
        const pageFallback = dark ? '#11161c' : '#f4f6f8';
        const surfaceFallback = dark ? '#1b222a' : '#ffffff';
        return {
            page: readBuyerThemeToken('--nv-bg', pageFallback),
            bottom: readBuyerThemeToken('--nv-surface', surfaceFallback)
        };
    }

    function syncBuyerThemeChrome() {
        if (!isMarketplaceSurface())
            return;
        const body = document.body;
        if (body && body.classList && !body.classList.contains('nevo-native-app'))
            return;
        const palette = getBuyerThemeChromePalette();
        const metaThemeColor = document.getElementById('nevoThemeColorMeta');
        if (metaThemeColor)
            metaThemeColor.setAttribute('content', palette.page);
        const telegram = window.Telegram && window.Telegram.WebApp;
        if (!telegram)
            return;
        try {
            if (typeof telegram.setHeaderColor === 'function')
                telegram.setHeaderColor(palette.page);
            if (typeof telegram.setBackgroundColor === 'function')
                telegram.setBackgroundColor(palette.page);
            if (typeof telegram.setBottomBarColor === 'function')
                telegram.setBottomBarColor(palette.bottom);
        }
        catch (error) {
            console.warn('[runtime] buyer theme chrome sync unavailable:', error);
        }
    }

    function installBuyerThemeChromeSync() {
        if (!isMarketplaceSurface())
            return;
        const sync = () => {
            if (typeof window.requestAnimationFrame === 'function')
                window.requestAnimationFrame(syncBuyerThemeChrome);
            else
                window.setTimeout(syncBuyerThemeChrome, 0);
        };
        if (typeof MutationObserver === 'function' && !buyerThemeObserver) {
            buyerThemeObserver = new MutationObserver(sync);
            buyerThemeObserver.observe(root, {
                attributes: true,
                attributeFilter: ['data-nevo-theme']
            });
        }
        if (document.readyState === 'loading')
            document.addEventListener('DOMContentLoaded', syncBuyerThemeChrome, { once: true });
        else
            syncBuyerThemeChrome();
    }

    function cacheAdaptiveTopbar() {
        adaptiveTopbarHome = document.getElementById('homePage');
        adaptiveTopbar = adaptiveTopbarHome && adaptiveTopbarHome.querySelector('.buyer-topbar');
    }

    function syncAdaptiveTopbar() {
        if (!isMarketplaceSurface())
            return false;
        if ((!adaptiveTopbarHome || !adaptiveTopbar) && document.readyState !== 'loading')
            cacheAdaptiveTopbar();
        if (!adaptiveTopbarHome || !adaptiveTopbar)
            return false;
        const homeHidden = Boolean(adaptiveTopbarHome.hidden)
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
        if ((!adaptiveTopbarHome || !adaptiveTopbar) && document.readyState !== 'loading')
            cacheAdaptiveTopbar();
        if (!adaptiveTopbarHome || !adaptiveTopbar)
            return;
        const homeHidden = Boolean(adaptiveTopbarHome.hidden)
            || adaptiveTopbarHome.getAttribute('aria-hidden') === 'true';
        if (homeHidden) {
            if (adaptiveTopbarCompact)
                syncAdaptiveTopbar();
            return;
        }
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
        if (adaptiveTopbarBound || !isMarketplaceSurface())
            return;
        cacheAdaptiveTopbar();
        if (!adaptiveTopbarHome || !adaptiveTopbar)
            return;
        adaptiveTopbarBound = true;
        syncAdaptiveTopbar();
        window.addEventListener('scroll', scheduleAdaptiveTopbarSync, { passive: true });
        if (typeof MutationObserver === 'function') {
            adaptiveTopbarObserver = new MutationObserver(scheduleAdaptiveTopbarSync);
            adaptiveTopbarObserver.observe(adaptiveTopbarHome, {
                attributes: true,
                attributeFilter: ['hidden', 'aria-hidden', 'style']
            });
        }
    }

    function scheduleFirstLaunchHaptic() {
        if (launchHapticScheduled
            || !isMarketplaceSurface()
            || document.visibilityState === 'hidden'
            || hasSeenLaunch()
            || prefersReducedMotion())
            return false;
        if (typeof window.hapticImpact !== 'function')
            return false;
        launchHapticScheduled = true;
        const emit = () => {
            if (document.visibilityState === 'hidden'
                || hasSeenLaunch()
                || prefersReducedMotion()
                || !root.classList.contains('nevo-runtime-booting'))
                return;
            window.hapticImpact('soft');
        };
        if (document.readyState === 'loading')
            document.addEventListener('DOMContentLoaded', emit, { once: true });
        else
            emit();
        return true;
    }

    if (launchState.revealed || root.classList.contains('nevo-runtime-ready'))
        root.classList.remove('nevo-runtime-booting');
    else
        root.classList.add('nevo-runtime-booting');
    applyDzBootstrapBrand();
    installBuyerThemeChromeSync();

    if (document.readyState === 'loading')
        document.addEventListener('DOMContentLoaded', initializeAdaptiveTopbar, { once: true });
    else
        initializeAdaptiveTopbar();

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
        if (launchState.revealed || root.classList.contains('nevo-runtime-ready'))
            return null;
        splash = document.createElement('div');
        splash.id = 'nevoBootSplash';
        splash.setAttribute('role', 'status');
        splash.setAttribute('aria-live', 'polite');
        splash.setAttribute('aria-label', 'DZ загружается');
        if (isMarketplaceSurface()) {
            splash.innerHTML = '<div class="nevo-splash-card"><div class="nevo-splash-mark" aria-hidden="true">DZ</div></div>';
        }
        else {
            splash.innerHTML = '<div class="nevo-runtime-splash-card"><div class="nevo-runtime-splash-mark" aria-hidden="true">DZ</div><strong>DZ</strong><span id="nevoBootStatus">ПОДКЛЮЧАЕМ TELEGRAM</span><div class="nevo-runtime-splash-loader"><i></i></div></div>';
        }
        document.body.prepend(splash);
        return splash;
    }

    function setStatus(text) {
        const status = document.getElementById('nevoBootStatus');
        if (status && text)
            status.textContent = String(text);
    }

    function revealBuyerSplash(options = {}) {
        if (launchState.closing || launchState.revealed)
            return;
        claimBuyerLaunchRuntime();
        launchState.closing = true;
        if (hardBootTimer !== null) {
            window.clearTimeout(hardBootTimer);
            hardBootTimer = null;
        }
        const policy = launchPolicy();
        const requestedExitMs = options.exitMs === undefined ? policy.exitMs : Number(options.exitMs);
        const visibleStartedAt = Number.isFinite(launchState.visibleAt)
            ? launchState.visibleAt
            : Date.now();
        const elapsedVisibleMs = Math.max(0, Date.now() - visibleStartedAt);
        const remainingMs = Math.max(0, BUYER_HARD_BOOT_LIMIT_MS - elapsedVisibleMs);
        const shortLaunch = policy.minVisibleMs === 0;
        const maxExitMs = Math.min(remainingMs, policy.exitMs);
        const exitMs = Math.max(0, Math.min(
            maxExitMs,
            Number.isFinite(requestedExitMs) ? requestedExitMs : policy.exitMs
        ));
        const requestedMinVisibleMs = options.minVisibleMs === undefined
            ? policy.minVisibleMs
            : Number(options.minVisibleMs);
        const maxMinVisibleMs = shortLaunch
            ? 0
            : Math.max(0, remainingMs - exitMs);
        const requestedBoundedMinVisibleMs = Math.max(0, Math.min(
            maxMinVisibleMs,
            Number.isFinite(requestedMinVisibleMs) ? requestedMinVisibleMs : policy.minVisibleMs
        ));
        const minVisibleMs = shortLaunch
            ? 0
            : Math.min(maxMinVisibleMs, Math.max(policy.minVisibleMs, requestedBoundedMinVisibleMs));
        const delay = Math.max(0, minVisibleMs - elapsedVisibleMs);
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

    function revealControlPlaneSplash(options = {}) {
        if (splashClosed)
            return;
        splashClosed = true;
        if (hardBootTimer !== null) {
            window.clearTimeout(hardBootTimer);
            hardBootTimer = null;
        }
        const minVisibleMs = Number(options.minVisibleMs || 650);
        const delay = Math.max(0, minVisibleMs - (Date.now() - startedAt));
        window.setTimeout(() => {
            const splash = document.getElementById('nevoBootSplash');
            root.classList.remove('nevo-runtime-booting');
            root.classList.add('nevo-runtime-ready');
            if (!splash)
                return;
            splash.classList.add('nevo-splash-hide');
            window.setTimeout(() => splash.remove(), 420);
        }, delay);
    }

    function closeSplash(options = {}) {
        if (isMarketplaceSurface())
            return revealBuyerSplash(options);
        return revealControlPlaneSplash(options);
    }

    function armHardBootTimer(options = {}) {
        if (hardBootTimer !== null)
            return;
        if (isMarketplaceSurface()) {
            if (launchState.closing || launchState.revealed)
                return;
            if (!Number.isFinite(launchState.visibleAt))
                return;
            hardBootTimer = window.setTimeout(() => {
                console.error('[runtime] hard boot timeout; revealing application');
                closeSplash({ minVisibleMs: 0, exitMs: 0 });
            }, BUYER_HARD_BOOT_LIMIT_MS);
            return;
        }
        const requestedMs = Math.max(1000, Number(options.hardBootTimeoutMs || 12000));
        hardBootTimer = window.setTimeout(() => {
            console.error('[runtime] hard boot timeout; revealing application');
            closeSplash({ minVisibleMs: 0 });
        }, requestedMs);
    }

    function applySuperadminTheme() {
        var _a, _b, _c, _d, _e, _f;
        const body = document.body;
        if (!body || !body.classList.contains('superadmin-app'))
            return;
        const tg = ((_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.webApp)
            || ((_b = window.Telegram) === null || _b === void 0 ? void 0 : _b.WebApp);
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
            syncBuyerThemeChrome();
            const telegram = window.NEVO_TELEGRAM;
            (_a = telegram === null || telegram === void 0 ? void 0 : telegram.init) === null || _a === void 0 ? void 0 : _a.call(telegram, {
                ready: true,
                expand: true,
                disableVerticalSwipes: true,
                hideBackButton: Boolean(options.hideBackButton)
            });
            claimBuyerLaunchRuntime();
            armHardBootTimer(options);
            (_b = telegram === null || telegram === void 0 ? void 0 : telegram.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(telegram);
            scheduleFirstLaunchHaptic();
            setStatus('ПРОВЕРЯЕМ СЕССИЮ');
            const sessionTimeoutMs = isMarketplaceSurface()
                ? Math.max(0, Math.min(700, Number(options.sessionTimeoutMs || 700)))
                : Number(options.sessionTimeoutMs || 5000);
            const initData = await (((_c = telegram === null || telegram === void 0 ? void 0 : telegram.waitForSession) === null || _c === void 0 ? void 0 : _c.call(telegram, {
                timeoutMs: sessionTimeoutMs,
                intervalMs: 60
            })) || Promise.resolve(''));
            setStatus(initData ? 'ЗАГРУЖАЕМ ДАННЫЕ' : 'ОТКРЫВАЕМ ПРИЛОЖЕНИЕ');
            return { initData, hasSession: Boolean(initData) };
        })();
        return bootPromise;
    }

    async function finishAfter(task, options = {}) {
        if (isMarketplaceSurface()) {
            const policy = launchPolicy();
            armHardBootTimer(options);
            if (policy.minVisibleMs === 0)
                closeSplash({ minVisibleMs: 0, exitMs: policy.exitMs });

            const marketplaceBoot = policy.minVisibleMs > 0
                && window.NEVO_MARKETPLACE_BOOT
                && typeof window.NEVO_MARKETPLACE_BOOT.then === 'function'
                ? window.NEVO_MARKETPLACE_BOOT
                : null;
            const effectiveTask = marketplaceBoot || task;
            const requestedTaskWaitMs = Number(options.maxTaskWaitMs);
            const maxTaskWaitMs = marketplaceBoot
                ? BUYER_HARD_BOOT_LIMIT_MS
                : (Number.isFinite(requestedTaskWaitMs)
                    ? Math.max(0, Math.min(BUYER_HARD_BOOT_LIMIT_MS, requestedTaskWaitMs))
                    : BUYER_HARD_BOOT_LIMIT_MS);
            try {
                await begin(options);
                if (effectiveTask) {
                    await Promise.race([
                        Promise.resolve(effectiveTask),
                        sleep(maxTaskWaitMs)
                    ]);
                }
                if (marketplaceBoot && !launchState.revealed) {
                    const visibleStartedAt = Number.isFinite(launchState.visibleAt)
                        ? launchState.visibleAt
                        : Date.now();
                    const elapsedVisibleMs = Math.max(0, Date.now() - visibleStartedAt);
                    const homeReadyBudgetMs = Math.max(0, BUYER_HARD_BOOT_LIMIT_MS - elapsedVisibleMs);
                    if (homeReadyBudgetMs > 0)
                        await waitForBuyerHomeReady(homeReadyBudgetMs);
                    if (!launchState.revealed)
                        await waitForBuyerPaint();
                }
            }
            finally {
                closeSplash(options);
            }
            return;
        }

        const effectiveTask = task;
        const maxTaskWaitMs = Math.max(1000, Number(options.maxTaskWaitMs || 9000));
        armHardBootTimer(options);
        try {
            await begin(options);
            if (effectiveTask) {
                await Promise.race([
                    Promise.resolve(effectiveTask),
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
            syncBuyerThemeChrome();
            scheduleAdaptiveTopbarSync();
        }
    });
    window.addEventListener('focus', () => {
        var _a, _b;
        (_b = (_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.stabilizeViewport) === null || _b === void 0 ? void 0 : _b.call(_a);
        applyDzBootstrapBrand();
        applySuperadminTheme();
        syncBuyerThemeChrome();
        scheduleAdaptiveTopbarSync();
    });

    window.NEVO_RUNTIME = Object.freeze({
        begin,
        finishAfter,
        closeSplash,
        launchPolicy,
        syncAdaptiveTopbar,
        setStatus,
        applySuperadminTheme,
        syncBuyerThemeChrome
    });
})();