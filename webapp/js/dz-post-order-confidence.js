/* Stage P2.14 — Post-Order Confidence & Communication.
 * Presentation only. Verified /my-orders remains buyer order authority;
 * Telegram bot delivery remains the push-notification channel.
 */
(function () {
    'use strict';

    const BUILD = 'P2.14.0';
    const EVENT_SEPARATOR = '::status::';
    let patched = false;

    function isMarketplacePage() {
        const path = String(window.location && window.location.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function storageKey() {
        return window.NEVO_STORAGE && window.NEVO_STORAGE.KEYS
            ? String(window.NEVO_STORAGE.KEYS.seenNotifications || '')
            : '';
    }

    function notificationOrders() {
        try {
            return typeof window.getNotificationOrders === 'function'
                ? window.getNotificationOrders()
                : [];
        } catch (_) {
            return [];
        }
    }

    function baseOrderKey(order) {
        try {
            if (typeof window.getNotificationOrderKey === 'function') {
                return String(window.getNotificationOrderKey(order) || '');
            }
        } catch (_) {}
        return String(
            (order && (order.id || order.order_id || order.createdAt || order.created_at)) || ''
        );
    }

    function normalizedStatus(order) {
        const raw = String(order && (order.status || order.status_text) || '').trim();
        try {
            const normalize = window.NEVO_STORAGE && window.NEVO_STORAGE.normalizeOrderHistoryStatus;
            const normalized = typeof normalize === 'function' ? normalize(raw) : raw;
            return String(normalized || raw || 'unknown').trim().toLowerCase();
        } catch (_) {
            return raw.toLowerCase() || 'unknown';
        }
    }

    function eventKey(order) {
        const base = baseOrderKey(order);
        if (!base) return '';
        return base + EVENT_SEPARATOR + normalizedStatus(order);
    }

    function readSeen() {
        const key = storageKey();
        if (!key) return new Set();
        try {
            const raw = JSON.parse(localStorage.getItem(key) || '[]');
            return new Set(Array.isArray(raw) ? raw.map(String).filter(Boolean) : []);
        } catch (_) {
            return new Set();
        }
    }

    function writeSeen(values) {
        const key = storageKey();
        if (!key) return;
        try {
            localStorage.setItem(key, JSON.stringify(Array.from(values).slice(-200)));
        } catch (error) {
            console.warn('[post-order] seen-state write skipped', error);
        }
    }

    function migrateLegacySeenKeys() {
        const seen = readSeen();
        let changed = false;
        notificationOrders().forEach(function (order) {
            const base = baseOrderKey(order);
            const current = eventKey(order);
            if (base && current && seen.has(base) && !seen.has(current)) {
                seen.add(current);
                changed = true;
            }
        });
        if (changed) writeSeen(seen);
    }

    function updateEventBadge() {
        const badge = document.getElementById('notificationBadge');
        if (!badge) return;
        const seen = readSeen();
        const unread = notificationOrders().filter(function (order) {
            const key = eventKey(order);
            return key && !seen.has(key);
        }).length;
        badge.textContent = unread > 9 ? '9+' : String(unread);
        badge.hidden = unread === 0;
    }

    function markEventNotificationsSeen() {
        const seen = new Set();
        notificationOrders().forEach(function (order) {
            const key = eventKey(order);
            if (key) seen.add(key);
        });
        writeSeen(seen);
        updateEventBadge();
    }

    function notificationOverlayOpen() {
        const overlay = document.getElementById('notificationOverlay');
        return Boolean(
            overlay && (
                overlay.classList.contains('open') ||
                overlay.getAttribute('aria-hidden') === 'false'
            )
        );
    }

    function patchNotificationCardNavigation() {
        const original = window.createNotificationElement;
        if (typeof original !== 'function' || original.__dzP214Wrapped) return false;
        const wrapped = function (order) {
            const item = original.apply(this, arguments);
            if (item && typeof item.addEventListener === 'function') {
                item.addEventListener('click', function (event) {
                    event.preventDefault();
                    event.stopImmediatePropagation();
                    try {
                        if (typeof window.closeNotifications === 'function') window.closeNotifications();
                        if (typeof window.openOrders === 'function') {
                            Promise.resolve(window.openOrders()).catch(function (error) {
                                console.warn('[post-order] order navigation failed', error);
                            });
                        }
                    } catch (error) {
                        console.warn('[post-order] order navigation failed', error);
                    }
                }, true);
            }
            return item;
        };
        wrapped.__dzP214Wrapped = true;
        wrapped.__dzP214Original = original;
        window.createNotificationElement = wrapped;
        return true;
    }

    function patchNotificationOpen() {
        const original = window.openNotifications;
        if (typeof original !== 'function' || original.__dzP214Wrapped) return false;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            markEventNotificationsSeen();

            if (typeof window.loadOrdersFromSupabase === 'function') {
                Promise.resolve(window.loadOrdersFromSupabase())
                    .then(function () {
                        if (!notificationOverlayOpen()) {
                            updateEventBadge();
                            return;
                        }
                        if (typeof window.renderNotifications === 'function') {
                            window.renderNotifications();
                        }
                        markEventNotificationsSeen();
                    })
                    .catch(function (error) {
                        console.warn('[post-order] order refresh failed', error);
                    });
            }
            return result;
        };
        wrapped.__dzP214Wrapped = true;
        wrapped.__dzP214Original = original;
        window.openNotifications = wrapped;
        return true;
    }

    function apply() {
        if (!isMarketplacePage()) return true;
        if (!window.NEVO_STORAGE) return false;
        if (
            typeof window.getNotificationOrders !== 'function' ||
            typeof window.getNotificationOrderKey !== 'function' ||
            typeof window.openNotifications !== 'function' ||
            typeof window.createNotificationElement !== 'function'
        ) {
            return false;
        }

        migrateLegacySeenKeys();
        window.updateNotificationBadge = updateEventBadge;
        window.markCurrentNotificationsSeen = markEventNotificationsSeen;
        const cardReady = patchNotificationCardNavigation();
        const openReady = patchNotificationOpen();
        patched = Boolean(cardReady && openReady);
        updateEventBadge();
        document.documentElement.dataset.dzPostOrderConfidence = BUILD;
        return patched;
    }

    function boot() {
        if (apply()) return;
        [100, 300, 700, 1400].forEach(function (delay) {
            window.setTimeout(function () {
                if (!patched) apply();
            }, delay);
        });
    }

    if (document.readyState === 'complete') boot();
    else window.addEventListener('load', boot, { once: true });

    window.DZ_POST_ORDER_CONFIDENCE = Object.freeze({
        build: BUILD,
        refresh: apply,
        eventKey: eventKey,
        refreshBadge: updateEventBadge
    });
})();
