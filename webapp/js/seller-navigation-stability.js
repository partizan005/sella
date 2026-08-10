/* Stage 16.2E.4 — Seller navigation stability + internal storefront routing.
 * Owns only navigation safety. It does not own data, auth or rendering.
 */
(function () {
    'use strict';

    const BUILD = '16.2E.4';
    let installed = false;
    let lastTarget = '';
    let lastAt = 0;

    function visible(node) {
        if (!node || !node.isConnected) return false;
        if (node.hidden || node.style.display === 'none') return false;
        try { return getComputedStyle(node).display !== 'none'; } catch (_) { return true; }
    }

    function sellerHomeReady() {
        const root = document.getElementById('sellerWorkspacePage');
        if (!visible(root)) return false;
        if (String(root.dataset.sellerWorkspaceView || '') !== 'dashboard') return false;
        return visible(root.querySelector('.sn-seller-home'));
    }

    function normalizeTarget(type) {
        const value = String(type || '').toLowerCase();
        return value === 'admin' ? 'dashboard' : value;
    }

    function sellerRowTitle(row) {
        const strong = row && row.querySelector('.sn-row-copy strong');
        return String(strong && strong.textContent || '').trim();
    }

    function installInternalStorefrontRouting() {
        if (document.documentElement.dataset.nevoInternalStorefrontRouting === BUILD) return;
        document.documentElement.dataset.nevoInternalStorefrontRouting = BUILD;

        document.addEventListener('click', event => {
            const row = event.target && event.target.closest
                ? event.target.closest('#sellerWorkspacePage .sn-settings-row')
                : null;
            if (!row) return;

            const title = sellerRowTitle(row);
            if (title !== 'Открыть витрину') return;

            // The Telegram-native seller home originally used WebApp.openLink()
            // with the public Vercel URL. That leaves Telegram and opens a normal
            // browser. Reuse the existing marketplace internal `shop` route instead.
            event.preventDefault();
            event.stopPropagation();
            event.stopImmediatePropagation();

            if (typeof window.openSellerLink === 'function') {
                window.openSellerLink('shop');
            }
        }, true);
    }

    function install() {
        if (installed || typeof window.openSellerLink !== 'function') return false;
        const previous = window.openSellerLink;
        if (previous && previous.__nevoSellerNavigationStability === BUILD) {
            installInternalStorefrontRouting();
            installed = true;
            return true;
        }

        function stableOpenSellerLink(type) {
            const target = normalizeTarget(type);
            const now = Date.now();

            // Back-repair and legacy routing may emit dashboard while the
            // Telegram-native seller home is already fully visible. Never
            // re-enter the same dashboard: native openView() emits haptic and
            // writes the workspace-view attribute, which otherwise feeds back.
            if (target === 'dashboard' && sellerHomeReady()) return;

            // Collapse duplicate same-target transitions emitted in the same
            // WebKit frame / mutation batch. Human taps are far slower than this.
            if (target && target === lastTarget && now - lastAt < 220) return;
            lastTarget = target;
            lastAt = now;
            return previous.apply(this, arguments);
        }

        stableOpenSellerLink.__nevoSellerNavigationStability = BUILD;
        stableOpenSellerLink.__nevoPreviousOpenSellerLink = previous;
        window.openSellerLink = stableOpenSellerLink;
        installInternalStorefrontRouting();
        window.NEVO_SELLER_NAVIGATION_STABILITY = Object.freeze({ build: BUILD });
        installed = true;
        return true;
    }

    let tries = 0;
    const timer = window.setInterval(() => {
        tries += 1;
        if (install() || tries > 100) window.clearInterval(timer);
    }, 50);
})();
