(function () {
    'use strict';

    const BUILD = 'PILOT5.1';

    function sellers() {
        try {
            const getter = window.DZ_SUPERADMIN_SELLERS;
            const rows = typeof getter === 'function' ? getter() : [];
            return Array.isArray(rows) ? rows : [];
        } catch (_) {
            return [];
        }
    }

    function el(tag, className, text) {
        const item = document.createElement(tag);
        if (className) item.className = className;
        if (text !== undefined && text !== null) item.textContent = String(text);
        return item;
    }

    function text(value, fallback = 'Не указано') {
        const result = String(value == null ? '' : value).trim();
        return result || fallback;
    }

    function money(value) {
        const amount = Number(value || 0);
        return (Number.isFinite(amount) ? amount : 0).toLocaleString('ru-RU') + ' ₽';
    }

    function shortDate(value) {
        if (!value) return '—';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return '—';
        return date.toLocaleDateString('ru-RU', { day: '2-digit', month: 'short', year: 'numeric' });
    }

    function planLabel(value) {
        const plan = String(value || 'free').toLowerCase();
        if (plan === 'basic') return 'Start';
        if (plan === 'pro') return 'Growth';
        if (plan === 'vip') return 'Legacy VIP';
        return 'Free';
    }

    function statusLabel(value) {
        const status = String(value || '').toLowerCase();
        if (status === 'active') return 'Активен';
        if (status === 'pending') return 'На модерации';
        if (status === 'blocked') return 'Заблокирован';
        return text(value, '—');
    }

    function initials(value) {
        if (typeof window.DZ_STORE_INITIALS === 'function') {
            return window.DZ_STORE_INITIALS(value);
        }
        const source = text(value, 'DZ').split(/\s+/).filter(Boolean);
        return ((source[0] || 'D')[0] + (source[1] || source[0] || 'Z')[0]).toUpperCase().slice(0, 2);
    }

    function badge(label, extra) {
        return el('span', 'seller-preview-badge' + (extra ? ' ' + extra : ''), label);
    }

    function section(title, aside) {
        const wrapper = el('section', 'seller-preview-section');
        const head = el('div', 'seller-preview-section-head');
        head.appendChild(el('strong', '', title));
        if (aside) head.appendChild(el('span', '', aside));
        wrapper.appendChild(head);
        return wrapper;
    }

    function addFact(grid, label, value) {
        const row = el('div', 'seller-preview-fact');
        row.append(el('span', '', label), el('strong', '', text(value)));
        grid.appendChild(row);
    }

    function renderIdentity(root, seller, onboarding) {
        const box = el('section', 'seller-preview-identity');
        box.appendChild(el('div', 'seller-preview-avatar', initials(seller.shop_name || seller.name)));
        const copy = el('div', 'seller-preview-identity-copy');
        copy.appendChild(el('strong', '', text(seller.shop_name, 'Магазин')));
        const username = String(seller.username || '').replace(/^@/, '');
        copy.appendChild(el('span', '', text(seller.name, '—') + (username ? ' · @' + username : '')));
        const badges = el('div', 'seller-preview-badges');
        badges.appendChild(badge(planLabel(seller.plan)));
        badges.appendChild(badge(statusLabel(seller.status)));
        if (onboarding && onboarding.founding_seller) {
            const number = Number(onboarding.founding_seller_number || 0);
            badges.appendChild(badge(number > 0 ? 'Founding #' + number : 'Founding Seller', 'is-founding'));
        }
        copy.appendChild(badges);
        box.appendChild(copy);
        root.appendChild(box);
    }

    function renderOnboarding(root, onboarding) {
        const box = section(onboarding && onboarding.stage_title ? onboarding.stage_title : 'Запуск магазина', onboarding ? (Number(onboarding.launch_done || 0) + ' / ' + Number(onboarding.launch_total || 5) + ' · ' + Math.round(Number(onboarding.progress || 0)) + '%') : '—');
        if (!onboarding) {
            box.appendChild(el('div', 'seller-preview-empty', 'Прогресс запуска недоступен'));
            root.appendChild(box);
            return;
        }
        const progress = el('div', 'seller-preview-progress');
        const bar = el('span');
        bar.style.width = Math.max(0, Math.min(100, Number(onboarding.progress || 0))) + '%';
        progress.appendChild(bar);
        box.appendChild(progress);
        const blocker = onboarding.next_blocker;
        box.appendChild(el('div', 'seller-preview-fact',
            'Ready: ' + (onboarding.launch_complete ? 'да' : 'нет') +
            ' · ' + Number(onboarding.counts && onboarding.counts.blocking_products || 0) +
            ' блокирующих товаров · ' +
            (onboarding.founding_seller
                ? 'Founding #' + Number(onboarding.founding_seller_number || 0)
                : 'Pilot10: нет')));
        if (blocker && blocker.detail) {
            box.appendChild(el('div', 'seller-preview-fact', text(blocker.detail)));
        }
        const tasks = el('div', 'seller-preview-checklist');
        (Array.isArray(onboarding.tasks) ? onboarding.tasks : []).forEach(task => {
            const row = el('div', 'seller-preview-check' + (task && task.done ? ' is-done' : ''));
            row.appendChild(el('span', 'seller-preview-check-state', task && task.done ? '✓' : '•'));
            const copy = el('div');
            copy.appendChild(el('strong', '', text(task && task.title, 'Шаг')));
            copy.appendChild(el('small', '', text(task && task.detail, '')));
            row.appendChild(copy);
            tasks.appendChild(row);
        });
        box.appendChild(tasks);
        root.appendChild(box);
    }

    function renderMetrics(root, metrics) {
        const box = section('Показатели', 'Read-only');
        const grid = el('div', 'seller-preview-metrics');
        [
            [Number(metrics.products || 0), 'товаров'],
            [Number(metrics.published_products || 0), 'в продаже'],
            [Number(metrics.stock_units || 0), 'остаток'],
            [Number(metrics.orders || 0), 'заказов'],
            [Number(metrics.active_orders || 0), 'не отменены'],
            [money(metrics.revenue), 'оборот']
        ].forEach(([value, label]) => {
            const item = el('div');
            item.append(el('strong', '', value), el('span', '', label));
            grid.appendChild(item);
        });
        box.appendChild(grid);
        root.appendChild(box);
    }

    function renderFacts(root, seller, fulfillment) {
        const box = section('Профиль и получение');
        const grid = el('div', 'seller-preview-facts');
        addFact(grid, 'Telegram ID владельца', seller.telegram_id);
        addFact(grid, 'Контакт для заказов', seller.phone);
        addFact(grid, 'Доставка', fulfillment.delivery_info);
        addFact(grid, 'Самовывоз', [fulfillment.pickup_city, fulfillment.pickup_address].filter(Boolean).join(', '));
        addFact(grid, 'Возврат', fulfillment.return_policy);
        box.appendChild(grid);
        root.appendChild(box);
    }

    function renderProducts(root, products) {
        const rows = Array.isArray(products) ? products : [];
        const box = section('Последние товары', 'до 8');
        const list = el('div', 'seller-preview-list');
        if (!rows.length) list.appendChild(el('div', 'seller-preview-empty', 'Товаров пока нет'));
        rows.forEach(product => {
            const row = el('div', 'seller-preview-row');
            const left = el('div');
            left.append(el('strong', '', text(product.name, 'Товар')), el('small', '', text(product.brand, 'Без бренда') + ' · остаток ' + Number(product.stock || 0)));
            const right = el('div', 'seller-preview-row-end');
            right.append(el('strong', '', money(product.price)), el('span', product.published ? 'is-positive' : 'is-muted', product.published ? 'Опубликован' : 'Скрыт'));
            row.append(left, right);
            list.appendChild(row);
        });
        box.appendChild(list);
        root.appendChild(box);
    }

    function renderOrders(root, orders) {
        const rows = Array.isArray(orders) ? orders : [];
        const box = section('Последние заказы', 'до 5');
        const list = el('div', 'seller-preview-list');
        if (!rows.length) list.appendChild(el('div', 'seller-preview-empty', 'Заказов пока нет'));
        rows.forEach(order => {
            const row = el('div', 'seller-preview-row');
            const left = el('div');
            left.append(el('strong', '', '№ ' + text(order.id, '—')), el('small', '', shortDate(order.created_at)));
            const right = el('div', 'seller-preview-row-end');
            right.append(el('strong', '', money(order.total)), el('span', '', text(order.status, 'Без статуса')));
            row.append(left, right);
            list.appendChild(row);
        });
        box.appendChild(list);
        root.appendChild(box);
    }

    function openStorefront(slug, sellerId) {
        const safeSlug = String(slug || '').trim();
        if (!safeSlug) {
            if (typeof window.showToast === 'function') window.showToast('У магазина пока нет публичной ссылки');
            return;
        }
        const url = new URL('./index.html', window.location.href);
        url.searchParams.set('shop', safeSlug);
        url.searchParams.set('source', 'superadmin_preview');
        const safeSellerId = String(sellerId || '').trim();
        if (safeSellerId) url.searchParams.set('seller_preview', safeSellerId);
        window.location.assign(url.href);
    }

    function openSellerWorkspace(sellerId) {
        const safeSellerId = String(sellerId || '').trim();
        if (!safeSellerId) {
            if (typeof window.showToast === 'function') window.showToast('У магазина нет корректного ID');
            return;
        }
        const url = new URL('./admin.html', window.location.href);
        url.searchParams.set('seller_id', safeSellerId);
        url.searchParams.set('source', 'superadmin_seller_support');
        window.location.assign(url.href);
    }

    function closeSellerPreview() {
        const overlay = document.getElementById('sellerPreviewOverlay');
        if (!overlay || overlay.hidden) return;
        overlay.classList.remove('is-visible');
        window.setTimeout(() => { overlay.hidden = true; }, 170);
    }

    function openSellerPreview(sellerId) {
        const seller = sellers().find(item => String(item.id) === String(sellerId));
        if (!seller) {
            if (typeof window.showToast === 'function') window.showToast('Продавец не найден');
            return;
        }
        const overlay = document.getElementById('sellerPreviewOverlay');
        const root = document.getElementById('sellerPreviewContent');
        const title = document.getElementById('sellerPreviewTitle');
        const storefront = document.getElementById('sellerPreviewStorefront');
        if (!overlay || !root || !title || !storefront) return;

        const preview = seller.preview && typeof seller.preview === 'object' ? seller.preview : {};
        const onboarding = seller.onboarding && typeof seller.onboarding === 'object' ? seller.onboarding : null;
        const metrics = preview.metrics && typeof preview.metrics === 'object' ? preview.metrics : {};
        const fulfillment = preview.fulfillment && typeof preview.fulfillment === 'object' ? preview.fulfillment : {};

        title.textContent = text(seller.shop_name, 'Просмотр продавца');
        root.replaceChildren();
        renderIdentity(root, seller, onboarding);
        renderOnboarding(root, onboarding);
        renderMetrics(root, metrics);
        renderFacts(root, seller, fulfillment);
        renderProducts(root, preview.products);
        renderOrders(root, preview.orders);

        const note = el('div', 'seller-preview-security-note');
        note.appendChild(el('span', 'seller-preview-security-icon', '✓'));
        note.appendChild(el('span', '', 'Предпросмотр остаётся read-only. «Управлять магазином» открывает отдельный Seller Workspace с superadmin-сессией и явно выбранным магазином; действия пишутся в audit как действия superadmin.'));
        root.appendChild(note);

        storefront.onclick = () => openStorefront(seller.slug, seller.id);
        const adminButton = document.getElementById('sellerPreviewAdmin');
        if (adminButton) adminButton.onclick = () => openSellerWorkspace(seller.id);
        overlay.hidden = false;
        window.requestAnimationFrame(() => overlay.classList.add('is-visible'));
        try { window.DZ_ICONS && window.DZ_ICONS.render(overlay); } catch (_) {}
        try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback && window.Telegram.WebApp.HapticFeedback.impactOccurred('light'); } catch (_) {}
    }

    function requestedPreviewSellerId() {
        try {
            return String(new URLSearchParams(window.location.search).get('preview_seller') || '').trim();
        } catch (_) {
            return '';
        }
    }

    function restoreRequestedPreview() {
        const sellerId = requestedPreviewSellerId();
        if (!sellerId) return;
        let attempts = 0;
        let sellersTabRequested = false;
        const timer = window.setInterval(() => {
            attempts += 1;
            const main = document.getElementById('mainContent');
            if (main && !main.hidden && !sellersTabRequested && typeof window.switchTab === 'function') {
                sellersTabRequested = true;
                window.switchTab('sellers');
            }
            const seller = sellers().find(item => String(item.id) === sellerId);
            if (seller) {
                window.clearInterval(timer);
                openSellerPreview(sellerId);
                try {
                    const cleanUrl = new URL(window.location.href);
                    cleanUrl.searchParams.delete('preview_seller');
                    window.history.replaceState(null, '', cleanUrl.href);
                } catch (_) {}
                return;
            }
            if (attempts >= 80) window.clearInterval(timer);
        }, 125);
    }

    window.openSellerPreview = openSellerPreview;
    window.openSellerWorkspace = openSellerWorkspace;
    window.closeSellerPreview = closeSellerPreview;
    window.DZ_SUPERADMIN_SELLER_PREVIEW_BUILD = BUILD;
    restoreRequestedPreview();

    document.getElementById('sellerPreviewOverlay')?.addEventListener('click', event => {
        if (event.target && event.target.id === 'sellerPreviewOverlay') closeSellerPreview();
    });
    window.addEventListener('keydown', event => {
        if (event.key === 'Escape') closeSellerPreview();
    });
})();
