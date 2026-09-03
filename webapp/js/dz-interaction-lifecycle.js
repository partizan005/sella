/* DZ UI-1 — transient interaction lifecycle owner.
 *
 * Keeps modal/sheet dimmers subordinate to navigation without mutating their
 * visual state directly. Every dismissal goes through the existing close owner
 * (public close function, close/cancel control, or the owner's backdrop click).
 * Sensitive seller mutations and product-editor dirty state remain owned by
 * their existing modules.
 */
(function () {
    'use strict';

    const BUILD = 'UI1.1';
    const RETRY_MS = 25;
    const RETRY_LIMIT = 240;
    const backHandlerWrappers = new WeakMap();
    let patchedBackButton = null;
    let pageLifecycleInstalled = false;
    let sellerLifecycleInstalled = false;

    function visible(node) {
        if (!node || node.hidden) return false;
        try {
            const style = window.getComputedStyle(node);
            return style.display !== 'none'
                && style.visibility !== 'hidden'
                && Number(style.opacity || 1) > 0.01
                && style.pointerEvents !== 'none';
        } catch (_) {
            return true;
        }
    }

    function findVisible(selector) {
        return Array.from(document.querySelectorAll(selector)).find(visible) || null;
    }

    function callOwner(names) {
        for (const name of names || []) {
            const owner = window[name];
            if (typeof owner !== 'function') continue;
            owner();
            return true;
        }
        return false;
    }

    function clickControl(node, selectors) {
        for (const selector of selectors || []) {
            const control = node && node.querySelector ? node.querySelector(selector) : null;
            if (!control || control.disabled || typeof control.click !== 'function') continue;
            control.click();
            return true;
        }
        return false;
    }

    function clickBackdrop(node) {
        if (!node || typeof node.click !== 'function') return false;
        node.click();
        return true;
    }

    function dismissLayer(layer) {
        const node = findVisible(layer.selector);
        if (!node) return false;
        if (callOwner(layer.owners)) return true;
        if (clickControl(node, layer.controls)) return true;
        return layer.backdrop !== false ? clickBackdrop(node) : false;
    }

    const PRODUCT_CHILD_LAYERS = Object.freeze([
        {
            selector: '.swp-crop-overlay.is-open',
            controls: ['.swp-crop-cancel'],
            backdrop: true
        },
        {
            selector: '.swp-photo-guide-overlay.is-open',
            controls: ['.swp-photo-guide-close'],
            backdrop: true
        },
        {
            selector: '.swp-color-media-prune-overlay.is-open',
            controls: ['.swp-color-media-prune-cancel'],
            backdrop: true
        },
        {
            selector: '.swp-delete-confirm-overlay.is-open',
            controls: ['.swp-delete-confirm-cancel'],
            backdrop: true
        },
        {
            selector: '.swp-discard-overlay.is-open',
            controls: ['.swp-discard-keep'],
            backdrop: true
        }
    ]);

    const SELLER_TRANSIENT_LAYERS = Object.freeze([
        {
            selector: '[data-dz-tariff-sheet]',
            controls: ['.dz-tariff-sheet-x'],
            backdrop: true
        },
        {
            selector: '.sn-action-overlay.is-open',
            controls: ['.sn-action-cancel'],
            backdrop: true
        }
    ]);

    const BUYER_TRANSIENT_LAYERS = Object.freeze([
        {
            selector: '#rateModal.is-open',
            owners: ['closeRateModal'],
            backdrop: true
        },
        {
            selector: '#photoFullscreen.active',
            owners: ['closeFullscreen'],
            controls: ['#photoFullscreenClose'],
            backdrop: true
        },
        {
            selector: '#sizeGuideModal.active, #sizeGuideModal.open',
            owners: ['closeSizeGuide'],
            controls: ['.size-guide-close'],
            backdrop: true
        },
        {
            selector: '#shareSheet.active, #shareSheet.open',
            owners: ['closeShareSheet'],
            controls: ['.share-cancel'],
            backdrop: true
        },
        {
            selector: '#orderFilterOverlay.is-open',
            owners: ['closeOrderFilterSheet'],
            backdrop: true
        },
        {
            selector: '#notificationOverlay.open',
            owners: ['closeNotifications'],
            controls: ['.notification-close'],
            backdrop: true
        },
        {
            selector: '#themeAppearanceOverlay.is-open',
            owners: ['closeThemeAppearanceSheet'],
            controls: ['.theme-appearance-close'],
            backdrop: true
        },
        {
            selector: '#nevoActionMenuOverlay.is-open',
            owners: ['closeNevoActionMenu'],
            controls: ['.nevo-action-menu-close'],
            backdrop: true
        },
        {
            selector: '#allCategoriesOverlay.open',
            owners: ['closeAllCategoriesSheet'],
            controls: ['.all-categories-close'],
            backdrop: true
        }
    ]);

    const PRODUCT_EDITOR_LAYER = Object.freeze({
        selector: '.swp-editor-overlay.is-open',
        controls: ['.swp-editor-close'],
        backdrop: false
    });

    function dismissTopForBack() {
        for (const layer of PRODUCT_CHILD_LAYERS) {
            if (dismissLayer(layer)) return true;
        }
        for (const layer of SELLER_TRANSIENT_LAYERS) {
            if (dismissLayer(layer)) return true;
        }
        for (const layer of BUYER_TRANSIENT_LAYERS) {
            if (dismissLayer(layer)) return true;
        }
        return dismissLayer(PRODUCT_EDITOR_LAYER);
    }

    function dismissNavigationTransients() {
        let dismissed = false;
        for (const layer of BUYER_TRANSIENT_LAYERS) {
            dismissed = dismissLayer(layer) || dismissed;
        }
        for (const layer of SELLER_TRANSIENT_LAYERS) {
            dismissed = dismissLayer(layer) || dismissed;
        }
        return dismissed;
    }

    function dismissSellerViewTransients() {
        let dismissed = false;
        for (const layer of SELLER_TRANSIENT_LAYERS) {
            dismissed = dismissLayer(layer) || dismissed;
        }
        return dismissed;
    }

    function patchBackButton() {
        const backButton = window.Telegram
            && window.Telegram.WebApp
            && window.Telegram.WebApp.BackButton;
        if (!backButton || typeof backButton.onClick !== 'function') return false;
        if (patchedBackButton === backButton) return true;

        const nativeOnClick = backButton.onClick.bind(backButton);
        const nativeOffClick = typeof backButton.offClick === 'function'
            ? backButton.offClick.bind(backButton)
            : null;

        const lifecycleOnClick = function (handler) {
            if (typeof handler !== 'function') return nativeOnClick(handler);
            let wrapped = backHandlerWrappers.get(handler);
            if (!wrapped) {
                wrapped = function () {
                    if (dismissTopForBack()) return;
                    return handler.apply(this, arguments);
                };
                backHandlerWrappers.set(handler, wrapped);
            }
            return nativeOnClick(wrapped);
        };

        const lifecycleOffClick = function (handler) {
            if (!nativeOffClick) return undefined;
            const wrapped = typeof handler === 'function' ? backHandlerWrappers.get(handler) : null;
            return nativeOffClick(wrapped || handler);
        };

        try {
            backButton.onClick = lifecycleOnClick;
            if (nativeOffClick) backButton.offClick = lifecycleOffClick;
            patchedBackButton = backButton;
            return true;
        } catch (error) {
            console.warn('[dz-ui1] Telegram BackButton lifecycle patch unavailable:', error);
            return false;
        }
    }

    function installPageLifecycle() {
        if (pageLifecycleInstalled) return true;
        const current = window.updatePage;
        if (typeof current !== 'function') return false;
        if (current.__dzInteractionLifecycle === BUILD) {
            pageLifecycleInstalled = true;
            return true;
        }

        const wrapped = function () {
            dismissNavigationTransients();
            return current.apply(this, arguments);
        };
        try {
            Object.defineProperty(wrapped, '__dzInteractionLifecycle', {
                value: BUILD,
                configurable: false,
                enumerable: false,
                writable: false
            });
        } catch (_) {}
        window.updatePage = wrapped;
        pageLifecycleInstalled = true;
        return true;
    }

    function installSellerLifecycle() {
        if (sellerLifecycleInstalled) return true;
        const current = window.NEVO_SELLER_WORKSPACE;
        if (!current || typeof current.open !== 'function') return false;
        if (current.__dzInteractionLifecycle === BUILD) {
            sellerLifecycleInstalled = true;
            return true;
        }

        const facade = Object.create(current);
        Object.defineProperty(facade, 'open', {
            value: function () {
                dismissSellerViewTransients();
                return current.open.apply(current, arguments);
            },
            enumerable: true
        });
        Object.defineProperty(facade, '__dzInteractionLifecycle', {
            value: BUILD,
            enumerable: false
        });
        Object.freeze(facade);
        window.NEVO_SELLER_WORKSPACE = facade;
        sellerLifecycleInstalled = true;
        return true;
    }

    function refreshInstallation(attempt) {
        patchBackButton();
        installPageLifecycle();
        installSellerLifecycle();
        if (pageLifecycleInstalled && sellerLifecycleInstalled && patchedBackButton) return;
        if (attempt < RETRY_LIMIT) {
            window.setTimeout(() => refreshInstallation(attempt + 1), RETRY_MS);
        } else {
            console.warn('[dz-ui1] Interaction lifecycle owners were not fully ready');
        }
    }

    patchBackButton();
    refreshInstallation(0);

    window.DZ_INTERACTION_LIFECYCLE = Object.freeze({
        build: BUILD,
        dismissTopForBack,
        dismissNavigationTransients,
        dismissSellerViewTransients
    });
    document.documentElement.dataset.dzInteractionLifecycle = BUILD;
})();
