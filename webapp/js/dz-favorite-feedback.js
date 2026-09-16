/* DZ UI-13 — Favorite Feedback Integrity.
 * Presentation feedback only. Favorite authority remains in marketplace-app.js/backend.
 */
(function () {
    'use strict';

    const pending = new Set();
    let installed = false;

    function emitSelection() {
        if (typeof window.hapticSelection === 'function') window.hapticSelection();
    }

    function emitError() {
        if (typeof window.hapticNotification === 'function') window.hapticNotification('error');
    }

    function install() {
        if (installed) return true;
        const originalToggle = window.toggleFavorite;
        const originalIsFavorite = window.isFavorite;
        if (typeof originalToggle !== 'function' || typeof originalIsFavorite !== 'function') return false;

        installed = true;
        window.toggleFavorite = async function dzToggleFavoriteWithFeedback(productId) {
            const id = String(productId || '').trim();
            if (!id || pending.has(id)) return;

            const before = Boolean(originalIsFavorite(id));
            pending.add(id);
            emitSelection();

            try {
                const result = await originalToggle.apply(this, arguments);
                const after = Boolean(originalIsFavorite(id));
                if (after === before) emitError();
                return result;
            }
            catch (error) {
                emitError();
                throw error;
            }
            finally {
                pending.delete(id);
            }
        };
        return true;
    }

    function installWhenMarketplaceReady() {
        if (install()) return;
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', install, { once: true });
            return;
        }
        queueMicrotask(install);
    }

    installWhenMarketplaceReady();
    window.DZ_FAVORITE_FEEDBACK = Object.freeze({ install });
})();
