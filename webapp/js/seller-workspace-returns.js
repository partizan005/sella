/* DZ LAUNCH-2 — seller Returns tab owner. */
(function (root, factory) {
    'use strict';
    const api = factory(root);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.DZ_SELLER_RETURNS = Object.freeze(api);
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const LABELS = Object.freeze({
        requested: 'Ожидает решения', approved: 'Одобрено', rejected: 'Отклонено',
        return_in_transit: 'Покупатель передал товар', received: 'Товар получен',
        exchange_preparing: 'Обмен готовится', exchange_in_transit: 'Обмен отправлен',
        completed: 'Завершено', cancelled: 'Отменено'
    });
    const ACTION_LABELS = Object.freeze({
        approve: 'Одобрить', reject: 'Отклонить', mark_received: 'Товар получен',
        mark_refunded: 'Деньги возвращены', mark_exchange_preparing: 'Готовлю обмен',
        mark_exchange_handed_over: 'Обмен отправлен'
    });

    function statusLabel(request) {
        return LABELS[String(request && request.status || '').toLowerCase()] || 'Статус уточняется';
    }

    function actionsFor(request) {
        const status = String(request && request.status || '').toLowerCase();
        const type = String(request && request.request_type || '').toLowerCase();
        const refund = String(request && request.refund_status || '').toLowerCase();
        if (status === 'requested') return ['approve', 'reject'];
        if (status === 'return_in_transit') return ['mark_received'];
        if (status === 'received' && type === 'return' && ['pending', 'disputed'].includes(refund)) return ['mark_refunded'];
        if (status === 'received' && type === 'exchange') return ['mark_exchange_preparing'];
        if (status === 'exchange_preparing') return ['mark_exchange_handed_over'];
        return [];
    }

    function restockOptionsFor(item) {
        if (item && item.source_variant_exists === false) return ['non_sellable'];
        return ['restock', 'non_sellable'];
    }

    function clean(value, max) {
        return String(value == null ? '' : value).replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max || 500);
    }

    function element(tag, className, text) {
        const node = root.document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function contactBuyer(request) {
        const target = clean(request && request.buyer_telegram_id, 64);
        const tg = root && root.Telegram && root.Telegram.WebApp;
        if (!target) return;
        const url = 'https://t.me/dz_app_bot?start=seller_contact_' + encodeURIComponent(target);
        if (tg && typeof tg.openTelegramLink === 'function') tg.openTelegramLink(url);
        else if (root && root.location) root.location.href = url;
    }

    async function applyAction(request, action, context, button, disposition) {
        if (button) button.disabled = true;
        let note = null;
        if (action === 'reject' && root && typeof root.prompt === 'function') {
            note = root.prompt('Причина отклонения', '') || null;
        }
        try {
            await context.post('/seller-returns/action', {
                return_request_id: String(request.id || ''),
                action,
                restock_disposition: disposition || null,
                note
            }, 15000);
            await render(context.target, context);
            if (typeof root.hapticNotification === 'function') root.hapticNotification('success');
        } catch (error) {
            if (typeof root.showToast === 'function') root.showToast(error.message || 'Не удалось изменить заявку');
        } finally {
            if (button) button.disabled = false;
        }
    }

    function card(request, context) {
        const article = element('article', 'seller-workspace-card seller-order-card');
        const head = element('div', 'seller-order-head');
        head.appendChild(element('strong', '', (request.request_type === 'exchange' ? 'Обмен · #' : 'Возврат · #') + clean(request.order_id, 50)));
        head.appendChild(element('span', '', statusLabel(request)));
        article.appendChild(head);
        const item = Array.isArray(request.items) ? request.items[0] || {} : {};
        article.appendChild(element('div', 'seller-order-meta', clean(item.product_name, 120) || 'Товар'));
        const source = [item.source_size, item.source_color].filter(Boolean).join(' · ');
        const target = [item.exchange_size, item.exchange_color].filter(Boolean).join(' · ');
        article.appendChild(element('div', 'seller-order-items', `${source || 'Без варианта'} × ${Math.max(1, Number(item.quantity || 1))}${target ? ' → ' + target : ''}`));
        article.appendChild(element('p', 'seller-order-ozon-hint', clean(request.reason_text || request.reason_code, 1000)));
        if (request.request_type === 'exchange') {
            const reserved = Boolean(
                item.exchange_reserved_at &&
                !item.exchange_released_at
            );
            const availability = reserved
                ? 'Вариант зарезервирован для этого обмена'
                : (Number(item.target_stock || 0) > 0
                    ? `Целевой остаток сейчас: ${Number(item.target_stock)}`
                    : 'Целевой вариант сейчас недоступен');
            article.appendChild(element('div', 'seller-order-meta', availability));
        }
        if (String(request.status || '').toLowerCase() === 'return_in_transit' && item.source_variant_exists === false) {
            article.appendChild(element(
                'div',
                'seller-order-meta',
                `${source || 'Этот вариант'} больше не продаётся — автоматически вернуть в остаток нельзя.`
            ));
        }
        const actions = element('div', 'seller-order-actions');
        actionsFor(request).forEach(action => {
            if (action === 'mark_received') {
                const optionLabels = {
                    restock: 'Вернуть в продажу',
                    non_sellable: 'Не возвращать в продажу'
                };
                restockOptionsFor(item).forEach(disposition => {
                    const button = element('button', '', optionLabels[disposition]);
                    button.type = 'button';
                    button.addEventListener('click', () => applyAction(request, action, context, button, disposition));
                    actions.appendChild(button);
                });
                return;
            }
            const button = element('button', '', ACTION_LABELS[action]);
            button.type = 'button';
            button.addEventListener('click', () => applyAction(request, action, context, button));
            actions.appendChild(button);
        });
        const contact = element('button', '', 'Написать покупателю');
        contact.type = 'button';
        contact.addEventListener('click', () => contactBuyer(request));
        actions.appendChild(contact);
        article.appendChild(actions);
        return article;
    }

    async function render(target, options) {
        const context = Object.assign({}, options || {}, { target });
        target.replaceChildren(context.stateBlock('Загрузка возвратов…', 'Получаем заявки только вашего магазина.'));
        try {
            const data = await context.post('/seller-returns/list', { limit: 100, offset: 0 });
            const requests = Array.isArray(data.requests) ? data.requests : [];
            target.replaceChildren();
            if (!requests.length) {
                target.appendChild(context.stateBlock('Возвратов пока нет', 'Новые заявки появятся здесь автоматически.'));
                return;
            }
            requests.forEach(request => target.appendChild(card(request, context)));
        } catch (error) {
            target.replaceChildren(context.stateBlock('Не удалось загрузить возвраты', error.message));
        }
    }

    return { statusLabel, actionsFor, restockOptionsFor, render };
});
