/* DZ Buyer Product — canonical PDP presentation adapter. */
(function () {
    'use strict';

    const BUILD = '1.1.1';
    const DZ_TELEGRAM_BLUE = '#2aabee';
    const INFO_ICONS = Object.freeze({
        details: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M12 11v5"></path><path d="M12 8h.01"></path></svg>',
        delivery: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h11v10H3z"></path><path d="M14 10h4l3 3v3h-7z"></path><circle cx="7" cy="18" r="2"></circle><circle cx="18" cy="18" r="2"></circle></svg>',
        returns: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"></path><path d="M3 3v5h5"></path></svg>'
    });
    let installed = false;

    function syncAccent() {
        document.documentElement.style.setProperty('--dz-telegram-blue', DZ_TELEGRAM_BLUE);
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
        swapClass(seller, 'product-seller-contact', 'dz-product-seller');
        swapClass(seller?.querySelector('.product-seller-contact-icon, .dz-product-seller-icon'), 'product-seller-contact-icon', 'dz-product-seller-icon');
        swapClass(seller?.querySelector('.product-seller-contact-copy, .dz-product-seller-copy'), 'product-seller-contact-copy', 'dz-product-seller-copy');
        swapClass(seller?.querySelector('.product-seller-contact-arrow, .dz-product-seller-arrow'), 'product-seller-contact-arrow', 'dz-product-seller-arrow');

        const options = document.getElementById('productOptions');
        swapClass(options, 'nv-product-options', 'dz-product-options');

        const description = document.getElementById('productDescription');
        swapClass(description, 'product-description-card', 'dz-product-description');
        swapClass(document.getElementById('productDescriptionTitle'), 'product-description-title', 'dz-product-description-title');
        swapClass(document.getElementById('productDescriptionText'), 'product-description-text', 'dz-product-description-text');
        swapClass(document.getElementById('productDescriptionToggle'), 'product-description-toggle', 'dz-product-description-toggle');

        const infoGroup = document.getElementById('productInfoTabs');
        swapClass(infoGroup, 'product-info-tabs', 'dz-product-info-group');
        swapClass(infoGroup?.querySelector('.product-info-tablist, .dz-product-info-list'), 'product-info-tablist', 'dz-product-info-list');
        infoGroup?.querySelectorAll('[data-product-info-tab]').forEach(button => swapClass(button, 'product-info-tab', 'dz-product-info-row'));
        infoGroup?.querySelectorAll('[data-product-info-panel]').forEach(panel => swapClass(panel, 'product-info-panel', 'dz-product-info-panel'));
    }

    function initials(value) {
        const words = String(value || '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
        const result = words.map(word => Array.from(word)[0] || '').join('').toUpperCase();
        return result || 'DZ';
    }

    function shopName(product) {
        const seller = product?.sellers && typeof product.sellers === 'object' ? product.sellers : null;
        return String(seller?.shop_name || product?.shop_name || product?.seller_name || '').trim();
    }

    function decorateSeller(product) {
        const legacyShop = document.getElementById('productShopName');
        if (legacyShop) {
            legacyShop.style.display = 'none';
            legacyShop.setAttribute('aria-hidden', 'true');
        }

        const button = document.getElementById('productContactBtn');
        const name = shopName(product);
        if (!button || !name) return;

        const icon = button.querySelector('.dz-product-seller-icon, .product-seller-contact-icon');
        const copy = button.querySelector('.dz-product-seller-copy, .product-seller-contact-copy');
        const strong = copy?.querySelector('strong');
        const small = copy?.querySelector('small');
        if (icon) icon.replaceChildren(document.createTextNode(initials(name)));
        if (strong) strong.textContent = name;
        if (small) small.textContent = 'Написать продавцу';
        button.dataset.dzSellerCapsule = 'true';
        button.setAttribute('aria-label', `Магазин ${name}. Написать продавцу`);
    }

    function decorateRating() {
        const rating = document.getElementById('productStarsRow');
        if (!rating) return;
        const text = rating.textContent.trim().toLocaleLowerCase('ru-RU');
        rating.classList.toggle('dz-no-social-proof', !text || text.includes('нет отзывов') || text.includes('пока нет отзывов'));
    }

    function decorateSizeButtons() {
        document.querySelectorAll('#productSizes [data-variant-size]').forEach(button => {
            button.querySelectorAll('.size-stock-sup').forEach(node => node.remove());
            const size = String(button.dataset.variantSize || '').trim();
            if (size) button.setAttribute('aria-label', `Размер ${size}`);
        });
    }

    function decorateColorButtons() {
        const container = document.getElementById('productColors');
        if (!container) return;
        const buttons = Array.from(container.querySelectorAll('[data-variant-color]'));
        buttons.forEach(button => {
            const color = String(button.dataset.variantColor || '').trim();
            if (!color) return;

            let swatch = button.querySelector('.dz-product-color-swatch');
            let label = button.querySelector('.dz-product-color-label');
            if (!swatch) {
                swatch = button.querySelector('span');
                if (!swatch) return;
                swatch.classList.add('dz-product-color-swatch');
            }
            if (!label) {
                label = document.createElement('span');
                label.className = 'dz-product-color-label';
                button.appendChild(label);
            }
            label.textContent = color;
            button.classList.add('dz-product-color-option');
            button.setAttribute('aria-label', color);
        });
        container.classList.toggle('dz-has-many-colors', buttons.length > 4);
    }

    function ensureInfoIcon(button, iconName) {
        let icon = button.querySelector('.dz-product-info-icon');
        if (icon) return icon;
        icon = document.createElement('span');
        icon.className = 'dz-product-info-icon';
        icon.setAttribute('aria-hidden', 'true');
        icon.innerHTML = INFO_ICONS[iconName] || INFO_ICONS.details;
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
            ['productInfoTabDetails', 'О товаре', 'Характеристики и описание', 'details'],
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

    function reorderCommercialContent() {
        const info = document.querySelector('#productPage .dz-product-info, #productPage .product-detail-info');
        const seller = document.getElementById('productContactBtn');
        const options = document.getElementById('productOptions');
        const description = document.getElementById('productDescription');
        if (!info || !seller || !options || !description) return;
        if (seller.nextElementSibling !== options) info.insertBefore(options, seller.nextElementSibling);
        if (options.nextElementSibling !== description) info.insertBefore(description, options.nextElementSibling);
    }

    function decorate(product) {
        const page = document.getElementById('productPage');
        if (!page) return;
        syncAccent();
        migrateLegacyClasses();
        decorateSeller(product || window._openProduct || null);
        decorateRating();
        decorateSizeButtons();
        decorateColorButtons();
        decorateInfoRows();
        reorderCommercialContent();
        page.dataset.dzProductOwner = 'dz-buyer-product';
        delete page.dataset.dzTelegramProductPage;
    }

    function install() {
        if (installed) return true;
        if (typeof window.openProductDetail !== 'function') return false;
        installed = true;
        const originalOpen = window.openProductDetail;
        window.openProductDetail = function (product) {
            const result = originalOpen.apply(this, arguments);
            decorate(product);
            window.dispatchEvent(new CustomEvent('dz:buyer-product-opened', {
                detail: { product }
            }));
            return result;
        };

        // Direct-product bootstrap may finish before this adapter has wrapped the
        // marketplace function. Canonicalize that already-open DOM exactly once.
        if (window._openProduct) {
            decorate(window._openProduct);
        }

        document.documentElement.dataset.dzBuyerProduct = BUILD;
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 180) window.setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[dz/buyer-product] marketplace runtime was not ready');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    } else {
        boot(0);
    }

    window.DZ_BUYER_PRODUCT = Object.freeze({ BUILD, decorate, syncAccent });
})();
