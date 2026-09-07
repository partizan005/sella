(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports)
        module.exports = api;
    if (root)
        root.DZ_PLP_SHEET_SWIPE = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
    'use strict';

    const BUILD = 'UI16D.1';
    const START_THRESHOLD = 8;
    const FAST_MIN_DISTANCE = 56;
    const FAST_VELOCITY = 0.6;
    const MAX_DISTANCE_THRESHOLD = 160;
    const DISTANCE_RATIO = 0.24;
    const RETURN_MS = 180;
    const CLOSE_MS = 180;

    const SHEET_CONFIGS = Object.freeze([
        Object.freeze({
            key: 'plpFilter',
            overlaySelector: '#dzPlpFilterOverlay',
            sheetSelector: '.dz-plp-sheet',
            handleSelector: '.dz-plp-sheet-handle, .dz-plp-sheet-header',
            scrollSelector: '.dz-plp-sheet-body',
            closeName: 'closePlpFilterSheet'
        }),
        Object.freeze({
            key: 'plpSort',
            overlaySelector: '#dzPlpSortOverlay',
            sheetSelector: '.dz-plp-sheet',
            handleSelector: '.dz-plp-sheet-handle, .dz-plp-sheet-header',
            scrollSelector: '.dz-plp-sheet-body',
            closeName: 'closePlpSortSheet'
        }),
        Object.freeze({
            key: 'notifications',
            overlaySelector: '#notificationOverlay',
            sheetSelector: '.notification-panel',
            handleSelector: '.notification-handle, .notification-header',
            scrollSelector: '.notification-list',
            closeName: 'closeNotifications'
        }),
        Object.freeze({
            key: 'appearance',
            overlaySelector: '#themeAppearanceOverlay',
            sheetSelector: '.theme-appearance-sheet',
            handleSelector: '.theme-appearance-handle, .theme-appearance-header',
            scrollSelector: '.theme-appearance-options',
            closeName: 'closeThemeAppearanceSheet'
        }),
        Object.freeze({
            key: 'categories',
            overlaySelector: '#allCategoriesOverlay',
            sheetSelector: '.all-categories-sheet',
            handleSelector: '.all-categories-handle, .all-categories-header',
            scrollSelector: '.all-categories-list',
            closeName: 'closeAllCategoriesSheet'
        }),
        Object.freeze({
            key: 'actionMenu',
            overlaySelector: '#nevoActionMenuOverlay',
            sheetSelector: '.nevo-action-menu-sheet',
            handleSelector: '.nevo-action-menu-handle, .nevo-action-menu-header',
            scrollSelector: '.nevo-action-menu-group',
            closeName: 'closeNevoActionMenu'
        }),
        Object.freeze({
            key: 'orderFilter',
            overlaySelector: '#orderFilterOverlay',
            sheetSelector: '.nevo-ref-order-filter-sheet',
            handleSelector: '.nevo-ref-sheet-handle, header',
            scrollSelector: '.nevo-ref-filter-options',
            closeName: 'closeOrderFilterSheet'
        }),
        Object.freeze({
            key: 'share',
            overlaySelector: '#shareSheet',
            sheetSelector: '.share-sheet',
            handleSelector: '.share-sheet-handle',
            scrollSelector: '.share-sheet',
            closeName: 'closeShareSheet'
        }),
        Object.freeze({
            key: 'sizeGuide',
            overlaySelector: '#sizeGuideModal',
            sheetSelector: '.size-guide-sheet',
            handleSelector: '.share-sheet-handle, .size-guide-head',
            scrollSelector: '.nv-size-guide-scroll',
            closeName: 'closeSizeGuide'
        })
    ]);

    function finiteNumber(value, fallback) {
        const number = Number(value);
        return Number.isFinite(number) ? number : fallback;
    }

    function shouldStartDrag(options) {
        const config = options || {};
        const deltaY = finiteNumber(config.deltaY, 0);
        const scrollTop = Math.max(0, finiteNumber(config.scrollTop, 0));
        if (config.keyboardActive || config.interactive || deltaY < START_THRESHOLD)
            return false;
        if (config.fromGrabber)
            return true;
        return scrollTop <= 1;
    }

    function shouldDismiss(options) {
        const config = options || {};
        const distance = finiteNumber(config.distance, 0);
        if (distance <= 0)
            return false;
        const elapsedMs = Math.max(1, finiteNumber(config.elapsedMs, 1));
        const sheetHeight = Math.max(1, finiteNumber(config.sheetHeight, 1));
        const distanceThreshold = Math.min(
            MAX_DISTANCE_THRESHOLD,
            Math.max(104, sheetHeight * DISTANCE_RATIO)
        );
        const velocity = distance / elapsedMs;
        return distance >= distanceThreshold ||
            (distance >= FAST_MIN_DISTANCE && velocity >= FAST_VELOCITY);
    }

    function isInteractiveTarget(target) {
        if (!target || typeof target.closest !== 'function')
            return false;
        return Boolean(target.closest(
            'button,input,select,textarea,a,label,[contenteditable="true"],[role="button"]'
        ));
    }

    function isKeyboardActive(doc) {
        const active = doc && doc.activeElement;
        if (!active || typeof active.matches !== 'function')
            return false;
        return active.matches('input,textarea,select,[contenteditable="true"]');
    }

    function now() {
        if (typeof performance !== 'undefined' && performance && typeof performance.now === 'function')
            return performance.now();
        return Date.now();
    }

    function closeCanonicalSheet(config) {
        if (typeof window === 'undefined' || !config)
            return false;
        const close = window[config.closeName];
        if (typeof close !== 'function')
            return false;
        close();
        return true;
    }

    function resetVisualState(sheet) {
        if (!sheet)
            return;
        sheet.classList.remove(
            'is-dz-sheet-dragging',
            'is-dz-sheet-swipe-returning',
            'is-dz-sheet-swipe-closing'
        );
        sheet.style.removeProperty('transform');
        sheet.style.removeProperty('--dz-sheet-drag-distance');
    }

    function findScrollOwner(sheet, config) {
        if (!sheet || !config || !config.scrollSelector)
            return null;
        if (typeof sheet.matches === 'function' && sheet.matches(config.scrollSelector))
            return sheet;
        if (typeof sheet.querySelector !== 'function')
            return null;
        return sheet.querySelector(config.scrollSelector);
    }

    function bindSheet(sheet, overlay, config) {
        if (!sheet || !overlay || !config)
            return sheet;
        const boundKey = `${BUILD}:${config.key}`;
        if (sheet.dataset.dzSwipeBound === boundKey)
            return sheet;

        sheet.dataset.dzSwipeBound = boundKey;
        sheet.dataset.dzSwipeKey = config.key;

        const handles = sheet.querySelectorAll(config.handleSelector || '');
        handles.forEach(function (handle) {
            handle.dataset.dzSheetSwipeHandle = BUILD;
        });
        const initialScrollOwner = findScrollOwner(sheet, config);
        if (initialScrollOwner)
            initialScrollOwner.dataset.dzSheetSwipeScroll = BUILD;

        let gesture = null;
        let cleanupTimer = null;

        function clearCleanupTimer() {
            if (cleanupTimer !== null) {
                window.clearTimeout(cleanupTimer);
                cleanupTimer = null;
            }
        }

        function finishReturn() {
            clearCleanupTimer();
            sheet.classList.remove('is-dz-sheet-dragging');
            sheet.classList.add('is-dz-sheet-swipe-returning');
            sheet.style.transform = 'translate3d(0, 0, 0)';
            cleanupTimer = window.setTimeout(function () {
                resetVisualState(sheet);
                cleanupTimer = null;
            }, RETURN_MS + 40);
        }

        function finishClose(distance) {
            clearCleanupTimer();
            sheet.classList.remove('is-dz-sheet-dragging', 'is-dz-sheet-swipe-returning');
            sheet.classList.add('is-dz-sheet-swipe-closing');
            const finalDistance = Math.max(
                Math.max(0, finiteNumber(distance, 0)),
                Math.max(1, finiteNumber(sheet.offsetHeight, 1)) + 24
            );
            sheet.style.transform = `translate3d(0, ${finalDistance}px, 0)`;
            cleanupTimer = window.setTimeout(function () {
                closeCanonicalSheet(config);
                resetVisualState(sheet);
                cleanupTimer = null;
            }, CLOSE_MS);
        }

        function onTouchStart(event) {
            if (!event.touches || event.touches.length !== 1 ||
                sheet.classList.contains('is-dz-sheet-swipe-closing'))
                return;
            const touch = event.touches[0];
            const target = event.target;
            const closestHandle = target && typeof target.closest === 'function'
                ? target.closest(config.handleSelector)
                : null;
            const fromGrabber = Boolean(closestHandle && sheet.contains(closestHandle));
            const body = findScrollOwner(sheet, config);
            gesture = {
                startY: finiteNumber(touch.clientY, 0),
                lastY: finiteNumber(touch.clientY, 0),
                startAt: now(),
                body: body,
                startScrollTop: body ? Math.max(0, finiteNumber(body.scrollTop, 0)) : 0,
                fromGrabber: fromGrabber,
                interactive: isInteractiveTarget(target),
                keyboardActive: isKeyboardActive(sheet.ownerDocument || document),
                dragging: false,
                blocked: false
            };
        }

        function onTouchMove(event) {
            if (!gesture || !event.touches || event.touches.length !== 1)
                return;
            const touch = event.touches[0];
            const currentY = finiteNumber(touch.clientY, gesture.lastY);
            const deltaY = currentY - gesture.startY;
            gesture.lastY = currentY;

            if (!gesture.dragging) {
                if (gesture.blocked)
                    return;
                if (deltaY <= -START_THRESHOLD) {
                    gesture.blocked = true;
                    return;
                }
                if (!shouldStartDrag({
                    deltaY: deltaY,
                    scrollTop: gesture.startScrollTop,
                    fromGrabber: gesture.fromGrabber,
                    interactive: gesture.interactive,
                    keyboardActive: gesture.keyboardActive
                })) {
                    if (deltaY >= START_THRESHOLD &&
                        (gesture.interactive || gesture.keyboardActive ||
                            (!gesture.fromGrabber && gesture.startScrollTop > 1))) {
                        gesture.blocked = true;
                    }
                    return;
                }
                gesture.dragging = true;
                sheet.classList.remove('is-dz-sheet-swipe-returning');
                sheet.classList.add('is-dz-sheet-dragging');
            }

            const distance = Math.max(0, deltaY);
            if (event.cancelable)
                event.preventDefault();
            sheet.style.setProperty('--dz-sheet-drag-distance', `${distance}px`);
            sheet.style.transform = `translate3d(0, ${distance}px, 0)`;
        }

        function endGesture(event, cancelled) {
            if (!gesture)
                return;
            const activeGesture = gesture;
            gesture = null;
            if (!activeGesture.dragging)
                return;

            let endY = activeGesture.lastY;
            if (event && event.changedTouches && event.changedTouches.length)
                endY = finiteNumber(event.changedTouches[0].clientY, endY);
            const distance = Math.max(0, endY - activeGesture.startY);
            const elapsedMs = Math.max(1, now() - activeGesture.startAt);
            const dismiss = !cancelled && shouldDismiss({
                distance: distance,
                elapsedMs: elapsedMs,
                sheetHeight: sheet.offsetHeight
            });
            if (dismiss)
                finishClose(distance);
            else
                finishReturn();
        }

        sheet.addEventListener('touchstart', onTouchStart, { passive: true });
        sheet.addEventListener('touchmove', onTouchMove, { passive: false });
        sheet.addEventListener('touchend', function (event) { endGesture(event, false); }, { passive: true });
        sheet.addEventListener('touchcancel', function (event) { endGesture(event, true); }, { passive: true });
        return sheet;
    }

    function mount(rootNode) {
        if (typeof document === 'undefined')
            return 0;
        const root = rootNode && typeof rootNode.querySelectorAll === 'function'
            ? rootNode
            : document;
        let mounted = 0;

        SHEET_CONFIGS.forEach(function (config) {
            const overlays = [];
            if (root.matches && root.matches(config.overlaySelector))
                overlays.push(root);
            root.querySelectorAll(config.overlaySelector).forEach(function (overlay) {
                if (!overlays.includes(overlay))
                    overlays.push(overlay);
            });

            overlays.forEach(function (overlay) {
                const sheet = overlay.matches && overlay.matches(config.sheetSelector)
                    ? overlay
                    : overlay.querySelector(config.sheetSelector);
                if (!sheet)
                    return;
                bindSheet(sheet, overlay, config);
                mounted += 1;
            });
        });

        return mounted;
    }

    function startBrowserRuntime() {
        if (typeof document === 'undefined' || typeof MutationObserver === 'undefined')
            return;
        const start = function () {
            if (!document.body)
                return;
            mount(document);
            const observer = new MutationObserver(function (records) {
                const hasAddedElement = records.some(function (record) {
                    return Array.from(record.addedNodes || []).some(function (node) {
                        return node && node.nodeType === 1;
                    });
                });
                if (hasAddedElement)
                    mount(document);
            });
            observer.observe(document.body, { childList: true, subtree: true });
            document.documentElement.dataset.dzPlpSheetSwipe = BUILD;
        };
        if (document.readyState === 'loading')
            document.addEventListener('DOMContentLoaded', start, { once: true });
        else
            start();
    }

    startBrowserRuntime();

    return {
        BUILD: BUILD,
        SHEET_CONFIGS: SHEET_CONFIGS,
        shouldStartDrag: shouldStartDrag,
        shouldDismiss: shouldDismiss,
        isInteractiveTarget: isInteractiveTarget,
        isKeyboardActive: isKeyboardActive,
        findScrollOwner: findScrollOwner,
        bindSheet: bindSheet,
        mount: mount
    };
});
