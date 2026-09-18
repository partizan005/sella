/* DZ LAUNCH-2 — buyer Returns & Exchange runtime. */
(function (root, factory) {
    'use strict';
    const api = factory(root);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.DZ_BUYER_RETURNS = Object.freeze(api);
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const TERMINAL = new Set(['completed', 'cancelled', 'rejected']);
    const NON_CONSUMING = new Set(['cancelled', 'rejected']);
    const LABELS = Object.freeze({
        requested: 'Ожидает продавца',
        approved: 'Возврат одобрен',
        rejected: 'Заявка отклонена',
        return_in_transit: 'Товар в пути',
        received: 'Продавец получил товар',
        exchange_preparing: 'Продавец готовит обмен',
        exchange_in_transit: 'Обмен отправлен',
        completed: 'Завершено',
        cancelled: 'Заявка отменена'
    });
    const ACTION_LABELS = Object.freeze({
        cancel_requested: 'Отменить заявку',
        mark_return_handed_over: 'Товар передан продавцу',
        confirm_refund_received: 'Деньги получил',
        report_refund_problem: 'Есть проблема',
        confirm_exchange_received: 'Обмен получил'
    });
    let requests = [];
    let orders = [];
    let draft = null;
    let requestsLoaded = false;
    let badgeRefreshInFlight = null;

    function statusLabel(request) {
        const status = String(request && request.status || '').trim().toLowerCase();
        if (status === 'received' && request && request.request_type === 'return') {
            if (request.refund_status === 'seller_marked_refunded') return 'Продавец отметил деньги возвращёнными';
            if (request.refund_status === 'buyer_confirmed') return 'Деньги получены';
            if (request.refund_status === 'disputed') return 'Нужна связь с продавцом';
            return 'Продавец возвращает деньги';
        }
        return LABELS[status] || 'Статус уточняется';
    }

    function actionsFor(request) {
        const status = String(request && request.status || '').toLowerCase();
        const type = String(request && request.request_type || '').toLowerCase();
        const refund = String(request && request.refund_status || '').toLowerCase();
        if (status === 'requested') return ['cancel_requested'];
        if (status === 'approved') return ['mark_return_handed_over'];
        if (status === 'exchange_in_transit' && type === 'exchange') return ['confirm_exchange_received'];
        if (status === 'received' && refund === 'seller_marked_refunded') {
            return ['confirm_refund_received', 'report_refund_problem'];
        }
        return [];
    }

    function activeCount(items) {
        return (Array.isArray(items) ? items : []).filter(item =>
            !TERMINAL.has(String(item && item.status || '').toLowerCase())
        ).length;
    }

    function currentActiveCount() {
        return activeCount(requests);
    }

    function requestItems(request) {
        return Array.isArray(request && request.items) ? request.items : [];
    }

    function remainingReturnQuantity(allRequests, orderId, itemIndex, purchasedQuantity) {
        const purchased = Math.max(0, Math.floor(Number(purchasedQuantity) || 0));
        const targetOrderId = String(orderId || '');
        const targetIndex = Number(itemIndex);
        const used = (Array.isArray(allRequests) ? allRequests : []).reduce((total, request) => {
            if (String(request && request.order_id || '') !== targetOrderId) return total;
            const status = String(request && request.status || '').trim().toLowerCase();
            if (NON_CONSUMING.has(status)) return total;
            return total + requestItems(request).reduce((itemTotal, item) => {
                if (Number(item && item.order_item_index) !== targetIndex) return itemTotal;
                return itemTotal + Math.max(0, Math.floor(Number(item && item.quantity) || 0));
            }, 0);
        }, 0);
        return Math.max(0, purchased - used);
    }

    function exchangeVariants(variants, source) {
        const productId = String(source && source.product_id || '');
        const sourceSize = String(source && source.size || '').trim().toLowerCase();
        const sourceColor = String(source && source.color || '').trim().toLowerCase();
        return (Array.isArray(variants) ? variants : []).filter(variant => {
            if (String(variant && variant.product_id || '') !== productId) return false;
            if (Number(variant && variant.stock || 0) <= 0 || variant.is_unassigned === true) return false;
            const size = String(variant && variant.size || '').trim().toLowerCase();
            const color = String(variant && variant.color || '').trim().toLowerCase();
            return size !== sourceSize || color !== sourceColor;
        }).map(variant => ({
            product_id: String(variant.product_id),
            size: variant.size || null,
            color: variant.color || null,
            stock: Number(variant.stock || 0)
        }));
    }

    function escapeHtml(value) {
        return String(value == null ? '' : value)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;')
            .replace(/>/g, '&gt;').replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function initData() {
        if (!root) return '';
        if (typeof root.getTelegramInitData === 'function') return String(root.getTelegramInitData() || '');
        return String(root.Telegram && root.Telegram.WebApp && root.Telegram.WebApp.initData || '');
    }

    async function post(path, payload) {
        if (!root || typeof root.apiJson !== 'function') throw new Error('API временно недоступен');
        const result = await root.apiJson(path, {
            method: 'POST',
            json: Object.assign({ init_data: initData() }, payload || {})
        });
        if (!result.ok) {
            const body = result.data || {};
            const error = new Error(body.error || 'Не удалось обновить заявку');
            error.code = body.code || 'RETURN_API_ERROR';
            throw error;
        }
        return result.data || {};
    }

    function container() {
        return root && root.document ? root.document.getElementById('buyerReturnsRuntime') : null;
    }

    function updateBadge() {
        if (!root || !root.document) return;
        const count = activeCount(requests);
        const badge = root.document.getElementById('profileOrderReturnsCount');
        if (badge) {
            badge.textContent = String(count);
            badge.hidden = count <= 0;
        }
    }

    function contactSeller(request) {
        const telegramId = String(request && request.seller_telegram_id || '').trim();
        const tg = root && root.Telegram && root.Telegram.WebApp;
        if (telegramId && tg && typeof tg.openTelegramLink === 'function') {
            tg.openTelegramLink('https://t.me/dz_app_bot?start=contact_' + encodeURIComponent(telegramId));
        }
    }

    async function act(requestId, action, button) {
        if (button) button.disabled = true;
        try {
            await post('/returns/action', { return_request_id: requestId, action });
            await load();
            if (root && typeof root.hapticNotification === 'function') root.hapticNotification('success');
        } catch (error) {
            if (root && typeof root.showToast === 'function') root.showToast(error.message);
        } finally {
            if (button) button.disabled = false;
        }
    }

    function renderHistory(target) {
        if (!requests.length) {
            target.innerHTML = '<div class="nv-returns-empty"><strong>Заявок пока нет</strong><span>Оформить возврат или обмен можно из завершённого заказа.</span></div>';
            return;
        }
        target.innerHTML = requests.map(request => {
            const item = requestItems(request)[0] || {};
            const variant = [item.source_size, item.source_color].filter(Boolean).join(' · ');
            const exchange = [item.exchange_size, item.exchange_color].filter(Boolean).join(' · ');
            const actions = actionsFor(request).map(action =>
                `<button type="button" data-return-action="${escapeHtml(action)}" data-return-id="${escapeHtml(request.id)}">${escapeHtml(ACTION_LABELS[action])}</button>`
            ).join('');
            return `<article class="nv-return-request-card">
                <header><span>${request.request_type === 'exchange' ? 'Обмен' : 'Возврат'} · заказ ${escapeHtml(request.order_id)}</span><strong>${escapeHtml(statusLabel(request))}</strong></header>
                <div class="nv-return-request-item"><b>${escapeHtml(item.product_name || 'Товар')}</b><span>${escapeHtml(variant)} · ${Number(item.quantity || 1)} шт.</span>${exchange ? `<small>На замену: ${escapeHtml(exchange)}</small>` : ''}</div>
                ${request.seller_note ? `<p>${escapeHtml(request.seller_note)}</p>` : ''}
                <div class="nv-return-actions">${actions}<button type="button" data-return-contact="${escapeHtml(request.id)}">Написать продавцу</button></div>
            </article>`;
        }).join('');
        target.querySelectorAll('[data-return-action]').forEach(button => {
            button.addEventListener('click', () => act(button.dataset.returnId, button.dataset.returnAction, button));
        });
        target.querySelectorAll('[data-return-contact]').forEach(button => {
            button.addEventListener('click', () => contactSeller(requests.find(item => String(item.id) === button.dataset.returnContact)));
        });
    }

    function productVariants(item) {
        const product = (root && Array.isArray(root._catalog) ? root._catalog : [])
            .find(row => String(row && row.id || '') === String(item && (item.id || item.product_id) || ''));
        return exchangeVariants(product && product.variants, {
            product_id: String(item && (item.id || item.product_id) || ''),
            size: item && item.size,
            color: item && item.color
        });
    }

    function renderDraft(target) {
        const order = draft && draft.order;
        const itemIndex = Number(draft && draft.itemIndex);
        const item = order && Array.isArray(order.items) ? order.items[itemIndex] : null;
        if (!order || !item) {
            draft = null;
            renderHistory(target);
            return;
        }
        const purchasedQuantity = Math.max(1, Number(item.qty || 1));
        const remainingQuantity = Math.max(0, Math.min(purchasedQuantity, Number(draft.remainingQuantity ?? purchasedQuantity)));
        if (remainingQuantity <= 0) {
            draft = null;
            target.innerHTML = '<div class="nv-returns-empty"><strong>Возврат или обмен уже оформлен</strong><span>Для этой единицы товара новая заявка недоступна.</span></div>';
            return;
        }
        const variants = productVariants(item);
        const remainingHint = remainingQuantity < purchasedQuantity
            ? ` · доступно к оформлению ${remainingQuantity} шт.`
            : '';
        target.innerHTML = `<form class="nv-return-form" id="buyerReturnForm">
            <button class="nv-return-form-back" type="button" data-return-form-back>← К истории</button>
            <h2>${escapeHtml(item.name || 'Товар')}</h2>
            <p>${[item.size, item.color].filter(Boolean).map(escapeHtml).join(' · ')} · куплено ${purchasedQuantity} шт.${remainingHint}</p>
            <label>Количество<input name="quantity" type="number" min="1" max="${remainingQuantity}" value="1" required></label>
            <label>Что оформить<select name="request_type"><option value="return">Возврат</option><option value="exchange">Обмен</option></select></label>
            <label>Причина<select name="reason_code"><option value="size">Не подошёл размер</option><option value="color">Не подошёл цвет</option><option value="quality">Качество или дефект</option><option value="other">Другая причина</option></select></label>
            <label>Комментарий<textarea name="reason_text" maxlength="1000" placeholder="Необязательно"></textarea></label>
            <label data-exchange-field hidden>Вариант для обмена<select name="exchange_variant">${variants.map((variant, index) => `<option value="${index}">${escapeHtml([variant.size, variant.color].filter(Boolean).join(' · '))}</option>`).join('')}</select><small>${variants.length ? 'Обмен только на вариант этого же товара.' : 'Нужного варианта сейчас нет в наличии'}</small></label>
            <button class="nv-return-submit" type="submit">Отправить заявку</button>
            <button class="nv-return-contact-inline" type="button" data-return-contact-order>Написать продавцу</button>
        </form>`;
        const form = target.querySelector('#buyerReturnForm');
        const type = form.querySelector('[name="request_type"]');
        const exchangeField = form.querySelector('[data-exchange-field]');
        const submit = form.querySelector('.nv-return-submit');
        const syncType = () => {
            const exchange = type.value === 'exchange';
            exchangeField.hidden = !exchange;
            submit.disabled = exchange && !variants.length;
        };
        type.addEventListener('change', syncType);
        syncType();
        form.querySelector('[data-return-form-back]').addEventListener('click', () => { draft = null; render(); });
        form.querySelector('[data-return-contact-order]').addEventListener('click', () => {
            contactSeller({ seller_telegram_id: order.sellerTelegramId || order.seller_telegram_id || '' });
        });
        form.addEventListener('submit', async event => {
            event.preventDefault();
            submit.disabled = true;
            const data = new root.FormData(form);
            const chosen = variants[Number(data.get('exchange_variant') || 0)] || null;
            try {
                await post('/returns/create', {
                    order_id: String(order.id || ''),
                    item_index: itemIndex,
                    quantity: Number(data.get('quantity')),
                    request_type: String(data.get('request_type')),
                    reason_code: String(data.get('reason_code')),
                    reason_text: String(data.get('reason_text') || ''),
                    idempotency_key: draft.idempotencyKey,
                    exchange_size: chosen && chosen.size,
                    exchange_color: chosen && chosen.color
                });
                if (root && typeof root.showToast === 'function') {
                    root.showToast('Заявка сохранена в DZ. Продавец увидит причину и комментарий автоматически. Повторно объяснять продавцу не нужно.');
                }
                draft = null;
                await load();
            } catch (error) {
                if (root && typeof root.showToast === 'function') root.showToast(error.message);
                submit.disabled = false;
            }
        });
    }

    function fallbackUuid() {
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, char => {
            const value = Math.floor(Math.random() * 16);
            return (char === 'x' ? value : (value & 3) | 8).toString(16);
        });
    }

    function createDraft(context, generateId) {
        if (!context || !context.order) return null;
        const createId = typeof generateId === 'function' ? generateId : fallbackUuid;
        return {
            order: context.order,
            itemIndex: Number(context.itemIndex || 0),
            idempotencyKey: String(createId())
        };
    }

    function render() {
        const target = container();
        if (!target) return;
        if (draft) renderDraft(target);
        else renderHistory(target);
        if (root && root.DZ_ICONS && typeof root.DZ_ICONS.render === 'function') root.DZ_ICONS.render(target);
    }

    async function load() {
        const target = container();
        if (target) target.innerHTML = '<div class="nv-returns-loading">Загружаем заявки…</div>';
        const data = await post('/returns/list', { limit: 100, offset: 0 });
        requests = Array.isArray(data.requests) ? data.requests : [];
        requestsLoaded = true;
        updateBadge();
        render();
        return requests.slice();
    }

    async function refreshBadge() {
        if (requestsLoaded) return currentActiveCount();
        if (badgeRefreshInFlight) return badgeRefreshInFlight;
        badgeRefreshInFlight = post('/returns/list', { limit: 100, offset: 0 })
            .then(data => {
                requests = Array.isArray(data.requests) ? data.requests : [];
                requestsLoaded = true;
                updateBadge();
                return currentActiveCount();
            })
            .finally(() => { badgeRefreshInFlight = null; });
        return badgeRefreshInFlight;
    }

    async function open(nextOrders) {
        orders = Array.isArray(nextOrders) ? nextOrders : orders;
        try { return await load(); }
        catch (error) {
            const target = container();
            if (target) target.innerHTML = `<div class="nv-returns-empty"><strong>Не удалось загрузить заявки</strong><span>${escapeHtml(error.message)}</span><button type="button" data-returns-retry>Повторить</button></div>`;
            const retry = target && target.querySelector('[data-returns-retry]');
            if (retry) retry.addEventListener('click', load);
            return [];
        }
    }

    async function openCreate(context) {
        const order = context && context.order;
        const itemIndex = Number(context && context.itemIndex || 0);
        const item = order && Array.isArray(order.items) ? order.items[itemIndex] : null;
        if (!order || !item) {
            if (root && typeof root.showToast === 'function') root.showToast('Товар заказа временно недоступен');
            return null;
        }
        const target = container();
        if (target) target.innerHTML = '<div class="nv-returns-loading">Проверяем доступное количество…</div>';
        try {
            const data = await post('/returns/list', { limit: 100, offset: 0 });
            requests = Array.isArray(data.requests) ? data.requests : [];
            requestsLoaded = true;
            updateBadge();
        } catch (error) {
            if (root && typeof root.showToast === 'function') root.showToast(error.message || 'Не удалось проверить возвраты');
            if (target) renderHistory(target);
            return null;
        }
        const remainingQuantity = remainingReturnQuantity(
            requests,
            String(order.id || ''),
            itemIndex,
            Math.max(1, Number(item.qty || 1))
        );
        if (remainingQuantity <= 0) {
            draft = null;
            if (root && typeof root.showToast === 'function') {
                root.showToast('Возврат или обмен по этому товару уже оформлен.');
            }
            if (target) {
                target.innerHTML = '<div class="nv-returns-empty"><strong>Возврат или обмен уже оформлен</strong><span>Для этой единицы товара новая заявка недоступна.</span></div>';
            }
            return null;
        }
        const nativeUuid = root && root.crypto && typeof root.crypto.randomUUID === 'function'
            ? () => root.crypto.randomUUID()
            : fallbackUuid;
        draft = createDraft(context, nativeUuid);
        draft.remainingQuantity = remainingQuantity;
        render();
        return draft;
    }

    return {
        statusLabel,
        actionsFor,
        activeCount,
        currentActiveCount,
        remainingReturnQuantity,
        exchangeVariants,
        createDraft,
        refreshBadge,
        open,
        openCreate,
        load
    };
});
