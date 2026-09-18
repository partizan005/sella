/* DZ UI-16B.6 — Telegram-native seller center summary.
 * Reuses seller identity and metrics already loaded by marketplace-app.js.
 * No network requests and no authorization decisions live here.
 */
(function () {
    'use strict';

    const BUILD = 'UI16B.6';
    let observer = null;

    function metricLabel(rawValue, singular, paucal, plural) {
        const digits = String(rawValue == null ? '' : rawValue).replace(/[^0-9]/g, '');
        const value = Number(digits);
        if (!digits || !Number.isFinite(value)) return plural;
        const mod10 = value % 10;
        const mod100 = value % 100;
        if (mod100 >= 11 && mod100 <= 14) return plural;
        if (mod10 === 1) return singular;
        if (mod10 >= 2 && mod10 <= 4) return paucal;
        return plural;
    }

    function makeMetric(className, iconName, valueId, labelText) {
        const item = document.createElement('div');
        item.className = `dz-profile-seller-summary-item ${className}`;

        const icon = document.createElement('span');
        icon.className = 'dz-profile-seller-summary-icon';
        const iconNode = document.createElement('i');
        iconNode.dataset.dzIcon = iconName;
        iconNode.setAttribute('aria-hidden', 'true');
        icon.appendChild(iconNode);

        const copy = document.createElement('span');
        copy.className = 'dz-profile-seller-summary-copy';
        const value = document.createElement('strong');
        value.id = valueId;
        value.textContent = '—';
        const label = document.createElement('small');
        label.textContent = labelText;
        copy.append(value, label);

        item.append(icon, copy);
        return item;
    }

    function makeStatus() {
        const item = document.createElement('div');
        item.className = 'dz-profile-seller-summary-item dz-profile-seller-summary-status';

        const dot = document.createElement('span');
        dot.className = 'dz-profile-seller-status-dot';
        dot.setAttribute('aria-hidden', 'true');

        const copy = document.createElement('span');
        copy.className = 'dz-profile-seller-summary-copy';
        const title = document.createElement('strong');
        title.id = 'dzProfileSellerStatus';
        title.textContent = 'Магазин';
        const detail = document.createElement('small');
        detail.id = 'dzProfileSellerStatusDetail';
        detail.textContent = 'Проверяем статус';
        copy.append(title, detail);

        item.append(dot, copy);
        return item;
    }

    function syncMetrics() {
        const productSource = document.getElementById('profileSellerProducts');
        const orderSource = document.getElementById('profileSellerOrders');
        const productTarget = document.getElementById('dzProfileSellerProducts');
        const orderTarget = document.getElementById('dzProfileSellerOrders');
        const productLabel = productTarget && productTarget.nextElementSibling;
        const orderLabel = orderTarget && orderTarget.nextElementSibling;

        const products = String((productSource && productSource.textContent) || '—').trim() || '—';
        const orders = String((orderSource && orderSource.textContent) || '—').trim() || '—';

        if (productTarget) productTarget.textContent = products;
        if (orderTarget) orderTarget.textContent = orders;
        if (productLabel) productLabel.textContent = metricLabel(products, 'товар', 'товара', 'товаров');
        if (orderLabel) orderLabel.textContent = metricLabel(orders, 'заказ', 'заказа', 'заказов');
    }

    function syncStatus() {
        const seller = window._currentSellerProfile || null;
        const title = document.getElementById('dzProfileSellerStatus');
        const detail = document.getElementById('dzProfileSellerStatusDetail');
        const dot = document.querySelector('#profilePage .dz-profile-seller-status-dot');
        if (!title || !detail || !dot) return;

        const active = Boolean(
            seller
            && seller.active === true
            && String(seller.status || 'active').toLowerCase() === 'active'
        );
        title.textContent = active ? 'Магазин активен' : 'Требует внимания';
        detail.textContent = active ? 'Работает' : 'Проверьте магазин';
        dot.classList.toggle('is-inactive', !active);
    }

    function syncVisibility() {
        const entry = document.getElementById('profileSellerEntry');
        const hub = document.querySelector('#profilePage .dz-profile-seller-hub');
        const summary = hub && hub.querySelector('.dz-profile-seller-summary');
        const verified = Boolean(entry && !entry.hidden);
        if (hub) hub.classList.toggle('has-verified-seller', verified);
        if (summary) summary.hidden = !verified;
        if (verified) {
            syncMetrics();
            syncStatus();
        }
    }

    function connectSources() {
        if (observer) observer.disconnect();
        const products = document.getElementById('profileSellerProducts');
        const orders = document.getElementById('profileSellerOrders');
        const entry = document.getElementById('profileSellerEntry');
        const sources = [products, orders, entry].filter(Boolean);
        if (!sources.length) return;

        observer = new MutationObserver(() => {
            syncMetrics();
            syncStatus();
            syncVisibility();
        });
        if (products) observer.observe(products, { childList: true, characterData: true, subtree: true });
        if (orders) observer.observe(orders, { childList: true, characterData: true, subtree: true });
        if (entry) observer.observe(entry, { attributes: true, attributeFilter: ['hidden'] });
    }

    function ensureSellerSummary() {
        const hub = document.querySelector('#profilePage .dz-profile-seller-hub');
        const entry = document.getElementById('profileSellerEntry');
        const tariffs = hub && hub.querySelector('[data-dz-compliance-link="tariffs"]');
        const documents = hub && hub.querySelector('[data-dz-compliance-link="documents"]');
        if (!hub || !entry || !tariffs || !documents) return null;

        const title = entry.querySelector('.nevo-ref-seller-entry-copy strong');
        const subtitle = entry.querySelector('.nevo-ref-seller-entry-copy small');
        if (title) title.textContent = 'Центр продавца';
        if (subtitle) subtitle.textContent = 'Товары, заказы и магазин';

        let summary = hub.querySelector('.dz-profile-seller-summary');
        if (!summary) {
            summary = document.createElement('div');
            summary.className = 'dz-profile-seller-summary';
            summary.setAttribute('aria-label', 'Сводка продавца');
            summary.append(
                makeMetric('is-products', 'package', 'dzProfileSellerProducts', 'товаров'),
                makeMetric('is-orders', 'receipt-text', 'dzProfileSellerOrders', 'заказов'),
                makeStatus()
            );
            entry.insertAdjacentElement('afterend', summary);
        }

        let actions = hub.querySelector('.dz-profile-seller-actions');
        if (!actions) {
            actions = document.createElement('div');
            actions.className = 'dz-profile-seller-actions';
            hub.appendChild(actions);
        }

        const tariffTitle = tariffs.querySelector('strong');
        if (tariffTitle) tariffTitle.textContent = 'Тарифы';
        actions.appendChild(tariffs);
        actions.appendChild(documents);

        connectSources();
        syncMetrics();
        syncStatus();
        syncVisibility();
        if (window.DZ_ICONS) window.DZ_ICONS.render(document);
        document.documentElement.dataset.dzProfileSellerHub = BUILD;
        return hub;
    }

    function mount() {
        const mounted = ensureSellerSummary();
        if (!mounted) {
            requestAnimationFrame(ensureSellerSummary);
            return false;
        }
        return true;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', mount, { once: true });
    } else {
        mount();
    }

    window.DZ_PROFILE_SELLER_HUB = Object.freeze({
        build: BUILD,
        mount,
        sync: syncVisibility,
    });
})();
