/* Stage P2.10A — opaque seller contact routing for buyer/order handoff. */
(function () {
    'use strict';

    const BUILD = 'P2.10A.0';
    let marketplacePatched = false;
    let superadminPatched = false;

    function pathIsMarketplace() {
        const path = String(window.location?.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function pathIsSuperadmin() {
        return String(window.location?.pathname || '').toLowerCase().endsWith('/superadmin.html');
    }

    async function openSellerContact(contactToken) {
        const token = String(contactToken || '').trim();
        if (!token) return;

        try {
            const initData = getTelegramInitData()
                || await waitForTelegramSession({ timeoutMs: 5000 });
            if (!initData) throw new Error('Telegram session unavailable');

            const { response, data, ok } = await apiJson('/seller-contact/resolve', {
                method: 'POST',
                json: {
                    init_data: initData,
                    contact_token: token
                }
            });
            if (!ok || !data?.contact_url) {
                throw new Error(data?.error || `HTTP ${response.status}`);
            }
            const app = window.NEVO_TELEGRAM?.webApp || window.Telegram?.WebApp || window.tg;
            if (!app?.openTelegramLink) throw new Error('Telegram link API unavailable');
            app.openTelegramLink(String(data.contact_url));
        } catch (error) {
            console.warn('[seller-identity] contact resolve failed:', error);
            if (typeof window.showToast === 'function') {
                window.showToast('Продавец сейчас недоступен');
            }
        }
    }

    function patchMarketplace() {
        if (!pathIsMarketplace()) return;

        const originalResolver = window.getOrderSellerTelegramId;
        if (typeof originalResolver === 'function' && !originalResolver.__dzP210aWrapped) {
            const wrappedResolver = function (subOrder) {
                const direct = String(subOrder?.seller_contact_token || '').trim();
                if (direct) return direct;
                const items = Array.isArray(subOrder?.items) ? subOrder.items : [];
                const item = items.find(candidate => candidate?.seller_contact_token);
                if (item) return String(item.seller_contact_token || '').trim();
                return String(originalResolver.call(this, subOrder) || '').trim();
            };
            wrappedResolver.__dzP210aWrapped = true;
            wrappedResolver.__dzP210aOriginal = originalResolver;
            window.getOrderSellerTelegramId = wrappedResolver;
        }

        const originalContact = window.contactSellerFromOrder;
        if (typeof originalContact === 'function' && !originalContact.__dzP210aWrapped) {
            const wrappedContact = function (contactToken) {
                return openSellerContact(contactToken);
            };
            wrappedContact.__dzP210aWrapped = true;
            wrappedContact.__dzP210aOriginal = originalContact;
            window.contactSellerFromOrder = wrappedContact;
        }

        const originalProduct = window.openProductDetail;
        if (typeof originalProduct === 'function' && !originalProduct.__dzP210aWrapped) {
            const wrappedProduct = function (product) {
                const result = originalProduct.apply(this, arguments);
                const button = document.getElementById('productContactBtn');
                const token = String(product?.seller_contact_token || '').trim();
                if (button) {
                    button.style.display = token ? 'flex' : 'none';
                    button.onclick = token ? () => openSellerContact(token) : null;
                }
                return result;
            };
            wrappedProduct.__dzP210aWrapped = true;
            wrappedProduct.__dzP210aOriginal = originalProduct;
            window.openProductDetail = wrappedProduct;
        }

        const originalSuccess = window.showOrderSuccess;
        if (typeof originalSuccess === 'function' && !originalSuccess.__dzP210aWrapped) {
            const wrappedSuccess = function (result, deliveryInfo) {
                const safeResult = result && typeof result === 'object'
                    ? {
                        ...result,
                        orders: Array.isArray(result.orders)
                            ? result.orders.map(order => ({
                                ...order,
                                telegram_id: order?.seller_contact_token || ''
                            }))
                            : result.orders
                    }
                    : result;
                return originalSuccess.call(this, safeResult, deliveryInfo);
            };
            wrappedSuccess.__dzP210aWrapped = true;
            wrappedSuccess.__dzP210aOriginal = originalSuccess;
            window.showOrderSuccess = wrappedSuccess;
        }

        marketplacePatched = Boolean(
            window.contactSellerFromOrder?.__dzP210aWrapped
            && window.openProductDetail?.__dzP210aWrapped
        );
        document.documentElement.dataset.dzSellerIdentityIntegrity = BUILD;
    }

    function relabelArchiveButtons() {
        document.querySelectorAll('button[onclick^="deleteSeller("]').forEach(button => {
            if (!button.dataset.dzArchiveCopy) {
                button.dataset.dzArchiveCopy = '1';
                button.innerHTML = button.innerHTML.replace('Удалить', 'Архивировать');
            }
        });
    }

    function patchSuperadmin() {
        if (!pathIsSuperadmin()) return;
        if (typeof window.deleteSeller === 'function' && !window.deleteSeller.__dzP210aWrapped) {
            const wrappedDelete = async function (telegramId, shopName) {
                const confirmed = await window.requestSuperadminConfirmation({
                    title: 'Архивировать магазин?',
                    message: 'Магазин будет скрыт из DZ. Товары, заказы и история продавца сохранятся.',
                    confirmLabel: 'Архивировать',
                    danger: true,
                    requiredText: shopName
                });
                if (!confirmed) return;

                const result = await window.callSellerAction('delete', telegramId);
                if (!result.ok) {
                    window.showToast('Ошибка: ' + (result.error || ''));
                    return;
                }
                window.showToast(`${shopName} архивирован`);
                await Promise.allSettled([
                    window.loadSellers?.(),
                    window.loadOverview?.(),
                    window.loadPending?.()
                ]);
            };
            wrappedDelete.__dzP210aWrapped = true;
            window.deleteSeller = wrappedDelete;
        }

        if (typeof window.renderSellers === 'function' && !window.renderSellers.__dzP210aWrapped) {
            const originalRender = window.renderSellers;
            const wrappedRender = function () {
                const result = originalRender.apply(this, arguments);
                relabelArchiveButtons();
                return result;
            };
            wrappedRender.__dzP210aWrapped = true;
            wrappedRender.__dzP210aOriginal = originalRender;
            window.renderSellers = wrappedRender;
        }

        relabelArchiveButtons();
        superadminPatched = Boolean(window.deleteSeller?.__dzP210aWrapped);
        document.documentElement.dataset.dzSellerIdentityIntegrity = BUILD;
    }

    function apply() {
        patchMarketplace();
        patchSuperadmin();
    }

    function boot() {
        apply();
        if ((pathIsMarketplace() && marketplacePatched) || (pathIsSuperadmin() && superadminPatched)) {
            return;
        }
        [50, 150, 350, 700, 1200].forEach(delay => window.setTimeout(apply, delay));
    }

    if (document.readyState === 'complete') boot();
    else window.addEventListener('load', boot, { once: true });

    window.DZ_SELLER_IDENTITY_INTEGRITY = Object.freeze({
        build: BUILD,
        openSellerContact,
        refresh: apply
    });
})();
