/* NEVO shared public configuration. Never put secret keys in browser files. */
(function () {
    'use strict';
    const config = Object.freeze({
        API_URL: 'https://nevo-api.twc1.net',
        SUPABASE_URL: 'https://afuqlhopqxuxiyrmckwo.supabase.co',
        SUPABASE_KEY: 'sb_publishable_l0eJswsN_g_DJb5vWelysw_EA55hkpd'
    });
    window.NEVO_CONFIG = config;
    window.API_URL = config.API_URL;
    window.SUPABASE_URL = config.SUPABASE_URL;
    window.SUPABASE_KEY = config.SUPABASE_KEY;
})();

/* Stage 16.2F.1 — keep Seller-only body observers asleep outside Seller Workspace.
 * The native seller and seller polish runtimes historically observed document.body
 * with subtree:true for variant/editor work. On iOS WebKit that means every buyer
 * DOM mutation wakes Seller code. Keep those exact observers lifecycle-scoped and
 * frame-coalesced without changing any other MutationObserver in NEVO.
 */
(function () {
    'use strict';

    const NativeMutationObserver = window.MutationObserver;
    if (typeof NativeMutationObserver !== 'function' || window.NEVO_SELLER_OBSERVER_GUARD) return;

    const BUILD = '16.2F.1';

    function sellerRoot() {
        return document.getElementById('sellerWorkspacePage');
    }

    function sellerVisible() {
        const root = sellerRoot();
        if (!root || !root.isConnected || root.hidden || root.style.display === 'none') return false;
        try { return getComputedStyle(root).display !== 'none'; }
        catch (_) { return true; }
    }

    function isManagedSellerBodyObserver(callback, target, options) {
        if (!target || target !== document.body || !options || options.childList !== true || options.subtree !== true) {
            return false;
        }
        let source = '';
        try { source = Function.prototype.toString.call(callback); } catch (_) {}
        return String(callback && callback.name || '') === 'sortVariantRows'
            || (source.includes('swp-editor-sheet') && source.includes('mountEditorEnhancement'));
    }

    window.MutationObserver = function NevoSellerLifecycleMutationObserver(callback) {
        let managed = false;
        let bodyTarget = null;
        let bodyOptions = null;
        let bodyConnected = false;
        let lifecycleObserver = null;
        let framePending = false;
        let queuedRecords = [];
        let queuedObserver = null;

        const dispatch = function (records, currentObserver) {
            if (!managed) {
                callback(records, currentObserver);
                return;
            }
            queuedRecords = records;
            queuedObserver = currentObserver;
            if (framePending) return;
            framePending = true;
            const schedule = typeof window.requestAnimationFrame === 'function'
                ? window.requestAnimationFrame.bind(window)
                : function (fn) { return window.setTimeout(fn, 16); };
            schedule(function () {
                framePending = false;
                const recordsToSend = queuedRecords;
                const observerToSend = queuedObserver || observer;
                queuedRecords = [];
                queuedObserver = null;
                callback(recordsToSend, observerToSend);
            });
        };

        const observer = new NativeMutationObserver(dispatch);
        const nativeObserve = observer.observe.bind(observer);
        const nativeDisconnect = observer.disconnect.bind(observer);
        const nativeTakeRecords = observer.takeRecords.bind(observer);

        function syncBodyObserver() {
            if (!managed || !bodyTarget || !bodyOptions) return;
            if (sellerVisible()) {
                if (!bodyConnected) {
                    nativeObserve(bodyTarget, bodyOptions);
                    bodyConnected = true;
                }
                return;
            }
            if (bodyConnected) {
                nativeDisconnect();
                bodyConnected = false;
            }
        }

        observer.observe = function (target, options) {
            if (!isManagedSellerBodyObserver(callback, target, options)) {
                return nativeObserve(target, options);
            }

            managed = true;
            bodyTarget = target;
            bodyOptions = Object.assign({}, options);

            const root = sellerRoot();
            if (root && !lifecycleObserver) {
                lifecycleObserver = new NativeMutationObserver(syncBodyObserver);
                lifecycleObserver.observe(root, {
                    attributes: true,
                    attributeFilter: ['style', 'class']
                });
            }
            syncBodyObserver();
        };

        observer.disconnect = function () {
            nativeDisconnect();
            bodyConnected = false;
            queuedRecords = [];
            queuedObserver = null;
            if (lifecycleObserver) {
                lifecycleObserver.disconnect();
                lifecycleObserver = null;
            }
        };

        observer.takeRecords = function () {
            return nativeTakeRecords();
        };

        return observer;
    };
    window.MutationObserver.prototype = NativeMutationObserver.prototype;

    window.NEVO_SELLER_OBSERVER_GUARD = Object.freeze({
        build: BUILD,
        mode: 'seller-visible-only'
    });
})();
