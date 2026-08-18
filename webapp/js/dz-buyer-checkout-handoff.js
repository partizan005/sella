/* Stage P2.9A / P2.10D — buyer checkout and order handoff.
 *
 * Presentation only. Seller contact authority is exclusively P2.10A opaque
 * contact routing; this module must never resolve or expose raw seller IDs.
 */
(function () {
    'use strict';

    const BUILD = 'P2.9A.1';
    const PAYMENT_VALUE = 'ask_seller';
    let patched = false;

    function isMarketplacePage() {
        const path = String(window.location?.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function ensurePaymentExplanation(select) {
        if (!select) return;

        const current = select.querySelector(`option[value="${PAYMENT_VALUE}"]`);
        select.replaceChildren();
        const option = current || document.createElement('option');
        option.value = PAYMENT_VALUE;
        option.textContent = 'Согласовать с продавцом';
        option.selected = true;
        select.appendChild(option);
        select.value = PAYMENT_VALUE;
        select.dataset.dzSellerPaymentOnly = '1';
        select.setAttribute('aria-label', 'Оплата товара согласуется с продавцом');

        const label = document.querySelector('label[for="orderPayment"]');
        if (label) label.textContent = 'Оплата товара';

        const row = select.closest('.nv-payment-row, .order-field');
        if (row && !row.querySelector('[data-dz-payment-handoff-note]')) {
            const note = document.createElement('div');
            note.className = 'dz-buyer-payment-handoff-note';
            note.dataset.dzPaymentHandoffNote = '1';
            note.textContent = 'DZ не принимает оплату за товар. Способ оплаты согласуется напрямую с продавцом после подтверждения заказа.';
            row.appendChild(note);
        }
    }

    function patchCheckoutCopy() {
        document.querySelectorAll('.cart-total-label, .os-total-label').forEach(element => {
            if (String(element.textContent || '').trim() === 'К оплате') {
                element.textContent = 'Сумма заказа';
            }
        });
        ensurePaymentExplanation(document.getElementById('orderPayment'));
    }

    function pickupUnavailableForCart() {
        const cards = Array.from(document.querySelectorAll('#pickupShopsList .pickup-shop-card'));
        if (!cards.length) return true;
        return cards.some(card => card.classList.contains('unavailable'));
    }

    function preferAvailableDelivery() {
        if (!pickupUnavailableForCart()) return;
        if (typeof window.selectDeliveryMethod !== 'function') return;

        const deliveryTab = document.querySelector('.delivery-tab[data-method="ozon"]');
        if (!deliveryTab) return;

        window.selectDeliveryMethod('ozon');
        const note = document.querySelector('#ozonContent .delivery-note span');
        if (note && !note.dataset.dzAutoDeliveryCopy) {
            note.dataset.dzAutoDeliveryCopy = '1';
            note.textContent = 'Самовывоз доступен не для всех товаров в корзине, поэтому выбрана доставка. Пункт выдачи согласуется после оформления.';
        }
    }

    function patchOpenOrder() {
        const original = window.openOrder;
        if (typeof original !== 'function' || original.__dzP29aWrapped) return;

        const wrapped = function () {
            const result = original.apply(this, arguments);
            patchCheckoutCopy();
            window.queueMicrotask(() => {
                patchCheckoutCopy();
                preferAvailableDelivery();
            });
            return result;
        };
        wrapped.__dzP29aWrapped = true;
        wrapped.__dzP29aOriginal = original;
        window.openOrder = wrapped;
    }

    function apply() {
        if (!isMarketplacePage()) return;
        patchOpenOrder();
        patchCheckoutCopy();
        document.documentElement.dataset.dzBuyerCheckoutHandoff = BUILD;
        patched = Boolean(window.openOrder?.__dzP29aWrapped);
    }

    function boot() {
        apply();
        if (patched) return;
        [50, 150, 350, 700].forEach(delay => window.setTimeout(apply, delay));
    }

    if (document.readyState === 'complete') boot();
    else window.addEventListener('load', boot, { once: true });

    window.DZ_BUYER_CHECKOUT_HANDOFF = Object.freeze({
        build: BUILD,
        paymentValue: PAYMENT_VALUE,
        refresh: apply,
        preferAvailableDelivery
    });
})();
