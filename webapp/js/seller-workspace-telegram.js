/* Stage 16.2F — Telegram-native Seller Workspace convergence.
 * Presentation/routing only. Seller authority remains on trusted backend APIs.
 * P2.15B exposes existing authorized fulfillment fields in seller order cards,
 * adds local status filtering and a clear fulfillment hierarchy without adding
 * a second order mutation path or changing backend authority.
 */
(function () {
    'use strict';

    const BUILD = '16.2F.1';
    const P2_15B_BUILD = 'P2.15B.0';
    const VIEWS = new Set(['dashboard', 'products', 'orders', 'stats', 'profile']);
    const STATUS_OPTIONS = Object.freeze([
        { code: 'assembly', label: 'В сборке', status: '📦 В сборке', icon: 'box' },
        { code: 'ready', label: 'Готов к выдаче', status: '🏪 Готов к выдаче', icon: 'store' },
        { code: 'shipped', label: 'Отправлен', status: '🚚 Отправлен', icon: 'truck' },
        { code: 'done', label: 'Выполнен', status: '✔️ Выполнен', icon: 'check' }
    ]);
    const ORDER_FILTERS = Object.freeze([
        { code: 'all', label: 'Все' },
        { code: 'pending', label: 'Новые' },
        { code: 'assembly', label: 'В сборке' },
        { code: 'ready', label: 'К выдаче' },
        { code: 'shipped', label: 'Отправлены' },
        { code: 'done', label: 'Выполнены' },
        { code: 'cancelled', label: 'Отменены' }
    ]);
    const ALLOWED_NEXT_CODES = Object.freeze({
        pending: Object.freeze(['assembly']),
        assembly: Object.freeze(['ready', 'shipped']),
        ready: Object.freeze(['done']),
        shipped: Object.freeze(['done'])
    });
    const CANCELLED_STATUS = '❌ Отменён';

    let installed = false;
    let root = null;
    let nativeHome = null;
    let statusOverlay = null;
    let previousOpenSellerLink = null;
    let activeView = 'dashboard';
    let activeOrderFilter = 'all';
    let renderToken = 0;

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
        const paths = {
            products: '<path d="M6 8h12l1 12H5L6 8Z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
            orders: '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v8l8 4 8-4V8M12 12v8"/>',
            stats: '<path d="M4 20V12M10 20V5M16 20v-9M22 20V8"/>',
            profile: '<path d="M4 10v10h16V10M3 4h18l-1 6a3 3 0 0 1-5 1.8A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.2A3 3 0 0 1 4 10L3 4Z"/>',
            store: '<path d="M4 10v10h16V10M3 4h18l-1 6a3 3 0 0 1-5 1.8A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.2A3 3 0 0 1 4 10L3 4Z"/>',
            share: '<path d="M12 3v12M8 7l4-4 4 4"/><path d="M5 11v8h14v-8"/>',
            user: '<circle cx="12" cy="8" r="3"/><path d="M5 20a7 7 0 0 1 14 0"/>',
            phone: '<path d="M7 3h3l1.5 4-2 1.5a14 14 0 0 0 6 6L17 12.5l4 1.5v3a3 3 0 0 1-3 3C10.3 20 4 13.7 4 6a3 3 0 0 1 3-3Z"/>',
            pin: '<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
            card: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 9h18M7 15h4"/>',
            box: '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v8l8 4 8-4V8M12 12v8"/>',
            truck: '<path d="M3 6h11v10H3zM14 10h4l3 3v3h-7z"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
            check: '<path d="m5 12 4 4L19 6"/>',
            cancel: '<path d="M6 6l12 12M18 6 6 18"/>',
            chevron: '<path d="m9 6 6 6-6 6"/>'
        };
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('aria-hidden', 'true');
        svg.innerHTML = paths[name] || paths.products;
        return svg;
    }

    function addStyle() {
        if (document.querySelector('link[data-nevo-seller-telegram-native]')) return;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = './css/seller-workspace-telegram.css?v=' + encodeURIComponent(P2_15B_BUILD);
        link.dataset.nevoSellerTelegramNative = P2_15B_BUILD;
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
        if (plan === 'basic') return 'Бизнес';
        if (plan === 'pro') return 'Pro';
        if (plan === 'vip') return 'VIP';
        return plan || 'Старт';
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

    function ensureHome() {
        if (nativeHome && nativeHome.isConnected) return nativeHome;
        nativeHome = el('section', 'sn-seller-home');
        nativeHome.dataset.sellerNativeHome = BUILD;
        root.insertBefore(nativeHome, root.firstChild);
        return nativeHome;
    }

    function renderHome() {
        const host = ensureHome();
        const value = seller();
        host.replaceChildren();
        const legacyDashboard = document.getElementById('profileSellerBlock');
        if (legacyDashboard) legacyDashboard.style.display = 'none';
        root.querySelectorAll('.seller-workspace-panel').forEach(panel => panel.classList.remove('is-active'));
        host.hidden = false;
        activeView = 'dashboard';
        root.dataset.sellerWorkspaceView = 'dashboard';

        const identity = el('div', 'sn-seller-identity');
        const avatar = el('div', 'sn-seller-avatar');
        const logoUrl = safeImage(value && value.logo);
        if (logoUrl) {
            const img = el('img');
            img.src = logoUrl;
            img.alt = '';
            avatar.appendChild(img);
        } else avatar.textContent = (clean(value && value.shop_name, 1) || 'D').toUpperCase();
        identity.append(avatar, el('h1', '', clean(value && value.shop_name, 100) || 'Мой магазин'));
        identity.appendChild(el('p', '', `${planLabel(value && value.plan)} · ${sellerStatusLabel(value && value.status)}`));
        host.appendChild(identity);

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

    function statusCode(value) {
        const s = String(value || '').trim().toLowerCase();
        if (s.includes('отмен') || s.includes('cancel')) return 'cancelled';
        if (s.includes('выполн') || s.includes('done') || s.includes('completed')) return 'done';
        if (s.includes('выдач') || s.includes('ready')) return 'ready';
        if (s.includes('отправ') || s.includes('shipped')) return 'shipped';
        if (s.includes('сбор') || s.includes('accepted') || s.includes('принят') || s.includes('assembly')) return 'assembly';
        return 'pending';
    }

    function deliveryLabel(value) {
        const key = clean(value, 40).toLowerCase();
        const labels = {
            pickup: 'Самовывоз',
            ozon: 'Ozon Доставка',
            cdek: 'СДЭК'
        };
        return labels[key] || clean(value, 100) || 'Не указано';
    }

    function paymentLabel(value) {
        const key = clean(value, 40).toLowerCase();
        const labels = {
            online: 'Онлайн',
            on_delivery: 'При получении',
            ask_seller: 'Согласовать с покупателем'
        };
        return labels[key] || clean(value, 100) || 'Не указано';
    }

    function nextFulfillmentStep(order) {
        const code = statusCode(order && order.status);
        const delivery = clean(order && order.delivery_method, 40).toLowerCase();
        if (code === 'pending') return 'Начать сборку';
        if (code === 'assembly') {
            return delivery === 'pickup' ? 'Подготовить к выдаче' : 'Передать в доставку';
        }
        if (code === 'ready') return 'Выдать покупателю';
        if (code === 'shipped') return 'После получения — завершить';
        return '';
    }

    function allowedStatusOptions(value) {
        const allowed = ALLOWED_NEXT_CODES[statusCode(value)] || [];
        return STATUS_OPTIONS.filter(option => allowed.includes(option.code));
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
        const code = statusCode(value);
        return code === 'cancelled' || code === 'done';
    }

    function dateLabel(value) {
        if (!value) return '';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return clean(value, 24).slice(0, 16);
        return date.toLocaleString('ru-RU', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    }

    function matchesOrderFilter(order, code) {
        return code === 'all' || statusCode(order && order.status) === code;
    }

    function orderFilters(orders, onSelect) {
        const host = el('nav', 'sn-order-filters');
        host.setAttribute('aria-label', 'Фильтр заказов по статусу');
        ORDER_FILTERS.forEach(filter => {
            const count = orders.filter(order => matchesOrderFilter(order, filter.code)).length;
            const button = el('button', 'sn-order-filter');
            button.type = 'button';
            button.dataset.orderFilter = filter.code;
            button.setAttribute('aria-pressed', filter.code === activeOrderFilter ? 'true' : 'false');
            if (filter.code === activeOrderFilter) button.classList.add('is-active');
            button.append(el('span', 'sn-order-filter-label', filter.label), el('span', 'sn-order-filter-count', String(count)));
            button.addEventListener('click', () => {
                if (activeOrderFilter === filter.code) return;
                activeOrderFilter = filter.code;
                host.querySelectorAll('.sn-order-filter').forEach(node => {
                    const active = node.dataset.orderFilter === activeOrderFilter;
                    node.classList.toggle('is-active', active);
                    node.setAttribute('aria-pressed', active ? 'true' : 'false');
                });
                haptic();
                if (typeof onSelect === 'function') onSelect();
            });
            host.appendChild(button);
        });
        return host;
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

    function fulfillmentLine(iconName, value, options) {
        const row = el('div', 'sn-fulfillment-line');
        const glyph = el('span', 'sn-fulfillment-icon');
        glyph.appendChild(icon(iconName));
        const text = clean(value, options && options.max ? options.max : 240) || 'Не указано';
        let copy;
        if (options && options.href) {
            copy = el('a', 'sn-fulfillment-value', text);
            copy.href = options.href;
        } else copy = el('span', 'sn-fulfillment-value', text);
        row.append(glyph, copy);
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
        const copy = el('div', 'sn-order-title');
        copy.append(el('strong', '', 'Заказ #' + clean(order.id, 60)), el('span', '', dateLabel(order.created_at)));
        head.append(copy, el('span', `sn-status-badge is-${statusTone(order.status)}`, statusLabel(order.status)));
        card.appendChild(head);

        const items = el('div', 'sn-order-items');
        const source = Array.isArray(order.items) ? order.items : [];
        if (source.length) source.forEach(item => items.appendChild(orderItem(item)));
        else items.appendChild(state('Состав заказа не указан', ''));
        card.appendChild(items);

        const fulfillment = el('div', 'sn-fulfillment');
        const buyer = clean(order.buyer_name, 100);
        if (buyer) fulfillment.appendChild(fulfillmentLine('user', buyer, { max: 100 }));

        const phone = clean(order.buyer_phone, 30);
        if (phone) {
            const dial = phone.replace(/[^\d+]/g, '');
            fulfillment.appendChild(fulfillmentLine('phone', phone, { max: 30, href: dial ? `tel:${dial}` : '' }));
        }

        const deliveryKey = clean(order.delivery_method, 40).toLowerCase();
        fulfillment.appendChild(fulfillmentLine(deliveryKey === 'pickup' ? 'store' : 'truck', deliveryLabel(order.delivery_method), { max: 100 }));

        const address = clean(order.buyer_address, 240);
        if (address) fulfillment.appendChild(fulfillmentLine('pin', address, { max: 240 }));

        fulfillment.appendChild(fulfillmentLine('card', `Оплата: ${paymentLabel(order.payment_method)}`, { max: 120 }));
        card.appendChild(fulfillment);

        const nextStep = nextFulfillmentStep(order);
        if (nextStep) {
            const next = el('div', 'sn-next-step');
            next.append(el('span', '', 'Дальше'), el('strong', '', nextStep));
            card.appendChild(next);
        }

        const details = el('div', 'sn-order-details');
        details.appendChild(statusRow(order, refresh));
        const total = el('div', 'sn-detail-row sn-order-total');
        total.append(el('strong', '', 'Итого'), el('strong', '', money(order.total)));
        details.appendChild(total);
        card.appendChild(details);
        return card;
    }

    async function renderOrders() {
        const panel = root.querySelector('[data-seller-workspace-panel="orders"]');
        if (!panel) return;
        const token = ++renderToken;
        panel.replaceChildren(pageHead('Заказы', ''));
        const list = el('div', 'sn-orders-list');
        list.appendChild(state('Загрузка заказов…', 'Получаем данные магазина.'));
        panel.appendChild(list);
        try {
            const orders = await fetchOrders();
            if (token !== renderToken || activeView !== 'orders') return;
            list.remove();
            if (!orders.length) {
                panel.appendChild(state('Заказов пока нет', 'Новые заказы появятся здесь автоматически.'));
                return;
            }
            const filteredList = el('div', 'sn-orders-list');
            const refresh = () => renderOrders();
            const paint = () => {
                filteredList.replaceChildren();
                const rows = orders.filter(order => matchesOrderFilter(order, activeOrderFilter));
                if (!rows.length) {
                    filteredList.appendChild(state('Здесь пока пусто', 'Заказов с таким статусом сейчас нет.'));
                    return;
                }
                rows.forEach(order => filteredList.appendChild(orderCard(order, refresh)));
            };
            const filters = orderFilters(orders, paint);
            panel.append(filters, filteredList);
            paint();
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

    async function transitionOrderStatus(order, status, button, refresh) {
        if (!order || !order.id || !button) return false;
        button.disabled = true;
        try {
            await post('/update-order-status', {
                order_id: String(order.id),
                status
            }, 15000);
            haptic('success');
            closeStatusSheet();
            if (typeof refresh === 'function') await refresh();
            return true;
        } catch (error) {
            button.disabled = false;
            haptic('error');
            toast(error.message || 'Не удалось изменить статус');
            return false;
        }
    }

    function openCancelConfirmation(order, refresh) {
        if (terminalStatus(order && order.status)) return;
        const overlay = ensureStatusOverlay();
        overlay.replaceChildren();
        const sheet = el('section', 'sn-action-sheet');
        sheet.setAttribute('role', 'alertdialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(el('div', 'sn-action-handle'));
        const title = el('div', 'sn-action-title');
        title.append(
            el('strong', '', 'Отменить заказ?'),
            el('span', '', 'Заказ #' + clean(order.id, 60) + ' будет завершён. Остатки товаров восстановит сервер.')
        );
        sheet.appendChild(title);

        const confirm = el('button', 'sn-action-cancel', 'Отменить заказ');
        confirm.type = 'button';
        confirm.style.color = 'var(--nv-danger, #ff3b30)';
        confirm.addEventListener('click', () => transitionOrderStatus(order, CANCELLED_STATUS, confirm, refresh));
        sheet.appendChild(confirm);

        const back = el('button', 'sn-action-cancel', 'Назад');
        back.type = 'button';
        back.addEventListener('click', () => openStatusSheet(order, refresh));
        sheet.appendChild(back);

        overlay.appendChild(sheet);
        overlay.hidden = false;
        overlay.setAttribute('aria-hidden', 'false');
        requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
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
        title.append(el('strong', '', 'Статус заказа'), el('span', '', '#' + clean(order.id, 60)));
        sheet.appendChild(title);
        const group = el('div', 'sn-action-group');
        allowedStatusOptions(order && order.status).forEach(option => {
            const button = el('button', 'sn-action-row');
            button.type = 'button';
            const tile = el('span', 'sn-action-icon');
            tile.appendChild(icon(option.icon));
            button.append(tile, el('span', 'sn-action-copy', option.label));
            button.addEventListener('click', () => transitionOrderStatus(order, option.status, button, refresh));
            group.appendChild(button);
        });
        sheet.appendChild(group);

        const cancelOrder = el('button', 'sn-action-cancel', 'Отменить заказ');
        cancelOrder.type = 'button';
        cancelOrder.style.color = 'var(--nv-danger, #ff3b30)';
        cancelOrder.addEventListener('click', () => openCancelConfirmation(order, refresh));
        sheet.appendChild(cancelOrder);

        const close = el('button', 'sn-action-cancel', 'Закрыть');
        close.type = 'button';
        close.addEventListener('click', closeStatusSheet);
        sheet.appendChild(close);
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
            renderHome();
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
        root.dataset.dzSellerOrderFulfillment = P2_15B_BUILD;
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
            fulfillmentBuild: P2_15B_BUILD,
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