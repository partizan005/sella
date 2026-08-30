/*
 * DZ Product Page Telegram-native Refresh — PDP.2
 * Progressive DOM decoration only. Business logic remains in marketplace-app.js.
 */
(function () {
    'use strict';

    const BUILD = 'PDP.2';
    const DZ_TELEGRAM_BLUE = '#2aabee';
    const INFO_ICONS = Object.freeze({
        details: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M12 11v5"></path><path d="M12 8h.01"></path></svg>',
        delivery: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h11v10H3z"></path><path d="M14 10h4l3 3v3h-7z"></path><circle cx="7" cy="18" r="2"></circle><circle cx="18" cy="18" r="2"></circle></svg>',
        returns: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"></path><path d="M3 3v5h5"></path></svg>',
    });

    function syncDzAccent() {
        // Commerce actions stay visually stable across Telegram accent themes.
        document.documentElement.style.setProperty('--dz-telegram-blue', DZ_TELEGRAM_BLUE);
    }

    function initials(value) {
        const words = String(value || '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
        const result = words.map(word => Array.from(word)[0] || '').join('').toUpperCase();
        return result || 'DZ';
    }

    function currentShopName() {
        const product = window._openProduct || null;
        if (!product || typeof product !== 'object') return '';
        const seller = product.sellers && typeof product.sellers === 'object' ? product.sellers : null;
        return String(seller && seller.shop_name || product.shop_name || product.seller_name || '').trim();
    }

    function decorateSeller() {
        const button = document.getElementById('productContactBtn');
        const legacyShop = document.getElementById('productShopName');
        if (legacyShop) legacyShop.classList.add('dz-product-shop-meta-hidden');
        if (!button) return;

        const shopName = currentShopName();
        if (!shopName) return;
        const icon = button.querySelector('.product-seller-contact-icon');
        const strong = button.querySelector('.product-seller-contact-copy strong');
        const small = button.querySelector('.product-seller-contact-copy small');
        const sellerInitials = initials(shopName);

        if (icon && icon.textContent.trim() !== sellerInitials) icon.replaceChildren(document.createTextNode(sellerInitials));
        if (strong && strong.textContent.trim() !== shopName) strong.textContent = shopName;
        if (small && small.textContent.trim() !== 'Написать продавцу') small.textContent = 'Написать продавцу';
        button.setAttribute('aria-label', `Магазин ${shopName}. Написать продавцу`);
        button.dataset.dzSellerCapsule = 'true';
    }

    function decorateRating() {
        const rating = document.getElementById('productStarsRow');
        if (!rating) return;
        const text = rating.textContent.trim().toLocaleLowerCase('ru-RU');
        rating.classList.toggle('dz-no-social-proof', !text || text.includes('нет отзывов') || text.includes('пока нет отзывов'));
    }

    function decorateSizeButtons() {
        const container = document.getElementById('productSizes');
        if (!container) return;
        Array.from(container.querySelectorAll('.size-btn')).forEach(button => {
            // Legacy stock counters can render as a tiny red superscript next to the size.
            // Keep stock authority in JS, but the selector itself must communicate only the size.
            const size = String(button.dataset.variantSize || button.dataset.size || '').trim();
            if (!size) return;
            if (button.dataset.dzSizeLabel !== size) {
                button.replaceChildren(document.createTextNode(size));
                button.dataset.dzSizeLabel = size;
            }
            button.setAttribute('aria-label', `Размер ${size}`);
        });
    }

    function decorateColorButtons() {
        const container = document.getElementById('productColors');
        if (!container) return;
        const buttons = Array.from(container.querySelectorAll('[data-variant-color]'));
        buttons.forEach(button => {
            const color = String(button.dataset.variantColor || '').trim();
            if (!color) return;
            const existingLabel = button.querySelector('.dz-product-color-label');
            const existingSwatch = button.querySelector('.dz-product-color-swatch');
            if (existingLabel && existingSwatch) {
                if (existingLabel.textContent !== color) existingLabel.textContent = color;
                button.setAttribute('aria-label', color);
                return;
            }
            const swatch = button.querySelector('span');
            if (!swatch) return;
            swatch.classList.add('dz-product-color-swatch');
            const label = document.createElement('span');
            label.className = 'dz-product-color-label';
            label.textContent = color;
            button.replaceChildren(swatch, label);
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
            Array.from(button.childNodes).filter(node => node.nodeType === Node.TEXT_NODE).forEach(node => node.remove());
            labelNode = document.createElement('span');
            labelNode.className = 'dz-product-info-label';
            button.appendChild(labelNode);
        }
        if (labelNode.textContent !== label) labelNode.textContent = label;
    }

    function decorateInfoTabs() {
        const configs = [
            ['productInfoTabDetails', 'О товаре', 'Характеристики и описание', 'details'],
            ['productInfoTabDelivery', 'Доставка', 'Сроки и способы получения', 'delivery'],
            ['productInfoTabReturns', 'Возврат и обмен', 'Условия продавца', 'returns'],
        ];
        configs.forEach(([id, label, subtitle, iconName]) => {
            const button = document.getElementById(id);
            if (!button) return;
            ensureInfoIcon(button, iconName);
            ensureInfoLabel(button, label);
            if (button.dataset.dzSubtitle !== subtitle) button.dataset.dzSubtitle = subtitle;
        });
    }

    function reorderCommercialContent() {
        const info = document.querySelector('#productPage .product-detail-info');
        const seller = document.getElementById('productContactBtn');
        const options = document.getElementById('productOptions');
        const description = document.getElementById('productDescription');
        if (!info || !seller || !options || !description) return;
        if (seller.nextElementSibling !== options) info.insertBefore(options, seller.nextElementSibling);
        if (options.nextElementSibling !== description) info.insertBefore(description, options.nextElementSibling);
    }

    function hideHeroMetaBadges() {
        const badges = document.querySelector('#productPage .product-meta-badges');
        if (badges && badges.getAttribute('aria-hidden') !== 'true') badges.setAttribute('aria-hidden', 'true');
    }

    function decorateProductPage() {
        const page = document.getElementById('productPage');
        if (!page) return;
        syncDzAccent();
        decorateSeller();
        decorateRating();
        decorateSizeButtons();
        decorateColorButtons();
        decorateInfoTabs();
        reorderCommercialContent();
        hideHeroMetaBadges();
        page.dataset.dzTelegramProductPage = BUILD;
    }

    function install() {
        const page = document.getElementById('productPage');
        if (!page) return;
        decorateProductPage();
        let scheduled = false;
        const scheduleDecorate = () => {
            if (scheduled) return;
            scheduled = true;
            window.queueMicrotask(() => {
                scheduled = false;
                decorateProductPage();
            });
        };
        const observer = new MutationObserver(scheduleDecorate);
        observer.observe(page, { childList: true, subtree: true, characterData: true });
        window.addEventListener('pagehide', () => observer.disconnect(), { once: true });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
    else install();

    window.DZ_PRODUCT_PAGE_TELEGRAM = Object.freeze({ BUILD, decorate: decorateProductPage, syncTelegramBlue: syncDzAccent });
})();
