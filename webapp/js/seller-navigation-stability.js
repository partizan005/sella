/* Stage 16.2E.3 — Seller navigation stability.
 * Owns only re-entry suppression. It does not own data, auth or rendering.
 */
(function () {
    'use strict';

    const BUILD = '16.2E.3';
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

    function install() {
        if (installed || typeof window.openSellerLink !== 'function') return false;
        const previous = window.openSellerLink;
        if (previous && previous.__nevoSellerNavigationStability === BUILD) {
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
