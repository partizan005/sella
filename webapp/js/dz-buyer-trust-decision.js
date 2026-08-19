/* Stage P2.12D — Buyer Trust & Product Decision Layer.
 * Presentation only. Trusted /public-catalog remains seller/product authority.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12D.0';
    let patched = false;

    function isMarketplacePage() {
        const path = String(window.location?.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function clean(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 300);
    }

    function sellerFor(product) {
        const seller = product && product.sellers;
        return seller && typeof seller === 'object' ? seller : {};
    }

    function pluralReviews(value) {
        const count = Math.max(0, Number(value) || 0);
        const mod10 = count % 10;
        const mod100 = count % 100;
        if (mod10 === 1 && mod100 !== 11) return 'отзыв';
        if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 'отзыва';
        return 'отзывов';
    }

    function prefersReducedMotion() {
        try {
            return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
        } catch (_) {
            return false;
        }
    }

    function makeIcon(name) {
        const wrap = document.createElement('span');
        wrap.className = 'dz-trust-row-icon';
        const icon = document.createElement('i');
        icon.setAttribute('data-lucide', name);
        icon.setAttribute('aria-hidden', 'true');
        wrap.appendChild(icon);
        return wrap;
    }

    function makeRow(options) {
        const interactive = typeof options.onClick === 'function';
        const row = document.createElement(interactive ? 'button' : 'div');
        row.className = 'dz-trust-row';
        if (interactive) {
            row.type = 'button';
            row.addEventListener('click', options.onClick);
            if (options.ariaLabel) row.setAttribute('aria-label', options.ariaLabel);
        }

        const copy = document.createElement('span');
        copy.className = 'dz-trust-row-copy';
        const title = document.createElement('strong');
        title.textContent = options.title;
        const detail = document.createElement('small');
        detail.textContent = options.detail;
        copy.append(title, detail);

        row.append(makeIcon(options.icon), copy);
        if (interactive) {
            const arrow = document.createElement('i');
            arrow.className = 'dz-trust-row-arrow';
            arrow.setAttribute('data-lucide', 'chevron-right');
            arrow.setAttribute('aria-hidden', 'true');
            row.appendChild(arrow);
        }
        return row;
    }

    function openSellerStorefront() {
        const shopName = document.getElementById('productShopName');
        if (shopName && typeof shopName.onclick === 'function') {
            shopName.click();
        }
    }

    function openInfoTab(name) {
        if (typeof window.activateProductInfoTab === 'function') {
            window.activateProductInfoTab(name);
            const tabs = document.getElementById('productInfoTabs');
            if (tabs && typeof tabs.scrollIntoView === 'function') {
                tabs.scrollIntoView({
                    block: 'nearest',
                    behavior: prefersReducedMotion() ? 'auto' : 'smooth'
                });
            }
        }
    }

    function sellerReviewDetail(seller) {
        const count = Math.max(0, Number(seller.reviews_count) || 0);
        const rating = Number(seller.rating_avg || seller.rating || 0);
        if (count > 0 && Number.isFinite(rating) && rating > 0) {
            return `${rating.toFixed(1)} · ${count} подтверждённых ${pluralReviews(count)}`;
        }
        return 'Подтверждённых отзывов пока нет';
    }

    function deliveryDetail(seller) {
        const hasDelivery = Boolean(clean(seller.delivery_info, 1000));
        const city = clean(seller.pickup_city, 80);
        const address = clean(seller.pickup_address, 240);
        const hasPickup = Boolean(city && address);
        if (hasDelivery && hasPickup) return `Условия указаны · самовывоз, ${city}`;
        if (hasDelivery) return 'Продавец указал условия доставки';
        if (hasPickup) return `Самовывоз, ${city} · доставка согласуется`;
        return 'Детали доставки согласуются после оформления';
    }

    function returnDetail(seller) {
        return clean(seller.return_policy, 1000)
            ? 'Продавец указал условия возврата'
            : 'Условия возврата пока не указаны';
    }

    function ensurePanel(product) {
        const seller = sellerFor(product);
        const contact = document.getElementById('productContactBtn');
        const summary = document.querySelector('#productPage .nv-product-summary');
        const anchor = contact || summary;
        if (!anchor || !anchor.parentNode) return;

        let panel = document.getElementById('dzBuyerTrustPanel');
        if (!panel) {
            panel = document.createElement('section');
            panel.id = 'dzBuyerTrustPanel';
            panel.className = 'dz-buyer-trust-panel';
            panel.dataset.build = BUILD;
            panel.setAttribute('aria-label', 'Информация о покупке');
            anchor.insertAdjacentElement('afterend', panel);
        } else if (contact && panel.previousElementSibling !== contact) {
            contact.insertAdjacentElement('afterend', panel);
        }

        panel.replaceChildren();

        const head = document.createElement('div');
        head.className = 'dz-trust-head';
        const headIcon = makeIcon('shield-check');
        headIcon.classList.add('dz-trust-head-icon');
        const headCopy = document.createElement('span');
        const headTitle = document.createElement('strong');
        headTitle.textContent = 'О покупке';
        const headSub = document.createElement('small');
        headSub.textContent = 'Главное перед оформлением заказа';
        headCopy.append(headTitle, headSub);
        head.append(headIcon, headCopy);
        panel.appendChild(head);

        const shopName = clean(seller.shop_name, 100) || 'Магазин DZ';
        panel.appendChild(makeRow({
            icon: 'store',
            title: shopName,
            detail: sellerReviewDetail(seller),
            onClick: clean(seller.slug, 140) ? openSellerStorefront : null,
            ariaLabel: `Открыть магазин ${shopName}`
        }));

        panel.appendChild(makeRow({
            icon: 'truck',
            title: 'Доставка',
            detail: deliveryDetail(seller),
            onClick: () => openInfoTab('delivery'),
            ariaLabel: 'Открыть условия доставки'
        }));

        panel.appendChild(makeRow({
            icon: 'rotate-ccw',
            title: 'Возврат',
            detail: returnDetail(seller),
            onClick: () => openInfoTab('returns'),
            ariaLabel: 'Открыть условия возврата'
        }));

        const note = document.createElement('div');
        note.className = 'dz-trust-order-note';
        const noteIcon = document.createElement('i');
        noteIcon.setAttribute('data-lucide', 'info');
        noteIcon.setAttribute('aria-hidden', 'true');
        const noteText = document.createElement('span');
        noteText.textContent = 'DZ фиксирует заказ. Оплату и детали получения вы согласуете с продавцом.';
        note.append(noteIcon, noteText);
        panel.appendChild(note);
    }

    function harmonizeDelivery(product) {
        const seller = sellerFor(product);
        const body = document.getElementById('productDeliveryBody');
        if (!body) return;

        body.querySelectorAll('.product-delivery-label').forEach(label => {
            if (clean(label.textContent, 80) !== 'Доставка Озон') return;
            const content = label.parentElement;
            if (!content) return;
            Array.from(content.childNodes).forEach(node => {
                if (node !== label && node.parentNode === content) content.removeChild(node);
            });
            content.append(document.createTextNode(
                'Пункт выдачи и детали доставки согласуются с продавцом после оформления заказа.'
            ));
        });

        const existing = body.querySelector('[data-dz-delivery-fallback]');
        const hasSellerDelivery = Boolean(clean(seller.delivery_info, 1000));
        if (hasSellerDelivery) {
            if (existing && existing.parentNode) existing.parentNode.removeChild(existing);
            return;
        }
        if (existing) return;

        const fallback = document.createElement('div');
        fallback.className = 'dz-trust-policy-fallback';
        fallback.dataset.dzDeliveryFallback = '1';
        const icon = document.createElement('i');
        icon.setAttribute('data-lucide', 'circle-info');
        icon.setAttribute('aria-hidden', 'true');
        const text = document.createElement('span');
        text.textContent = 'Продавец пока не указал отдельные условия доставки.';
        fallback.append(icon, text);
        body.prepend(fallback);
    }

    function harmonizeReturns(product) {
        const seller = sellerFor(product);
        if (clean(seller.return_policy, 1000)) return;
        const returnText = document.getElementById('productReturnText');
        if (!returnText) return;
        returnText.textContent = 'Продавец пока не указал условия возврата. Уточните их до оформления заказа.';
    }

    function render(product) {
        if (!product) return;
        ensurePanel(product);
        harmonizeDelivery(product);
        harmonizeReturns(product);
        try {
            if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
            } else if (typeof window.renderLucide === 'function') {
                window.renderLucide();
            }
        } catch (_) {}
    }

    function patchOpenProductDetail() {
        const original = window.openProductDetail;
        if (typeof original !== 'function' || original.__dzP212dWrapped) return;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            const product = window._openProduct || arguments[0] || null;
            window.queueMicrotask(() => render(product));
            return result;
        };
        wrapped.__dzP212dWrapped = true;
        wrapped.__dzP212dOriginal = original;
        window.openProductDetail = wrapped;
        patched = true;
    }

    function apply() {
        if (!isMarketplacePage()) return;
        patchOpenProductDetail();
        const page = document.getElementById('productPage');
        if (page && page.style.display === 'block' && window._openProduct) {
            render(window._openProduct);
        }
        document.documentElement.dataset.dzBuyerTrustDecision = BUILD;
    }

    function boot() {
        apply();
        if (!patched) {
            window.setTimeout(apply, 100);
            window.setTimeout(apply, 300);
        }
    }

    if (document.readyState === 'complete') boot();
    else window.addEventListener('load', boot, { once: true });

    window.DZ_BUYER_TRUST_DECISION = Object.freeze({
        build: BUILD,
        refresh: apply,
        renderCurrent: () => render(window._openProduct || null)
    });
})();
