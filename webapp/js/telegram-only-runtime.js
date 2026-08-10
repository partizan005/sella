/* Stage 16.2F — Telegram-only browser boundary and single-owner seller BackButton. */
(function () {
    'use strict';

    const BUILD = '16.2F.0';
    const BOT_USERNAME = 'nevo_app_bot';
    const MINI_APP_SHORT_NAME = 'nevo';
    const ROOT_ID = 'sellerWorkspacePage';
    let gate = null;
    let bridgeInstalled = false;
    let backPatchDepth = 0;
    let backPatch = null;

    function telegramLaunch(startParam) {
        const base = `https://t.me/${BOT_USERNAME}/${MINI_APP_SHORT_NAME}`;
        const value = String(startParam || '').trim();
        return value ? `${base}?startapp=${encodeURIComponent(value)}` : base;
    }

    function currentInitData() {
        try {
            return typeof window.getTelegramInitData === 'function'
                ? String(window.getTelegramInitData() || '')
                : String(window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.initData || '');
        } catch (_) {
            return '';
        }
    }

    function sellerRoot() {
        return document.getElementById(ROOT_ID);
    }

    function sellerVisible() {
        const root = sellerRoot();
        if (!root || root.style.display === 'none') return false;
        try { return getComputedStyle(root).display !== 'none'; } catch (_) { return true; }
    }

    function addGateStyles() {
        if (document.getElementById('nevoTelegramOnlyStyles')) return;
        const style = document.createElement('style');
        style.id = 'nevoTelegramOnlyStyles';
        style.textContent = `
            #nevoTelegramOnlyGate{position:fixed;inset:0;z-index:2147483646;display:flex;align-items:center;justify-content:center;padding:24px;background:#f2f2f7;color:#111;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text",Arial,sans-serif;text-align:center}
            #nevoTelegramOnlyGate .nto-card{width:min(100%,420px);display:flex;flex-direction:column;align-items:center;gap:12px}
            #nevoTelegramOnlyGate .nto-icon{width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:#007aff;color:#fff;font-size:31px;font-weight:700}
            #nevoTelegramOnlyGate .nto-icon.is-checking{animation:nto-pulse 1.05s ease-in-out infinite alternate}
            #nevoTelegramOnlyGate h1{margin:8px 0 0;font-size:24px;line-height:1.16;letter-spacing:-.02em}
            #nevoTelegramOnlyGate p{margin:0;color:#8e8e93;font-size:16px;line-height:1.4;max-width:330px}
            #nevoTelegramOnlyGate button{width:100%;min-height:50px;margin-top:10px;border:0;border-radius:12px;background:#007aff;color:#fff;font:600 17px/1.2 -apple-system,BlinkMacSystemFont,"SF Pro Text",Arial,sans-serif}
            @keyframes nto-pulse{from{opacity:.55;transform:scale(.96)}to{opacity:1;transform:scale(1)}}
            @media(prefers-reduced-motion:reduce){#nevoTelegramOnlyGate .nto-icon.is-checking{animation:none}}
            @media(prefers-color-scheme:dark){#nevoTelegramOnlyGate{background:#000;color:#fff}#nevoTelegramOnlyGate p{color:#8e8e93}}
        `;
        document.head.appendChild(style);
    }

    function removeGate() {
        if (gate && gate.parentNode) gate.parentNode.removeChild(gate);
        gate = null;
        document.documentElement.classList.remove('nevo-telegram-only-blocked');
    }

    function showGate(mode) {
        if (currentInitData()) { removeGate(); return; }
        const checking = mode === 'checking';
        addGateStyles();
        document.documentElement.classList.add('nevo-telegram-only-blocked');
        if (!gate || !gate.isConnected) {
            gate = document.createElement('div');
            gate.id = 'nevoTelegramOnlyGate';
            gate.setAttribute('role', 'dialog');
            gate.setAttribute('aria-modal', 'true');
            const card = document.createElement('div');
            card.className = 'nto-card';
            const icon = document.createElement('div');
            icon.className = 'nto-icon';
            icon.dataset.ntoIcon = '1';
            icon.textContent = 'N';
            const title = document.createElement('h1');
            title.dataset.ntoTitle = '1';
            const text = document.createElement('p');
            text.dataset.ntoText = '1';
            const button = document.createElement('button');
            button.type = 'button';
            button.dataset.ntoOpen = '1';
            button.addEventListener('click', () => { window.location.href = telegramLaunch(''); });
            card.append(icon, title, text, button);
            gate.appendChild(card);
            (document.body || document.documentElement).appendChild(gate);
        }
        const icon = gate.querySelector('[data-nto-icon]');
        const title = gate.querySelector('[data-nto-title]');
        const text = gate.querySelector('[data-nto-text]');
        const button = gate.querySelector('[data-nto-open]');
        if (icon) icon.classList.toggle('is-checking', checking);
        if (title) title.textContent = checking ? 'Проверяем Telegram…' : 'NEVO работает только в Telegram';
        if (text) text.textContent = checking
            ? 'Подтверждаем безопасный запуск мини-приложения.'
            : 'Откройте мини-приложение через Telegram. Каталог и оформление заказов во внешнем браузере недоступны.';
        if (button) {
            button.hidden = checking;
            button.textContent = 'Открыть в Telegram';
        }
    }

    async function verifyTelegramContainer() {
        if (currentInitData()) { removeGate(); return true; }
        showGate('checking');
        let initData = '';
        try {
            if (typeof window.waitForTelegramSession === 'function') {
                initData = await window.waitForTelegramSession({ timeoutMs: 4500, intervalMs: 60 });
            }
        } catch (_) {}
        if (initData || currentInitData()) {
            removeGate();
            return true;
        }
        showGate('blocked');
        return false;
    }

    function openTelegram(startParam) {
        const url = telegramLaunch(startParam);
        try {
            const app = window.Telegram && window.Telegram.WebApp;
            if (app && typeof app.openTelegramLink === 'function') {
                app.openTelegramLink(url);
                return;
            }
        } catch (_) {}
        window.location.href = url;
    }

    function sellerSlug() {
        const seller = window._currentSellerProfile || null;
        return seller && seller.slug ? String(seller.slug).trim().toLowerCase() : '';
    }

    async function shareSellerTelegramLink() {
        const slug = sellerSlug();
        if (!slug) return;
        const url = telegramLaunch(`shop_${slug}`);
        const seller = window._currentSellerProfile || {};
        const title = String(seller.shop_name || 'Магазин NEVO');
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
            openTelegram(`shop_${slug}`);
        }
    }

    function installSellerExternalLinkGuard() {
        document.addEventListener('click', event => {
            const button = event.target && event.target.closest ? event.target.closest('button') : null;
            if (!button || !button.closest || !button.closest('#' + ROOT_ID)) return;
            const label = String(button.textContent || '').replace(/\s+/g, ' ').trim();
            if (label === 'Открыть витрину') {
                const slug = sellerSlug();
                if (!slug) return;
                event.preventDefault();
                event.stopImmediatePropagation();
                openTelegram(`shop_${slug}`);
            } else if (label === 'Поделиться магазином') {
                event.preventDefault();
                event.stopImmediatePropagation();
                void shareSellerTelegramLink();
            }
        }, true);
    }

    function telegramBackButton() {
        try {
            return window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.BackButton
                ? window.Telegram.WebApp.BackButton
                : null;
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
        try {
            if (typeof original.onClick === 'function') back.onClick = function () { return back; };
            if (typeof original.offClick === 'function') back.offClick = function () { return back; };
            if (typeof original.show === 'function') back.show = function () { return back; };
            if (typeof original.hide === 'function') back.hide = function () { return back; };
            backPatch = original;
        } catch (_) {
            backPatch = null;
        }
    }

    function endBackSuppression() {
        backPatchDepth = Math.max(0, backPatchDepth - 1);
        if (backPatchDepth !== 0 || !backPatch) return;
        const { back, onClick, offClick, show, hide } = backPatch;
        try {
            back.onClick = onClick;
            back.offClick = offClick;
            back.show = show;
            back.hide = hide;
        } catch (_) {}
        backPatch = null;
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

    function syncMarketplaceBackButton() {
        if (!sellerVisible()) return;
        try {
            if (typeof window.updateTelegramBackButton === 'function') {
                window.updateTelegramBackButton(ROOT_ID);
                return;
            }
            const back = telegramBackButton();
            if (!back || typeof window.goBack !== 'function') return;
            if (typeof back.offClick === 'function') back.offClick(window.goBack);
            if (typeof back.onClick === 'function') back.onClick(window.goBack);
            if (typeof back.show === 'function') back.show();
        } catch (_) {}
    }

    function installSellerBackBridge() {
        if (bridgeInstalled) return true;
        if (!window.NEVO_SELLER_WORKSPACE || typeof window.NEVO_SELLER_WORKSPACE.open !== 'function') return false;
        if (typeof window.openSellerWorkspace !== 'function' || typeof window.goBack !== 'function') return false;

        const baseApi = window.NEVO_SELLER_WORKSPACE;
        const baseOpen = baseApi.open.bind(baseApi);
        const baseOpenSellerWorkspace = window.openSellerWorkspace;
        const marketplaceGoBack = window.goBack;

        window.openSellerWorkspace = function () {
            const args = arguments;
            const result = withoutSellerBackBindings(() => baseOpenSellerWorkspace.apply(this, args));
            Promise.resolve(result).finally(() => window.queueMicrotask(syncMarketplaceBackButton));
            return result;
        };

        const replacement = {};
        Object.keys(baseApi).forEach(key => { replacement[key] = baseApi[key]; });
        replacement.open = function (view) {
            const result = withoutSellerBackBindings(() => baseOpen(view));
            Promise.resolve(result).finally(() => window.queueMicrotask(syncMarketplaceBackButton));
            return result;
        };
        window.NEVO_SELLER_WORKSPACE = Object.freeze(replacement);

        window.goBack = function () {
            if (sellerVisible()) {
                const root = sellerRoot();
                const view = String(root && root.dataset.sellerWorkspaceView || 'dashboard');
                if (view !== 'dashboard') {
                    if (typeof window.openSellerLink === 'function') {
                        window.openSellerLink('dashboard');
                        window.queueMicrotask(syncMarketplaceBackButton);
                    }
                    return;
                }
            }
            return marketplaceGoBack.apply(this, arguments);
        };

        bridgeInstalled = true;
        window.NEVO_SELLER_BACK_OWNER = Object.freeze({ build: BUILD, owner: 'marketplace-goBack' });
        window.queueMicrotask(syncMarketplaceBackButton);
        return true;
    }

    function install() {
        showGate('checking');
        installSellerExternalLinkGuard();
        void verifyTelegramContainer();

        let tries = 0;
        const timer = window.setInterval(() => {
            tries += 1;
            if (installSellerBackBridge() || tries > 120) window.clearInterval(timer);
        }, 100);

        const recovery = window.setInterval(() => {
            if (currentInitData()) {
                removeGate();
                window.clearInterval(recovery);
            }
        }, 1000);
        window.setTimeout(() => window.clearInterval(recovery), 30000);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', install, { once: true });
    } else {
        install();
    }
})();
