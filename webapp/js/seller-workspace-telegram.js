/* Stage 16.2F — Telegram-native Seller Workspace convergence.
 * Presentation/routing only. Seller authority remains on trusted backend APIs.
 */
(function () {
    'use strict';

    const BUILD = 'PILOT5.0';
    const VIEWS = new Set(['dashboard', 'products', 'orders', 'stats', 'profile']);
    const STATUS_OPTIONS = Object.freeze({
        packing: Object.freeze({ label: 'В сборке', status: '📦 В сборке', icon: 'box' }),
        pickup: Object.freeze({ label: 'Готов к выдаче', status: '🏪 Готов к выдаче', icon: 'store' }),
        shipped: Object.freeze({ label: 'Отправлен', status: '🚚 Отправлен', icon: 'truck' }),
        ozonHandover: Object.freeze({ label: 'Передал в Ozon', status: '🚚 Отправлен', icon: 'truck' }),
        done: Object.freeze({ label: 'Выполнен', status: '✔️ Выполнен', icon: 'check' })
    });

    let installed = false;
    let root = null;
    let nativeHome = null;
    let statusOverlay = null;
    let previousOpenSellerLink = null;
    let activeView = 'dashboard';
    let renderToken = 0;
    let activationCache = null;
    let activationCacheAt = 0;
    let activationInFlight = null;

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }

    function seller() { return window._currentSellerProfile || null; }
    function sellerId() {
        const value = seller();
        return value && value.id != null ? String(value.id) : '';
    }

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 500);
    }

    function deliveryMethod(order) {
        return clean(order && order.delivery_method, 30).toLowerCase();
    }

    function isOzonOrder(order) {
        return deliveryMethod(order) === 'ozon';
    }

    function statusOptions(order) {
        const method = deliveryMethod(order);
        const options = [STATUS_OPTIONS.packing];
        if (method === 'pickup') options.push(STATUS_OPTIONS.pickup);
        else if (method === 'ozon') options.push(STATUS_OPTIONS.ozonHandover);
        else options.push(STATUS_OPTIONS.shipped);
        options.push(STATUS_OPTIONS.done);
        return options;
    }

    function formatOrderNumber(value) {
        const raw = clean(value, 60);
        if (!raw) return '';
        return '#' + raw.replace(/^NV-/i, '');
    }

    function safeImage(value) {
        if (typeof window.safeHttpsUrl === 'function') return window.safeHttpsUrl(value);
        try {
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function money(value) {
        const n = Number(value || 0);
        return (Number.isFinite(n) ? n : 0).toLocaleString('ru-RU') + ' ₽';
    }

    function num(value) {
        const n = Number(value || 0);
        return (Number.isFinite(n) ? n : 0).toLocaleString('ru-RU');
    }

    function haptic(type) {
        try {
            const h = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!h) return;
            if (type === 'success' || type === 'error') h.notificationOccurred(type);
            else h.selectionChanged();
        } catch (_) {}
    }

    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
        else console.info('[seller-native]', message);
    }

    async function post(path, payload, timeoutMs) {
        const session = initData();
        if (!session) throw new Error('Откройте DZ через Telegram');
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 15000,
            json: {
                init_data: session,
                seller_id: sellerId() || null,
                ...(payload || {})
            }
        });
        if (!result.ok) {
            const error = new Error(clean(result.data && result.data.error, 220) || 'Ошибка сервера');
            error.status = result.response.status;
            error.code = result.data && result.data.code;
            throw error;
        }
        return result.data || {};
    }

    function icon(name) {
        if (!window.DZ_ICONS || typeof window.DZ_ICONS.create !== 'function') {
            throw new Error('DZ icon authority unavailable');
        }
        return window.DZ_ICONS.create(name);
    }

    async function copySellerValue(value, successMessage) {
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
            input.style.left = '-9999px';
            input.style.top = '0';
            document.body.appendChild(input);
            try {
                input.focus();
                input.select();
                input.setSelectionRange(0, input.value.length);
                copied = typeof document.execCommand === 'function' && document.execCommand('copy');
            } catch (_) {
                copied = false;
            }
            input.remove();
        }

        if (copied) {
            haptic();
            toast(successMessage || 'Скопировано');
            return true;
        }
        toast('Не удалось скопировать');
        return false;
    }

    function sellerCopyButton(value, ariaLabel, successMessage) {
        const button = el('button', 'sn-ozon-copy-button');
        button.type = 'button';
        button.setAttribute('aria-label', ariaLabel);
        button.appendChild(icon('copy'));
        button.addEventListener('click', event => {
            event.stopPropagation();
            copySellerValue(value, successMessage);
        });
        return button;
    }

    function ozonShipmentName(order) {
        const raw = clean(order && order.id, 60)
            .replace(/^NV-/i, '')
            .replace(/^DZ-/i, '');
        return 'DZ #' + (raw || 'ORDER');
    }

    function ozonBridgeRow(label, displayValue, options) {
        const row = el('div', 'sn-ozon-row');
        const copy = el('div', 'sn-ozon-copy');
        const value = clean(displayValue, 320);
        copy.append(el('span', '', label), el('strong', '', value || 'Не указано'));
        row.appendChild(copy);

        if (value && (!options || options.copy !== false)) {
            row.appendChild(sellerCopyButton(
                options && options.copyValue != null ? options.copyValue : value,
                options && options.ariaLabel ? options.ariaLabel : 'Скопировать ' + label.toLowerCase(),
                options && options.successMessage ? options.successMessage : 'Скопировано'
            ));
        }
        return row;
    }

    function renderOzonBridge(order) {
        if (!isOzonOrder(order)) return null;

        const section = el('section', 'sn-ozon-bridge');
        const head = el('div', 'sn-ozon-head');
        const headCopy = el('div');
        headCopy.append(el('strong', '', 'Ozon Доставка'), el('span', '', 'Данные для оформления отправления'));
        head.appendChild(headCopy);

        const rawStatus = String(order && order.status || '').toLowerCase();
        if (rawStatus.includes('отправ') || rawStatus.includes('shipped')) {
            head.appendChild(el('em', 'sn-ozon-state', 'Передано в Ozon'));
        } else if (rawStatus.includes('выполн') || rawStatus.includes('done')) {
            head.appendChild(el('em', 'sn-ozon-state is-complete', 'Выполнено'));
        }
        section.appendChild(head);

        section.appendChild(ozonBridgeRow('Получатель', order && order.buyer_name, {
            ariaLabel: 'Скопировать имя получателя',
            successMessage: 'Имя скопировано'
        }));
        section.appendChild(ozonBridgeRow('Телефон', order && order.buyer_phone, {
            ariaLabel: 'Скопировать телефон',
            successMessage: 'Телефон скопирован'
        }));
        section.appendChild(ozonBridgeRow('Пункт Ozon / адрес', order && order.buyer_address, {
            ariaLabel: 'Скопировать адрес',
            successMessage: 'Адрес скопирован'
        }));
        section.appendChild(ozonBridgeRow('Стоимость товаров', money(order && order.total), {
            copyValue: String(Math.max(0, Number(order && order.total) || 0)),
            ariaLabel: 'Скопировать стоимость товаров',
            successMessage: 'Стоимость скопирована'
        }));
        section.appendChild(ozonBridgeRow('Название отправления', ozonShipmentName(order), {
            ariaLabel: 'Скопировать название отправления',
            successMessage: 'Название скопировано'
        }));
        section.appendChild(el(
            'p',
            'sn-ozon-hint',
            'Размер, категорию, тариф, страховку и фото выберите непосредственно в Ozon.'
        ));
        return section;
    }

    function addStyle() {
        if (document.querySelector('link[data-nevo-seller-telegram-native]')) return;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = './css/seller-workspace-telegram.css?v=' + encodeURIComponent(BUILD);
        link.dataset.nevoSellerTelegramNative = BUILD;
        document.head.appendChild(link);
    }

    function sectionLabel(text) { return el('div', 'sn-section-label', text); }

    function settingsRow({ title, subtitle, iconName, tone, value, onClick }) {
        const row = el('button', 'sn-settings-row');
        row.type = 'button';
        if (onClick) row.addEventListener('click', onClick);
        const tile = el('span', 'sn-row-icon is-' + (tone || 'blue'));
        tile.appendChild(icon(iconName || 'products'));
        const copy = el('span', 'sn-row-copy');
        copy.appendChild(el('strong', '', title));
        if (subtitle) copy.appendChild(el('small', '', subtitle));
        const trailing = el('span', 'sn-row-trailing');
        if (value) trailing.appendChild(el('span', '', value));
        trailing.appendChild(icon('chevron'));
        row.append(tile, copy, trailing);
        return row;
    }

    function planLabel(value) {
        const plan = clean(value, 30).toLowerCase();
        if (plan === 'basic') return 'Start';
        if (plan === 'pro') return 'Growth';
        if (plan === 'vip') return 'Legacy VIP';
        return 'Free';
    }

    function sellerStatusLabel(value) {
        const status = clean(value, 40).toLowerCase();
        const labels = {
            active: 'Активен',
            pending: 'На модерации',
            inactive: 'Неактивен',
            blocked: 'Приостановлен',
            suspended: 'Приостановлен'
        };
        return labels[status] || clean(value, 40) || 'Активен';
    }

    function telegramShopUrl(value) {
        const slug = clean(value && value.slug, 100).toLowerCase();
        const base = 'https://t.me/dz_app_bot';
        return slug ? `${base}?startapp=${encodeURIComponent(`shop_${slug}`)}` : base;
    }

    async function shareShop() {
        const value = seller();
        if (!value) return;
        const url = telegramShopUrl(value);
        const title = clean(value.shop_name, 100) || 'Магазин DZ';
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
            toast('Telegram-ссылка на магазин скопирована');
        } catch (_) {
            const tg = window.Telegram && window.Telegram.WebApp;
            if (tg && typeof tg.openTelegramLink === 'function') tg.openTelegramLink(url);
        }
    }

    function activationCopy(onboarding) {
        const stage = clean(onboarding && onboarding.stage, 40);
        if (stage === 'live') return 'Магазин готов к продажам. Приведите первых покупателей на витрину.';
        if (stage === 'first_order') return 'Первый заказ уже пришёл. Обработайте его до завершения.';
        if (stage === 'operating') return 'Первый цикл продажи завершён. Магазин работает.';
        return 'Закройте базовые шаги, чтобы магазин был готов принимать заказы.';
    }

    function activationTaskRow(task) {
        const row = el('div', 'sn-activation-task' + (task && task.done ? ' is-done' : ''));
        const state = el('span', 'sn-activation-task-state', task && task.done ? '✓' : '');
        const copy = el('span', 'sn-activation-task-copy');
        copy.appendChild(el('strong', '', clean(task && task.title, 100) || 'Шаг'));
        copy.appendChild(el('small', '', clean(task && task.detail, 160)));
        row.append(state, copy);
        return row;
    }

    async function activationPayload(force) {
        const fresh = activationCache && Date.now() - activationCacheAt < 15000;
        if (!force && fresh) return activationCache;
        if (activationInFlight) return activationInFlight;

        activationInFlight = post('/seller-analytics')
            .then(data => {
                activationCache = data && data.onboarding && typeof data.onboarding === 'object'
                    ? data.onboarding
                    : null;
                activationCacheAt = Date.now();
                return activationCache;
            })
            .finally(() => {
                activationInFlight = null;
            });
        return activationInFlight;
    }

    function activationAction(onboarding) {
        const action = onboarding && onboarding.next_action;
        if (!action || typeof action !== 'object') return;
        if (action.type === 'share') {
            shareShop();
            return;
        }
        if (action.type === 'workspace') {
            const view = clean(action.view, 30);
            if (VIEWS.has(view)) openView(view);
        }
    }

    function renderActivationCard(card, onboarding) {
        card.replaceChildren();
        if (!onboarding || typeof onboarding !== 'object') {
            card.appendChild(el('p', 'sn-activation-empty', 'Статус запуска временно недоступен.'));
            return;
        }

        const head = el('div', 'sn-activation-head');
        const copy = el('div', 'sn-activation-head-copy');
        copy.appendChild(el('strong', '', clean(onboarding.stage_title, 100) || 'Запуск магазина'));
        copy.appendChild(el(
            'small',
            '',
            onboarding.launch_complete
                ? activationCopy(onboarding)
                : `${Number(onboarding.launch_done || 0)} из ${Number(onboarding.launch_total || 5)} шагов`
        ));
        head.appendChild(copy);

        if (onboarding.founding_seller) {
            const number = Number(onboarding.founding_seller_number || 0);
            head.appendChild(el(
                'span',
                'sn-founding-badge',
                number > 0 ? `Founding #${number}` : 'Founding Seller'
            ));
        }
        card.appendChild(head);

        const progress = el('div', 'sn-activation-progress');
        const bar = el('span');
        bar.style.width = Math.max(0, Math.min(100, Number(onboarding.progress || 0))) + '%';
        progress.appendChild(bar);
        card.appendChild(progress);

        const blocker = onboarding.next_blocker;
        if (!onboarding.launch_complete && blocker && blocker.detail) {
            const count = Number(blocker.count || 0);
            card.appendChild(el('p', 'sn-activation-empty', clean(blocker.detail, 160) + (count > 1 ? ` · блокирующих товаров: ${count}` : '')));
        }

        const tasks = Array.isArray(onboarding.tasks) ? onboarding.tasks : [];
        if (!onboarding.launch_complete && tasks.length) {
            const list = el('div', 'sn-activation-tasks');
            tasks.forEach(task => list.appendChild(activationTaskRow(task)));
            card.appendChild(list);
        } else {
            const milestones = onboarding.milestones && typeof onboarding.milestones === 'object'
                ? onboarding.milestones
                : {};
            const strip = el('div', 'sn-activation-milestones');
            [
                ['Товар', milestones.first_product],
                ['Заказ', milestones.first_order],
                ['Завершён', milestones.first_completed_order]
            ].forEach(entry => {
                const item = el('span', entry[1] ? 'is-done' : '');
                item.appendChild(el('b', '', entry[1] ? '✓' : '•'));
                item.appendChild(document.createTextNode(entry[0]));
                strip.appendChild(item);
            });
            card.appendChild(strip);
        }

        const action = onboarding.next_action;
        if (action && action.label) {
            const button = el('button', 'sn-activation-action', clean(action.label, 100));
            button.type = 'button';
            button.addEventListener('click', () => activationAction(onboarding));
            card.appendChild(button);
        }
    }

    async function hydrateActivationCard(card, token, force) {
        try {
            const onboarding = await activationPayload(force);
            if (token !== renderToken || !card.isConnected) return;
            renderActivationCard(card, onboarding);
        } catch (error) {
            if (token !== renderToken || !card.isConnected) return;
            console.warn('[seller-native] activation load failed:', error);
            renderActivationCard(card, null);
        }
    }

    function ensureHome() {
        if (nativeHome && nativeHome.isConnected) return nativeHome;
        nativeHome = el('section', 'sn-seller-home');
        nativeHome.dataset.sellerNativeHome = BUILD;
        root.insertBefore(nativeHome, root.firstChild);
        return nativeHome;
    }

    function renderHome(forceActivation) {
        const host = ensureHome();
        const value = seller();
        const token = renderToken;
        host.replaceChildren();
        const legacyDashboard = document.getElementById('profileSellerBlock');
        if (legacyDashboard) legacyDashboard.style.display = 'none';
        root.querySelectorAll('.seller-workspace-panel').forEach(panel => panel.classList.remove('is-active'));
        host.hidden = false;
        activeView = 'dashboard';
        root.dataset.sellerWorkspaceView = 'dashboard';

        const identity = el('div', 'sn-seller-identity');
        const avatar = el('div', 'sn-seller-avatar');
        const sellerIdentity = window.DZ_SELLER_IDENTITY;
        if (sellerIdentity && typeof sellerIdentity.render === 'function') sellerIdentity.render(avatar, value);
        identity.append(avatar, el('h1', '', clean(value && value.shop_name, 100) || 'Мой магазин'));
        identity.appendChild(el('p', '', `${planLabel(value && (value.effective_plan || value.plan))} · ${sellerStatusLabel(value && value.status)}`));
        host.appendChild(identity);

        host.appendChild(sectionLabel('Запуск магазина'));
        const activation = el('section', 'sn-activation-card');
        activation.appendChild(el('p', 'sn-activation-empty', 'Проверяем готовность магазина…'));
        host.appendChild(activation);
        hydrateActivationCard(activation, token, Boolean(forceActivation));

        host.appendChild(sectionLabel('Управление'));
        const management = el('div', 'sn-settings-group');
        management.append(
            settingsRow({ title: 'Товары', subtitle: 'Каталог, фото и остатки', iconName: 'products', tone: 'blue', onClick: () => openView('products') }),
            settingsRow({ title: 'Заказы', subtitle: 'Покупки и статусы', iconName: 'orders', tone: 'orange', onClick: () => openView('orders') }),
            settingsRow({ title: 'Аналитика', subtitle: 'Продажи и активность', iconName: 'stats', tone: 'purple', onClick: () => openView('stats') }),
            settingsRow({ title: 'Настройки', subtitle: 'Витрина, доставка и подписка', iconName: 'profile', tone: 'gray', onClick: () => openView('profile') })
        );
        host.appendChild(management);

        host.appendChild(sectionLabel('Магазин'));
        const actions = el('div', 'sn-settings-group');
        actions.append(
            settingsRow({ title: 'Открыть витрину', iconName: 'store', tone: 'green', onClick: () => {
                if (typeof window.openSellerLink === 'function') window.openSellerLink('shop');
            }}),
            settingsRow({ title: 'Поделиться магазином', iconName: 'share', tone: 'blue', onClick: shareShop })
        );
        host.appendChild(actions);
    }

    function hideHome() { if (nativeHome) nativeHome.hidden = true; }

    async function fetchOrders() {
        const rows = [];
        let offset = 0;
        const limit = 100;
        while (offset <= 2000) {
            const data = await post('/seller-orders', { limit, offset });
            const page = Array.isArray(data.orders) ? data.orders : [];
            rows.push(...page);
            if (!(data.pagination && data.pagination.has_more === true)) break;
            offset += limit;
        }
        return rows;
    }

    async function fetchProducts() {
        const rows = [];
        let offset = 0;
        const limit = 200;
        while (offset <= 2000) {
            const data = await post('/seller-products', { limit, offset });
            const page = Array.isArray(data.products) ? data.products : [];
            rows.push(...page);
            if (!(data.pagination && data.pagination.has_more === true)) break;
            offset += limit;
        }
        return rows;
    }

    function pageHead(title, subtitle) {
        const head = el('header', 'sn-page-head');
        head.appendChild(el('h1', '', title));
        if (subtitle) head.appendChild(el('p', '', subtitle));
        return head;
    }

    function state(title, text) {
        const block = el('div', 'sn-state');
        block.appendChild(el('strong', '', title));
        if (text) block.appendChild(el('span', '', text));
        return block;
    }

    function statusLabel(value) {
        const raw = clean(value, 80);
        if (!raw) return 'Новый';
        return raw
            .replace(/^📦\s*/u, '')
            .replace(/^🏪\s*/u, '')
            .replace(/^🚚\s*/u, '')
            .replace(/^✔️?\s*/u, '')
            .replace(/^✅\s*/u, '')
            .replace(/^❌\s*/u, '') || raw;
    }

    function statusTone(value) {
        const s = String(value || '').toLowerCase();
        if (s.includes('отмен') || s.includes('cancel')) return 'danger';
        if (s.includes('выполн') || s.includes('done')) return 'success';
        if (s.includes('отправ') || s.includes('shipped')) return 'info';
        if (s.includes('выдач')) return 'warning';
        return 'accent';
    }

    function terminalStatus(value) {
        const s = String(value || '').toLowerCase();
        return s.includes('отмен') || s.includes('cancel') || s.includes('выполн') || s.includes('done');
    }

    function dateLabel(value) {
        if (!value) return '';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return clean(value, 20).slice(0, 10);
        return date.toLocaleDateString('ru-RU', { day: '2-digit', month: 'short', year: 'numeric' });
    }

    function orderItem(item) {
        const row = el('div', 'sn-order-item');
        const media = el('div', 'sn-order-item-media');
        const photo = safeImage(item && item.photo);
        if (photo) {
            const img = el('img');
            img.src = photo;
            img.alt = '';
            img.loading = 'lazy';
            media.appendChild(img);
        } else media.appendChild(icon('products'));
        const copy = el('div', 'sn-order-item-copy');
        copy.appendChild(el('strong', '', clean(item && item.name, 120) || 'Товар'));
        const variant = [clean(item && item.size, 40), clean(item && item.color, 60)].filter(Boolean).join(' · ');
        copy.appendChild(el('span', '', variant || 'Без варианта'));
        const qty = Math.max(1, Number(item && item.qty) || 1);
        copy.appendChild(el('small', '', `${qty} шт.`));
        const price = el('div', 'sn-order-item-price', money((Number(item && item.price) || 0) * qty));
        row.append(media, copy, price);
        return row;
    }

    function detailRow(label, value, className) {
        const row = el('div', 'sn-detail-row' + (className ? ' ' + className : ''));
        row.append(el('span', '', label), el('span', 'sn-detail-value', value));
        return row;
    }

    function statusRow(order, refresh) {
        const terminal = terminalStatus(order && order.status);
        const row = el(terminal ? 'div' : 'button', 'sn-detail-row sn-status-row' + (terminal ? ' is-terminal' : ''));
        if (!terminal) row.type = 'button';
        row.appendChild(el('span', '', 'Статус'));
        const right = el('span', 'sn-detail-value');
        right.appendChild(el('span', `sn-status-value is-${statusTone(order.status)}`, statusLabel(order.status)));
        if (!terminal) right.appendChild(icon('chevron'));
        row.appendChild(right);
        if (!terminal) row.addEventListener('click', () => openStatusSheet(order, refresh));
        return row;
    }

    function orderCard(order, refresh) {
        const card = el('article', 'sn-order-card');
        const head = el('header', 'sn-order-card-head');
        const copy = el('div');
        copy.append(el('strong', '', formatOrderNumber(order.id)), el('span', '', dateLabel(order.created_at)));
        head.append(copy, el('span', `sn-status-badge is-${statusTone(order.status)}`, statusLabel(order.status)));
        card.appendChild(head);

        const items = el('div', 'sn-order-items');
        const source = Array.isArray(order.items) ? order.items : [];
        if (source.length) source.forEach(item => items.appendChild(orderItem(item)));
        else items.appendChild(state('Состав заказа не указан', ''));
        card.appendChild(items);

        const ozonBridge = renderOzonBridge(order);
        if (ozonBridge) card.appendChild(ozonBridge);

        const details = el('div', 'sn-order-details');
        const buyer = clean(order.buyer_name, 100);
        if (buyer) details.appendChild(detailRow('Покупатель', buyer));
        const delivery = clean(order.delivery_method, 100);
        if (delivery) details.appendChild(detailRow('Доставка', delivery));
        details.appendChild(statusRow(order, refresh));
        const total = el('div', 'sn-detail-row sn-order-total');
        total.append(el('strong', '', 'Итого'), el('strong', '', money(order.total)));
        details.appendChild(total);
        card.appendChild(details);
        return card;
    }

    function renderOrdersShell(panel, activeTab) {
        panel.replaceChildren(pageHead('Заказы', 'Заказы покупателей и заявки на возврат или обмен.'));
        const tabs = el('div', 'seller-order-actions');
        const ordersTab = el('button', '', 'Заказы');
        const returnsTab = el('button', '', 'Возвраты');
        ordersTab.type = returnsTab.type = 'button';
        ordersTab.setAttribute('aria-pressed', activeTab === 'orders' ? 'true' : 'false');
        returnsTab.setAttribute('aria-pressed', activeTab === 'returns' ? 'true' : 'false');
        ordersTab.addEventListener('click', () => renderOrders());
        returnsTab.addEventListener('click', () => renderSellerReturns());
        tabs.append(ordersTab, returnsTab);
        panel.appendChild(tabs);
        const list = el('div', activeTab === 'orders' ? 'sn-orders-list' : 'seller-workspace-list');
        panel.appendChild(list);
        return list;
    }

    function renderSellerReturns() {
        const panel = root.querySelector('[data-seller-workspace-panel="orders"]');
        if (!panel) return;
        ++renderToken;
        const list = renderOrdersShell(panel, 'returns');
        if (!window.DZ_SELLER_RETURNS || typeof window.DZ_SELLER_RETURNS.render !== 'function') {
            list.appendChild(state('Возвраты временно недоступны', 'Обновите страницу и попробуйте снова.'));
            return;
        }
        return window.DZ_SELLER_RETURNS.render(list, { post, node: el, stateBlock: state });
    }

    async function renderOrders() {
        const panel = root.querySelector('[data-seller-workspace-panel="orders"]');
        if (!panel) return;
        const token = ++renderToken;
        const list = renderOrdersShell(panel, 'orders');
        list.appendChild(state('Загрузка заказов…', 'Получаем данные магазина.'));
        try {
            const orders = await fetchOrders();
            if (token !== renderToken || activeView !== 'orders') return;
            list.replaceChildren();
            if (!orders.length) {
                list.appendChild(state('Заказов пока нет', 'Новые заказы появятся здесь автоматически.'));
                return;
            }
            const refresh = () => renderOrders();
            orders.forEach(order => list.appendChild(orderCard(order, refresh)));
        } catch (error) {
            if (token === renderToken) list.replaceChildren(state('Не удалось загрузить заказы', error.message || 'Попробуйте ещё раз.'));
        }
    }

    function ensureStatusOverlay() {
        if (statusOverlay && statusOverlay.isConnected) return statusOverlay;
        statusOverlay = el('div', 'sn-action-overlay');
        statusOverlay.hidden = true;
        statusOverlay.setAttribute('aria-hidden', 'true');
        statusOverlay.addEventListener('click', event => { if (event.target === statusOverlay) closeStatusSheet(); });
        document.body.appendChild(statusOverlay);
        return statusOverlay;
    }

    function closeStatusSheet() {
        if (!statusOverlay || statusOverlay.hidden) return;
        statusOverlay.classList.remove('is-open');
        statusOverlay.setAttribute('aria-hidden', 'true');
        setTimeout(() => { if (statusOverlay) statusOverlay.hidden = true; }, 180);
    }

    function openStatusSheet(order, refresh) {
        if (terminalStatus(order && order.status)) return;
        const overlay = ensureStatusOverlay();
        overlay.replaceChildren();
        const sheet = el('section', 'sn-action-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(el('div', 'sn-action-handle'));
        const title = el('div', 'sn-action-title');
        title.append(el('strong', '', 'Статус заказа'), el('span', '', formatOrderNumber(order.id)));
        sheet.appendChild(title);
        const group = el('div', 'sn-action-group');
        statusOptions(order).forEach(option => {
            const button = el('button', 'sn-action-row');
            button.type = 'button';
            const tile = el('span', 'sn-action-icon');
            tile.appendChild(icon(option.icon));
            button.append(tile, el('span', 'sn-action-copy', option.label));
            if (String(order.status || '') === option.status) {
                const check = el('span', 'sn-action-check');
                check.appendChild(icon('check'));
                button.appendChild(check);
            }
            button.addEventListener('click', async () => {
                if (String(order.status || '') === option.status) return closeStatusSheet();
                button.disabled = true;
                try {
                    await post('/update-order-status', { order_id: String(order.id || ''), status: option.status }, 15000);
                    haptic('success');
                    closeStatusSheet();
                    if (typeof refresh === 'function') await refresh();
                } catch (error) {
                    button.disabled = false;
                    haptic('error');
                    toast(error.message || 'Не удалось изменить статус');
                }
            });
            group.appendChild(button);
        });
        sheet.appendChild(group);
        const cancel = el('button', 'sn-action-cancel', 'Отмена');
        cancel.type = 'button';
        cancel.addEventListener('click', closeStatusSheet);
        sheet.appendChild(cancel);
        overlay.appendChild(sheet);
        overlay.hidden = false;
        overlay.setAttribute('aria-hidden', 'false');
        requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
    }

    function metric(label, value) {
        const cell = el('div', 'sn-metric-cell');
        cell.append(el('span', '', label), el('strong', '', value));
        return cell;
    }

    function productPhoto(product) {
        const photos = product && Array.isArray(product.photos) ? product.photos : [];
        return safeImage(product && (product.photo || photos[0]));
    }

    function topProduct(productId, stat, product) {
        const row = el('div', 'sn-top-product-row');
        const media = el('div', 'sn-top-product-media');
        const photo = productPhoto(product);
        if (photo) {
            const img = el('img');
            img.src = photo;
            img.alt = '';
            img.loading = 'lazy';
            media.appendChild(img);
        } else media.appendChild(icon('products'));
        const copy = el('div', 'sn-top-product-copy');
        copy.appendChild(el('strong', '', clean(product && product.name, 120) || `Товар #${productId}`));
        copy.appendChild(el('span', '', `${num(stat.favorite)} в избранном · ${num(stat.cart)} в корзину`));
        const value = el('div', 'sn-top-product-value');
        value.append(el('strong', '', num(stat.view)), el('span', '', 'просмотров'));
        row.append(media, copy, value);
        return row;
    }

    async function renderStats() {
        const panel = root.querySelector('[data-seller-workspace-panel="stats"]');
        if (!panel) return;
        const token = ++renderToken;
        panel.replaceChildren(pageHead('Аналитика', 'Продажи и активность карточек товаров.'));
        const stack = el('div', 'sn-analytics-stack');
        stack.appendChild(state('Считаем показатели…', 'Получаем агрегаты магазина.'));
        panel.appendChild(stack);
        try {
            const [data, products] = await Promise.all([post('/seller-analytics'), fetchProducts()]);
            if (token !== renderToken || activeView !== 'stats') return;
            const summary = data.summary && typeof data.summary === 'object' ? data.summary : {};
            const productMap = new Map(products.map(product => [String(product.id), product]));
            stack.replaceChildren();
            stack.appendChild(sectionLabel('Сводка'));
            const metrics = el('div', 'sn-metrics-group');
            metrics.append(
                metric('Заказы', num(summary.orders)),
                metric('Выручка', money(summary.revenue)),
                metric('Просмотры', num(summary.views)),
                metric('В избранном', num(summary.favorites))
            );
            stack.appendChild(metrics);

            const entries = data.product_stats && typeof data.product_stats === 'object'
                ? Object.entries(data.product_stats)
                : [];
            const ranked = entries
                .map(([productId, raw]) => ({
                    productId,
                    stat: raw && typeof raw === 'object' ? raw : {},
                    product: productMap.get(String(productId)) || null
                }))
                .filter(item => Number(item.stat.view || 0) > 0 || Number(item.stat.favorite || 0) > 0 || Number(item.stat.cart || 0) > 0 || Number(item.stat.order || 0) > 0)
                .sort((a, b) => Number(b.stat.view || 0) - Number(a.stat.view || 0))
                .slice(0, 5);
            stack.appendChild(sectionLabel('Популярные товары'));
            const group = el('div', 'sn-top-products-group');
            if (!ranked.length) group.appendChild(state('Пока недостаточно данных', 'Активность товаров появится здесь после просмотров и заказов.'));
            else ranked.forEach(item => group.appendChild(topProduct(item.productId, item.stat, item.product)));
            stack.appendChild(group);
        } catch (error) {
            if (token === renderToken) stack.replaceChildren(state('Аналитика недоступна', error.message || 'Попробуйте ещё раз.'));
        }
    }

    function sortVariantRows() {
        document.querySelectorAll('.swp-variant-grid').forEach(host => {
            const rows = Array.from(host.querySelectorAll('.swp-variant-row'));
            if (rows.length < 2) return;
            const collator = new Intl.Collator('ru', { numeric: true, sensitivity: 'base' });
            const sorted = rows.slice().sort((a, b) => {
                const sizeCompare = collator.compare(a.dataset.size || '', b.dataset.size || '');
                return sizeCompare || collator.compare(a.dataset.color || '', b.dataset.color || '');
            });
            if (rows.some((row, index) => row !== sorted[index])) sorted.forEach(row => host.appendChild(row));
        });
    }

    async function openView(view) {
        const target = VIEWS.has(view) ? view : 'dashboard';
        activeView = target;
        renderToken += 1;
        hideHome();
        haptic();

        if (target === 'dashboard') {
            await window.NEVO_SELLER_WORKSPACE.open('dashboard');
            renderHome(true);
            return;
        }
        if (target === 'products') {
            await window.NEVO_SELLER_WORKSPACE.open('products');
            if (window.NEVO_SELLER_PRODUCTS && typeof window.NEVO_SELLER_PRODUCTS.open === 'function') window.NEVO_SELLER_PRODUCTS.open();
            sortVariantRows();
            return;
        }
        if (target === 'profile') {
            await window.NEVO_SELLER_WORKSPACE.open('profile');
            if (window.NEVO_SELLER_PROFILE && typeof window.NEVO_SELLER_PROFILE.open === 'function') window.NEVO_SELLER_PROFILE.open();
            return;
        }
        await window.NEVO_SELLER_WORKSPACE.open(target);
        activeView = target;
        if (target === 'orders') await renderOrders();
        if (target === 'stats') await renderStats();
    }

    function visible() {
        if (!root || !root.isConnected || root.style.display === 'none') return false;
        try { return getComputedStyle(root).display !== 'none'; } catch (_) { return true; }
    }

    function syncVisibility() {
        const isVisible = visible();
        document.body.classList.toggle('nevo-seller-native-active', isVisible);
        if (!isVisible) {
            hideHome();
            closeStatusSheet();
            return;
        }
        const view = root.dataset.sellerWorkspaceView || 'dashboard';
        if (view === 'dashboard') {
            const editor = document.querySelector('.swp-editor-overlay.is-open');
            if (editor) {
                const close = editor.querySelector('.swp-editor-close');
                if (close) close.click();
                setTimeout(() => openView('products'), 0);
                return;
            }
            activeView = 'dashboard';
            renderHome();
        } else {
            activeView = VIEWS.has(view) ? view : activeView;
            hideHome();
        }
    }

    function installNavigation() {
        previousOpenSellerLink = window.openSellerLink;
        window.openSellerLink = function (type) {
            if (type === 'admin' || type === 'dashboard') return void openView('dashboard');
            if (type === 'products' || type === 'orders' || type === 'stats' || type === 'profile') return void openView(type);
            if (type === 'add') {
                openView('products').then(() => {
                    if (window.NEVO_SELLER_PRODUCTS && typeof window.NEVO_SELLER_PRODUCTS.add === 'function') window.NEVO_SELLER_PRODUCTS.add();
                });
                return;
            }
            if (typeof previousOpenSellerLink === 'function') return previousOpenSellerLink.apply(this, arguments);
        };
    }

    function deepLink() {
        const params = new URLSearchParams(location.search);
        if (params.get('workspace') !== 'seller') return;
        const requested = params.get('tab') || 'dashboard';
        const target = VIEWS.has(requested) ? requested : 'dashboard';
        let tries = 0;
        const run = () => {
            tries += 1;
            if (visible() && seller()) return void openView(target);
            if (tries < 120) setTimeout(run, 100);
        };
        run();
    }

    function install() {
        if (installed) return true;
        root = document.getElementById('sellerWorkspacePage');
        if (!root || !window.NEVO_SELLER_WORKSPACE || !window.NEVO_SELLER_PRODUCTS || !window.NEVO_SELLER_PROFILE || typeof window.openSellerLink !== 'function') return false;
        installed = true;
        addStyle();
        root.classList.add('nevo-seller-telegram-native');
        root.dataset.sellerTelegramNativeBuild = BUILD;
        ensureHome();
        installNavigation();
        new MutationObserver(syncVisibility).observe(root, {
            attributes: true,
            attributeFilter: ['style', 'class']
        });
        syncVisibility();
        sortVariantRows();
        deepLink();
        window.NEVO_SELLER_TELEGRAM = Object.freeze({
            build: BUILD,
            open: openView,
            refresh: () => openView(activeView)
        });
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 220) setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[seller-native] Seller Workspace modules were not ready');
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    else boot(0);
})();