/* Stage P2.12C — DZ curated merchandising collections.
 * Presentation-only: collection metadata comes from the trusted backend while
 * /public-catalog remains product, seller, price and inventory authority.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12C.0';
    const ENDPOINT = '/public/collections';
    const MAX_COLLECTIONS = 4;
    const MAX_PRODUCT_IDS = 24;
    const MAX_VISIBLE = 4;
    const MIN_VISIBLE = 2;
    const SUPABASE_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';

    function clean(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 200);
    }

    function safeImage(value) {
        try {
            const url = new URL(String(value || ''));
            if (url.protocol !== 'https:' || url.hostname !== SUPABASE_HOST) return '';
            return url.href;
        } catch (_) {
            return '';
        }
    }

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function money(value) {
        const number = Number(value || 0);
        if (!Number.isFinite(number)) return '';
        return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(number) + ' ₽';
    }

    function haptic() {
        try {
            if (typeof window.hapticSelection === 'function') window.hapticSelection();
            else if (window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback) {
                window.Telegram.WebApp.HapticFeedback.selectionChanged();
            }
        } catch (_) {}
    }

    function renderIcons() {
        try {
            if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
            }
        } catch (_) {}
    }

    function telegramInitData() {
        try {
            if (typeof window.getTelegramInitData === 'function') {
                const value = String(window.getTelegramInitData() || '').trim();
                if (value) return value;
            }
            return String(window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.initData || '').trim();
        } catch (_) {
            return '';
        }
    }

    function catalog() {
        return Array.isArray(window._catalog)
            ? window._catalog.filter(function (item) { return item && item.id != null; })
            : [];
    }

    function explicitUnavailable(product) {
        const status = clean(product && product.stock_status, 80).toLowerCase();
        if (status && (status.includes('нет') || status.includes('out'))) return true;
        const resolvers = [window.getProductTotalStock, window.productTotalStock, window.totalStock];
        for (const resolver of resolvers) {
            if (typeof resolver !== 'function') continue;
            try {
                const total = Number(resolver(product));
                if (Number.isFinite(total)) return total <= 0;
            } catch (_) {}
        }
        return false;
    }

    function productImage(product) {
        const direct = safeImage(product && product.photo);
        if (direct) return direct;
        const photos = product && Array.isArray(product.photos) ? product.photos : [];
        for (const item of photos) {
            const candidate = safeImage(item);
            if (candidate) return candidate;
        }
        return '';
    }

    function makeProductCard(product) {
        const card = element('button', 'dz-merch-card dz-collection-card');
        card.type = 'button';
        card.setAttribute('aria-label', 'Открыть ' + (clean(product.name, 120) || 'товар'));

        const media = element('span', 'dz-merch-card-media');
        const imageUrl = productImage(product);
        if (imageUrl) {
            const image = document.createElement('img');
            image.src = imageUrl;
            image.alt = '';
            image.loading = 'lazy';
            image.decoding = 'async';
            media.appendChild(image);
        } else {
            const fallback = element('span', 'dz-merch-card-placeholder');
            const icon = document.createElement('i');
            icon.setAttribute('data-lucide', 'shopping-bag');
            fallback.appendChild(icon);
            media.appendChild(fallback);
        }

        const copy = element('span', 'dz-merch-card-copy');
        const brand = clean(product.brand, 80);
        if (brand) copy.appendChild(element('span', 'dz-merch-card-brand', brand));
        copy.appendChild(element('strong', 'dz-merch-card-name', clean(product.name, 120) || 'Товар'));

        const priceRow = element('span', 'dz-merch-card-price-row');
        priceRow.appendChild(element('strong', 'dz-merch-card-price', money(product.price)));
        const previous = Number(product.previous_price || 0);
        const current = Number(product.price || 0);
        if (Number.isFinite(previous) && Number.isFinite(current) && previous > current && current > 0) {
            priceRow.appendChild(element('span', 'dz-merch-card-old-price', money(previous)));
        }
        copy.appendChild(priceRow);

        card.append(media, copy);
        card.addEventListener('click', function () {
            haptic();
            try {
                if (typeof window.openProductDirect === 'function') {
                    window.openProductDirect(String(product.id));
                    closeSheet();
                    return;
                }
                if (typeof window.openProduct === 'function') {
                    window.openProduct(product);
                    closeSheet();
                }
            } catch (error) {
                console.warn('[dz-collections] product navigation failed', error);
            }
        });
        return card;
    }

    function validateCollection(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const id = clean(raw.id, 80);
        const key = clean(raw.key, 80).toLowerCase();
        const title = clean(raw.title, 80);
        const subtitle = clean(raw.subtitle, 180);
        const position = Number(raw.position || 0);
        if (!id || !/^[a-z0-9][a-z0-9-]{1,79}$/.test(key) || !title || !Number.isFinite(position)) return null;
        const ids = [];
        const seen = new Set();
        const sourceIds = Array.isArray(raw.product_ids) ? raw.product_ids.slice(0, MAX_PRODUCT_IDS) : [];
        sourceIds.forEach(function (value) {
            const productId = clean(value, 32);
            if (!/^\d{1,20}$/.test(productId) || seen.has(productId)) return;
            seen.add(productId);
            ids.push(productId);
        });
        return { id, key, title, subtitle, position, product_ids: ids };
    }

    function resolveProducts(collection, items) {
        const byId = new Map(items.map(function (item) { return [String(item.id), item]; }));
        const products = [];
        collection.product_ids.forEach(function (productId) {
            const product = byId.get(String(productId));
            if (!product || explicitUnavailable(product)) return;
            products.push(product);
        });
        return products;
    }

    async function fetchCollections() {
        if (typeof window.apiJson !== 'function') return [];
        const initData = telegramInitData();
        if (!initData) return [];
        try {
            const result = await window.apiJson(ENDPOINT, {
                method: 'GET',
                timeoutMs: 6000,
                headers: { 'X-Telegram-Init-Data': initData }
            });
            const data = result && result.data ? result.data : {};
            if (!result.ok || data.ok === false || data.schema_ready === false) return [];
            const rows = Array.isArray(data.collections) ? data.collections : [];
            return rows
                .map(validateCollection)
                .filter(Boolean)
                .sort(function (a, b) { return a.position - b.position || a.key.localeCompare(b.key); })
                .slice(0, MAX_COLLECTIONS);
        } catch (error) {
            console.warn('[dz-collections] optional collections unavailable', error);
            return [];
        }
    }

    function ensureSheet() {
        let overlay = document.getElementById('dzCollectionOverlay');
        if (overlay) return overlay;

        overlay = element('div', 'dz-collection-overlay');
        overlay.id = 'dzCollectionOverlay';
        overlay.hidden = true;
        overlay.setAttribute('aria-hidden', 'true');

        const sheet = element('section', 'dz-collection-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.setAttribute('aria-labelledby', 'dzCollectionSheetTitle');
        sheet.appendChild(element('div', 'dz-collection-sheet-handle'));

        const header = element('header', 'dz-collection-sheet-header');
        const copy = element('div');
        const title = element('h2', '', 'Подборка');
        title.id = 'dzCollectionSheetTitle';
        const subtitle = element('p', 'dz-collection-sheet-subtitle');
        subtitle.id = 'dzCollectionSheetSubtitle';
        copy.append(title, subtitle);
        const close = element('button', 'dz-collection-sheet-close');
        close.type = 'button';
        close.setAttribute('aria-label', 'Закрыть');
        const closeIcon = document.createElement('i');
        closeIcon.setAttribute('data-lucide', 'x');
        close.appendChild(closeIcon);
        header.append(copy, close);
        sheet.appendChild(header);

        const grid = element('div', 'dz-collection-sheet-grid');
        grid.id = 'dzCollectionSheetGrid';
        sheet.appendChild(grid);
        overlay.appendChild(sheet);
        document.body.appendChild(overlay);

        close.addEventListener('click', closeSheet);
        overlay.addEventListener('click', function (event) {
            if (event.target === overlay) closeSheet();
        });
        document.addEventListener('keydown', function (event) {
            if (event.key === 'Escape' && overlay.classList.contains('is-open')) closeSheet();
        });
        renderIcons();
        return overlay;
    }

    function openSheet(collection, products) {
        const overlay = ensureSheet();
        const title = document.getElementById('dzCollectionSheetTitle');
        const subtitle = document.getElementById('dzCollectionSheetSubtitle');
        const grid = document.getElementById('dzCollectionSheetGrid');
        if (!title || !subtitle || !grid) return;
        title.textContent = collection.title;
        subtitle.textContent = collection.subtitle || products.length + ' товаров';
        subtitle.hidden = !subtitle.textContent;
        grid.replaceChildren();
        products.forEach(function (product) { grid.appendChild(makeProductCard(product)); });
        overlay.hidden = false;
        overlay.setAttribute('aria-hidden', 'false');
        document.body.classList.add('dz-collection-sheet-open');
        requestAnimationFrame(function () { overlay.classList.add('is-open'); });
        haptic();
        renderIcons();
    }

    function closeSheet() {
        const overlay = document.getElementById('dzCollectionOverlay');
        if (!overlay || !overlay.classList.contains('is-open')) return;
        overlay.classList.remove('is-open');
        overlay.setAttribute('aria-hidden', 'true');
        document.body.classList.remove('dz-collection-sheet-open');
        window.setTimeout(function () { overlay.hidden = true; }, 220);
    }

    function renderCollection(collection, products) {
        if (products.length < MIN_VISIBLE) return null;
        const section = element('section', 'home-section dz-curated-collection');
        section.dataset.collectionKey = collection.key;
        section.dataset.build = BUILD;

        const head = element('div', 'home-section-head dz-curated-collection-head');
        const copy = element('div');
        copy.appendChild(element('div', 'home-section-title', collection.title));
        if (collection.subtitle) copy.appendChild(element('div', 'home-section-subtitle', collection.subtitle));
        head.appendChild(copy);

        if (products.length > MAX_VISIBLE) {
            const all = element('button', 'dz-curated-collection-all', 'Все');
            all.type = 'button';
            const icon = document.createElement('i');
            icon.setAttribute('data-lucide', 'chevron-right');
            all.appendChild(icon);
            all.addEventListener('click', function () { openSheet(collection, products); });
            head.appendChild(all);
        }

        const grid = element('div', 'dz-merchandising-grid dz-curated-collection-grid');
        products.slice(0, MAX_VISIBLE).forEach(function (product) { grid.appendChild(makeProductCard(product)); });
        section.append(head, grid);
        return section;
    }

    function mountCollections(rows, items) {
        const homePicks = document.getElementById('homePicks');
        const anchor = homePicks && homePicks.closest('.home-section');
        if (!anchor || !anchor.parentNode) return [];

        document.querySelectorAll('.dz-curated-collection[data-build="' + BUILD + '"]').forEach(function (node) {
            node.remove();
        });

        const mounted = [];
        let cursor = anchor;
        rows.forEach(function (collection) {
            const products = resolveProducts(collection, items);
            const section = renderCollection(collection, products);
            if (!section) return;
            cursor.parentNode.insertBefore(section, cursor.nextSibling);
            cursor = section;
            mounted.push({
                key: collection.key,
                productIds: products.map(function (product) { return String(product.id); })
            });
        });
        renderIcons();
        return mounted;
    }

    async function boot() {
        if (window.DZ_MERCHANDISING_COLLECTIONS || window._shopSlug) return;
        try {
            if (window.NEVO_MARKETPLACE_BOOT && typeof window.NEVO_MARKETPLACE_BOOT.then === 'function') {
                await window.NEVO_MARKETPLACE_BOOT;
            }
        } catch (_) {}

        const items = catalog();
        if (!items.length || window._shopSlug) return;
        const rows = await fetchCollections();
        const mounted = mountCollections(rows, items);
        window.DZ_MERCHANDISING_COLLECTIONS = Object.freeze({
            build: BUILD,
            collectionKeys: Object.freeze(mounted.map(function (item) { return item.key; })),
            catalogAuthority: '/public-catalog'
        });
        document.documentElement.dataset.dzMerchandisingCollections = BUILD;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { boot(); }, { once: true });
    } else {
        boot();
    }
})();