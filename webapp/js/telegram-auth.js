/* Shared Telegram Mini App context for NEVO.
 * Browser-side user data is for UI only. Authorization must always be verified by the backend using initData.
 */
(function () {
    'use strict';

    const webApp = window.Telegram?.WebApp || null;

    function getTelegramInitData() {
        return String(webApp?.initData || '');
    }

    function parseTelegramUserFromInitData(initData = getTelegramInitData()) {
        if (!initData) return null;
        try {
            const rawUser = new URLSearchParams(initData).get('user');
            if (!rawUser) return null;
            const user = JSON.parse(rawUser);
            return user && typeof user === 'object' ? user : null;
        } catch (_) {
            return null;
        }
    }

    function getTelegramUser() {
        const unsafeUser = webApp?.initDataUnsafe?.user;
        if (unsafeUser && typeof unsafeUser === 'object') return unsafeUser;
        return parseTelegramUserFromInitData();
    }

    function getTelegramUserId() {
        const id = getTelegramUser()?.id;
        return id === undefined || id === null || id === '' ? null : String(id);
    }

    function hasTelegramSession() {
        return getTelegramInitData().length > 0;
    }

    function getTelegramSafeAreaTop() {
        const inset = Number(webApp?.safeAreaInset?.top || 0);
        return Number.isFinite(inset) && inset > 0 ? inset : 0;
    }


    function triggerTelegramHaptic(kind, value) {
        const haptic = webApp?.HapticFeedback;
        if (!haptic) return false;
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
        } catch (error) {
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

    function initTelegramWebApp(options = {}) {
        if (!webApp) {
            console.warn('[telegram-auth] Telegram WebApp SDK is unavailable');
            return null;
        }

        const {
            ready = true,
            expand = true,
            disableVerticalSwipes = false,
            hideBackButton = false
        } = options;

        try {
            if (ready && typeof webApp.ready === 'function') webApp.ready();
            if (expand && typeof webApp.expand === 'function') webApp.expand();
            if (disableVerticalSwipes && typeof webApp.disableVerticalSwipes === 'function') {
                webApp.disableVerticalSwipes();
            }
            if (hideBackButton && webApp.BackButton?.hide) webApp.BackButton.hide();
        } catch (error) {
            console.warn('[telegram-auth] WebApp initialization warning:', error);
        }

        return webApp;
    }

    const api = Object.freeze({
        webApp,
        init: initTelegramWebApp,
        getInitData: getTelegramInitData,
        getUser: getTelegramUser,
        getUserId: getTelegramUserId,
        hasSession: hasTelegramSession,
        getSafeAreaTop: getTelegramSafeAreaTop,
        parseUserFromInitData: parseTelegramUserFromInitData,
        hapticImpact,
        hapticSelection,
        hapticNotification
    });

    window.NEVO_TELEGRAM = api;
    Object.assign(window, {
        initTelegramWebApp,
        getTelegramInitData,
        getTelegramUser,
        getTelegramUserId,
        hasTelegramSession,
        getTelegramSafeAreaTop,
        hapticImpact,
        hapticSelection,
        hapticNotification
    });
})();
