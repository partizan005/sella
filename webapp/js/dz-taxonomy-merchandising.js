(function () {
    'use strict';

    const BUILD = 'SUPERADMIN2B.0';
    let scheduled = false;

    function registry() {
        return window.DZ_TAXONOMY_REGISTRY || null;
    }

    function categories() {
        const owner = registry();
        return owner && typeof owner.getAll === 'function' ? owner.getAll() : [];
    }

    function rankHomeCategories(rows) {
        return (Array.isArray(rows) ? rows : []).slice().sort(function (a, b) {
            const featuredDelta = Number(b && b.is_featured === true) - Number(a && a.is_featured === true);
            if (featuredDelta) return featuredDelta;
            const aPosition = Number(a && a.position);
            const bPosition = Number(b && b.position);
            const positionDelta = (Number.isFinite(aPosition) ? aPosition : 0) - (Number.isFinite(bPosition) ? bPosition : 0);
            if (positionDelta) return positionDelta;
            return String(a && a.code || '').localeCompare(String(b && b.code || ''));
        });
    }

    function categoryMap() {
        return new Map(categories().map(function (row) { return [String(row.code), row]; }));
    }

    function safeUrl(value) {
        try {
            if (typeof window.safeHttpsUrl === 'function') return window.safeHttpsUrl(value) || '';
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function activeAudience() {
        try {
            const value = String(localStorage.getItem('dz_home_audience') || '').trim();
            return ['men', 'women', 'all'].includes(value) ? value : 'all';
        } catch (_) { return 'all'; }
    }

    function patchHomeCategories() {
        const homeOwner = window.DZ_HOME_V2;
        const rail = document.querySelector('#dzHomeV2 .dz-home-category-rail');
        const owner = registry();
        if (!homeOwner || !rail || !owner || typeof homeOwner.deriveCategoryModel !== 'function') return;

        const products = Array.isArray(window._catalog) ? window._catalog : [];
        const audience = activeAudience();
        const ordered = rankHomeCategories(categories()).map(function (category) {
            const code = String(category.code || '');
            const items = products.filter(function (product) {
                if (String(product && product.category || '') !== code) return false;
                const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
                    ? product.extra_fields
                    : {};
                if (extra.is_published === false) return false;
                if (typeof homeOwner.hasPositiveStock === 'function' && !homeOwner.hasPositiveStock(product)) return false;
                if (typeof homeOwner.matchesAudience === 'function' && !homeOwner.matchesAudience(product, audience)) return false;
                return true;
            });
            if (!items.length) return null;
            const productWithImage = items.find(function (product) {
                return safeUrl(product && (product.photo || (Array.isArray(product.photos) && product.photos[0])));
            }) || items[0];
            return {
                code: code,
                title: String(category.title || code),
                image: safeUrl(category.image_url)
                    || safeUrl(productWithImage && (productWithImage.photo || (Array.isArray(productWithImage.photos) && productWithImage.photos[0]))),
                count: items.length
            };
        }).filter(Boolean).slice(0, 4);

        rail.replaceChildren();
        ordered.forEach(function (category) {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'dz-home-category-card';
            button.dataset.category = category.code;

            const media = document.createElement('span');
            media.className = 'dz-home-category-media';
            if (category.image) {
                const image = document.createElement('img');
                image.src = category.image;
                image.alt = '';
                image.loading = 'lazy';
                media.appendChild(image);
            } else {
                const icon = document.createElement('i');
                icon.setAttribute('data-dz-icon', 'shopping-bag');
                media.appendChild(icon);
            }

            const title = document.createElement('strong');
            title.textContent = category.title;
            const count = document.createElement('small');
            count.className = 'dz-home-category-count';
            count.textContent = typeof homeOwner.formatProductCount === 'function'
                ? homeOwner.formatProductCount(category.count)
                : String(category.count);
            button.append(media, title, count);
            button.addEventListener('click', function () {
                if (typeof window.navigateToCategory === 'function') {
                    window.navigateToCategory(category.code, { subcategory: '', presetKey: '', presetLabel: '' });
                } else if (typeof window.openCategory === 'function') {
                    window.openCategory(category.code);
                }
            });
            rail.appendChild(button);
        });

        const section = rail.closest('.dz-home-section');
        if (section) section.hidden = ordered.length === 0;
        try {
            if (window.DZ_ICONS && typeof window.DZ_ICONS.render === 'function') window.DZ_ICONS.render(document);
        } catch (_) {}
    }

    function patchCatalogCategories() {
        const meta = categoryMap();
        const list = document.querySelector('#catalogHubPage .dz-catalog-v2-list');
        if (!list) return;
        const cards = new Map();
        list.querySelectorAll('.dz-catalog-v2-card[data-category]').forEach(function (card) {
            cards.set(String(card.dataset.category || ''), card);
        });

        const orderedCards = [];
        categories().forEach(function (category) {
            const card = cards.get(String(category.code));
            if (!card) return; // zero-product categories stay off the storefront
            const heading = card.querySelector('.dz-catalog-v2-heading strong');
            if (heading) heading.textContent = String(category.title || '');
            const image = card.querySelector('.dz-catalog-v2-media img');
            const imageUrl = safeUrl(category.image_url);
            if (image && imageUrl) image.src = imageUrl;
            const main = card.querySelector('.dz-catalog-v2-main');
            const count = card.querySelector('.dz-catalog-v2-heading small');
            if (main) {
                main.setAttribute('aria-label', [String(category.title || ''), count && count.textContent].filter(Boolean).join(', '));
            }
            orderedCards.push(card);
        });
        cards.forEach(function (card, code) {
            if (!meta.has(code)) card.remove();
        });
        if (orderedCards.length) {
            orderedCards.forEach(function (card) { list.appendChild(card); });
        }
    }

    function patchCategoryPages() {
        const meta = categoryMap();
        document.querySelectorAll('.category-page[data-catalog-category]').forEach(function (page) {
            const category = meta.get(String(page.dataset.catalogCategory || ''));
            if (!category) return;
            const title = page.querySelector('.native-catalog-heading h1');
            const summary = page.querySelector('.native-catalog-heading p');
            if (title) title.textContent = String(category.title || '');
            if (summary && String(category.summary || '').trim()) summary.textContent = String(category.summary);
        });
    }

    function apply() {
        scheduled = false;
        patchHomeCategories();
        patchCatalogCategories();
        patchCategoryPages();
        document.documentElement.dataset.dzTaxonomyMerchandising = BUILD;
    }

    function schedule() {
        if (scheduled) return;
        scheduled = true;
        window.requestAnimationFrame(apply);
    }

    window.addEventListener('dz:taxonomy-loaded', schedule);
    window.addEventListener('dz:catalog-loaded', function () {
        schedule();
        window.setTimeout(schedule, 0);
    });
    document.addEventListener('DOMContentLoaded', function () {
        schedule();
        window.setTimeout(schedule, 120);
        window.setTimeout(schedule, 700);
    }, { once: true });

    window.DZ_TAXONOMY_MERCHANDISING = Object.freeze({
        build: BUILD,
        rankHomeCategories: rankHomeCategories,
        apply: apply,
        schedule: schedule
    });
})();