/* DZ Buyer Size Fit — size guide and fit recommendations only. */
(function () {
    'use strict';

    const BUILD = '1.1.0';
    const FIT = Object.freeze({
        small: ['Маломерит', 'Рекомендуем рассмотреть размер больше привычного.'],
        true_to_size: ['Размер в размер', 'Соответствует размерной сетке.'],
        large: ['Большемерит', 'Рекомендуем рассмотреть размер меньше привычного.']
    });
    const FIT_SCALES = Object.freeze({
        clothes_intl: Object.freeze(['XXS','XS','S','M','L','XL','XXL','3XL']),
        clothes_ru: Object.freeze(['38','40','42','44','46','48','50','52','54','56','58','60']),
        shoes_eu: Object.freeze(Array.from({ length: 23 }, (_, index) => String(index + 24)))
    });

    function clean(value, max = 500) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max);
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function measurement(value) {
        return clean(value, 24).replace(/[^0-9.,\-–—/ ]+/g, '').slice(0, 24);
    }

    function extras(product) {
        return product?.extra_fields && typeof product.extra_fields === 'object' && !Array.isArray(product.extra_fields)
            ? product.extra_fields
            : {};
    }

    function sizes(product) {
        const seen = new Set();
        return String(product?.sizes || '')
            .split(',')
            .map(value => clean(value, 50))
            .filter(value => {
                const key = value.toLocaleLowerCase('ru-RU');
                if (!value || seen.has(key)) return false;
                seen.add(key);
                return true;
            })
            .slice(0, 40);
    }

    function fit(product) {
        const value = clean(extras(product).size_behavior, 40);
        return FIT[value] ? { value, title: FIT[value][0], text: FIT[value][1] } : null;
    }

    function productType(product) {
        const category = clean(product?.category, 50);
        const registry = window.DZ_TAXONOMY_REGISTRY;
        if (registry && typeof registry.productType === 'function') {
            return clean(registry.productType(category), 30) || 'generic';
        }
        return ['clothes','shoes','accessories','beauty','perfume'].includes(category)
            ? category
            : 'generic';
    }

    function chart(product) {
        const type = productType(product);
        const source = extras(product).size_chart;
        if (!['clothes', 'shoes'].includes(type)
            || !source
            || typeof source !== 'object'
            || !Array.isArray(source.rows)
            || (source.type && source.type !== type)) return null;

        const allowed = new Set(sizes(product).map(value => value.toLocaleLowerCase('ru-RU')));
        const rows = source.rows.slice(0, 40).map(row => {
            const size = clean(row?.size, 50);
            if (!size || (allowed.size && !allowed.has(size.toLocaleLowerCase('ru-RU')))) return null;
            if (type === 'shoes') {
                const foot_cm = measurement(row?.foot_cm);
                return foot_cm ? { size, foot_cm } : null;
            }
            const chest = measurement(row?.chest);
            const waist = measurement(row?.waist);
            const hips = measurement(row?.hips);
            return (chest || waist || hips) ? { size, chest, waist, hips } : null;
        }).filter(Boolean);

        return rows.length
            ? {
                type: type,
                source: clean(source.source, 30) || 'seller',
                scheme: clean(extras(product).size_scheme, 40),
                rows
            }
            : null;
    }

    function recommendationScheme(data) {
        const known = new Set(['clothes_intl', 'clothes_ru', 'shoes_eu']);
        if (!data || data.source !== 'dz_standard') return '';
        if (known.has(data.scheme)) return data.scheme;
        const values = data.rows.map(row => clean(row.size, 50));
        if (data.type === 'shoes' && values.every(value => /^\d{2}$/.test(value))) return 'shoes_eu';
        if (data.type === 'clothes') {
            const intl = new Set(['XXS','XS','S','M','L','XL','XXL','3XL']);
            if (values.every(value => intl.has(value.toUpperCase()))) return 'clothes_intl';
            if (values.every(value => /^\d{2}$/.test(value) && Number(value) >= 38 && Number(value) <= 60 && Number(value) % 2 === 0)) return 'clothes_ru';
        }
        return '';
    }

    function fitRecommendationRows(product, data) {
        const config = fit(product);
        const scheme = recommendationScheme(data);
        const scale = FIT_SCALES[scheme];
        if (!config || !scale) return [];
        const usualOffset = config.value === 'small' ? -1 : config.value === 'large' ? 1 : 0;
        const scaleIndex = new Map(scale.map((value, index) => [value.toLocaleLowerCase('ru-RU'), index]));
        return data.rows.map(row => {
            const recommended = clean(row.size, 50);
            const index = scaleIndex.get(recommended.toLocaleLowerCase('ru-RU'));
            if (index == null) return null;
            const usual = scale[index + usualOffset];
            return usual ? { usual, recommended } : null;
        }).filter(Boolean);
    }

    function fitRecommendationHost(body) {
        let host = document.getElementById('dzSizeFitRecommendations');
        if (host) return host;
        const table = body?.closest?.('table');
        if (!table || !table.parentNode) return null;
        host = el('section', 'dz-size-fit-recommendations');
        host.id = 'dzSizeFitRecommendations';
        table.parentNode.insertBefore(host, table);
        return host;
    }

    function renderFitRecommendations(product, data, body) {
        const host = fitRecommendationHost(body);
        if (!host) return;
        const rows = fitRecommendationRows(product, data);
        host.replaceChildren();
        if (!rows.length) {
            host.hidden = true;
            return;
        }
        host.hidden = false;
        host.append(
            el('strong', 'dz-size-fit-recommendations-title', 'Подбор по посадке'),
            el('small', 'dz-size-fit-recommendations-help', 'Ваш обычный размер → размер этой модели')
        );
        const list = el('div', 'dz-size-fit-map');
        rows.forEach(item => {
            const chip = el('div', 'dz-size-fit-map-item');
            chip.dataset.usualSize = item.usual;
            chip.dataset.recommendedSize = item.recommended;
            chip.append(el('span', '', item.usual), el('b', '', '→'), el('strong', '', item.recommended));
            list.appendChild(chip);
        });
        host.appendChild(list);
    }

    function renderFit(product) {
        document.getElementById('dzProductSizeBehavior')?.remove();
        const link = document.getElementById('sizeGuideLink');
        const config = fit(product);
        if (!link) return;
        if (config) link.dataset.dzFitTitle = config.title;
        else delete link.dataset.dzFitTitle;
    }

    function highlightGuide() {
        const active = document.querySelector('#productSizes .dz-product-size-option.active[data-variant-size]');
        const key = clean(active?.dataset.variantSize, 50).toLocaleLowerCase('ru-RU');
        document.querySelectorAll('#sizeGuideModalRows tr[data-size-guide-size]').forEach(row =>
            row.classList.toggle('is-selected', Boolean(key) && row.dataset.sizeGuideSize.toLocaleLowerCase('ru-RU') === key));
        document.querySelectorAll('#dzSizeFitRecommendations [data-recommended-size]').forEach(item =>
            item.classList.toggle('is-selected', Boolean(key) && clean(item.dataset.recommendedSize, 50).toLocaleLowerCase('ru-RU') === key));
    }

    function renderGuide(product) {
        const link = document.getElementById('sizeGuideLink');
        const head = document.getElementById('sizeGuideModalHead');
        const body = document.getElementById('sizeGuideModalRows');
        if (!link || !head || !body) return;
        const data = chart(product);
        head.replaceChildren();
        body.replaceChildren();
        if (!data) {
            link.style.display = 'none';
            const recommendations = document.getElementById('dzSizeFitRecommendations');
            if (recommendations) recommendations.hidden = true;
            return;
        }

        const config = fit(product);
        renderFitRecommendations(product, data, body);
        link.replaceChildren();
        const ruler = el('i');
        ruler.dataset.dzIcon = 'ruler';
        const chevron = el('i');
        chevron.dataset.dzIcon = 'chevron-right';
        link.append(ruler, document.createTextNode(config ? config.title : 'Таблица размеров'), chevron);
        link.style.display = 'inline-flex';

        const title = document.querySelector('#sizeGuideModal .size-guide-title');
        if (title) title.textContent = 'Как выбрать размер';
        const note = document.querySelector('#sizeGuideModal .nv-size-guide-note');
        const automatic = data.source === 'dz_standard';
        if (note) {
            const prefix = config ? `${config.title}. ${config.text} ` : '';
            note.textContent = automatic
                ? `${prefix}Ориентировочная стандартная сетка DZ. Для точной посадки учитывайте особенности бренда.`
                : `${prefix}Таблица указана продавцом для этой модели.`;
        }

        const th = text => el('th', '', text);
        if (data.type === 'shoes') head.append(th('Размер'), th('Длина стопы, см'));
        else head.append(th('Размер'), th('Грудь'), th('Талия'), th('Бёдра'));
        data.rows.forEach(item => {
            const row = el('tr');
            row.dataset.sizeGuideSize = item.size;
            row.appendChild(el('td', 'is-size', item.size));
            if (data.type === 'shoes') row.appendChild(el('td', '', item.foot_cm));
            else row.append(el('td', '', item.chest || '—'), el('td', '', item.waist || '—'), el('td', '', item.hips || '—'));
            body.appendChild(row);
        });
        highlightGuide();
        window.DZ_ICONS?.render(document);
    }

    function render(product) {
        if (!product || typeof product !== 'object') return;
        renderFit(product);
        renderGuide(product);
    }

    window.addEventListener('dz:buyer-product-opened', event => render(event.detail?.product));
    document.addEventListener('click', event => {
        if (!event.target.closest('#productSizes [data-variant-size]')) return;
        window.queueMicrotask(highlightGuide);
    });

    window.DZ_BUYER_SIZE_FIT = Object.freeze({ BUILD, render, highlightGuide });
})();
