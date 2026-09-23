(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) root.DZ_STORES_INDEX_MODEL = api;
})(typeof window !== 'undefined' ? window : null, function () {
    'use strict';

    const BUILD = 'PILOT3.1.6B.1';
    const CATEGORY_LABELS = Object.freeze({
        clothes: 'Одежда',
        shoes: 'Обувь',
        beauty: 'Косметика',
        accessories: 'Аксессуары',
        perfume: 'Парфюмерия'
    });
    const DEFAULT_MERCHANDISING = Object.freeze({
        visible: true,
        featured: false,
        position: 1000
    });

    function cleanText(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 160);
    }

    function safeUrl(rootRef, value) {
        try {
            if (rootRef && typeof rootRef.safeHttpsUrl === 'function') {
                return rootRef.safeHttpsUrl(value) || '';
            }
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) {
            return '';
        }
    }

    function normalizeMerchandising(raw) {
        const source = raw && typeof raw === 'object' ? raw : {};
        const visible = source.visible !== false;
        const featured = source.featured === true && visible;
        const position = Number(source.position);
        return {
            visible,
            featured,
            position: Number.isInteger(position) && position >= 0 && position <= 1000000
                ? position
                : DEFAULT_MERCHANDISING.position
        };
    }

    function ratingModel(seller) {
        const rating = Number(seller && (seller.rating_avg || seller.rating || 0));
        const reviewsCount = Math.max(0, Math.trunc(Number(seller && seller.reviews_count) || 0));
        return {
            rating: Number.isFinite(rating) ? rating : 0,
            reviewsCount,
            showRating: Number.isFinite(rating) && rating > 0 && reviewsCount > 0
        };
    }

    function deriveStores(products) {
        const byKey = new Map();
        (Array.isArray(products) ? products : []).forEach(function (product) {
            if (!product || typeof product !== 'object') return;
            const seller = product.sellers && typeof product.sellers === 'object'
                ? product.sellers
                : null;
            if (!seller) return;
            const slug = cleanText(seller.slug, 120).toLowerCase();
            if (!slug) return;
            const merchandising = normalizeMerchandising(seller.merchandising);
            if (!merchandising.visible) return;

            const sellerId = cleanText(
                seller.id != null ? seller.id : product.seller_id,
                32
            );
            const key = sellerId || slug;
            if (!key) return;

            if (!byKey.has(key)) {
                const rating = ratingModel(seller);
                byKey.set(key, {
                    sellerId,
                    slug,
                    name: cleanText(seller.shop_name, 90) || 'Магазин DZ',
                    logo: cleanText(seller.logo, 500),
                    rating: rating.rating,
                    reviewsCount: rating.reviewsCount,
                    showRating: rating.showRating,
                    productCount: 0,
                    categories: [],
                    featured: merchandising.featured,
                    position: merchandising.position,
                    _categoryKeys: new Set()
                });
            }

            const store = byKey.get(key);
            store.productCount += 1;
            const category = String(product.category || '').trim().toLowerCase();
            if (CATEGORY_LABELS[category]) store._categoryKeys.add(category);
        });

        const result = Array.from(byKey.values()).map(function (store) {
            store.categories = Array.from(store._categoryKeys)
                .map(function (key) { return CATEGORY_LABELS[key]; })
                .slice(0, 3);
            delete store._categoryKeys;
            return store;
        });

        result.sort(function (a, b) {
            if (a.featured !== b.featured) return a.featured ? -1 : 1;
            if (a.position !== b.position) return a.position - b.position;
            if (a.showRating !== b.showRating) return a.showRating ? -1 : 1;
            if (a.showRating && b.showRating && a.rating !== b.rating) return b.rating - a.rating;
            if (a.productCount !== b.productCount) return b.productCount - a.productCount;
            return a.name.localeCompare(b.name, 'ru');
        });
        return result;
    }

    function plural(value, forms) {
        const count = Math.max(0, Math.trunc(Number(value) || 0));
        const mod10 = count % 10;
        const mod100 = count % 100;
        const form = mod10 === 1 && mod100 !== 11
            ? forms[0]
            : (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? forms[1] : forms[2]);
        return count + ' ' + form;
    }

    function node(rootRef, tag, className, text) {
        const el = rootRef.document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }

    function icon(rootRef, name) {
        const el = node(rootRef, 'i');
        el.setAttribute('data-dz-icon', name);
        return el;
    }

    function renderIcons(rootRef) {
        try {
            if (rootRef && rootRef.DZ_ICONS && typeof rootRef.DZ_ICONS.render === 'function') {
                rootRef.DZ_ICONS.render(rootRef.document || document);
            }
        } catch (_) {}
    }

    function renderStoreList(rootRef, list, stores, onOpen) {
        list.replaceChildren();
        if (!Array.isArray(stores) || !stores.length) {
            const empty = node(rootRef, 'div', 'dz-stores-empty');
            const emptyIcon = node(rootRef, 'span', 'dz-stores-empty-icon');
            emptyIcon.appendChild(icon(rootRef, 'store'));
            empty.appendChild(emptyIcon);
            empty.appendChild(node(rootRef, 'strong', '', 'Пока нет доступных магазинов'));
            empty.appendChild(node(rootRef, 'span', '', 'Здесь появятся магазины с актуальными товарами.'));
            list.appendChild(empty);
            renderIcons(rootRef);
            return;
        }

        stores.forEach(function (store) {
            const button = node(rootRef, 'button', 'dz-store-card');
            button.type = 'button';
            button.setAttribute('aria-label', 'Открыть магазин ' + cleanText(store.name, 90));

            const avatar = node(rootRef, 'span', 'dz-store-card-avatar');
            const logo = safeUrl(rootRef, store.logo);
            if (logo) {
                const image = node(rootRef, 'img');
                image.src = logo;
                image.alt = '';
                image.loading = 'lazy';
                avatar.appendChild(image);
            } else {
                const initials = rootRef && typeof rootRef.DZ_STORE_INITIALS === 'function'
                    ? rootRef.DZ_STORE_INITIALS(store.name)
                    : (cleanText(store.name, 1).toUpperCase() || 'D');
                avatar.appendChild(node(
                    rootRef,
                    'span',
                    'dz-store-card-avatar-fallback',
                    initials
                ));
            }

            const copy = node(rootRef, 'span', 'dz-store-card-copy');
            copy.appendChild(node(rootRef, 'strong', 'dz-store-card-name', store.name));
            const meta = node(rootRef, 'span', 'dz-store-card-meta');
            if (store.showRating) {
                meta.appendChild(node(
                    rootRef,
                    'span',
                    'dz-store-card-rating',
                    '★ ' + Number(store.rating).toFixed(1) + ' · ' +
                    plural(store.reviewsCount, ['отзыв', 'отзыва', 'отзывов'])
                ));
            }
            meta.appendChild(node(
                rootRef,
                'span',
                'dz-store-card-count',
                plural(store.productCount, ['товар', 'товара', 'товаров'])
            ));
            if (store.categories && store.categories.length) {
                meta.appendChild(node(rootRef, 'span', 'dz-store-card-categories', store.categories.join(' · ')));
            }
            copy.appendChild(meta);

            const chevron = node(rootRef, 'span', 'dz-store-card-chevron');
            chevron.appendChild(icon(rootRef, 'chevron-right'));

            button.append(avatar, copy, chevron);
            button.addEventListener('click', function () {
                if (typeof onOpen === 'function') onOpen(store);
            });
            list.appendChild(button);
        });
        renderIcons(rootRef);
    }

    return Object.freeze({
        BUILD,
        CATEGORY_LABELS,
        DEFAULT_MERCHANDISING,
        cleanText,
        safeUrl,
        normalizeMerchandising,
        deriveStores,
        renderStoreList
    });
});
