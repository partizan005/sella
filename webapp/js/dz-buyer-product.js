/* DZ Buyer Product — canonical PDP presentation adapter. */
(function () {
    'use strict';

    const BUILD = 'PILOT3.1.6B.2';
    const INFO_ICONS = Object.freeze({
        details: 'info',
        delivery: 'truck',
        returns: 'rotate-ccw'
    });

    function syncAccent() {
        const root = document.documentElement;
        root.style.removeProperty('--dz-pdp-primary');
        root.style.setProperty('--dz-telegram-blue', 'var(--nevo-system-blue, #007aff)');
    }

    function swapClass(node, legacyName, dzName) {
        if (!node) return;
        if (legacyName) node.classList.remove(legacyName);
        if (dzName) node.classList.add(dzName);
    }

    function migrateLegacyClasses() {
        const page = document.getElementById('productPage');
        if (!page) return;

        swapClass(page.querySelector('.nv-product-media, .dz-product-media'), 'nv-product-media', 'dz-product-media');
        swapClass(document.getElementById('productImg'), 'product-detail-img', 'dz-product-media-frame');

        const info = page.querySelector('.product-detail-info, .dz-product-info');
        swapClass(info, 'product-detail-info', 'dz-product-info');
        swapClass(page.querySelector('.nv-product-summary, .dz-product-summary'), 'nv-product-summary', 'dz-product-summary');
        swapClass(document.getElementById('productBrand'), 'product-detail-brand', 'dz-product-brand');
        swapClass(document.getElementById('productName'), 'product-detail-name', 'dz-product-name');
        swapClass(document.getElementById('productPrice'), 'product-detail-price', 'dz-product-price');

        const seller = document.getElementById('productContactBtn');
        if (seller?.classList.contains('product-seller-contact') || seller?.classList.contains('dz-product-seller')) {
            swapClass(seller, 'product-seller-contact', 'dz-product-seller');
            swapClass(seller.querySelector('.product-seller-contact-icon, .dz-product-seller-icon'), 'product-seller-contact-icon', 'dz-product-seller-icon');
            swapClass(seller.querySelector('.product-seller-contact-copy, .dz-product-seller-copy'), 'product-seller-contact-copy', 'dz-product-seller-copy');
            swapClass(seller.querySelector('.product-seller-contact-arrow, .dz-product-seller-arrow'), 'product-seller-contact-arrow', 'dz-product-seller-arrow');
        }

        swapClass(document.getElementById('productOptions'), 'nv-product-options', 'dz-product-options');
        swapClass(document.getElementById('productDescription'), 'product-description-card', 'dz-product-description');
        swapClass(document.getElementById('productDescriptionTitle'), 'product-description-title', 'dz-product-description-title');
        swapClass(document.getElementById('productDescriptionText'), 'product-description-text', 'dz-product-description-text');
        swapClass(document.getElementById('productDescriptionToggle'), 'product-description-toggle', 'dz-product-description-toggle');

        const infoGroup = document.getElementById('productInfoTabs');
        swapClass(infoGroup, 'product-info-tabs', 'dz-product-info-group');
        swapClass(infoGroup?.querySelector('.product-info-tablist, .dz-product-info-list'), 'product-info-tablist', 'dz-product-info-list');
        infoGroup?.querySelectorAll('[data-product-info-tab]').forEach(button => swapClass(button, 'product-info-tab', 'dz-product-info-row'));
        infoGroup?.querySelectorAll('[data-product-info-panel]').forEach(panel => swapClass(panel, 'product-info-panel', 'dz-product-info-panel'));
    }

    function sellerRecord(product) {
        return product?.sellers && typeof product.sellers === 'object' ? product.sellers : null;
    }

    function sellerField(product, field) {
        const seller = sellerRecord(product);
        return String(seller?.[field] ?? product?.[field] ?? '').trim();
    }

    function shopName(product) {
        const seller = sellerRecord(product);
        return String(seller?.shop_name || product?.shop_name || product?.seller_name || '').trim();
    }

    function createSellerStoreButton() {
        const button = document.createElement('button');
        button.id = 'productSellerStoreBtn';
        button.className = 'dz-product-seller-store';
        button.type = 'button';

        const icon = document.createElement('span');
        icon.className = 'dz-product-seller-store-icon';
        icon.setAttribute('aria-hidden', 'true');

        const copy = document.createElement('span');
        copy.className = 'dz-product-seller-store-copy';
        const strong = document.createElement('strong');
        const small = document.createElement('small');
        small.textContent = 'Магазин на DZ';
        copy.append(strong, small);

        const arrow = document.createElement('span');
        arrow.className = 'dz-product-seller-store-arrow';
        arrow.setAttribute('aria-hidden', 'true');
        arrow.textContent = '›';

        button.append(icon, copy, arrow);
        return button;
    }

    function ensureSellerActions() {
        let actions = document.getElementById('productSellerActions');
        let storeButton = document.getElementById('productSellerStoreBtn');
        if (!actions) {
            const options = document.getElementById('productOptions');
            if (!options?.parentNode) return null;
            actions = document.createElement('div');
            actions.id = 'productSellerActions';
            actions.className = 'dz-product-seller-actions';
            options.parentNode.insertBefore(actions, options);
        }
        if (!storeButton) {
            storeButton = createSellerStoreButton();
            actions.appendChild(storeButton);
        }
        return { actions, storeButton };
    }

    function resetSellerActions() {
        const actions = document.getElementById('productSellerActions');
        const storeButton = document.getElementById('productSellerStoreBtn');
        if (storeButton) {
            const icon = storeButton.querySelector('.dz-product-seller-store-icon');
            const strong = storeButton.querySelector('.dz-product-seller-store-copy strong');
            if (icon) icon.textContent = '';
            if (strong) strong.textContent = '';
            storeButton.onclick = null;
            storeButton.disabled = true;
            storeButton.hidden = true;
            storeButton.removeAttribute('aria-label');
        }
        if (!actions) return;
        delete actions.dataset.dzSellerActions;
        actions.hidden = true;
    }

    function decorateSellerContact(contactButton, name) {
        if (!contactButton) return;
        contactButton.classList.remove('product-seller-contact', 'dz-product-seller', 'dz-product-seller-message');
        contactButton.classList.add('dz-product-seller-question');
        contactButton.dataset.dzSellerMessage = 'true';
        const label = contactButton.querySelector('.dz-product-seller-question-copy strong');
        if (label) label.textContent = 'Вопрос продавцу';
        contactButton.setAttribute(
            'aria-label',
            name ? `Задать вопрос продавцу ${name}` : 'Задать вопрос продавцу'
        );
    }

    async function storefrontRouting() {
        const ready = () => {
            const routing = window.DZ_STORES_ROUTING;
            return routing && typeof routing.openStorefront === 'function' ? routing : null;
        };
        const immediate = ready();
        if (immediate) return immediate;

        const deadline = Date.now() + 1200;
        while (Date.now() < deadline) {
            await new Promise(resolve => window.setTimeout(resolve, 40));
            const routing = ready();
            if (routing) return routing;
        }
        return null;
    }

    async function openProductSellerShop(product) {
        const seller = sellerRecord(product);
        const slug = String(seller?.slug || product?.shop_slug || '').trim();
        if (!slug) return false;

        const routing = await storefrontRouting();
        if (!routing) {
            if (typeof window.showToast === 'function') {
                window.showToast('Магазин пока недоступен');
            }
            return false;
        }

        const store = Object.assign({}, seller || {}, {
            slug,
            shop_name: shopName(product) || seller?.shop_name || 'Магазин'
        });
        const opened = await routing.openStorefront(store, {
            origin: 'pdp',
            returnProduct: product
        });
        if (!opened && typeof window.showToast === 'function') {
            window.showToast('Не удалось открыть магазин');
        }
        return opened;
    }

    function decorateSeller(product) {
        const contactButton = document.getElementById('productContactBtn');
        const name = shopName(product);
        decorateSellerContact(contactButton, name);

        if (!name) {
            resetSellerActions();
            return;
        }

        const seller = sellerRecord(product);
        const slug = String(seller?.slug || product?.shop_slug || '').trim();
        const sellerActions = ensureSellerActions();
        if (!sellerActions) return;
        const { actions, storeButton } = sellerActions;
        const icon = storeButton.querySelector('.dz-product-seller-store-icon');
        const strong = storeButton.querySelector('.dz-product-seller-store-copy strong');

        if (icon) {
            const identity = window.DZ_SELLER_IDENTITY;
            if (identity && typeof identity.render === 'function') {
                identity.render(icon, {
                    shop_name: name,
                    logo: sellerField(product, 'logo')
                });
            } else {
                icon.textContent = typeof window.DZ_STORE_INITIALS === 'function'
                    ? window.DZ_STORE_INITIALS(name)
                    : (Array.from(name)[0] || 'D').toUpperCase();
            }
        }
        if (strong) strong.textContent = name;
        storeButton.hidden = false;
        storeButton.disabled = !slug;
        storeButton.setAttribute('aria-label', slug ? `Открыть магазин ${name}` : `Магазин ${name}`);
        storeButton.onclick = storeButton.disabled ? null : () => { void openProductSellerShop(product); };

        actions.dataset.dzSellerActions = 'true';
        actions.hidden = false;
    }

    function decorateRating() {
        const rating = document.getElementById('productStarsRow');
        if (!rating) return;
        const text = rating.textContent.trim().toLocaleLowerCase('ru-RU');
        rating.classList.toggle('dz-no-social-proof', !text || text.includes('нет отзывов') || text.includes('пока нет отзывов'));
    }

    function syncSelectedColorTitle(color = '') {
        const title = document.getElementById('colorsTitle');
        if (!title) return;
        const active = document.querySelector('#productColors [data-variant-color].active');
        const selected = String(color || active?.dataset.variantColor || '').trim();
        title.textContent = selected ? `Цвет · ${selected}` : 'Цвет';
    }

    function decorateVariants() {
        document.querySelectorAll('#productSizes .dz-product-size-option[data-variant-size]').forEach(button => {
            const size = String(button.dataset.variantSize || '').trim();
            if (size) {
                button.removeAttribute('title');
                button.setAttribute('aria-label', button.disabled ? `Размер ${size}, недоступен` : `Размер ${size}`);
            }
        });

        const colors = document.getElementById('productColors');
        if (!colors) return;
        const buttons = Array.from(colors.querySelectorAll('.dz-product-color-option[data-variant-color]'));
        buttons.forEach(button => {
            const color = String(button.dataset.variantColor || '').trim();
            if (color) {
                button.removeAttribute('title');
                button.setAttribute('aria-label', button.disabled ? `Цвет ${color}, недоступен` : `Цвет ${color}`);
            }
        });
        colors.classList.toggle('dz-has-many-colors', buttons.length > 4);
        syncSelectedColorTitle();

        if (colors.dataset.dzColorTitleBound !== 'true') {
            colors.dataset.dzColorTitleBound = 'true';
            colors.addEventListener('click', event => {
                const button = event.target.closest('[data-variant-color]');
                if (!button || button.disabled) return;
                const color = String(button.dataset.variantColor || '').trim();
                window.queueMicrotask(() => syncSelectedColorTitle(color));
            });
        }
    }

    function currentMediaIndex(frame) {
        const dots = Array.from(frame.querySelectorAll('.photo-dot'));
        const active = dots.findIndex(dot => dot.classList.contains('active'));
        return active >= 0 ? active : 0;
    }

    function syncHeroAspect(frame = document.getElementById('productImg')) {
        if (!frame) return;
        const slides = Array.from(frame.querySelectorAll('.photo-slide'));
        if (!slides.length) {
            frame.style.removeProperty('aspect-ratio');
            return;
        }
        const index = Math.min(currentMediaIndex(frame), slides.length - 1);
        const media = slides[index]?.querySelector('img, video');
        if (!media) return;

        const apply = () => {
            const width = Number(media.naturalWidth || media.videoWidth || 0);
            const height = Number(media.naturalHeight || media.videoHeight || 0);
            if (width <= 0 || height <= 0) return;
            frame.style.aspectRatio = `${width} / ${height}`;
            frame.dataset.dzHeroMediaIndex = String(index);
        };

        const ready = media.tagName === 'IMG'
            ? Boolean(media.complete && media.naturalWidth > 0)
            : Number(media.readyState || 0) >= 1;
        if (ready) {
            apply();
            return;
        }
        media.addEventListener(media.tagName === 'IMG' ? 'load' : 'loadedmetadata', apply, { once: true });
    }

    function bindHeroMedia() {
        const frame = document.getElementById('productImg');
        if (!frame) return;
        if (frame.dataset.dzHeroMediaBound !== 'true') {
            frame.dataset.dzHeroMediaBound = 'true';
            frame.addEventListener('click', event => {
                if (!event.target.closest('.photo-dot')) return;
                window.queueMicrotask(() => syncHeroAspect(frame));
            });
        }
        const slider = frame.querySelector('.photo-slider');
        if (slider && slider.dataset.dzHeroAspectBound !== 'true') {
            slider.dataset.dzHeroAspectBound = 'true';
            slider.addEventListener('transitionend', () => syncHeroAspect(frame));
        }
        frame.querySelectorAll('img, video').forEach(media => {
            if (media.dataset.dzHeroAspectBound === 'true') return;
            media.dataset.dzHeroAspectBound = 'true';
            const eventName = media.tagName === 'IMG' ? 'load' : 'loadedmetadata';
            media.addEventListener(eventName, () => syncHeroAspect(frame), { once: true });
        });
        syncHeroAspect(frame);
    }

    function ensureInfoIcon(button, iconName) {
        let icon = button.querySelector('.dz-product-info-icon');
        if (icon) return icon;
        icon = document.createElement('span');
        icon.className = 'dz-product-info-icon';
        icon.setAttribute('aria-hidden', 'true');
        if (!window.DZ_ICONS || typeof window.DZ_ICONS.create !== 'function') {
            throw new Error('DZ icon authority unavailable');
        }
        icon.appendChild(window.DZ_ICONS.create(INFO_ICONS[iconName] || INFO_ICONS.details));
        button.prepend(icon);
        return icon;
    }

    function ensureInfoLabel(button, label) {
        let labelNode = button.querySelector('.dz-product-info-label');
        if (!labelNode) {
            Array.from(button.childNodes)
                .filter(node => node.nodeType === Node.TEXT_NODE)
                .forEach(node => node.remove());
            labelNode = document.createElement('span');
            labelNode.className = 'dz-product-info-label';
            button.appendChild(labelNode);
        }
        labelNode.textContent = label;
    }

    function decorateInfoRows() {
        const configs = [
            ['productInfoTabDetails', 'О товаре', 'Характеристики товара', 'details'],
            ['productInfoTabDelivery', 'Доставка', 'Сроки и способы получения', 'delivery'],
            ['productInfoTabReturns', 'Возврат и обмен', 'Условия продавца', 'returns']
        ];
        configs.forEach(([id, label, subtitle, iconName]) => {
            const button = document.getElementById(id);
            if (!button) return;
            ensureInfoIcon(button, iconName);
            ensureInfoLabel(button, label);
            button.dataset.dzSubtitle = subtitle;
        });
    }

    function activateTrustTarget(target) {
        const tab = document.getElementById(target === 'returns' ? 'productInfoTabReturns' : 'productInfoTabDelivery');
        if (!tab) return;
        tab.click();
        document.getElementById('productInfoTabs')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function createTrustRow(target, label, value) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'dz-product-trust-row';
        button.dataset.dzTrustTarget = target;
        button.setAttribute('aria-label', `${label}: ${value}`);

        const copy = document.createElement('span');
        copy.className = 'dz-product-trust-copy';
        const strong = document.createElement('strong');
        strong.textContent = label;
        const small = document.createElement('small');
        small.textContent = value;
        copy.append(strong, small);

        const arrow = document.createElement('span');
        arrow.className = 'dz-product-trust-arrow';
        arrow.setAttribute('aria-hidden', 'true');
        arrow.textContent = '›';

        button.append(copy, arrow);
        button.addEventListener('click', () => activateTrustTarget(target));
        return button;
    }

    function decorateTrustPreview(product) {
        const options = document.getElementById('productOptions');
        const description = document.getElementById('productDescription');
        if (!options || !description) return;

        const pickupCity = sellerField(product, 'pickup_city');
        const pickupAddress = sellerField(product, 'pickup_address');
        const deliveryInfo = sellerField(product, 'delivery_info');
        const returnPolicy = sellerField(product, 'return_policy');
        const pickupValue = [pickupCity, pickupAddress].filter(Boolean).join(' · ');
        const rows = [];
        if (pickupValue) {
            rows.push(['delivery', 'Получение', `Самовывоз · ${pickupValue}`]);
        } else if (deliveryInfo) {
            rows.push(['delivery', 'Получение', `Доставка · ${deliveryInfo}`]);
        }
        if (returnPolicy) rows.push(['returns', 'Возврат и обмен', returnPolicy]);

        let preview = document.getElementById('productTrustPreview');
        if (!rows.length) {
            preview?.remove();
            return;
        }
        if (!preview) {
            preview = document.createElement('section');
            preview.id = 'productTrustPreview';
            preview.className = 'dz-product-trust-preview';
            preview.setAttribute('aria-label', 'Получение и условия продавца');
        }
        preview.replaceChildren(...rows.map(row => createTrustRow(...row)));
        description.after(preview);
    }

    function ensureCheckoutTrust() {
        const payment = document.getElementById('orderPayment');
        const row = payment?.closest('.nv-form-row');
        if (!payment || !row) return;

        const label = document.querySelector('label[for="orderPayment"]');
        if (label) label.textContent = 'Предпочтительный способ';

        const optionLabels = {
            ask_seller: 'Уточнить у продавца',
            online: 'Онлайн после подтверждения',
            on_delivery: 'При получении — если доступно'
        };
        Array.from(payment.options).forEach(option => {
            const text = optionLabels[option.value];
            if (text) option.textContent = text;
        });

        const hintText = {
            ask_seller: 'Способ оплаты продавец сообщит после оформления заказа.',
            online: 'Онлайн-оплату продавец подтвердит после оформления заказа; на этом экране списания нет.',
            on_delivery: 'Оплата при получении будет доступна, если продавец подтвердит этот способ.'
        };

        let hint = document.getElementById('checkoutPaymentHint');
        if (!hint) {
            hint = document.createElement('div');
            hint.id = 'checkoutPaymentHint';
            hint.className = 'dz-checkout-payment-hint';
        }
        if (row.nextElementSibling !== hint) row.after(hint);

        const sync = () => {
            hint.hidden = false;
            hint.textContent = hintText[payment.value] || hintText.ask_seller;
        };
        if (payment.dataset.dzPaymentTrustBound !== 'true') {
            payment.dataset.dzPaymentTrustBound = 'true';
            payment.addEventListener('change', sync);
        }
        sync();
    }

    function decorate(product) {
        const page = document.getElementById('productPage');
        if (!page) return;
        syncAccent();
        migrateLegacyClasses();
        decorateSeller(product || window._openProduct || null);
        decorateRating();
        decorateVariants();
        bindHeroMedia();
        decorateInfoRows();
        decorateTrustPreview(product || window._openProduct || null);
        ensureCheckoutTrust();
        page.dataset.dzProductOwner = 'dz-buyer-product';
        delete page.dataset.dzTelegramProductPage;
    }

    window.addEventListener('dz:buyer-product-opened', event => {
        decorate(event.detail?.product || window._openProduct || null);
    });

    window.addEventListener('dz:buyer-product-media-changed', () => {
        bindHeroMedia();
    });

    function decorateAlreadyOpenProduct() {
        ensureCheckoutTrust();
        const page = document.getElementById('productPage');
        if (!window._openProduct || !page || page.style.display === 'none') return;
        decorate(window._openProduct);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => window.queueMicrotask(decorateAlreadyOpenProduct), { once: true });
    } else {
        window.queueMicrotask(decorateAlreadyOpenProduct);
    }

    document.documentElement.dataset.dzBuyerProduct = BUILD;
    window.DZ_BUYER_PRODUCT = Object.freeze({
        BUILD,
        decorate,
        syncAccent,
        syncHeroAspect,
        syncSelectedColorTitle,
        ensureCheckoutTrust
    });
})();
