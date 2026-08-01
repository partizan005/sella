/* Shared Telegram Mini App context for NEVO.
 * Browser-side user data is for UI only. Authorization must always be verified by the backend using initData.
 */
(function () {
    'use strict';
    var _a;
    let cachedWebApp = ((_a = window.Telegram) === null || _a === void 0 ? void 0 : _a.WebApp) || null;
    let viewportListenersInstalled = false;
    let sessionWaitPromise = null;
    let writeAccessOverride = null;
    function getWebApp() {
        var _a;
        const current = ((_a = window.Telegram) === null || _a === void 0 ? void 0 : _a.WebApp) || cachedWebApp || null;
        if (current)
            cachedWebApp = current;
        return current;
    }
    function getTelegramInitData() {
        var _a;
        return String(((_a = getWebApp()) === null || _a === void 0 ? void 0 : _a.initData) || '');
    }
    function parseTelegramUserFromInitData(initData = getTelegramInitData()) {
        if (!initData)
            return null;
        try {
            const rawUser = new URLSearchParams(initData).get('user');
            if (!rawUser)
                return null;
            const user = JSON.parse(rawUser);
            return user && typeof user === 'object' ? user : null;
        }
        catch (_) {
            return null;
        }
    }
    function getTelegramUser() {
        var _a;
        const webApp = getWebApp();
        const unsafeUser = (_a = webApp === null || webApp === void 0 ? void 0 : webApp.initDataUnsafe) === null || _a === void 0 ? void 0 : _a.user;
        if (unsafeUser && typeof unsafeUser === 'object')
            return unsafeUser;
        return parseTelegramUserFromInitData();
    }
    function getTelegramUserId() {
        var _a;
        const id = (_a = getTelegramUser()) === null || _a === void 0 ? void 0 : _a.id;
        return id === undefined || id === null || id === '' ? null : String(id);
    }
    function hasTelegramSession() {
        return getTelegramInitData().length > 0;
    }
    function hasTelegramWriteAccess() {
        var _a;
        if (writeAccessOverride === true)
            return true;
        const allowed = (_a = getTelegramUser()) === null || _a === void 0 ? void 0 : _a.allows_write_to_pm;
        return allowed === true;
    }
    function requestTelegramWriteAccess() {
        const webApp = getWebApp();
        if (!webApp || typeof webApp.requestWriteAccess !== 'function') {
            return Promise.resolve({ supported: false, granted: false, alreadyGranted: false });
        }
        if (hasTelegramWriteAccess()) {
            return Promise.resolve({ supported: true, granted: true, alreadyGranted: true });
        }
        return new Promise(resolve => {
            let settled = false;
            const finish = granted => {
                if (settled)
                    return;
                settled = true;
                window.clearTimeout(timeoutId);
                writeAccessOverride = granted === true ? true : false;
                resolve({ supported: true, granted: granted === true, alreadyGranted: false });
            };
            const timeoutId = window.setTimeout(() => finish(false), 20000);
            try {
                webApp.requestWriteAccess(granted => finish(Boolean(granted)));
            }
            catch (error) {
                console.warn('[telegram-auth] Write access request warning:', error);
                finish(false);
            }
        });
    }
    function getTelegramSafeAreaTop() {
        var _a, _b;
        const inset = Number(((_b = (_a = getWebApp()) === null || _a === void 0 ? void 0 : _a.safeAreaInset) === null || _b === void 0 ? void 0 : _b.top) || 0);
        return Number.isFinite(inset) && inset > 0 ? inset : 0;
    }
    function sleep(ms) {
        return new Promise(resolve => window.setTimeout(resolve, ms));
    }
    async function waitForTelegramSession(options = {}) {
        if (hasTelegramSession())
            return getTelegramInitData();
        if (sessionWaitPromise)
            return sessionWaitPromise;
        const timeoutMs = Math.max(250, Number(options.timeoutMs || 5000));
        const intervalMs = Math.max(30, Number(options.intervalMs || 60));
        const startedAt = Date.now();
        sessionWaitPromise = (async () => {
            var _a, _b, _c;
            while (Date.now() - startedAt < timeoutMs) {
                const webApp = getWebApp();
                try {
                    (_a = webApp === null || webApp === void 0 ? void 0 : webApp.ready) === null || _a === void 0 ? void 0 : _a.call(webApp);
                    (_b = webApp === null || webApp === void 0 ? void 0 : webApp.expand) === null || _b === void 0 ? void 0 : _b.call(webApp);
                    (_c = webApp === null || webApp === void 0 ? void 0 : webApp.disableVerticalSwipes) === null || _c === void 0 ? void 0 : _c.call(webApp);
                }
                catch (_) { }
                const initData = getTelegramInitData();
                if (initData)
                    return initData;
                await sleep(intervalMs);
            }
            return getTelegramInitData();
        })();
        try {
            return await sessionWaitPromise;
        }
        finally {
            sessionWaitPromise = null;
        }
    }
    async function ensureTelegramSession(options = {}) {
        const initData = await waitForTelegramSession(options);
        if (!initData) {
            const error = new Error('Telegram session is unavailable');
            error.code = 'TELEGRAM_SESSION_MISSING';
            throw error;
        }
        return initData;
    }
    function triggerTelegramHaptic(kind, value) {
        var _a;
        const haptic = (_a = getWebApp()) === null || _a === void 0 ? void 0 : _a.HapticFeedback;
        if (!haptic)
            return false;
        try {
            if (kind === 'impact' && typeof haptic.impactOccurred === 'function') {
                haptic.impactOccurred(value || 'light');
                return true;
            }
            if (kind === 'notification' && typeof haptic.notificationOccurred === 'function') {
                haptic.notificationOccurred(value || 'success');
                return true;
            }
            if (kind === 'selection' && typeof haptic.selectionChanged === 'function') {
                haptic.selectionChanged();
                return true;
            }
        }
        catch (error) {
            console.warn('[telegram-auth] Haptic feedback warning:', error);
        }
        return false;
    }
    function hapticImpact(style = 'light') {
        return triggerTelegramHaptic('impact', style);
    }
    function hapticSelection() {
        return triggerTelegramHaptic('selection');
    }
    function hapticNotification(type = 'success') {
        return triggerTelegramHaptic('notification', type);
    }
    function stabilizeTelegramViewport() {
        var _a, _b, _c;
        const webApp = getWebApp();
        if (!webApp)
            return null;
        try {
            (_a = webApp.expand) === null || _a === void 0 ? void 0 : _a.call(webApp);
            (_b = webApp.disableVerticalSwipes) === null || _b === void 0 ? void 0 : _b.call(webApp);
        }
        catch (error) {
            console.warn('[telegram-auth] Viewport stabilization warning:', error);
        }
        if (!viewportListenersInstalled) {
            viewportListenersInstalled = true;
            try {
                (_c = webApp.onEvent) === null || _c === void 0 ? void 0 : _c.call(webApp, 'viewportChanged', event => {
                    if ((event === null || event === void 0 ? void 0 : event.isStateStable) === false)
                        return;
                    window.setTimeout(() => {
                        var _a, _b;
                        try {
                            const current = getWebApp();
                            if (current && current.isExpanded === false)
                                (_a = current.expand) === null || _a === void 0 ? void 0 : _a.call(current);
                            (_b = current === null || current === void 0 ? void 0 : current.disableVerticalSwipes) === null || _b === void 0 ? void 0 : _b.call(current);
                        }
                        catch (_) { }
                    }, 40);
                });
            }
            catch (error) {
                console.warn('[telegram-auth] viewportChanged listener warning:', error);
            }
        }
        return webApp;
    }
    function initTelegramWebApp(options = {}) {
        var _a;
        const webApp = getWebApp();
        if (!webApp) {
            console.warn('[telegram-auth] Telegram WebApp SDK is unavailable');
            return null;
        }
        const { ready = true, expand = true, disableVerticalSwipes = true, hideBackButton = false } = options;
        try {
            if (ready && typeof webApp.ready === 'function')
                webApp.ready();
            if (expand && typeof webApp.expand === 'function')
                webApp.expand();
            if (disableVerticalSwipes && typeof webApp.disableVerticalSwipes === 'function') {
                webApp.disableVerticalSwipes();
            }
            if (hideBackButton && ((_a = webApp.BackButton) === null || _a === void 0 ? void 0 : _a.hide))
                webApp.BackButton.hide();
        }
        catch (error) {
            console.warn('[telegram-auth] WebApp initialization warning:', error);
        }
        stabilizeTelegramViewport();
        return webApp;
    }
    const api = {
        get webApp() { return getWebApp(); },
        init: initTelegramWebApp,
        getInitData: getTelegramInitData,
        getUser: getTelegramUser,
        getUserId: getTelegramUserId,
        hasSession: hasTelegramSession,
        hasWriteAccess: hasTelegramWriteAccess,
        requestWriteAccess: requestTelegramWriteAccess,
        waitForSession: waitForTelegramSession,
        ensureSession: ensureTelegramSession,
        stabilizeViewport: stabilizeTelegramViewport,
        getSafeAreaTop: getTelegramSafeAreaTop,
        parseUserFromInitData: parseTelegramUserFromInitData,
        hapticImpact,
        hapticSelection,
        hapticNotification
    };
    window.NEVO_TELEGRAM = Object.freeze(api);
    Object.assign(window, {
        initTelegramWebApp,
        getTelegramInitData,
        getTelegramUser,
        getTelegramUserId,
        hasTelegramSession,
        hasTelegramWriteAccess,
        requestTelegramWriteAccess,
        waitForTelegramSession,
        ensureTelegramSession,
        stabilizeTelegramViewport,
        getTelegramSafeAreaTop,
        hapticImpact,
        hapticSelection,
        hapticNotification
    });
})();
