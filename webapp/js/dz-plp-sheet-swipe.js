(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports)
        module.exports = api;
    if (root)
        root.DZ_PLP_SHEET_SWIPE = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
    'use strict';

    const BUILD = 'UI16D.0';
    const START_THRESHOLD = 8;
    const FAST_MIN_DISTANCE = 56;
    const FAST_VELOCITY = 0.6;
    const MAX_DISTANCE_THRESHOLD = 160;
    const DISTANCE_RATIO = 0.24;
    const RETURN_MS = 180;
    const CLOSE_MS = 180;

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

    function findOverlay(sheet) {
        if (!sheet || typeof sheet.closest !== 'function')
            return null;
        return sheet.closest('#dzPlpFilterOverlay, #dzPlpSortOverlay');
    }

    function closeCanonicalSheet(overlay) {
        if (typeof window === 'undefined' || !overlay)
            return false;
        if (overlay.id === 'dzPlpFilterOverlay' && typeof window.closePlpFilterSheet === 'function') {
            window.closePlpFilterSheet();
            return true;
        }
        if (overlay.id === 'dzPlpSortOverlay' && typeof window.closePlpSortSheet === 'function') {
            window.closePlpSortSheet();
            return true;
        }
        return false;
    }

    function resetVisualState(sheet) {
        if (!sheet)
            return;
        sheet.classList.remove('is-dragging', 'is-swipe-returning', 'is-swipe-closing');
        sheet.style.removeProperty('transform');
        sheet.style.removeProperty('--dz-sheet-drag-distance');
    }

    function bindSheet(sheet) {
        if (!sheet || sheet.dataset.dzSwipeBound === BUILD)
            return sheet;
        const overlay = findOverlay(sheet);
        if (!overlay)
            return sheet;
        sheet.dataset.dzSwipeBound = BUILD;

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
            sheet.classList.remove('is-dragging');
            sheet.classList.add('is-swipe-returning');
            sheet.style.transform = 'translate3d(0, 0, 0)';
            cleanupTimer = window.setTimeout(function () {
                resetVisualState(sheet);
                cleanupTimer = null;
            }, RETURN_MS + 40);
        }

        function finishClose(distance) {
            clearCleanupTimer();
            sheet.classList.remove('is-dragging', 'is-swipe-returning');
            sheet.classList.add('is-swipe-closing');
            const finalDistance = Math.max(
                Math.max(0, finiteNumber(distance, 0)),
                Math.max(1, finiteNumber(sheet.offsetHeight, 1)) + 24
            );
            sheet.style.transform = `translate3d(0, ${finalDistance}px, 0)`;
            cleanupTimer = window.setTimeout(function () {
                closeCanonicalSheet(overlay);
                resetVisualState(sheet);
                cleanupTimer = null;
            }, CLOSE_MS);
        }

        function onTouchStart(event) {
            if (!event.touches || event.touches.length !== 1 || sheet.classList.contains('is-swipe-closing'))
                return;
            const touch = event.touches[0];
            const body = sheet.querySelector('.dz-plp-sheet-body');
            const target = event.target;
            const fromGrabber = Boolean(
                target && typeof target.closest === 'function' &&
                target.closest('.dz-plp-sheet-handle, .dz-plp-sheet-header')
            );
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
                sheet.classList.remove('is-swipe-returning');
                sheet.classList.add('is-dragging');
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
            if (event && event.changedTouches && event.changedTouches.length) {
                endY = finiteNumber(event.changedTouches[0].clientY, endY);
            }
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
        const root = rootNode || document;
        const sheets = [];
        if (root.matches && root.matches('.dz-plp-sheet'))
            sheets.push(root);
        if (root.querySelectorAll)
            root.querySelectorAll('#dzPlpFilterOverlay .dz-plp-sheet, #dzPlpSortOverlay .dz-plp-sheet').forEach(function (sheet) {
                if (!sheets.includes(sheet)) sheets.push(sheet);
            });
        sheets.forEach(bindSheet);
        return sheets.length;
    }

    function startBrowserRuntime() {
        if (typeof document === 'undefined' || typeof MutationObserver === 'undefined')
            return;
        const start = function () {
            if (!document.body)
                return;
            mount(document);
            const observer = new MutationObserver(function (records) {
                records.forEach(function (record) {
                    record.addedNodes.forEach(function (node) {
                        if (node && node.nodeType === 1)
                            mount(node);
                    });
                });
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
        shouldStartDrag: shouldStartDrag,
        shouldDismiss: shouldDismiss,
        isInteractiveTarget: isInteractiveTarget,
        isKeyboardActive: isKeyboardActive,
        bindSheet: bindSheet,
        mount: mount
    };
});
