/* Stage 16.2 — Unified Seller Workspace runtime.
 *
 * This module mounts inside the existing #sellerWorkspacePage. It never trusts
 * seller_id as authorization: every seller request carries Telegram initData
 * and the backend resolves the owned seller again.
 *
 * The standalone admin remains a compatibility fallback until product editing,
 * subscription controls and shop media reach feature parity in later 16.2
 * substages. The staging branch therefore gains internal navigation without
 * prematurely deleting proven production paths.
 */
(function () {
    'use strict';

    const BUILD = 'LAUNCH1.0';
    const VALID_VIEWS = new Set(['dashboard', 'products', 'orders', 'stats', 'profile']);
    const VIEW_COPY = {
        dashboard: ['Обзор', 'Главная'],
        products: ['Каталог', 'Товары'],
        orders: ['Продажи', 'Заказы'],
        stats: ['Данные', 'Аналитика'],
        profile: ['Магазин', 'Настройки']
    };

    let installed = false;
    let activeView = 'dashboard';
    let legacyOpenSellerLink = null;
    let legacyOpenSellerWorkspace = null;
    let legacyGoBack = null;
    let workspaceBackHandler = null;
    let root = null;
    let dashboard = null;
    let dock = null;
    const panels = new Map();
    const loadState = {
        products: null,
        orders: null,
        stats: null,
        profile: null
    };

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }

    function currentSeller() {
        return window._currentSellerProfile || null;
    }

    function sellerId() {
        const seller = currentSeller();
        return seller && seller.id != null ? String(seller.id) : '';
    }

    function cleanText(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 500);
    }

    function safeImage(value) {
        if (typeof window.safeHttpsUrl === 'function') {
            return window.safeHttpsUrl(value);
        }
        try {
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) {
            return '';
        }
    }

    function money(value) {
        const number = Number(value || 0);
        return Number.isFinite(number)
            ? number.toLocaleString('ru-RU') + ' ₽'
            : '0 ₽';
    }

    function number(value) {
        const parsed = Number(value || 0);
        return Number.isFinite(parsed) ? parsed.toLocaleString('ru-RU') : '0';
    }

    function node(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text != null) element.textContent = String(text);
        return element;
    }

    function iconSvg(name) {
        const paths = {
            dashboard: '<path d="M4 5h6v6H4zM14 5h6v4h-6zM14 13h6v6h-6zM4 15h6v4H4z"/>',
            products: '<path d="M6 8h12l1 12H5L6 8Z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
            orders: '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v8l8 4 8-4V8M12 12v8"/>',
            stats: '<path d="M4 20V11M10 20V5M16 20v-8M22 20V8"/>',
            profile: '<path d="M4 10v10h16V10M3 4h18l-1 6a3 3 0 0 1-5 1.8A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.2A3 3 0 0 1 4 10L3 4Z"/>',
            copy: '<rect x="9" y="9" width="10" height="10" rx="2"/><path d="M15 9V7a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/>'
        };
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('aria-hidden', 'true');
        svg.innerHTML = paths[name] || paths.dashboard;
        return svg;
    }

    function addStylesheet() {
        if (document.querySelector('link[data-nevo-seller-workspace-v2]')) return;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = './css/seller-workspace-v2.css?v=' + encodeURIComponent(BUILD);
        link.dataset.nevoSellerWorkspaceV2 = BUILD;
        document.head.appendChild(link);
    }

    function makePageHead(view, description, actionLabel, action) {
        const head = node('header', 'seller-workspace-page-head');
        const copy = node('div');
        copy.appendChild(node('span', '', VIEW_COPY[view][0]));
        copy.appendChild(node('h2', '', VIEW_COPY[view][1]));
        copy.appendChild(node('p', '', description));
        head.appendChild(copy);
        if (action) {
            const button = node('button', 'seller-workspace-primary-action', actionLabel || '+');
            button.type = 'button';
            button.setAttribute('aria-label', actionLabel || 'Действие');
            button.addEventListener('click', action);
            head.appendChild(button);
        }
        return head;
    }

    function stateBlock(title, text) {
        const state = node('div', 'seller-workspace-state');
        state.appendChild(node('strong', '', title));
        state.appendChild(node('span', '', text));
        return state;
    }

    async function post(path, payload, timeoutMs) {
        const session = initData();
        if (!session) throw new Error('Откройте DZ через Telegram, чтобы управлять магазином');
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 12000,
            json: {
                init_data: session,
                seller_id: sellerId() || null,
                ...(payload || {})
            }
        });
        if (!result.ok) {
            const error = new Error(
                cleanText(result.data && result.data.error, 180) ||
                'Не удалось получить данные магазина'
            );
            error.status = result.response.status;
            throw error;
        }
        return result.data || {};
    }

    function compatibilityOpen(type) {
        if (typeof legacyOpenSellerLink === 'function') {
            legacyOpenSellerLink(type);
        }
    }

    function buildDock() {
        dock = node('nav', 'seller-workspace-dock');
        dock.setAttribute('aria-label', 'Разделы управления магазином');
        dock.hidden = true;
        ['dashboard', 'products', 'orders', 'stats', 'profile'].forEach(view => {
            const button = node('button', 'seller-workspace-tab');
            button.type = 'button';
            button.dataset.sellerWorkspaceTab = view;
            button.appendChild(iconSvg(view));
            button.appendChild(node('span', '', VIEW_COPY[view][1]));
            button.addEventListener('click', () => openView(view));
            dock.appendChild(button);
        });
        root.insertBefore(dock, root.firstChild);
    }

    function createPanels() {
        ['products', 'orders', 'stats', 'profile'].forEach(view => {
            const panel = node('section', 'seller-workspace-panel');
            panel.dataset.sellerWorkspacePanel = view;
            panel.hidden = false;
            root.appendChild(panel);
            panels.set(view, panel);
        });
    }

    function syncDock() {
        if (!dock) return;
        dock.hidden = false;
        dock.querySelectorAll('[data-seller-workspace-tab]').forEach(button => {
            const selected = button.dataset.sellerWorkspaceTab === activeView;
            button.classList.toggle('is-active', selected);
            button.setAttribute('aria-current', selected ? 'page' : 'false');
        });
    }

    function telegramBackButton() {
        return window.Telegram && window.Telegram.WebApp
            ? window.Telegram.WebApp.BackButton
            : null;
    }

    function syncBackButton() {
        const back = telegramBackButton();
        if (!back || typeof back.onClick !== 'function') return;
        if (workspaceBackHandler && typeof back.offClick === 'function') {
            try { back.offClick(workspaceBackHandler); } catch (_) {}
        }
        if (legacyGoBack && typeof back.offClick === 'function') {
            try { back.offClick(legacyGoBack); } catch (_) {}
        }
        workspaceBackHandler = function () {
            if (activeView !== 'dashboard') {
                openView('dashboard');
                return;
            }
            if (typeof legacyGoBack === 'function') legacyGoBack();
        };
        try {
            back.show && back.show();
            back.onClick(workspaceBackHandler);
        } catch (_) {}
    }

    function showDashboard() {
        if (dashboard) dashboard.style.display = '';
        panels.forEach(panel => panel.classList.remove('is-active'));
    }

    function showPanel(view) {
        if (dashboard) dashboard.style.display = 'none';
        panels.forEach((panel, key) => panel.classList.toggle('is-active', key === view));
    }

    async function openView(view, options) {
        const target = VALID_VIEWS.has(view) ? view : 'dashboard';
        activeView = target;
        syncDock();
        syncBackButton();
        root.dataset.sellerWorkspaceView = target;
        if (target === 'dashboard') {
            showDashboard();
            return;
        }
        showPanel(target);
        const force = Boolean(options && options.force);
        if (force || !loadState[target]) {
            const loaders = {
                products: loadProducts,
                orders: loadOrders,
                stats: loadStats,
                profile: loadProfile
            };
            loadState[target] = Promise.resolve(loaders[target]())
                .catch(error => {
                    console.error('[seller-workspace] load ' + target + ' failed', error);
                })
                .finally(() => {
                    loadState[target] = null;
                });
            await loadState[target];
        }
    }

    async function fetchAllSellerProducts() {
        const rows = [];
        const limit = 200;
        let offset = 0;
        let hasMore = true;
        while (hasMore && offset <= 2000) {
            const data = await post('/seller-products', { limit, offset });
            const page = Array.isArray(data.products) ? data.products : [];
            rows.push(...page);
            hasMore = data.pagination && data.pagination.has_more === true;
            offset += limit;
        }
        return rows;
    }

    function renderProductRow(product) {
        const card = node('article', 'seller-workspace-card seller-product-row');
        const media = node('div', 'seller-product-media');
        const imageUrl = safeImage(product.photo || (Array.isArray(product.photos) && product.photos[0]));
        if (imageUrl) {
            const image = node('img');
            image.src = imageUrl;
            image.alt = '';
            image.loading = 'lazy';
            media.appendChild(image);
        } else {
            media.textContent = '🛍';
        }
        const copy = node('div', 'seller-product-copy');
        copy.appendChild(node('strong', '', cleanText(product.name, 120) || 'Без названия'));
        const details = [cleanText(product.category, 50), cleanText(product.article, 60)].filter(Boolean).join(' · ');
        copy.appendChild(node('span', '', details || 'Товар магазина'));
        const stock = product.stock == null ? '' : 'Остаток: ' + number(product.stock);
        copy.appendChild(node('small', '', product.active === false ? 'Скрыт из каталога' : (stock || 'Активен')));
        const price = node('div', 'seller-product-price', money(product.price));
        card.appendChild(media);
        card.appendChild(copy);
        card.appendChild(price);
        return card;
    }

    async function loadProducts() {
        const panel = panels.get('products');
        if (!panel) return;
        panel.replaceChildren();
        panel.appendChild(makePageHead(
            'products',
            'Ассортимент и карточки вашего магазина.',
            '+',
            () => compatibilityOpen('add')
        ));
        const list = node('div', 'seller-workspace-list');
        list.appendChild(stateBlock('Загрузка товаров…', 'Получаем полный каталог вашего магазина.'));
        panel.appendChild(list);
        try {
            const products = await fetchAllSellerProducts();
            list.replaceChildren();
            if (!products.length) {
                list.appendChild(stateBlock('Товаров пока нет', 'Добавьте первую позицию в каталог.'));
                return;
            }
            products.forEach(product => list.appendChild(renderProductRow(product)));
            const editHint = stateBlock(
                'Каталог уже внутри DZ',
                'Полный редактор товара переносится следующим подэтапом 16.2; до parity старый редактор остаётся резервным.'
            );
            const editButton = node('button', 'seller-workspace-secondary-action', 'Открыть резервный редактор');
            editButton.type = 'button';
            editButton.addEventListener('click', () => compatibilityOpen('products'));
            editHint.appendChild(editButton);
            list.appendChild(editHint);
        } catch (error) {
            list.replaceChildren(stateBlock('Не удалось загрузить товары', error.message));
        }
    }

    async function fetchAllOrders() {
        const rows = [];
        const limit = 100;
        let offset = 0;
        let hasMore = true;
        while (hasMore && offset <= 2000) {
            const data = await post('/seller-orders', { limit, offset });
            const page = Array.isArray(data.orders) ? data.orders : [];
            rows.push(...page);
            hasMore = data.pagination && data.pagination.has_more === true;
            offset += limit;
        }
        return rows;
    }

    function orderItemsText(order) {
        const items = Array.isArray(order.items) ? order.items : [];
        return items.slice(0, 8).map(item => {
            const name = cleanText(item && item.name, 80) || 'Товар';
            const qty = Math.max(1, Number(item && item.qty) || 1);
            const variant = [cleanText(item && item.size, 30), cleanText(item && item.color, 30)]
                .filter(Boolean)
                .join(' · ');
            return name + (variant ? ' · ' + variant : '') + ' × ' + qty;
        }).join(', ');
    }

    async function copySellerValue(value, toastText) {
        const text = String(value == null ? '' : value).trim();
        if (!text) return false;
        let copied = false;
        try {
            if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
                await navigator.clipboard.writeText(text);
                copied = true;
            }
        } catch (_) {}
        if (!copied) {
            const input = document.createElement('textarea');
            input.value = text;
            input.setAttribute('readonly', '');
            input.style.position = 'fixed';
            input.style.opacity = '0';
            input.style.pointerEvents = 'none';
            document.body.appendChild(input);
            input.select();
            try { copied = document.execCommand('copy'); } catch (_) { copied = false; }
            input.remove();
        }
        if (copied) {
            if (typeof window.hapticSelection === 'function') window.hapticSelection();
            else if (typeof window.hapticImpact === 'function') window.hapticImpact('light');
            if (typeof window.showToast === 'function') window.showToast(toastText);
            return true;
        }
        if (typeof window.showToast === 'function') window.showToast('Не удалось скопировать');
        return false;
    }

    function sellerCopyButton(value, ariaLabel, toastText) {
        const button = node('button', 'seller-order-copy-button');
        button.type = 'button';
        button.setAttribute('aria-label', ariaLabel);
        button.appendChild(iconSvg('copy'));
        button.addEventListener('click', () => copySellerValue(value, toastText));
        return button;
    }

    function ozonShipmentName(order) {
        const raw = cleanText(order && order.id, 50)
            .replace(/^NV-/i, '')
            .replace(/^DZ-/i, '');
        return 'DZ #' + (raw || 'ORDER');
    }

    function ozonBridgeRow(label, value, options) {
        const row = node('div', 'seller-order-ozon-row');
        const copy = node('div', 'seller-order-ozon-copy');
        copy.appendChild(node('span', '', label));
        copy.appendChild(node('strong', '', value || 'Не указано'));
        row.appendChild(copy);
        if (value && options && options.copy !== false) {
            row.appendChild(sellerCopyButton(
                options.copyValue == null ? value : options.copyValue,
                options.ariaLabel || ('Скопировать ' + label.toLowerCase()),
                options.toastText || 'Скопировано'
            ));
        }
        return row;
    }

    function isShippedStatus(status) {
        const value = String(status || '').trim().toLowerCase();
        return value === 'shipped' || value.includes('отправлен');
    }

    function renderOzonBridge(order) {
        if (String(order && order.delivery_method || '').toLowerCase() !== 'ozon') return null;
        const section = node('section', 'seller-order-ozon-bridge');
        const header = node('div', 'seller-order-ozon-head');
        const title = node('div');
        title.appendChild(node('strong', '', 'Ozon Доставка'));
        title.appendChild(node('span', '', 'Данные для оформления отправления'));
        header.appendChild(title);
        if (isShippedStatus(order.status)) {
            header.appendChild(node('em', 'seller-order-ozon-state', 'Передано в Ozon'));
        }
        section.appendChild(header);

        const recipient = cleanText(order.buyer_name, 120);
        const phone = cleanText(order.buyer_phone, 30);
        const address = cleanText(order.buyer_address, 300);
        const declaredValue = money(order.total);
        const shipmentName = ozonShipmentName(order);

        section.appendChild(ozonBridgeRow('Получатель', recipient, {
            ariaLabel: 'Скопировать имя получателя',
            toastText: 'Имя скопировано'
        }));
        section.appendChild(ozonBridgeRow('Телефон', phone, {
            ariaLabel: 'Скопировать телефон',
            toastText: 'Телефон скопирован'
        }));
        section.appendChild(ozonBridgeRow('Пункт Ozon / адрес', address, {
            ariaLabel: 'Скопировать адрес',
            toastText: 'Адрес скопирован'
        }));
        section.appendChild(ozonBridgeRow('Стоимость товаров', declaredValue, {
            copyValue: String(Math.max(0, Number(order.total) || 0)),
            ariaLabel: 'Скопировать стоимость товаров',
            toastText: 'Стоимость скопирована'
        }));
        section.appendChild(ozonBridgeRow('Название отправления', shipmentName, {
            ariaLabel: 'Скопировать название отправления',
            toastText: 'Название скопировано'
        }));
        section.appendChild(node(
            'p',
            'seller-order-ozon-hint',
            'Размер, категорию, тариф, страховку и фото выберите непосредственно в Ozon.'
        ));
        return section;
    }

    async function updateOrder(order, status, button, card) {
        if (button) button.disabled = true;
        try {
            const data = await post('/update-order-status', {
                order_id: String(order.id || ''),
                status
            }, 15000);
            order.status = cleanText(data && data.status, 60) || status;
            if (card && card.parentNode) card.replaceWith(renderOrder(order));
            if (typeof window.hapticNotification === 'function') window.hapticNotification('success');
        } catch (error) {
            if (typeof window.showToast === 'function') window.showToast(error.message || 'Не удалось изменить статус');
        } finally {
            if (button) button.disabled = false;
        }
    }

    function renderOrder(order) {
        const card = node('article', 'seller-workspace-card seller-order-card');
        const head = node('div', 'seller-order-head');
        head.appendChild(node('strong', '', '#' + cleanText(order.id, 50)));
        const status = node('span', '', cleanText(order.status, 60) || 'Новый');
        status.dataset.orderStatus = '1';
        head.appendChild(status);
        card.appendChild(head);
        const buyer = cleanText(order.buyer_name, 100) || 'Покупатель';
        const date = cleanText(order.created_at, 40).slice(0, 10);
        card.appendChild(node('div', 'seller-order-meta', buyer + (date ? ' · ' + date : '')));
        card.appendChild(node('div', 'seller-order-items', orderItemsText(order) || 'Состав заказа не указан'));

        const ozonBridge = renderOzonBridge(order);
        if (ozonBridge) card.appendChild(ozonBridge);

        const total = node('div', 'seller-order-total');
        total.appendChild(node('span', '', 'Итого'));
        total.appendChild(node('strong', '', money(order.total)));
        card.appendChild(total);

        const actions = node('div', 'seller-order-actions');
        const deliveryMethod = String(order.delivery_method || '').toLowerCase();
        const entries = [['📦 В сборке', '📦 В сборке']];
        if (deliveryMethod === 'pickup') {
            entries.push(['🏪 К выдаче', '🏪 Готов к выдаче']);
        } else if (deliveryMethod === 'ozon') {
            entries.push(['Передал в Ozon', '🚚 Отправлен']);
        } else {
            entries.push(['🚚 Отправлен', '🚚 Отправлен']);
        }
        entries.push(['✔️ Выполнен', '✔️ Выполнен']);
        entries.forEach(entry => {
            const button = node('button', '', entry[0]);
            button.type = 'button';
            button.addEventListener('click', () => updateOrder(order, entry[1], button, card));
            actions.appendChild(button);
        });
        card.appendChild(actions);
        return card;
    }

    async function loadOrders() {
        const panel = panels.get('orders');
        if (!panel) return;
        panel.replaceChildren();
        panel.appendChild(makePageHead('orders', 'Заказы покупателей и заявки на возврат или обмен.'));
        const tabs = node('div', 'seller-order-actions');
        const ordersTab = node('button', '', 'Заказы');
        const returnsTab = node('button', '', 'Возвраты');
        ordersTab.type = returnsTab.type = 'button';
        tabs.appendChild(ordersTab);
        tabs.appendChild(returnsTab);
        panel.appendChild(tabs);
        const list = node('div', 'seller-workspace-list');
        list.appendChild(stateBlock('Загрузка заказов…', 'Получаем заказы только вашего магазина.'));
        panel.appendChild(list);
        returnsTab.addEventListener('click', () => {
            if (!window.DZ_SELLER_RETURNS || typeof window.DZ_SELLER_RETURNS.render !== 'function') {
                list.replaceChildren(stateBlock('Возвраты временно недоступны', 'Обновите страницу и попробуйте снова.'));
                return;
            }
            window.DZ_SELLER_RETURNS.render(list, { post, node, stateBlock });
        });
        ordersTab.addEventListener('click', () => loadOrders());
        try {
            const orders = await fetchAllOrders();
            list.replaceChildren();
            if (!orders.length) {
                list.appendChild(stateBlock('Заказов пока нет', 'Новые заказы появятся здесь автоматически.'));
                return;
            }
            orders.forEach(order => list.appendChild(renderOrder(order)));
        } catch (error) {
            list.replaceChildren(stateBlock('Не удалось загрузить заказы', error.message));
        }
    }

    async function loadStats() {
        const panel = panels.get('stats');
        if (!panel) return;
        panel.replaceChildren();
        panel.appendChild(makePageHead('stats', 'Продажи и активность карточек товаров.'));
        const stack = node('div', 'seller-workspace-stack');
        stack.appendChild(stateBlock('Считаем показатели…', 'Получаем агрегаты магазина с backend.'));
        panel.appendChild(stack);
        try {
            const data = await post('/seller-analytics');
            const summary = data.summary && typeof data.summary === 'object' ? data.summary : {};
            stack.replaceChildren();
            const metrics = node('div', 'seller-workspace-metrics');
            [
                ['Заказы', number(summary.orders)],
                ['Выручка', money(summary.revenue)],
                ['Просмотры', number(summary.views)],
                ['В избранное', number(summary.favorites)]
            ].forEach(entry => {
                const card = node('article', 'seller-workspace-card seller-workspace-metric');
                card.appendChild(node('span', '', entry[0]));
                card.appendChild(node('strong', '', entry[1]));
                metrics.appendChild(card);
            });
            stack.appendChild(metrics);

            const stats = data.product_stats && typeof data.product_stats === 'object'
                ? Object.values(data.product_stats)
                : [];
            if (stats.length) {
                const ranked = stats
                    .slice()
                    .sort((a, b) => Number(b.views || 0) - Number(a.views || 0))
                    .slice(0, 5);
                const card = node('article', 'seller-workspace-card seller-workspace-profile-card');
                card.appendChild(node('h3', '', 'Самые просматриваемые товары'));
                ranked.forEach(item => {
                    const row = node('div', 'seller-workspace-profile-meta');
                    const line = node('div');
                    line.appendChild(node('span', '', cleanText(item.name || item.product_name, 100) || 'Товар'));
                    line.appendChild(node('strong', '', number(item.views) + ' просмотров'));
                    row.appendChild(line);
                    card.appendChild(row);
                });
                stack.appendChild(card);
            }
        } catch (error) {
            stack.replaceChildren(stateBlock('Аналитика недоступна', error.message));
        }
    }

    async function loadProfile() {
        const panel = panels.get('profile');
        if (!panel) return;
        panel.replaceChildren();
        panel.appendChild(makePageHead('profile', 'Оформление, данные и параметры магазина.'));
        const stack = node('div', 'seller-workspace-stack');
        panel.appendChild(stack);
        try {
            const data = await post('/verify-seller');
            const seller = data.seller || currentSeller();
            if (!seller) throw new Error('Профиль магазина не найден');
            window._currentSellerProfile = seller;
            const card = node('article', 'seller-workspace-card seller-workspace-profile-card');
            card.appendChild(node('h3', '', cleanText(seller.shop_name, 100) || 'Мой магазин'));
            card.appendChild(node('p', '', cleanText(seller.description, 300) || 'Описание пока не заполнено.'));
            const meta = node('div', 'seller-workspace-profile-meta');
            [
                ['Статус', cleanText(seller.status, 50) || '—'],
                ['Тариф', cleanText(seller.plan, 50) || 'Старт'],
                ['Ссылка', seller.slug ? '@' + cleanText(seller.slug, 80) : '—']
            ].forEach(entry => {
                const row = node('div');
                row.appendChild(node('span', '', entry[0]));
                row.appendChild(node('strong', '', entry[1]));
                meta.appendChild(row);
            });
            card.appendChild(meta);
            const edit = node('button', 'seller-workspace-secondary-action', 'Открыть резервные настройки');
            edit.type = 'button';
            edit.style.marginTop = '14px';
            edit.addEventListener('click', () => compatibilityOpen('profile'));
            card.appendChild(edit);
            stack.replaceChildren(card);
        } catch (error) {
            stack.replaceChildren(stateBlock('Не удалось загрузить магазин', error.message));
        }
    }

    function internalOpenSellerLink(type) {
        if (type === 'admin' || type === 'dashboard') {
            openView('dashboard');
            return;
        }
        if (type === 'products' || type === 'orders' || type === 'stats' || type === 'profile') {
            openView(type);
            return;
        }
        compatibilityOpen(type);
    }

    function launchIntent() {
        const params = new URLSearchParams(window.location.search);
        if (params.get('workspace') !== 'seller') return;
        const requested = params.get('tab') || 'dashboard';
        const view = VALID_VIEWS.has(requested) ? requested : 'dashboard';
        let attempts = 0;
        const openWhenVerified = function () {
            attempts += 1;
            if (currentSeller() && typeof window.openSellerWorkspace === 'function') {
                window.openSellerWorkspace();
                openView(view);
                return;
            }
            if (attempts < 120) window.setTimeout(openWhenVerified, 100);
        };
        openWhenVerified();
    }

    function install() {
        if (installed) return true;
        root = document.getElementById('sellerWorkspacePage');
        dashboard = document.getElementById('profileSellerBlock');
        if (!root || !dashboard || typeof window.openSellerLink !== 'function' || typeof window.openSellerWorkspace !== 'function') {
            return false;
        }
        installed = true;
        addStylesheet();
        root.classList.add('nevo-seller-workspace-v2');
        root.dataset.sellerWorkspaceBuild = BUILD;
        legacyOpenSellerLink = window.openSellerLink;
        legacyOpenSellerWorkspace = window.openSellerWorkspace;
        legacyGoBack = typeof window.goBack === 'function' ? window.goBack : null;
        buildDock();
        createPanels();

        window.openSellerLink = internalOpenSellerLink;
        window.openSellerWorkspace = function () {
            const result = legacyOpenSellerWorkspace.apply(this, arguments);
            if (currentSeller()) {
                dock.hidden = false;
                openView('dashboard');
            }
            return result;
        };

        window.NEVO_SELLER_WORKSPACE = Object.freeze({
            build: BUILD,
            open: view => {
                window.openSellerWorkspace();
                return openView(view || 'dashboard');
            },
            refresh: () => openView(activeView, { force: true }),
            get activeView() { return activeView; }
        });
        launchIntent();
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 160) {
            window.setTimeout(() => boot(attempt + 1), 75);
        } else {
            console.warn('[seller-workspace] marketplace owner was not ready');
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    } else {
        boot(0);
    }
})();
