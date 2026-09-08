(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) {
        root.DZ_HOME_V2 = api;
        api.install();
    }
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'UI17.2';
    const AUDIENCE_STORAGE_KEY = 'dz_home_audience';
    const AUDIENCES = Object.freeze(['men', 'women', 'unisex', 'all']);
    const CATEGORY_ORDER = Object.freeze(['clothes', 'shoes', 'accessories', 'perfume', 'beauty']);
    const CATEGORY_META = Object.freeze({
        clothes: Object.freeze({ label: 'Одежда', filterLabel: 'Фильтры одежды' }),
        shoes: Object.freeze({ label: 'Обувь', filterLabel: 'Фильтры обуви' }),
        accessories: Object.freeze({ label: 'Аксессуары', filterLabel: 'Фильтры аксессуаров' }),
        perfume: Object.freeze({ label: 'Парфюмерия', filterLabel: 'Фильтры парфюма' }),
        beauty: Object.freeze({ label: 'Косметика', filterLabel: 'Фильтры косметики' })
    });
    const AUDIENCE_LABELS = Object.freeze({
        men: 'Мужчинам', women: 'Женщинам', unisex: 'Унисекс', all: 'Все'
    });
    const LEGACY_PERFUME_AUDIENCE = Object.freeze({
        'мужской': 'men', 'мужские': 'men', 'men': 'men',
        'женский': 'women', 'женские': 'women', 'women': 'women',
        'унисекс': 'unisex', 'unisex': 'unisex'
    });

    const state = {
        installed: false,
        wrappedHomePicks: false,
        products: [],
        audience: 'all',
        hero: null,
        heroLoaded: false,
        filterOverlay: null
    };

    function normalizeAudience(value) {
        const key = String(value || '').trim().toLowerCase();
        return AUDIENCES.includes(key) ? key : 'all';
    }

    function getProductAudience(product) {
        const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
            ? product.extra_fields : {};
        const direct = String(extra.audience || '').trim().toLowerCase();
        if (['men', 'women', 'unisex', 'kids'].includes(direct)) return direct;
        if (String(product && product.category || '') === 'perfume') {
            const legacy = String(product && product.subcategory || '').trim().toLowerCase();
            return LEGACY_PERFUME_AUDIENCE[legacy] || '';
        }
        return '';
    }

    function matchesAudience(product, audience) {
        const active = normalizeAudience(audience);
        if (active === 'all') return true;
        const value = getProductAudience(product);
        if (active === 'unisex') return value === 'unisex';
        if (active === 'men') return value === 'men' || value === 'unisex';
        if (active === 'women') return value === 'women' || value === 'unisex';
        return false;
    }

    function hasPositiveStock(product) {
        const variants = Array.isArray(product && product.variants) ? product.variants : [];
        if (variants.length) return variants.some(function (row) { return Number(row && row.stock) > 0; });
        const status = String(product && product.stock_status || '').trim().toLowerCase();
        if (['out_of_stock', 'sold_out', 'none'].includes(status)) return false;
        if (product && product.stock != null) return Number(product.stock) > 0 || status === 'in_stock';
        return true;
    }

    function eligibleForHome(product, audience) {
        if (!product || !CATEGORY_META[String(product.category || '')]) return false;
        const extra = product.extra_fields && typeof product.extra_fields === 'object' ? product.extra_fields : {};
        if (extra.is_published === false) return false;
        return hasPositiveStock(product) && matchesAudience(product, audience);
    }

    function filteredProducts(products, audience) {
        return (Array.isArray(products) ? products : []).filter(function (product) {
            return eligibleForHome(product, audience);
        });
    }

    function productImage(product) {
        const photos = Array.isArray(product && product.photos) ? product.photos : [];
        return String(product && (product.photo || photos[0]) || '').trim();
    }

    function deriveCategoryModel(products, audience) {
        const list = filteredProducts(products, audience);
        return CATEGORY_ORDER.map(function (key) {
            const items = list.filter(function (product) { return String(product.category || '') === key; });
            if (!items.length) return null;
            const withImage = items.find(function (product) { return productImage(product); }) || items[0];
            return {
                key: key,
                label: CATEGORY_META[key].label,
                filterLabel: CATEGORY_META[key].filterLabel,
                image: productImage(withImage),
                count: items.length
            };
        }).filter(Boolean);
    }

    function discountPercent(product) {
        const price = Number(product && product.price);
        const previous = Number(product && product.previous_price);
        if (!Number.isFinite(price) || !Number.isFinite(previous) || price <= 0 || previous <= price) return 0;
        return Math.max(1, Math.min(99, Math.round((1 - price / previous) * 100)));
    }

    function derivePromoModel(products, audience) {
        const discounted = filteredProducts(products, audience)
            .map(function (product) { return { product: product, discount: discountPercent(product) }; })
            .filter(function (entry) { return entry.discount > 0; })
            .sort(function (a, b) { return b.discount - a.discount; });
        if (discounted.length < 2) {
            return {
                visible: false,
                maxDiscount: discounted[0] ? discounted[0].discount : 0,
                title: 'Выгодные предложения',
                products: discounted.map(function (entry) { return entry.product; })
            };
        }
        const maxDiscount = discounted[0].discount;
        return {
            visible: true,
            maxDiscount: maxDiscount,
            title: 'Скидки до ' + maxDiscount + '%',
            products: discounted.map(function (entry) { return entry.product; })
        };
    }

    function sellerFromProduct(product) {
        const seller = product && product.sellers;
        return seller && typeof seller === 'object' ? seller : null;
    }

    function deriveStoreModel(products, audience) {
        const byKey = new Map();
        filteredProducts(products, audience).forEach(function (product) {
            const seller = sellerFromProduct(product);
            if (!seller) return;
            const slug = String(seller.slug || '').trim();
            const id = String(seller.id != null ? seller.id : product.seller_id || '').trim();
            const key = slug || id;
            if (!key) return;
            if (!byKey.has(key)) {
                const rating = Number(seller.rating_avg || seller.rating || 0);
                const reviews = Math.max(0, Number(seller.reviews_count) || 0);
                byKey.set(key, {
                    id: id,
                    slug: slug,
                    name: String(seller.shop_name || 'Магазин DZ').trim() || 'Магазин DZ',
                    logo: String(seller.logo || '').trim(),
                    rating: Number.isFinite(rating) ? rating : 0,
                    reviewsCount: reviews,
                    showRating: Number.isFinite(rating) && rating > 0 && reviews > 0,
                    productCount: 0
                });
            }
            byKey.get(key).productCount += 1;
        });
        return Array.from(byKey.values()).sort(function (a, b) {
            if (a.showRating !== b.showRating) return a.showRating ? -1 : 1;
            if (a.showRating && b.showRating && b.rating !== a.rating) return b.rating - a.rating;
            return b.productCount - a.productCount || a.name.localeCompare(b.name, 'ru');
        });
    }

    function dateValue(product) {
        const parsed = new Date(product && product.created_at || 0).getTime();
        return Number.isFinite(parsed) ? parsed : 0;
    }

    function newestProducts(products, audience, limit) {
        return filteredProducts(products, audience).slice().sort(function (a, b) {
            return dateValue(b) - dateValue(a) || Number(b.id || 0) - Number(a.id || 0);
        }).slice(0, Math.max(0, Number(limit) || 0));
    }

    function primaryProducts(products, audience, limit) {
        const list = newestProducts(products, audience, 100);
        const chosen = [];
        const sellerCounts = new Map();
        const categoryCounts = new Map();
        list.slice().sort(function (a, b) {
            const discountDelta = discountPercent(b) - discountPercent(a);
            if (discountDelta) return discountDelta;
            return dateValue(b) - dateValue(a);
        }).forEach(function (product) {
            if (chosen.length >= limit) return;
            const seller = sellerFromProduct(product);
            const sellerKey = String(seller && (seller.slug || seller.id) || product.seller_id || '');
            const category = String(product.category || '');
            const sellerCount = sellerCounts.get(sellerKey) || 0;
            const categoryCount = categoryCounts.get(category) || 0;
            if (chosen.length < Math.min(4, limit) && (sellerCount >= 2 || categoryCount >= 3)) return;
            chosen.push(product);
            sellerCounts.set(sellerKey, sellerCount + 1);
            categoryCounts.set(category, categoryCount + 1);
        });
        if (chosen.length < limit) {
            list.forEach(function (product) {
                if (chosen.length < limit && !chosen.includes(product)) chosen.push(product);
            });
        }
        return chosen.slice(0, limit);
    }

    function buildHomeModel(products, audience) {
        const activeAudience = normalizeAudience(audience);
        return {
            audience: activeAudience,
            categories: deriveCategoryModel(products, activeAudience),
            primary: primaryProducts(products, activeAudience, 8),
            promo: derivePromoModel(products, activeAudience),
            stores: deriveStoreModel(products, activeAudience).slice(0, 8),
            newest: newestProducts(products, activeAudience, 8)
        };
    }

    function cleanText(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 200);
    }

    function safeUrl(value) {
        try {
            if (root && typeof root.safeHttpsUrl === 'function') return root.safeHttpsUrl(value) || '';
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function node(tag, className, text) {
        const el = root.document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }

    function icon(name) {
        const el = node('i');
        el.setAttribute('data-lucide', name);
        return el;
    }

    function renderIcons() {
        try {
            if (typeof root.renderLucide === 'function') root.renderLucide();
            else if (root.lucide && typeof root.lucide.createIcons === 'function') root.lucide.createIcons();
        } catch (_) {}
    }

    function readAudiencePreference() {
        try { return normalizeAudience(root.localStorage.getItem(AUDIENCE_STORAGE_KEY)); }
        catch (_) { return 'all'; }
    }

    function writeAudiencePreference(value) {
        const normalized = normalizeAudience(value);
        try { root.localStorage.setItem(AUDIENCE_STORAGE_KEY, normalized); } catch (_) {}
        return normalized;
    }

    function haptic() {
        try {
            if (typeof root.hapticSelection === 'function') root.hapticSelection();
            else if (root.Telegram && root.Telegram.WebApp && root.Telegram.WebApp.HapticFeedback) {
                root.Telegram.WebApp.HapticFeedback.selectionChanged();
            }
        } catch (_) {}
    }

    function setShopMode(enabled) {
        if (!root || !root.document) return;
        const page = root.document.getElementById('homePage');
        if (page) page.classList.toggle('dz-home-v2-shop-mode', Boolean(enabled));
    }

    function openProduct(product) {
        const id = product && product.id;
        if (id == null) return;
        if (typeof root.openProductDirect === 'function') root.openProductDirect(id);
    }

    function openCategory(key) {
        if (typeof root.openCategory === 'function') root.openCategory(key);
    }

    function openStore(store) {
        if (!store || !store.slug) return;
        root._shopSlug = store.slug;
        setShopMode(true);
        const homeRoot = root.document.getElementById('dzHomeV2');
        if (homeRoot) homeRoot.hidden = true;
        if (typeof root.loadCatalog === 'function') {
            Promise.resolve(root.loadCatalog()).then(function () {
                if (typeof root.updatePage === 'function') root.updatePage('homePage');
            }).catch(function () {
                root._shopSlug = '';
                setShopMode(false);
                if (homeRoot) homeRoot.hidden = false;
            });
        }
    }

    function favoriteState(product) {
        try { return typeof root.isFavorite === 'function' && root.isFavorite(product.id); }
        catch (_) { return false; }
    }

    function formatMoney(value) {
        const amount = Number(value);
        if (!Number.isFinite(amount)) return '';
        return Math.round(amount).toLocaleString('ru-RU').replace(/\u00a0/g, ' ') + ' ₽';
    }

    function productCard(product) {
        const card = node('article', 'dz-home-product-card');
        card.tabIndex = 0;
        card.setAttribute('role', 'button');
        const media = node('div', 'dz-home-product-media');
        const imageUrl = safeUrl(productImage(product));
        if (imageUrl) {
            const image = node('img');
            image.src = imageUrl;
            image.alt = '';
            image.loading = 'lazy';
            media.appendChild(image);
        } else {
            media.appendChild(icon('shopping-bag'));
        }

        const favorite = favoriteState(product);
        const fav = node(
            'button',
            'dz-home-product-favorite home-favorite-btn' + (favorite ? ' is-active active' : '')
        );
        fav.type = 'button';
        fav.dataset.id = String(product.id || '');
        fav.setAttribute('aria-label', favorite ? 'Удалить из избранного' : 'Добавить в избранное');
        fav.setAttribute('aria-pressed', String(favorite));
        fav.appendChild(icon('heart'));
        fav.addEventListener('click', function (event) {
            event.stopPropagation();
            if (typeof root.onFavClick === 'function') root.onFavClick(event, product.id);
            else if (typeof root.toggleFavorite === 'function') root.toggleFavorite(product.id);
        });
        media.appendChild(fav);

        const discount = discountPercent(product);
        if (discount) media.appendChild(node('span', 'dz-home-product-discount', '−' + discount + '%'));
        card.appendChild(media);

        const seller = sellerFromProduct(product);
        const brand = cleanText(product.brand, 50);
        if (brand) card.appendChild(node('span', 'dz-home-product-brand', brand));
        card.appendChild(node('strong', 'dz-home-product-name', cleanText(product.name, 100) || 'Товар'));
        const priceRow = node('div', 'dz-home-product-price-row');
        priceRow.appendChild(node('strong', 'dz-home-product-price', formatMoney(product.price)));
        if (discount) priceRow.appendChild(node('span', 'dz-home-product-old-price', formatMoney(product.previous_price)));
        card.appendChild(priceRow);
        if (seller) {
            const sellerLine = node('div', 'dz-home-product-seller');
            sellerLine.appendChild(node('span', '', cleanText(seller.shop_name, 70) || 'Магазин DZ'));
            const rating = Number(seller.rating_avg || seller.rating || 0);
            const reviews = Math.max(0, Number(seller.reviews_count) || 0);
            if (rating > 0 && reviews > 0) sellerLine.appendChild(node('small', '', '★ ' + rating.toFixed(1)));
            card.appendChild(sellerLine);
        }
        card.addEventListener('click', function () { openProduct(product); });
        card.addEventListener('keydown', function (event) {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                openProduct(product);
            }
        });
        return card;
    }

    function section(title, subtitle, actionLabel) {
        const block = node('section', 'dz-home-section');
        const head = node('header', 'dz-home-section-head');
        const copy = node('div');
        copy.appendChild(node('h2', '', title));
        if (subtitle) copy.appendChild(node('p', '', subtitle));
        head.appendChild(copy);
        if (actionLabel) {
            const action = node('button', 'dz-home-section-more', actionLabel);
            action.type = 'button';
            head.appendChild(action);
        }
        block.appendChild(head);
        return block;
    }

    function ensureTopbar() {
        const topbar = root.document.querySelector('#homePage .buyer-topbar');
        if (!topbar) return;
        const caption = topbar.querySelector('.buyer-brand-caption');
        if (caption) {
            caption.textContent = 'Больше, чем покупки в Telegram';
            caption.classList.add('dz-home-brand-caption-v2');
        }
        const actions = topbar.querySelector('.buyer-top-actions');
        if (actions && !actions.querySelector('[data-dz-home-favorites]')) {
            const button = node('button', 'buyer-icon-btn dz-home-top-favorite');
            button.type = 'button';
            button.dataset.dzHomeFavorites = '1';
            button.setAttribute('aria-label', 'Открыть избранное');
            button.appendChild(icon('heart'));
            button.addEventListener('click', function () {
                if (typeof root.openFavorites === 'function') root.openFavorites('home');
            });
            actions.appendChild(button);
        }

        const search = root.document.getElementById('topSearchInput');
        if (search) search.placeholder = 'Поиск товаров, брендов и магазинов…';
        const searchBar = root.document.getElementById('topSearchBar');
        if (searchBar && !searchBar.querySelector('[data-dz-home-filter]')) {
            const filter = node('button', 'dz-home-search-filter');
            filter.type = 'button';
            filter.dataset.dzHomeFilter = '1';
            filter.setAttribute('aria-label', 'Открыть фильтры');
            filter.appendChild(icon('sliders-horizontal'));
            filter.addEventListener('click', function (event) {
                event.preventDefault();
                event.stopPropagation();
                openDzHomeFilterSheet();
            });
            searchBar.appendChild(filter);
        }
    }

    function ensureRoot() {
        const page = root.document.getElementById('homePage');
        if (!page) return null;
        let home = root.document.getElementById('dzHomeV2');
        if (home) return home;
        home = node('div', 'dz-home-v2');
        home.id = 'dzHomeV2';
        const inline = root.document.getElementById('inlineSearchResults');
        if (inline && inline.parentNode === page) inline.insertAdjacentElement('afterend', home);
        else page.appendChild(home);
        page.classList.add('dz-home-v2-ready');
        return home;
    }

    function renderAudience(home, model) {
        const nav = node('div', 'dz-home-audience');
        nav.setAttribute('role', 'tablist');
        AUDIENCES.forEach(function (key) {
            const button = node(
                'button',
                'dz-home-audience-option' + (model.audience === key ? ' is-active' : ''),
                AUDIENCE_LABELS[key]
            );
            button.type = 'button';
            button.dataset.audience = key;
            button.setAttribute('role', 'tab');
            button.setAttribute('aria-selected', String(model.audience === key));
            button.addEventListener('click', function () {
                state.audience = writeAudiencePreference(key);
                state.hero = null;
                state.heroLoaded = false;
                haptic();
                render({ products: state.products });
            });
            nav.appendChild(button);
        });
        home.appendChild(nav);
    }

    function heroFallbackForAudience(audience, model) {
        const copy = {
            men: ['DZ · Мужчинам', 'Новый сезон уже здесь', 'Одежда, обувь и аксессуары для нового образа'],
            women: ['DZ · Женщинам', 'Новая коллекция', 'Свежие образы от магазинов DZ'],
            unisex: ['DZ · Унисекс', 'Стиль без рамок', 'Универсальные вещи и аксессуары'],
            all: ['DZ · Marketplace', 'Новое в DZ', 'Свежие поступления от магазинов']
        }[normalizeAudience(audience)];
        const visualProduct = model && Array.isArray(model.primary)
            ? model.primary.find(function (product) { return productImage(product); })
            : null;
        const firstCategory = model && Array.isArray(model.categories) ? model.categories[0] : null;
        return {
            kicker: copy[0],
            title: copy[1],
            subtitle: copy[2],
            cta_label: 'Смотреть',
            image_url: visualProduct ? productImage(visualProduct) : '',
            target_type: firstCategory ? 'category' : 'none',
            target_value: firstCategory ? firstCategory.key : null
        };
    }

    function bannerAudienceMatches(banner, audience) {
        const active = normalizeAudience(audience);
        if (active === 'all') return true;
        const direct = normalizeAudience(banner && banner.audience);
        if (banner && banner.audience && direct !== 'all') {
            return direct === active || (direct === 'unisex' && (active === 'men' || active === 'women'));
        }
        const raw = Array.isArray(banner && banner.audiences) ? banner.audiences : [];
        const allowed = raw.map(normalizeAudience).filter(function (value) { return value !== 'all'; });
        if (!allowed.length) return false;
        return allowed.includes(active) || (allowed.includes('unisex') && (active === 'men' || active === 'women'));
    }

    function chooseHero(payload, model) {
        const banners = Array.isArray(payload && payload.banners) ? payload.banners : [];
        const activeAudience = normalizeAudience(model && model.audience);
        const categoryKeys = new Set(
            Array.isArray(model && model.categories)
                ? model.categories.map(function (item) { return item.key; })
                : []
        );
        return banners.find(function (banner) {
            if (!bannerAudienceMatches(banner, activeAudience)) return false;
            const type = String(banner && banner.target_type || 'none');
            if (type === 'category') return categoryKeys.has(String(banner.target_value || ''));
            return ['none', 'product', 'shop'].includes(type);
        }) || null;
    }

    function renderHero(home, model) {
        const hero = node('section', 'dz-home-hero');
        const banner = state.hero || heroFallbackForAudience(model.audience, model);
        const imageUrl = safeUrl(banner.image_url);
        if (imageUrl) hero.style.backgroundImage = 'url(' + JSON.stringify(imageUrl) + ')';
        const shade = node('div', 'dz-home-hero-shade');
        const content = node('div', 'dz-home-hero-copy');
        content.appendChild(node('span', 'dz-home-hero-kicker', cleanText(banner.kicker, 80)));
        content.appendChild(node('h1', '', cleanText(banner.title, 160) || 'Новое в DZ'));
        content.appendChild(node('p', '', cleanText(banner.subtitle, 220)));
        const cta = node('button', 'dz-home-hero-cta', cleanText(banner.cta_label, 40) || 'Смотреть');
        cta.type = 'button';
        cta.appendChild(icon('arrow-right'));
        cta.addEventListener('click', function () { navigateHero(banner, model); });
        content.appendChild(cta);
        hero.append(shade, content);
        home.appendChild(hero);
    }

    function navigateHero(banner, model) {
        const type = String(banner && banner.target_type || 'none');
        const value = String(banner && banner.target_value || '');
        if (type === 'category' && model.categories.some(function (category) { return category.key === value; })) {
            return openCategory(value);
        }
        if (type === 'product' && value && typeof root.openProductDirect === 'function') return root.openProductDirect(value);
        if (type === 'shop' && value) return openStore({ slug: value });
        const first = model.categories[0];
        if (first) openCategory(first.key);
    }

    function renderTrust(home) {
        const trust = node('section', 'dz-home-trust');
        [
            ['badge-check', 'Проверенные', 'магазины'],
            ['package-check', 'Актуальное', 'наличие'],
            ['badge-percent', 'Выгодные', 'предложения'],
            ['message-circle', 'Поддержка', 'в Telegram']
        ].forEach(function (entry) {
            const item = node('div', 'dz-home-trust-item');
            const badge = node('span', 'dz-home-trust-icon');
            badge.appendChild(icon(entry[0]));
            const copy = node('span');
            copy.appendChild(node('strong', '', entry[1]));
            copy.appendChild(node('small', '', entry[2]));
            item.append(badge, copy);
            trust.appendChild(item);
        });
        home.appendChild(trust);
    }

    function renderCategories(home, model) {
        if (!model.categories.length) return;
        const block = section('Популярные категории', '', 'Все ›');
        const rail = node('div', 'dz-home-category-rail');
        model.categories.forEach(function (category) {
            const button = node('button', 'dz-home-category-card');
            button.type = 'button';
            const media = node('span', 'dz-home-category-media');
            const url = safeUrl(category.image);
            if (url) {
                const image = node('img');
                image.src = url;
                image.alt = '';
                image.loading = 'lazy';
                media.appendChild(image);
            } else {
                media.appendChild(icon('shopping-bag'));
            }
            button.append(media, node('strong', '', category.label));
            button.addEventListener('click', function () { openCategory(category.key); });
            rail.appendChild(button);
        });
        const more = block.querySelector('.dz-home-section-more');
        if (more) more.addEventListener('click', function () {
            if (typeof root.openAllCategoriesSheet === 'function') root.openAllCategoriesSheet();
        });
        block.appendChild(rail);
        home.appendChild(block);
    }

    function renderProductRail(home, title, subtitle, products, className) {
        if (!products.length) return null;
        const block = section(title, subtitle, 'Все ›');
        if (className) block.classList.add(className);
        const rail = node('div', 'dz-home-product-rail');
        products.forEach(function (product) { rail.appendChild(productCard(product)); });
        const more = block.querySelector('.dz-home-section-more');
        if (more) more.addEventListener('click', function () {
            if (typeof root.openCatalog === 'function') root.openCatalog();
        });
        block.appendChild(rail);
        home.appendChild(block);
        return block;
    }

    function renderPromo(home, model) {
        if (!model.promo.visible) return;
        const promo = node('button', 'dz-home-promo');
        promo.type = 'button';
        const gift = node('span', 'dz-home-promo-icon');
        gift.appendChild(icon('gift'));
        const copy = node('span', 'dz-home-promo-copy');
        copy.appendChild(node('small', '', 'Выгодно сейчас'));
        copy.appendChild(node('strong', '', model.promo.title));
        copy.appendChild(node('span', '', 'На товары со сниженной ценой'));
        const cta = node('span', 'dz-home-promo-cta', 'Смотреть');
        cta.appendChild(icon('arrow-right'));
        promo.append(gift, copy, cta);
        promo.addEventListener('click', function () {
            const target = root.document.querySelector('#dzHomeV2 .dz-home-primary');
            const rail = target && target.querySelector('.dz-home-product-rail');
            if (target && rail) {
                const title = target.querySelector('h2');
                if (title) title.textContent = 'Выгодно сейчас';
                rail.replaceChildren();
                model.promo.products.slice(0, 8).forEach(function (product) {
                    rail.appendChild(productCard(product));
                });
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
        });
        home.appendChild(promo);
    }

    function renderStores(home, model) {
        if (!model.stores.length) return;
        const block = section('Магазины DZ', '', 'Все ›');
        const rail = node('div', 'dz-home-store-rail');
        model.stores.forEach(function (store) {
            const button = node('button', 'dz-home-store-card');
            button.type = 'button';
            const avatar = node('span', 'dz-home-store-avatar');
            const logo = safeUrl(store.logo);
            if (logo) {
                const img = node('img');
                img.src = logo;
                img.alt = '';
                img.loading = 'lazy';
                avatar.appendChild(img);
            } else {
                avatar.textContent = cleanText(store.name, 1).toUpperCase() || 'D';
            }
            const copy = node('span', 'dz-home-store-copy');
            copy.appendChild(node('strong', '', store.name));
            copy.appendChild(node(
                'small',
                '',
                store.showRating
                    ? ('★ ' + store.rating.toFixed(1) + ' · ' + store.reviewsCount + ' отзыв.')
                    : (store.productCount + ' товаров')
            ));
            button.append(avatar, copy);
            button.addEventListener('click', function () { openStore(store); });
            rail.appendChild(button);
        });
        const more = block.querySelector('.dz-home-section-more');
        if (more) more.addEventListener('click', function () {
            if (typeof root.openAllShops === 'function') root.openAllShops();
        });
        block.appendChild(rail);
        home.appendChild(block);
    }

    function renderSellerCta(home) {
        const block = node('section', 'dz-home-seller-cta');
        const copy = node('div');
        copy.appendChild(node('strong', '', 'Продаёте товары?'));
        copy.appendChild(node('span', '', 'Откройте магазин в DZ и продавайте внутри Telegram.'));
        const button = node('button', '', 'Стать продавцом');
        button.type = 'button';
        button.appendChild(icon('arrow-right'));
        button.addEventListener('click', function () {
            try {
                const url = 'https://t.me/dz_seller_bot';
                if (root.Telegram && root.Telegram.WebApp && typeof root.Telegram.WebApp.openTelegramLink === 'function') {
                    root.Telegram.WebApp.openTelegramLink(url);
                } else {
                    root.open(url, '_blank', 'noopener');
                }
            } catch (_) {}
        });
        block.append(copy, button);
        home.appendChild(block);
    }

    function closeDzHomeFilterSheet() {
        const overlay = state.filterOverlay || (root && root.document && root.document.getElementById('dzHomeFilterOverlay'));
        if (!overlay) return;
        overlay.classList.remove('is-open');
        overlay.setAttribute('aria-hidden', 'true');
        if (root.document.body) root.document.body.classList.remove('dz-home-filter-open');
    }

    function openCategoryFilter(category) {
        const key = String(category || '').trim();
        if (!CATEGORY_META[key]) return;
        closeDzHomeFilterSheet();
        if (typeof root.openCategory === 'function') root.openCategory(key);
        root.setTimeout(function () {
            if (typeof root.openPlpFilterSheet === 'function') root.openPlpFilterSheet(key);
        }, 80);
    }

    function ensureFilterOverlay() {
        if (!root || !root.document || !root.document.body) return null;
        let overlay = root.document.getElementById('dzHomeFilterOverlay');
        if (overlay) {
            state.filterOverlay = overlay;
            return overlay;
        }
        overlay = node('div', 'dz-home-filter-overlay');
        overlay.id = 'dzHomeFilterOverlay';
        overlay.setAttribute('aria-hidden', 'true');
        overlay.addEventListener('click', function (event) {
            if (event.target === overlay) closeDzHomeFilterSheet();
        });

        const sheet = node('section', 'dz-home-filter-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.setAttribute('aria-labelledby', 'dzHomeFilterTitle');
        sheet.appendChild(node('div', 'dz-home-filter-handle'));
        const header = node('header', 'dz-home-filter-header');
        const headerCopy = node('div');
        headerCopy.appendChild(node('small', '', 'Каталог DZ'));
        const title = node('h2', '', 'Фильтры');
        title.id = 'dzHomeFilterTitle';
        headerCopy.appendChild(title);
        headerCopy.appendChild(node('p', '', 'Сначала выберите раздел — дальше откроются его точные фильтры.'));
        const close = node('button', 'dz-home-filter-close');
        close.type = 'button';
        close.setAttribute('aria-label', 'Закрыть фильтры');
        close.appendChild(icon('x'));
        close.addEventListener('click', closeDzHomeFilterSheet);
        header.append(headerCopy, close);
        sheet.appendChild(header);
        const options = node('div', 'dz-home-filter-options');
        options.dataset.dzHomeFilterOptions = '1';
        sheet.appendChild(options);
        overlay.appendChild(sheet);
        root.document.body.appendChild(overlay);
        state.filterOverlay = overlay;
        root.closeDzHomeFilterSheet = closeDzHomeFilterSheet;

        if (root.DZ_PLP_SHEET_SWIPE && typeof root.DZ_PLP_SHEET_SWIPE.bindSheet === 'function') {
            root.DZ_PLP_SHEET_SWIPE.bindSheet(sheet, overlay, {
                key: 'homeFilter',
                handleSelector: '.dz-home-filter-handle, .dz-home-filter-header',
                scrollSelector: '.dz-home-filter-options',
                closeName: 'closeDzHomeFilterSheet'
            });
        }
        renderIcons();
        return overlay;
    }

    function openDzHomeFilterSheet() {
        const overlay = ensureFilterOverlay();
        if (!overlay) return;
        const options = overlay.querySelector('[data-dz-home-filter-options]');
        if (!options) return;
        const categories = deriveCategoryModel(state.products, state.audience);
        options.replaceChildren();
        if (!categories.length) {
            options.appendChild(node('div', 'dz-home-filter-empty', 'Пока нет доступных категорий для этой витрины.'));
        } else {
            categories.forEach(function (category) {
                const button = node('button', 'dz-home-filter-option');
                button.type = 'button';
                const iconBox = node('span', 'dz-home-filter-option-icon');
                iconBox.appendChild(icon('sliders-horizontal'));
                const copy = node('span', 'dz-home-filter-option-copy');
                copy.appendChild(node('strong', '', category.label));
                copy.appendChild(node('small', '', category.filterLabel));
                const arrow = node('span', 'dz-home-filter-option-arrow');
                arrow.appendChild(icon('chevron-right'));
                button.append(iconBox, copy, arrow);
                button.addEventListener('click', function () { openCategoryFilter(category.key); });
                options.appendChild(button);
            });
        }
        overlay.classList.add('is-open');
        overlay.setAttribute('aria-hidden', 'false');
        if (root.document.body) root.document.body.classList.add('dz-home-filter-open');
        renderIcons();
        haptic();
    }

    async function loadHero(model) {
        if (!root || typeof root.apiJson !== 'function') return;
        try {
            const result = await root.apiJson('/public/home', { method: 'GET', timeoutMs: 5000 });
            if (!result || !result.ok) {
                state.heroLoaded = true;
                return;
            }
            const picked = chooseHero(result.data, model);
            state.heroLoaded = true;
            state.hero = picked;
            if (picked) render({ products: state.products, skipHeroFetch: true });
        } catch (_) {
            state.heroLoaded = true;
        }
    }

    function render(options) {
        if (!root || !root.document) return null;
        if (root._shopSlug) {
            setShopMode(true);
            const existing = root.document.getElementById('dzHomeV2');
            if (existing) existing.hidden = true;
            return null;
        }
        setShopMode(false);
        const incoming = options && Array.isArray(options.products) ? options.products : state.products;
        state.products = incoming || [];
        if (!state.products.length && Array.isArray(root._catalog)) state.products = root._catalog;
        state.audience = normalizeAudience(state.audience || readAudiencePreference());
        const model = buildHomeModel(state.products, state.audience);
        ensureTopbar();
        const home = ensureRoot();
        if (!home) return model;
        home.hidden = false;
        home.replaceChildren();
        renderAudience(home, model);
        renderHero(home, model);
        renderTrust(home);
        renderCategories(home, model);
        renderProductRail(home, 'Стоит посмотреть', 'Подборка из актуального ассортимента', model.primary, 'dz-home-primary');
        renderPromo(home, model);
        renderStores(home, model);
        renderProductRail(home, 'Новинки', 'Свежие поступления от магазинов DZ', model.newest, 'dz-home-newest');
        renderSellerCta(home);
        renderIcons();
        root.document.documentElement.dataset.dzHomeV2 = BUILD;
        if (!state.heroLoaded && !(options && options.skipHeroFetch)) loadHero(model);
        return model;
    }

    function attachCatalogHook() {
        if (!root || state.wrappedHomePicks || typeof root.renderHomePicks !== 'function') return false;
        const original = root.renderHomePicks;
        root.renderHomePicks = function (items) {
            const result = original.apply(this, arguments);
            if (!root._shopSlug) {
                try { render({ products: Array.isArray(items) ? items : [] }); }
                catch (error) { console.warn('[home-v2] render fallback active', error); }
            } else {
                setShopMode(true);
                const current = root.document && root.document.getElementById('dzHomeV2');
                if (current) current.hidden = true;
            }
            return result;
        };
        state.wrappedHomePicks = true;
        if (!root._shopSlug && Array.isArray(root._catalog) && root._catalog.length) {
            render({ products: root._catalog });
        } else if (root._shopSlug) {
            setShopMode(true);
        }
        return true;
    }

    function install() {
        if (!root || !root.document || state.installed) return;
        state.installed = true;
        state.audience = readAudiencePreference();
        root.closeDzHomeFilterSheet = closeDzHomeFilterSheet;
        const attempt = function () { attachCatalogHook(); };
        attempt();
        root.setTimeout(attempt, 0);
        root.setTimeout(attempt, 100);
        root.setTimeout(attempt, 600);
        if (root.document.readyState === 'loading') {
            root.document.addEventListener('DOMContentLoaded', attempt, { once: true });
        } else {
            attempt();
        }
    }

    return Object.freeze({
        BUILD,
        AUDIENCE_STORAGE_KEY,
        normalizeAudience,
        getProductAudience,
        matchesAudience,
        hasPositiveStock,
        eligibleForHome,
        deriveCategoryModel,
        discountPercent,
        derivePromoModel,
        deriveStoreModel,
        newestProducts,
        primaryProducts,
        buildHomeModel,
        chooseHero,
        render,
        openDzHomeFilterSheet,
        closeDzHomeFilterSheet,
        install
    });
});
