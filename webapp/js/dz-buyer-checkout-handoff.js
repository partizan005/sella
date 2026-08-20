/* Stage P2.9A / P2.10D / P2.16C — buyer checkout and order handoff.
 *
 * Presentation only. Seller contact authority is exclusively P2.10A opaque
 * contact routing; this module must never resolve or expose raw seller IDs.
 * P2.16C refines Cart / Checkout presentation without adding data authority.
 */
(function () {
    'use strict';

    const BUILD = 'P2.9A.1';
    const CART_CHECKOUT_BUILD = 'P2.16C.0';
    const PAYMENT_VALUE = 'ask_seller';
    const LEGACY_TOTAL_COPY = 'Сумма заказа';
    let patched = false;

    function isMarketplacePage() {
        const path = String(window.location?.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function parseRubles(value) {
        const digits = String(value || '').replace(/[^0-9]/g, '');
        return Number(digits || 0);
    }

    function formatRubles(value) {
        return `${Math.max(0, Number(value) || 0).toLocaleString('ru-RU')} ₽`;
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
        select.classList.add('dz-payment-static-control');
        select.tabIndex = -1;
        select.setAttribute('aria-label', 'Оплата товара согласуется с продавцом');
        select.setAttribute('aria-readonly', 'true');

        const label = document.querySelector('label[for="orderPayment"]');
        if (label) label.textContent = 'Оплата товара';

        const row = select.closest('.nv-payment-row, .order-field');
        if (row) row.classList.add('dz-payment-static-row');
        if (row && !row.querySelector('[data-dz-payment-handoff-note]')) {
            const note = document.createElement('div');
            note.className = 'dz-buyer-payment-handoff-note';
            note.dataset.dzPaymentHandoffNote = '1';
            note.textContent = 'DZ не принимает оплату за товар. Способ оплаты согласуется напрямую с продавцом после подтверждения заказа.';
            row.appendChild(note);
        }
    }

    function ensureDeliveryChecks() {
        document.querySelectorAll('#orderPage .delivery-tab').forEach(tab => {
            tab.classList.add('dz-delivery-choice');
            if (tab.querySelector('[data-dz-delivery-check]')) return;
            const check = document.createElement('span');
            check.className = 'dz-delivery-check';
            check.dataset.dzDeliveryCheck = '1';
            check.textContent = '✓';
            check.setAttribute('aria-hidden', 'true');
            tab.appendChild(check);
        });
        const group = document.getElementById('deliveryTabs');
        if (group) group.classList.add('dz-delivery-choice-group');
    }

    function patchCartPresentation() {
        const page = document.getElementById('cartPage');
        if (!page) return;
        page.classList.add('dz-cart-refined');

        page.querySelectorAll('.cart-shop-saving').forEach(element => element.remove());

        const totalValue = document.getElementById('cartTotalPrice');
        const savingValue = document.getElementById('cartTotalSaving');
        const itemsValue = document.getElementById('cartSummaryItems');
        const shopsValue = document.getElementById('cartSummaryShops');
        const savingRow = document.getElementById('cartTotalSavingRow');
        const totalRow = totalValue?.closest('.nv-cart-total-row, .cart-total-row');
        const total = parseRubles(totalValue?.textContent);
        const saving = parseRubles(savingValue?.textContent);
        const merchandiseTotal = total + saving;

        if (itemsValue) {
            const row = itemsValue.closest('.nv-cart-summary-row');
            const label = row?.querySelector('span');
            if (label) label.textContent = 'Товары';
            itemsValue.textContent = formatRubles(merchandiseTotal);
            row?.classList.add('dz-cart-merchandise-row');
        }

        if (shopsValue) {
            const row = shopsValue.closest('.nv-cart-summary-row');
            if (row) {
                row.hidden = true;
                row.dataset.dzCartHiddenRow = '1';
            }
        }

        if (savingRow) {
            const label = savingRow.querySelector('span');
            if (label) label.textContent = 'Скидка';
            savingRow.hidden = saving <= 0;
        }
        if (savingValue) {
            savingValue.textContent = saving > 0 ? `−${formatRubles(saving)}` : formatRubles(0);
        }

        const totalLabel = page.querySelector('.cart-total-label');
        if (totalLabel) totalLabel.textContent = 'Итого';
        if (totalRow) totalRow.classList.add('dz-cart-final-total');

        const summary = document.getElementById('cartTotal');
        if (summary) {
            summary.classList.add('dz-cart-financial-summary');
            summary.setAttribute('aria-label', 'Сводка по корзине');
        }
    }

    function patchSubmitCopy() {
        const button = document.querySelector('#orderPage .order-submit');
        if (!button || button.classList.contains('is-loading')) return;
        const current = String(button.textContent || '').trim();
        if (button.disabled && current.includes('недоступен')) return;
        if (button.disabled && current.includes('Проверьте')) return;
        button.textContent = 'Отправить заказ';
    }

    function patchCheckoutCopy() {
        const page = document.getElementById('orderPage');
        if (page) page.classList.add('dz-checkout-refined');

        const cartTotalLabel = document.querySelector('#cartPage .cart-total-label');
        if (cartTotalLabel) cartTotalLabel.textContent = 'Итого';

        document.querySelectorAll('.os-total-label').forEach(element => {
            if (String(element.textContent || '').trim() === 'К оплате') {
                element.textContent = LEGACY_TOTAL_COPY;
            }
        });

        ensurePaymentExplanation(document.getElementById('orderPayment'));
        ensureDeliveryChecks();
        patchSubmitCopy();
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
        window.queueMicrotask(() => {
            patchCheckoutCopy();
            patchSubmitCopy();
        });
    }

    function wrapAfter(name, marker, after) {
        const original = window[name];
        if (typeof original !== 'function' || original[marker]) return false;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            after();
            window.queueMicrotask(after);
            return result;
        };
        wrapped[marker] = true;
        wrapped.__dzOriginal = original;
        window[name] = wrapped;
        return true;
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

    function patchPresentationFunctions() {
        wrapAfter('renderCart', '__dzP216cWrapped', patchCartPresentation);
        wrapAfter('openCart', '__dzP216cWrapped', patchCartPresentation);
        wrapAfter('selectDeliveryMethod', '__dzP216cWrapped', patchCheckoutCopy);
        wrapAfter('updateSubmitButtonState', '__dzP216cWrapped', patchSubmitCopy);
    }

    function apply() {
        if (!isMarketplacePage()) return;
        patchOpenOrder();
        patchPresentationFunctions();
        patchCartPresentation();
        patchCheckoutCopy();
        document.documentElement.dataset.dzBuyerCheckoutHandoff = BUILD;
        document.documentElement.dataset.dzCartCheckoutRefinement = CART_CHECKOUT_BUILD;
        patched = Boolean(
            window.openOrder?.__dzP29aWrapped &&
            window.renderCart?.__dzP216cWrapped &&
            window.openCart?.__dzP216cWrapped
        );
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
        cartCheckoutBuild: CART_CHECKOUT_BUILD,
        paymentValue: PAYMENT_VALUE,
        refresh: apply,
        patchCartPresentation,
        preferAvailableDelivery
    });
})();
