(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) root.DZ_PRODUCT_CARD = api;
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'PILOT4.0';
    const BRAND_PLACEHOLDERS = new Set(['no brand', 'nobrand', 'без бренда', 'none', 'null', 'n/a', '-']);

    function cleanText(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 200);
    }

    function node(tag, className, text) {
        const el = root.document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }

    function icon(name) {
        const el = node('i');
        el.setAttribute('data-dz-icon', name);
        return el;
    }

    function safeUrl(value) {
        try {
            if (root && typeof root.safeHttpsUrl === 'function') return root.safeHttpsUrl(value) || '';
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function productImage(product) {
        const photos = Array.isArray(product && product.photos) ? product.photos : [];
        return safeUrl(product && (product.photo || photos[0]) || '');
    }

    function canonicalVariantKey(value) {
        return String(value || '').trim().toLocaleLowerCase('ru-RU');
    }

    function exactVariants(product) {
        return Array.isArray(product && product.variants)
            ? product.variants.filter(variant => variant && !variant.is_unassigned)
            : [];
    }

    function validMoney(value, { allowZero = false } = {}) {
        const amount = Number(value);
        if (!Number.isInteger(amount)) return null;
        if (amount < (allowZero ? 0 : 1) || amount > 10000000) return null;
        return amount;
    }

    function variantEffectivePrice(product, variant) {
        const override = validMoney(variant && variant.price_override);
        const fallback = validMoney(product && product.price, { allowZero: true });
        return override == null ? (fallback == null ? 0 : fallback) : override;
    }

    function priceSummary(product) {
        const variants = exactVariants(product);
        const stocked = variants.filter(variant => Math.max(0, Number(variant.stock) || 0) > 0);
        const source = stocked.length ? stocked : variants;
        const prices = source.length
            ? source.map(variant => variantEffectivePrice(product, variant))
            : [variantEffectivePrice(product, null)];
        const distinct = [...new Set(prices.filter(price => Number.isFinite(price)))].sort((a, b) => a - b);
        const fallback = variantEffectivePrice(product, null);
        return {
            min: distinct.length ? distinct[0] : fallback,
            max: distinct.length ? distinct[distinct.length - 1] : fallback,
            varies: distinct.length > 1,
            count: distinct.length
        };
    }

    function resolvePrice(product, size, color) {
        const variants = exactVariants(product);
        if (variants.length) {
            const sizeKey = canonicalVariantKey(size);
            const colorKey = canonicalVariantKey(color);
            const exact = variants.find(variant =>
                canonicalVariantKey(variant.size) === sizeKey
                && canonicalVariantKey(variant.color) === colorKey
            );
            if (exact) return variantEffectivePrice(product, exact);
        }
        return priceSummary(product).min;
    }

    function discountPercent(product) {
        const price = Number(product && product.price);
        const previous = Number(product && product.previous_price);
        if (!Number.isFinite(price) || !Number.isFinite(previous) || price <= 0 || previous <= price) return 0;
        return Math.max(1, Math.min(99, Math.round((1 - price / previous) * 100)));
    }

    function formatMoney(value) {
        const amount = Number(value);
        if (!Number.isFinite(amount)) return '';
        return Math.round(amount).toLocaleString('ru-RU').replace(/\u00a0/g, ' ') + ' ₽';
    }

    function formatReviewCount(value) {
        const count = Math.max(0, Math.trunc(Number(value) || 0));
        const mod10 = count % 10;
        const mod100 = count % 100;
        const form = mod10 === 1 && mod100 !== 11
            ? 'отзыв'
            : (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? 'отзыва' : 'отзывов');
        return count + ' ' + form;
    }

    function normalizeBrand(product, shopName) {
        const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
            ? product.extra_fields : {};
        const brand = cleanText(product && (product.brand || extra.brand), 80);
        if (!brand) return '';
        const key = brand.toLocaleLowerCase('ru-RU').replace(/[\s_-]+/g, ' ').trim();
        if (BRAND_PLACEHOLDERS.has(key)) return '';
        const shopKey = cleanText(shopName, 80).toLocaleLowerCase('ru-RU').replace(/[\s_-]+/g, ' ').trim();
        if (shopKey && key === shopKey) return '';
        return brand;
    }

    function cardModel(product, options) {
        const source = product && typeof product === 'object' ? product : {};
        const settings = options && typeof options === 'object' ? options : {};
        const summary = priceSummary(source);
        const price = Number(summary.min);
        const discount = summary.varies ? 0 : discountPercent({ ...source, price });
        const rating = Number(source._avgStars || 0);
        const reviewsCount = Math.max(0, Math.trunc(Number(source._reviewCount) || 0));
        return {
            brand: normalizeBrand(source, settings.shopName || ''),
            title: cleanText(source.name, 100) || 'Товар',
            image: productImage(source),
            price: Number.isFinite(price) ? price : 0,
            pricePrefix: summary.varies ? 'от ' : '',
            previousPrice: discount ? Number(source.previous_price) : null,
            discount,
            rating: Number.isFinite(rating) ? rating : 0,
            reviewsCount,
            showRating: Number.isFinite(rating) && rating > 0 && reviewsCount > 0,
            hasVideo: Boolean(source.video_url)
        };
    }

    function resolveFavorite(product, options) {
        try {
            if (options && typeof options.isFavorite === 'function') return Boolean(options.isFavorite(product));
            if (root && typeof root.isFavorite === 'function') return Boolean(root.isFavorite(product.id));
        } catch (_) {}
        return false;
    }

    function resolveAvailability(product, options) {
        try {
            if (options && typeof options.hasStock === 'function') return Boolean(options.hasStock(product));
        } catch (_) {}
        return true;
    }

    function create(product, options) {
        const settings = options && typeof options === 'object' ? options : {};
        const model = cardModel(product, settings);
        const classes = ['dz-product-card'];
        if (settings.className) classes.push(String(settings.className));
        const available = resolveAvailability(product, settings);
        if (!available) classes.push('is-unavailable');

        const card = node('article', classes.join(' '));
        card.tabIndex = 0;
        card.setAttribute('role', 'button');
        if (product && product.id != null) card.dataset.productId = String(product.id);
        if (settings.surface) card.dataset.dzProductSurface = String(settings.surface);

        const media = node('div', 'dz-product-card-media');
        if (model.image) {
            const image = node('img', 'dz-product-card-image');
            image.src = model.image;
            image.alt = '';
            image.loading = 'lazy';
            image.decoding = 'async';
            media.appendChild(image);
        } else {
            const placeholder = node('span', 'dz-product-card-placeholder');
            placeholder.appendChild(icon('image'));
            media.appendChild(placeholder);
        }

        if (model.discount) media.appendChild(node('span', 'dz-product-card-discount', '−' + model.discount + '%'));

        if (model.hasVideo && settings.showVideo !== false) {
            const video = node('span', 'dz-product-card-video');
            video.setAttribute('aria-label', 'Есть видео');
            video.appendChild(icon('play'));
            media.appendChild(video);
        }

        const favorite = resolveFavorite(product, settings);
        const fav = node('button', 'dz-product-card-favorite' + (favorite ? ' is-active active' : ''));
        fav.type = 'button';
        fav.setAttribute('aria-label', favorite ? 'Удалить из избранного' : 'Добавить в избранное');
        fav.setAttribute('aria-pressed', String(favorite));
        fav.appendChild(icon('heart'));
        fav.addEventListener('click', function (event) {
            if (event && typeof event.stopPropagation === 'function') event.stopPropagation();
            if (settings && typeof settings.onFavorite === 'function') settings.onFavorite(event, product);
            else if (root && typeof root.onFavClick === 'function') root.onFavClick(event, product.id);
            else if (root && typeof root.toggleFavorite === 'function') root.toggleFavorite(product.id);
        });
        media.appendChild(fav);

        if (!available) media.appendChild(node('span', 'dz-product-card-unavailable', 'Нет в наличии'));

        const body = node('div', 'dz-product-card-body');
        if (model.brand) body.appendChild(node('span', 'dz-product-card-brand', model.brand));
        body.appendChild(node('strong', 'dz-product-card-title', model.title));

        if (model.showRating) {
            const rating = node('span', 'dz-product-card-rating');
            rating.append(icon('star'), node('strong', '', Number(model.rating).toFixed(1)), node('small', '', formatReviewCount(model.reviewsCount)));
            body.appendChild(rating);
        }

        const footer = node('div', 'dz-product-card-footer');
        const priceRow = node('div', 'dz-product-card-price-row');
        priceRow.appendChild(node('strong', 'dz-product-card-price', model.pricePrefix + formatMoney(model.price)));
        if (model.discount && Number.isFinite(model.previousPrice)) {
            priceRow.appendChild(node('span', 'dz-product-card-old-price', formatMoney(model.previousPrice)));
        }
        footer.appendChild(priceRow);
        body.appendChild(footer);
        card.append(media, body);

        function open() {
            if (settings && typeof settings.onOpen === 'function') settings.onOpen(product);
            else if (root && typeof root.openProductDirect === 'function') root.openProductDirect(product.id);
        }
        card.addEventListener('click', open);
        card.addEventListener('keydown', function (event) {
            if (event && (event.key === 'Enter' || event.key === ' ')) {
                event.preventDefault();
                open();
            }
        });
        return card;
    }

    return Object.freeze({
        BUILD,
        cardModel,
        create,
        normalizeBrand,
        discountPercent,
        formatMoney,
        formatReviewCount,
        priceSummary,
        resolvePrice
    });
});
