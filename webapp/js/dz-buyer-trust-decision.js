/* Stage P2.12D — Buyer Trust & Product Decision Layer.
 * Presentation only. Trusted /public-catalog remains seller/product authority.
 * P2.16D extends the already-composed presentation runtime with a vertical
 * Product Detail disclosure flow. It adds no data or mutation authority.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12D.0';
    const PRODUCT_DETAIL_BUILD = 'P2.16D.0';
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

    function disclosureGroup() {
        return document.getElementById('productInfoTabs');
    }

    function disclosureItem(name) {
        const group = disclosureGroup();
        return group ? group.querySelector(`[data-product-disclosure="${name}"]`) : null;
    }

    function reviewSummaryText(product) {
        const count = Math.max(0, Number(product && product._reviewCount) || 0);
        const rating = Number(product && product._avgStars || 0);
        if (count > 0 && Number.isFinite(rating) && rating > 0) {
            return `${rating.toFixed(1)} · ${count} ${pluralReviews(count)}`;
        }
        return 'Отзывов пока нет';
    }

    function updateProductReviewDisclosure(product) {
        const summary = document.getElementById('productReviewsInlineSummary');
        const meta = document.getElementById('productReviewsDisclosureMeta');
        const text = reviewSummaryText(product || window._openProduct || null);
        if (summary) summary.textContent = text;
        if (meta) meta.textContent = text;
    }

    function makeDisclosureItem(options) {
        const item = document.createElement('section');
        item.className = 'dz-product-disclosure';
        item.dataset.productDisclosure = options.name;

        const trigger = document.createElement('button');
        trigger.type = 'button';
        trigger.className = 'dz-product-disclosure-trigger';
        trigger.dataset.productDisclosureTrigger = options.name;
        trigger.setAttribute('aria-expanded', 'false');
        if (options.compatTab) trigger.dataset.productInfoTab = options.compatTab;

        const icon = document.createElement('span');
        icon.className = 'dz-product-disclosure-icon';
        const iconNode = document.createElement('i');
        iconNode.setAttribute('data-lucide', options.icon);
        iconNode.setAttribute('aria-hidden', 'true');
        icon.appendChild(iconNode);

        const label = document.createElement('span');
        label.className = 'dz-product-disclosure-label';
        label.textContent = options.label;

        const trailing = document.createElement('span');
        trailing.className = 'dz-product-disclosure-trailing';
        if (options.metaId) {
            const meta = document.createElement('small');
            meta.id = options.metaId;
            meta.className = 'dz-product-disclosure-meta';
            trailing.appendChild(meta);
        }
        const chevron = document.createElement('i');
        chevron.className = 'dz-product-disclosure-chevron';
        chevron.setAttribute('data-lucide', 'chevron-down');
        chevron.setAttribute('aria-hidden', 'true');
        trailing.appendChild(chevron);
        trigger.append(icon, label, trailing);

        const panel = options.panel;
        panel.classList.add('dz-product-disclosure-panel');
        panel.hidden = true;
        panel.setAttribute('aria-hidden', 'true');

        trigger.addEventListener('click', () => {
            toggleProductInfoDisclosure(options.name, { userInitiated: true });
        });
        item.append(trigger, panel);
        return item;
    }

    function makeReviewsPanel() {
        const panel = document.createElement('div');
        panel.className = 'dz-product-reviews-inline';
        panel.dataset.productInfoPanel = 'reviews';

        const summary = document.createElement('div');
        summary.id = 'productReviewsInlineSummary';
        summary.className = 'dz-product-reviews-inline-summary';

        const note = document.createElement('p');
        note.textContent = 'Отзывы публикуются после подтверждённой покупки.';

        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'dz-product-reviews-open';
        button.textContent = 'Смотреть все отзывы';
        button.addEventListener('click', () => {
            if (typeof window.openReviewsPage === 'function') window.openReviewsPage();
        });

        panel.append(summary, note, button);
        return panel;
    }

    function ensureProductDisclosure(product) {
        const group = disclosureGroup();
        if (!group) return false;

        if (group.dataset.dzProductDisclosure === PRODUCT_DETAIL_BUILD) {
            const descriptionItem = disclosureItem('description');
            const description = document.getElementById('productDescription');
            const hasDescription = Boolean(description && clean(
                document.getElementById('productDescriptionText')?.textContent,
                4000
            ));
            if (descriptionItem) descriptionItem.hidden = !hasDescription;
            updateProductReviewDisclosure(product);
            return true;
        }

        const description = document.getElementById('productDescription');
        const detailsPanel = document.getElementById('productInfoPanelDetails');
        const deliveryPanel = document.getElementById('productInfoPanelDelivery');
        const returnsPanel = document.getElementById('productInfoPanelReturns');
        if (!description || !detailsPanel || !deliveryPanel || !returnsPanel) return false;

        description.classList.add('dz-product-description-content');
        detailsPanel.classList.add('dz-product-characteristics-content');
        deliveryPanel.classList.add('dz-product-delivery-content');
        returnsPanel.classList.add('dz-product-returns-content');

        const descriptionItem = makeDisclosureItem({
            name: 'description',
            label: 'Описание',
            icon: 'align-left',
            panel: description
        });
        const detailsItem = makeDisclosureItem({
            name: 'details',
            label: 'Характеристики',
            icon: 'list-checks',
            panel: detailsPanel,
            compatTab: 'details'
        });
        const deliveryItem = makeDisclosureItem({
            name: 'delivery',
            label: 'Доставка',
            icon: 'truck',
            panel: deliveryPanel,
            compatTab: 'delivery'
        });
        const returnsItem = makeDisclosureItem({
            name: 'returns',
            label: 'Обмен и возврат',
            icon: 'rotate-ccw',
            panel: returnsPanel,
            compatTab: 'returns'
        });
        const reviewsItem = makeDisclosureItem({
            name: 'reviews',
            label: 'Отзывы',
            icon: 'star',
            panel: makeReviewsPanel(),
            metaId: 'productReviewsDisclosureMeta'
        });

        group.replaceChildren(
            descriptionItem,
            detailsItem,
            deliveryItem,
            returnsItem,
            reviewsItem
        );
        group.classList.add('dz-product-disclosure-list');
        group.dataset.dzProductDisclosure = PRODUCT_DETAIL_BUILD;
        group.setAttribute('aria-label', 'Информация о товаре');

        const hasDescription = Boolean(clean(
            document.getElementById('productDescriptionText')?.textContent,
            4000
        ));
        descriptionItem.hidden = !hasDescription;
        updateProductReviewDisclosure(product);

        const hasDetails = Boolean(document.querySelector('#productSpecsRows .product-specs-row'));
        const defaultSection = hasDescription ? 'description' : (hasDetails ? 'details' : 'delivery');
        toggleProductInfoDisclosure(defaultSection, { forceOpen: true, silent: true });
        return true;
    }

    function toggleProductInfoDisclosure(name, options = {}) {
        const allowed = new Set(['description', 'details', 'delivery', 'returns', 'reviews']);
        const targetName = allowed.has(name) ? name : 'description';
        const group = disclosureGroup();
        if (!group || group.dataset.dzProductDisclosure !== PRODUCT_DETAIL_BUILD) return false;

        const target = disclosureItem(targetName);
        if (!target || target.hidden) return false;
        const wasOpen = target.classList.contains('is-open');
        const shouldOpen = options.forceOpen === true || !wasOpen;

        group.querySelectorAll('[data-product-disclosure]').forEach(item => {
            const trigger = item.querySelector('[data-product-disclosure-trigger]');
            const panel = item.querySelector('.dz-product-disclosure-panel');
            const open = item === target && shouldOpen;
            item.classList.toggle('is-open', open);
            if (trigger) trigger.setAttribute('aria-expanded', open ? 'true' : 'false');
            if (panel) {
                panel.hidden = !open;
                panel.setAttribute('aria-hidden', open ? 'false' : 'true');
            }
        });

        if (options.userInitiated && typeof window.hapticSelection === 'function') {
            window.hapticSelection();
        }
        if (shouldOpen && options.scroll && typeof target.scrollIntoView === 'function') {
            target.scrollIntoView({
                block: 'nearest',
                behavior: prefersReducedMotion() ? 'auto' : 'smooth'
            });
        }
        if (!options.silent) updateProductReviewDisclosure(window._openProduct || null);
        return shouldOpen;
    }

    function patchInfoNavigation() {
        const original = window.activateProductInfoTab;
        if (typeof original !== 'function' || original.__dzP216dDisclosureAdapter) return;
        const wrapped = function (name) {
            const group = disclosureGroup();
            if (!group || group.dataset.dzProductDisclosure !== PRODUCT_DETAIL_BUILD) {
                return original.apply(this, arguments);
            }
            const target = ['details', 'delivery', 'returns'].includes(name) ? name : 'details';
            return toggleProductInfoDisclosure(target, { forceOpen: true, scroll: true });
        };
        wrapped.__dzP216dDisclosureAdapter = true;
        wrapped.__dzP216dOriginal = original;
        window.activateProductInfoTab = wrapped;
    }

    function patchReviewSummaryRefresh() {
        const original = window._refreshStarsRow;
        if (typeof original !== 'function' || original.__dzP216dReviewRefresh) return;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            updateProductReviewDisclosure(window._openProduct || null);
            return result;
        };
        wrapped.__dzP216dReviewRefresh = true;
        wrapped.__dzP216dOriginal = original;
        window._refreshStarsRow = wrapped;
    }

    function render(product) {
        if (!product) return;
        ensurePanel(product);
        harmonizeDelivery(product);
        harmonizeReturns(product);
        ensureProductDisclosure(product);
        updateProductReviewDisclosure(product);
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
        patchInfoNavigation();
        patchReviewSummaryRefresh();
        patchOpenProductDetail();
        const page = document.getElementById('productPage');
        if (page && page.style.display === 'block' && window._openProduct) {
            render(window._openProduct);
        }
        document.documentElement.dataset.dzBuyerTrustDecision = BUILD;
        document.documentElement.dataset.dzProductDetail = PRODUCT_DETAIL_BUILD;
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

    window.toggleProductInfoDisclosure = toggleProductInfoDisclosure;
    window.DZ_BUYER_TRUST_DECISION = Object.freeze({
        build: BUILD,
        productDetailBuild: PRODUCT_DETAIL_BUILD,
        refresh: apply,
        renderCurrent: () => render(window._openProduct || null),
        toggleProductInfoDisclosure
    });
})();
