/* Stage 16.2F — Seller navigation safety, single-owner BackButton and internal storefront routing.
 * Routing/presentation only. It never owns seller data, auth or backend logic.
 */
(function () {
    'use strict';

    const BUILD = '16.2F.0';
    const ROOT_ID = 'sellerWorkspacePage';
    const BOT_USERNAME = 'nevo_app_bot';
    const MINI_APP_SHORT_NAME = 'nevo';

    let linkWrapperInstalled = false;
    let internalStorefrontInstalled = false;
    let backOwnerInstalled = false;
    let lastTarget = '';
    let lastAt = 0;
    let backPatchDepth = 0;
    let backPatch = null;
    let ownedBackHandler = null;
    let marketplaceGoBack = null;

    function visible(node) {
        if (!node || !node.isConnected) return false;
        if (node.hidden || node.style.display === 'none') return false;
        try { return getComputedStyle(node).display !== 'none'; } catch (_) { return true; }
    }

    function sellerRoot() {
        return document.getElementById(ROOT_ID);
    }

    function sellerVisible() {
        return visible(sellerRoot());
    }

    function sellerHomeReady() {
        const root = sellerRoot();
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

    function telegramLaunch(startParam) {
        const base = `https://t.me/${BOT_USERNAME}/${MINI_APP_SHORT_NAME}`;
        const value = String(startParam || '').trim();
        return value ? `${base}?startapp=${encodeURIComponent(value)}` : base;
    }

    function sellerSlug() {
        const seller = window._currentSellerProfile || null;
        return seller && seller.slug ? String(seller.slug).trim().toLowerCase() : '';
    }

    async function shareSellerTelegramLink() {
        const slug = sellerSlug();
        if (!slug) return;
        const seller = window._currentSellerProfile || {};
        const title = String(seller.shop_name || 'Магазин NEVO');
        const url = telegramLaunch(`shop_${slug}`);
        try {
            if (navigator.share) {
                await navigator.share({ title, text: title, url });
                return;
            }
        } catch (error) {
            if (error && error.name === 'AbortError') return;
        }
        try {
            await navigator.clipboard.writeText(url);
            if (typeof window.showToast === 'function') window.showToast('Telegram-ссылка скопирована');
        } catch (_) {
            try {
                const app = window.Telegram && window.Telegram.WebApp;
                if (app && typeof app.openTelegramLink === 'function') app.openTelegramLink(url);
            } catch (_) {}
        }
    }

    function installInternalStorefrontRouting() {
        if (internalStorefrontInstalled) return;
        internalStorefrontInstalled = true;
        document.documentElement.dataset.nevoInternalStorefrontRouting = BUILD;

        document.addEventListener('click', event => {
            const row = event.target && event.target.closest
                ? event.target.closest('#sellerWorkspacePage .sn-settings-row')
                : null;
            if (!row) return;

            const title = sellerRowTitle(row);
            if (title !== 'Открыть витрину' && title !== 'Поделиться магазином') return;

            event.preventDefault();
            event.stopPropagation();
            event.stopImmediatePropagation();

            if (title === 'Открыть витрину') {
                // Stay inside the current Telegram Mini App. The legacy native
                // handler used WebApp.openLink(public Vercel URL), which opened a browser.
                if (typeof window.openSellerLink === 'function') {
                    window.openSellerLink('shop');
                }
                return;
            }

            void shareSellerTelegramLink();
        }, true);
    }

    function telegramBackButton() {
        try {
            const app = window.Telegram && window.Telegram.WebApp;
            return app && app.BackButton ? app.BackButton : null;
        } catch (_) {
            return null;
        }
    }

    function beginBackSuppression() {
        backPatchDepth += 1;
        if (backPatchDepth !== 1) return;
        const back = telegramBackButton();
        if (!back) return;

        const original = {
            back,
            onClick: back.onClick,
            offClick: back.offClick,
            show: back.show,
            hide: back.hide
        };
        const noop = function () { return back; };
        try {
            if (typeof original.onClick === 'function') back.onClick = noop;
            if (typeof original.offClick === 'function') back.offClick = noop;
            if (typeof original.show === 'function') back.show = noop;
            if (typeof original.hide === 'function') back.hide = noop;
            backPatch = original;
        } catch (_) {
            try {
                back.onClick = original.onClick;
                back.offClick = original.offClick;
                back.show = original.show;
                back.hide = original.hide;
            } catch (_) {}
            backPatch = null;
        }
    }

    function endBackSuppression() {
        backPatchDepth = Math.max(0, backPatchDepth - 1);
        if (backPatchDepth !== 0 || !backPatch) return;
        const original = backPatch;
        backPatch = null;
        try {
            original.back.onClick = original.onClick;
            original.back.offClick = original.offClick;
            original.back.show = original.show;
            original.back.hide = original.hide;
        } catch (_) {}
    }

    function withoutSellerBackBindings(callback) {
        beginBackSuppression();
        let result;
        try {
            result = callback();
        } catch (error) {
            endBackSuppression();
            throw error;
        }
        if (result && typeof result.then === 'function') {
            return Promise.resolve(result).finally(endBackSuppression);
        }
        endBackSuppression();
        return result;
    }

    function removeOwnedBackBinding() {
        const back = telegramBackButton();
        if (!back || !ownedBackHandler || typeof back.offClick !== 'function') return;
        try { back.offClick(ownedBackHandler); } catch (_) {}
    }

    function ensureOwnedBackHandler() {
        if (ownedBackHandler) return ownedBackHandler;
        ownedBackHandler = function () {
            if (!sellerVisible()) return;
            const root = sellerRoot();
            const view = String(root && root.dataset.sellerWorkspaceView || 'dashboard');

            if (view !== 'dashboard') {
                if (typeof window.openSellerLink === 'function') {
                    window.openSellerLink('dashboard');
                    window.setTimeout(bindOwnedBackButton, 0);
                }
                return;
            }

            // Seller home -> Profile. Remove our callback before the normal
            // marketplace navigation restores its own BackButton state.
            removeOwnedBackBinding();
            if (typeof marketplaceGoBack === 'function') marketplaceGoBack();
        };
        return ownedBackHandler;
    }

    function bindOwnedBackButton() {
        if (!sellerVisible() || backPatchDepth > 0) return;
        const back = telegramBackButton();
        if (!back || typeof back.onClick !== 'function') return;
        const handler = ensureOwnedBackHandler();
        try {
            if (typeof back.offClick === 'function') {
                back.offClick(handler);
                if (typeof marketplaceGoBack === 'function') back.offClick(marketplaceGoBack);
            }
            if (typeof back.show === 'function') back.show();
            back.onClick(handler);
        } catch (_) {}
    }

    function installOpenSellerLinkWrapper() {
        if (linkWrapperInstalled || typeof window.openSellerLink !== 'function') return false;
        const previous = window.openSellerLink;
        if (previous && previous.__nevoSellerNavigationStability === BUILD) {
            linkWrapperInstalled = true;
            return true;
        }

        function stableOpenSellerLink(type) {
            const target = normalizeTarget(type);
            const now = Date.now();

            // Never re-enter a dashboard that is already fully rendered.
            if (target === 'dashboard' && sellerHomeReady()) return;

            // Collapse same-target callbacks from one WebKit mutation/frame batch.
            if (target && target === lastTarget && now - lastAt < 220) return;
            lastTarget = target;
            lastAt = now;
            return previous.apply(this, arguments);
        }

        stableOpenSellerLink.__nevoSellerNavigationStability = BUILD;
        stableOpenSellerLink.__nevoPreviousOpenSellerLink = previous;
        window.openSellerLink = stableOpenSellerLink;
        linkWrapperInstalled = true;
        return true;
    }

    function installBackOwner() {
        if (backOwnerInstalled) return true;
        const baseApi = window.NEVO_SELLER_WORKSPACE;
        if (!baseApi || typeof baseApi.open !== 'function') return false;
        if (typeof window.openSellerWorkspace !== 'function' || typeof window.goBack !== 'function') return false;

        marketplaceGoBack = window.goBack;
        const baseOpen = baseApi.open.bind(baseApi);
        const baseOpenSellerWorkspace = window.openSellerWorkspace;

        function ownedOpenSellerWorkspace() {
            const args = arguments;
            const context = this;
            const result = withoutSellerBackBindings(() => baseOpenSellerWorkspace.apply(context, args));
            Promise.resolve(result).finally(() => window.setTimeout(bindOwnedBackButton, 0));
            return result;
        }
        ownedOpenSellerWorkspace.__nevoSellerBackOwner = BUILD;
        window.openSellerWorkspace = ownedOpenSellerWorkspace;

        const replacement = {};
        Object.keys(baseApi).forEach(key => { replacement[key] = baseApi[key]; });
        replacement.open = function (view) {
            const result = withoutSellerBackBindings(() => baseOpen(view));
            Promise.resolve(result).finally(() => window.setTimeout(bindOwnedBackButton, 0));
            return result;
        };
        window.NEVO_SELLER_WORKSPACE = Object.freeze(replacement);

        backOwnerInstalled = true;
        window.NEVO_SELLER_BACK_OWNER = Object.freeze({
            build: BUILD,
            owner: 'seller-navigation-stability'
        });
        window.setTimeout(bindOwnedBackButton, 0);
        return true;
    }

    function install() {
        installInternalStorefrontRouting();
        let tries = 0;
        const timer = window.setInterval(() => {
            tries += 1;
            const linksReady = installOpenSellerLinkWrapper();
            const backReady = installBackOwner();
            if ((linksReady && backReady) || tries > 160) window.clearInterval(timer);
        }, 50);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', install, { once: true });
    } else {
        install();
    }
})();
