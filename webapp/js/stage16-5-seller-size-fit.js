/* Stage 16.5 — Seller Workspace size/fit editor and legacy inventory migration UX. */
(function () {
    'use strict';

    const BUILD = 'SUPERADMIN2B.0';
    const PRODUCT_PATHS = new Set(['/add-product', '/update-product']);
    const FIT_VALUES = new Set(['small', 'true_to_size', 'large']);
    let installed = false;
    let products = [];
    let variantsByProduct = new Map();
    let pendingProduct = null;
    let activeMigration = null;

    function clean(value, max = 500) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max);
    }

    function productTypeForCategory(category) {
        const bridge = window.DZ_SELLER_TAXONOMY_BRIDGE;
        return bridge && typeof bridge.productType === 'function'
            ? bridge.productType(category)
            : 'generic';
    }

    function defaultSizeScheme(productType) {
        if (productType === 'shoes') return 'shoes_eu';
        if (productType === 'clothes') return 'clothes_intl';
        if (productType === 'beauty' || productType === 'perfume') return 'none';
        return 'custom';
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function pathOf(value) {
        try { return new URL(String(value || ''), window.location.origin).pathname; }
        catch (_) { return String(value || '').split('?')[0]; }
    }

    function optionsList(value) {
        const seen = new Set();
        return String(value || '').split(',').map(value => clean(value, 50)).filter(value => {
            const key = value.toLocaleLowerCase('ru-RU');
            if (!value || seen.has(key)) return false;
            seen.add(key);
            return true;
        }).slice(0, 40);
    }

    function measurement(value) {
        return clean(value, 24).replace(/[^0-9.,\-–—/ ]+/g, '').slice(0, 24);
    }

    const CLOTHES_STANDARD = Object.freeze({
        XXS: { chest: '76–80', waist: '56–60', hips: '82–86' },
        XS: { chest: '80–84', waist: '60–64', hips: '86–90' },
        S: { chest: '84–88', waist: '64–68', hips: '90–94' },
        M: { chest: '88–92', waist: '68–72', hips: '94–98' },
        L: { chest: '92–96', waist: '72–76', hips: '98–102' },
        XL: { chest: '96–100', waist: '76–80', hips: '102–106' },
        XXL: { chest: '100–104', waist: '80–84', hips: '106–110' },
        '3XL': { chest: '104–108', waist: '84–88', hips: '110–114' }
    });
    const CLOTHES_RU_WOMEN = Object.freeze({
        '38': { chest: '76', waist: '58', hips: '82' }, '40': { chest: '80', waist: '62', hips: '86' },
        '42': { chest: '84', waist: '66', hips: '90' }, '44': { chest: '88', waist: '70', hips: '94' },
        '46': { chest: '92', waist: '74', hips: '98' }, '48': { chest: '96', waist: '78', hips: '102' },
        '50': { chest: '100', waist: '82', hips: '106' }, '52': { chest: '104', waist: '86', hips: '110' },
        '54': { chest: '108', waist: '90', hips: '114' }, '56': { chest: '112', waist: '94', hips: '118' }
    });
    const CLOTHES_RU_MEN = Object.freeze({
        '44': { chest: '88', waist: '76', hips: '94' }, '46': { chest: '92', waist: '80', hips: '98' },
        '48': { chest: '96', waist: '84', hips: '102' }, '50': { chest: '100', waist: '88', hips: '106' },
        '52': { chest: '104', waist: '92', hips: '110' }, '54': { chest: '108', waist: '96', hips: '114' },
        '56': { chest: '112', waist: '100', hips: '118' }, '58': { chest: '116', waist: '104', hips: '122' },
        '60': { chest: '120', waist: '108', hips: '126' }
    });
    const SHOE_STANDARD = Object.freeze({
        '24': '15', '25': '15.5', '26': '16.5', '27': '17', '28': '17.5', '29': '18.5',
        '30': '19', '31': '19.5', '32': '20.5', '33': '21', '34': '21.5', '35': '22.5',
        '36': '23', '37': '23.5', '38': '24.5', '39': '25', '40': '25.5', '41': '26.5',
        '42': '27', '43': '27.5', '44': '28.5', '45': '29', '46': '30'
    });

    function automaticSizeChart(productType, sizeValues, scheme, audience) {
        const rows = [];
        for (const rawSize of (sizeValues || []).slice(0, 40)) {
            const size = clean(rawSize, 50);
            if (!size) continue;
            if (productType === 'shoes' && scheme === 'shoes_eu') {
                const foot_cm = SHOE_STANDARD[size];
                if (foot_cm) rows.push({ size, foot_cm });
                continue;
            }
            if (productType === 'clothes' && scheme === 'clothes_intl') {
                const standard = CLOTHES_STANDARD[size.toUpperCase()];
                if (standard) rows.push({ size, ...standard });
                continue;
            }
            if (productType === 'clothes' && scheme === 'clothes_ru') {
                const table = audience === 'women' ? CLOTHES_RU_WOMEN : audience === 'men' ? CLOTHES_RU_MEN : null;
                const standard = table && table[size];
                if (standard) rows.push({ size, ...standard });
            }
        }
        return { type: productType, source: 'dz_standard', rows };
    }

    function sizeChartSummary(item, productType) {
        if (productType === 'shoes') return `Стопа ${item.foot_cm} см`;
        return `Грудь ${item.chest} · талия ${item.waist} · бёдра ${item.hips}`;
    }

    function extra(product) {
        return product && product.extra_fields && typeof product.extra_fields === 'object' && !Array.isArray(product.extra_fields)
            ? product.extra_fields : {};
    }

    function editor() {
        const overlay = document.querySelector('.swp-editor-overlay');
        return overlay && !overlay.hidden && overlay.getAttribute('aria-hidden') !== 'true' ? overlay : null;
    }

    function fieldByLabel(overlay, prefix) {
        if (!overlay) return null;
        const target = String(prefix || '').toLocaleLowerCase('ru-RU');
        const field = Array.from(overlay.querySelectorAll('.swp-field')).find(item => {
            const first = item.firstElementChild;
            const label = first && first.tagName === 'SPAN' ? first : item.querySelector('span');
            return clean(label?.textContent, 100).toLocaleLowerCase('ru-RU').startsWith(target);
        });
        return field?.querySelector('input,select,textarea') || null;
    }

    function cacheProducts(data) {
        if (!Array.isArray(data?.products)) return;
        const map = new Map(products.map(item => [String(item.id), item]));
        data.products.forEach(item => { if (item?.id != null) map.set(String(item.id), item); });
        products = [...map.values()];
    }

    function cacheVariants(data) {
        if (!Array.isArray(data?.variants)) return;
        const map = new Map();
        data.variants.forEach(row => {
            const id = String(row?.product_id || '');
            if (!id) return;
            if (!map.has(id)) map.set(id, []);
            map.get(id).push({
                id: row.id == null ? null : String(row.id),
                product_id: id,
                size: row.size == null || row.size === '' ? null : String(row.size),
                color: row.color == null || row.color === '' ? null : String(row.color),
                stock: Math.max(0, Number(row.stock) || 0),
                is_unassigned: row.is_unassigned === true,
                stock_pool_id: row.stock_pool_id == null || row.stock_pool_id === '' ? null : String(row.stock_pool_id)
            });
        });
        variantsByProduct = map;
    }

    function inferProduct(overlay) {
        if (pendingProduct) return pendingProduct;
        const name = clean(fieldByLabel(overlay, 'Название')?.value, 200).toLocaleLowerCase('ru-RU');
        const price = Number(fieldByLabel(overlay, 'Цена')?.value);
        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        if (!name) return null;
        const matches = products.filter(item =>
            clean(item?.name, 200).toLocaleLowerCase('ru-RU') === name &&
            (!Number.isFinite(price) || Number(item?.price) === price) &&
            (!category || clean(item?.category, 50) === category)
        );
        return matches.length === 1 ? matches[0] : null;
    }

    function findProductFromCard(card) {
        const name = clean(card.querySelector('.seller-product-copy strong')?.textContent, 200).toLocaleLowerCase('ru-RU');
        const detail = clean(card.querySelector('.seller-product-copy span')?.textContent, 160).toLocaleLowerCase('ru-RU');
        const price = Number(clean(card.querySelector('.seller-product-price')?.textContent, 80).replace(/[^0-9]/g, '') || 0);
        const matches = products.filter(item => {
            if (clean(item?.name, 200).toLocaleLowerCase('ru-RU') !== name) return false;
            if (price && Number(item?.price) !== price) return false;
            const itemDetail = [clean(item?.brand, 70), clean(item?.subcategory || item?.category, 70)]
                .filter(Boolean).join(' · ').toLocaleLowerCase('ru-RU');
            return !detail || detail === itemDetail;
        });
        return matches.length === 1 ? matches[0] : null;
    }

    function chartMapFromProduct(product, productType) {
        const chart = extra(product).size_chart;
        const map = new Map();
        if (!chart || typeof chart !== 'object' || !Array.isArray(chart.rows) || (chart.type && chart.type !== productType)) return map;
        chart.rows.slice(0, 40).forEach(row => {
            const size = clean(row?.size, 50);
            if (!size) return;
            map.set(size.toLocaleLowerCase('ru-RU'), {
                chest: measurement(row?.chest), waist: measurement(row?.waist),
                hips: measurement(row?.hips), foot_cm: measurement(row?.foot_cm)
            });
        });
        return map;
    }

    function chartMapFromDom(section) {
        const map = new Map();
        section.querySelectorAll('[data-size-chart-row]').forEach(row => {
            const size = clean(row.dataset.sizeChartRow, 50);
            if (!size) return;
            map.set(size.toLocaleLowerCase('ru-RU'), {
                chest: measurement(row.querySelector('[data-chart-field="chest"]')?.value),
                waist: measurement(row.querySelector('[data-chart-field="waist"]')?.value),
                hips: measurement(row.querySelector('[data-chart-field="hips"]')?.value),
                foot_cm: measurement(row.querySelector('[data-chart-field="foot_cm"]')?.value)
            });
        });
        return map;
    }

    function chartInput(field, value, placeholder) {
        const input = el('input', 'dz-size-chart-input');
        input.type = 'text'; input.inputMode = 'decimal'; input.maxLength = 24;
        input.dataset.chartField = field; input.placeholder = placeholder; input.value = value || '';
        input.addEventListener('input', () => {
            const next = measurement(input.value);
            if (input.value !== next) input.value = next;
        });
        return input;
    }

    function setBehavior(section, value) {
        const next = FIT_VALUES.has(value) ? value : '';
        section.dataset.sizeBehaviorValue = next;
        section.querySelectorAll('[data-size-behavior]').forEach(button => {
            const selected = button.dataset.sizeBehavior === next;
            button.classList.toggle('is-selected', selected);
            button.setAttribute('aria-pressed', selected ? 'true' : 'false');
        });
    }

    function renderChart(section, product, preserve) {
        const overlay = editor();
        if (!overlay) return;
        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        const productType = productTypeForCategory(category);
        const audience = clean(fieldByLabel(overlay, 'Для кого')?.value, 30);
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const scheme = clean(overlay.dataset.dzSizeScheme, 40) || defaultSizeScheme(productType);
        const host = section.querySelector('[data-dz-size-chart-host]');
        const intro = section.querySelector('[data-dz-size-chart-intro]');
        if (!host || !intro) return;
        host.replaceChildren();
        section.hidden = !['clothes', 'shoes'].includes(productType);
        if (section.hidden) return;
        if (!sizeValues.length) {
            intro.textContent = 'Добавьте размеры товара — DZ подключит сетку автоматически.';
            host.appendChild(el('div', 'dz-size-chart-empty', 'Размеры пока не добавлены.'));
            return;
        }

        const chart = automaticSizeChart(productType, sizeValues, scheme, audience);
        intro.textContent = chart.rows.length
            ? 'Продавцу ничего заполнять не нужно — используется стандартная ориентировочная сетка DZ.'
            : 'Размеры сохранены. Для этой системы обозначений дополнительные мерки не требуются.';

        const preview = el('div', 'dz-auto-size-chart');
        const head = el('div', 'dz-auto-size-chart-head');
        head.append(el('strong', '', 'Размерная сетка'), el('span', '', 'Автоматически'));
        preview.appendChild(head);
        if (chart.rows.length) {
            chart.rows.forEach(item => {
                const row = el('div', 'dz-auto-size-chart-row');
                row.append(el('strong', '', item.size), el('span', '', sizeChartSummary(item, productType)));
                preview.appendChild(row);
            });
        } else {
            const row = el('div', 'dz-auto-size-chart-row');
            row.append(el('strong', '', 'Размеры'), el('span', '', sizeValues.join(' · ')));
            preview.appendChild(row);
        }
        host.appendChild(preview);
    }

    function buildSizeFitSection(product) {
        const section = el('section', 'swp-section dz-size-fit-editor');
        section.dataset.dzSizeFitEditor = BUILD;
        section.appendChild(el('h3', 'swp-section-title', 'Размер и посадка'));
        section.appendChild(el('p', 'dz-size-fit-help', 'Посадка модели и размерная сетка помогают покупателю выбрать вариант до оформления.'));
        section.appendChild(el('div', 'dz-size-fit-label', 'Как идёт размер'));
        const group = el('div', 'dz-size-behavior-options');
        [['','Не указано'],['small','Маломерит'],['true_to_size','Размер в размер'],['large','Большемерит']].forEach(([value, label]) => {
            const button = el('button', 'dz-size-behavior-option', label);
            button.type = 'button'; button.dataset.sizeBehavior = value; button.setAttribute('aria-pressed', 'false');
            button.addEventListener('click', () => { setBehavior(section, value); try { window.hapticSelection?.(); } catch (_) {} });
            group.appendChild(button);
        });
        section.appendChild(group);
        section.appendChild(el('div', 'dz-size-fit-label dz-size-chart-title', 'Размерная сетка товара'));
        const intro = el('p', 'dz-size-fit-help'); intro.dataset.dzSizeChartIntro = '1';
        const host = el('div', 'dz-size-chart-host'); host.dataset.dzSizeChartHost = '1';
        section.append(intro, host);
        setBehavior(section, FIT_VALUES.has(clean(extra(product).size_behavior, 40)) ? clean(extra(product).size_behavior, 40) : '');
        return section;
    }

    function readSizeFitPayload() {
        const overlay = editor();
        const section = overlay?.querySelector('[data-dz-size-fit-editor]');
        if (!section) return null;
        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        const productType = productTypeForCategory(category);
        const audience = clean(fieldByLabel(overlay, 'Для кого')?.value, 30);
        const scheme = clean(overlay.dataset.dzSizeScheme, 40) || defaultSizeScheme(productType);
        const selected = section.querySelector('[data-size-behavior].is-selected');
        const behavior = ['clothes', 'shoes'].includes(productType) && FIT_VALUES.has(selected?.dataset.sizeBehavior)
            ? selected.dataset.sizeBehavior
            : '';
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const chart = ['clothes', 'shoes'].includes(productType)
            ? automaticSizeChart(productType, sizeValues, scheme, audience)
            : { rows: [] };
        return { behavior, scheme, chart: chart.rows.length ? chart : null };
    }

    function mergeSizeFit(options) {
        if (!options?.json || typeof options.json !== 'object') return options;
        const data = readSizeFitPayload();
        if (!data) return options;
        const next = { ...options, json: { ...options.json } };
        const extras = next.json.extra_fields && typeof next.json.extra_fields === 'object' && !Array.isArray(next.json.extra_fields)
            ? { ...next.json.extra_fields } : {};
        delete extras.size_behavior; delete extras.size_chart; delete extras.size_scheme;
        if (data.behavior) extras.size_behavior = data.behavior;
        if (data.scheme) extras.size_scheme = data.scheme;
        if (data.chart) extras.size_chart = data.chart;
        next.json.extra_fields = extras;
        return next;
    }

    function oldStockBySize(rows) {
        const map = new Map();
        rows.filter(row => row.is_unassigned).forEach(row => {
            const size = clean(row.size, 50) || 'Без размера';
            map.set(size, (map.get(size) || 0) + Math.max(0, Number(row.stock) || 0));
        });
        return map;
    }

    function assignedStockBySize(overlay) {
        const map = new Map();
        overlay.querySelectorAll('.swp-variant-row[data-size] input').forEach(input => {
            const size = clean(input.closest('.swp-variant-row')?.dataset.size, 50) || 'Без размера';
            map.set(size, (map.get(size) || 0) + Math.max(0, Number(input.value) || 0));
        });
        return map;
    }

    function migrationDiff() {
        if (!activeMigration) return [];
        const assigned = assignedStockBySize(activeMigration.overlay);
        return [...activeMigration.old.entries()].map(([size, oldStock]) => ({ size, oldStock, newStock: assigned.get(size) || 0 }))
            .filter(item => item.oldStock !== item.newStock);
    }

    function updateMigrationStatus() {
        if (!activeMigration) return;
        if (!activeMigration.prepared) {
            activeMigration.status.classList.remove('is-ok');
            activeMigration.status.classList.add('is-warning');
            activeMigration.status.textContent = 'Нажмите «Распределить по цветам», затем укажите реальные количества.';
            return;
        }
        const diff = migrationDiff();
        activeMigration.status.classList.toggle('is-ok', diff.length === 0);
        activeMigration.status.classList.toggle('is-warning', diff.length > 0);
        if (!diff.length) {
            activeMigration.status.textContent = 'Готово: остаток каждого размера сохранён без изменения количества.';
            return;
        }
        const details = diff.slice(0, 8)
            .map(item => `${item.size}: нужно ${item.oldStock}, сейчас ${item.newStock}`)
            .join(' · ');
        activeMigration.status.textContent = `Распределите остаток отдельно по каждому размеру: ${details}${diff.length > 8 ? ' …' : ''}`;
    }

    function installMigration(overlay, product) {
        activeMigration = null;
        overlay?.querySelector('[data-dz-legacy-inventory]')?.remove();
        const id = product?.id != null ? String(product.id) : '';
        if (!id) return;
        const old = oldStockBySize(variantsByProduct.get(id) || []);
        if (!old.size) return;
        const inventory = Array.from(overlay.querySelectorAll('.swp-section')).find(section =>
            clean(section.querySelector('.swp-section-title')?.textContent, 100) === 'Размеры, цвета и остатки');
        if (!inventory) return;

        const notice = el('div', 'dz-legacy-inventory');
        notice.dataset.dzLegacyInventory = BUILD;
        notice.dataset.dzLegacyPrepared = '0';
        const title = inventory.querySelector('.swp-section-title');
        title?.insertAdjacentElement('afterend', notice);

        notice.appendChild(el('strong', '', 'Старые остатки по размерам'));
        notice.appendChild(el(
            'p',
            '',
            `Это остаток товара «${clean(product?.name, 80) || 'Товар'}» из старой схемы, где цвет не учитывался отдельно. Числа ниже — количество штук по размеру, а не номера SKU.`
        ));
        const chips = el('div', 'dz-legacy-inventory-chips');
        [...old.entries()]
            .sort((a, b) => String(a[0]).localeCompare(String(b[0]), 'ru', { numeric: true }))
            .forEach(([size, stock]) => chips.appendChild(el('span', '', `${size} — ${stock} шт.`)));

        const rebuild = Array.from(inventory.querySelectorAll('button')).find(button =>
            clean(button.textContent, 120).startsWith('Перестроить варианты'));
        const start = el('button', 'dz-legacy-start', 'Распределить по цветам');
        start.type = 'button';
        const status = el('div', 'dz-legacy-inventory-status');
        notice.append(chips, start, status);

        activeMigration = { id, overlay, old, status, notice, rebuild, prepared: false };
        start.addEventListener('click', () => {
            if (!activeMigration || activeMigration.id !== id) return;
            activeMigration.prepared = true;
            notice.dataset.dzLegacyPrepared = '1';
            rebuild?.click();
            window.requestAnimationFrame(updateMigrationStatus);
            try { window.hapticSelection?.(); } catch (_) {}
        });
        updateMigrationStatus();

        const host = inventory.querySelector('.swp-variant-grid');
        if (host && host.dataset.dzLegacyBound !== BUILD) {
            host.dataset.dzLegacyBound = BUILD;
            host.addEventListener('input', updateMigrationStatus);
        }
    }

    const COMMON_COLORS = Object.freeze([
        ['Чёрный', '#111111'], ['Белый', '#ffffff'], ['Серый', '#8e8e93'],
        ['Бежевый', '#d6c4aa'], ['Коричневый', '#8b5e3c'], ['Красный', '#ff3b30'],
        ['Розовый', '#ff8fab'], ['Синий', '#3478f6'], ['Зелёный', '#34c759'], ['Хаки', '#78866b']
    ]);

    function colorVisual(value) {
        const normalized = clean(value, 50);
        if (/^#[0-9a-f]{6}$/i.test(normalized)) return normalized;
        const found = COMMON_COLORS.find(([name]) => name.toLocaleLowerCase('ru-RU') === normalized.toLocaleLowerCase('ru-RU'));
        return found ? found[1] : '#c7c7cc';
    }

    function installColorEditor(overlay) {
        const input = fieldByLabel(overlay, 'Цвета через');
        const field = input?.closest('.swp-field');
        if (!input || !field) return;
        field.querySelector('[data-dz-color-editor]')?.remove();
        const label = field.querySelector(':scope > span');
        if (label) label.textContent = 'Цвета';
        input.hidden = true;
        input.tabIndex = -1;

        let selected = optionsList(input.value);
        const host = el('div', 'dz-color-editor');
        host.dataset.dzColorEditor = BUILD;
        const selectedHost = el('div', 'dz-color-selected');
        const palette = el('div', 'dz-color-palette');
        const customRow = el('div', 'dz-color-custom-row');
        const customInput = el('input', 'dz-color-custom-input');
        customInput.type = 'text'; customInput.maxLength = 50; customInput.placeholder = 'Например: Молочный';
        const picker = el('input', 'dz-color-custom-picker');
        picker.type = 'color'; picker.value = '#635BFF'; picker.title = 'Выбрать свой оттенок';
        const add = el('button', 'dz-color-add', 'Добавить цвет');
        add.type = 'button';
        customRow.append(customInput, picker, add);
        host.append(selectedHost, palette, customRow);
        field.appendChild(host);

        const same = (a, b) => a.toLocaleLowerCase('ru-RU') === b.toLocaleLowerCase('ru-RU');
        const has = value => selected.some(item => same(item, value));
        const sync = () => {
            input.value = selected.join(',');
            const legacy = overlay.querySelector('[data-dz-legacy-inventory]');
            input.dispatchEvent(new Event('input', { bubbles: true }));
            if (legacy) {
                legacy.dataset.dzLegacyPrepared = '0';
                if (activeMigration) activeMigration.prepared = false;
                updateMigrationStatus();
            } else {
                input.dispatchEvent(new Event('change', { bubbles: true }));
            }
            render();
        };
        const toggle = value => {
            const cleanValue = clean(value, 50);
            if (!cleanValue) return;
            selected = has(cleanValue)
                ? selected.filter(item => !same(item, cleanValue))
                : [...selected, cleanValue].slice(0, 30);
            sync();
            try { window.hapticSelection?.(); } catch (_) {}
        };
        const render = () => {
            selectedHost.replaceChildren();
            if (!selected.length) selectedHost.appendChild(el('span', 'dz-size-fit-help', 'Цвета пока не добавлены.'));
            selected.forEach(value => {
                const chip = el('button', 'dz-color-chip'); chip.type = 'button';
                const dot = el('i', 'dz-color-dot'); dot.style.setProperty('--dz-color', colorVisual(value));
                chip.append(dot, document.createTextNode(value), el('span', 'dz-color-remove', '×'));
                chip.addEventListener('click', () => toggle(value));
                selectedHost.appendChild(chip);
            });
            palette.replaceChildren();
            COMMON_COLORS.forEach(([name, hex]) => {
                const button = el('button', 'dz-color-palette-button' + (has(name) ? ' is-selected' : ''));
                button.type = 'button';
                const dot = el('i', 'dz-color-dot'); dot.style.setProperty('--dz-color', hex);
                button.append(dot, document.createTextNode(name));
                button.addEventListener('click', () => toggle(name));
                palette.appendChild(button);
            });
        };
        const addCustom = () => {
            const value = clean(customInput.value, 50) || String(picker.value || '').toUpperCase();
            if (!value || has(value)) return;
            selected = [...selected, value].slice(0, 30);
            customInput.value = '';
            sync();
        };
        add.addEventListener('click', addCustom);
        customInput.addEventListener('keydown', event => {
            if (event.key === 'Enter') { event.preventDefault(); addCustom(); }
        });
        render();
    }

    function attachEditor(product) {
        const overlay = editor();
        const scroll = overlay?.querySelector('.swp-editor-scroll');
        if (!overlay || !scroll) return;
        const storedScheme = clean(extra(product).size_scheme, 40);
        if (storedScheme && !overlay.dataset.dzSizeScheme) overlay.dataset.dzSizeScheme = storedScheme;
        let section = overlay.querySelector('[data-dz-size-fit-editor]');
        if (!section) {
            section = buildSizeFitSection(product);
            const details = Array.from(scroll.querySelectorAll('.swp-section')).find(item =>
                clean(item.querySelector('.swp-section-title')?.textContent, 100) === 'Характеристики');
            details ? scroll.insertBefore(section, details) : scroll.appendChild(section);
        }
        setBehavior(section, FIT_VALUES.has(clean(extra(product).size_behavior, 40)) ? clean(extra(product).size_behavior, 40) : '');
        renderChart(section, product, false);
        const category = fieldByLabel(overlay, 'Категория');
        const sizes = fieldByLabel(overlay, 'Размеры через');
        if (category && category.dataset.dzSizeFitBound !== BUILD) {
            category.dataset.dzSizeFitBound = BUILD;
            category.addEventListener('change', () => { setBehavior(section, ''); renderChart(section, null, false); activeMigration = null; });
        }
        if (sizes && sizes.dataset.dzSizeFitBound !== BUILD) {
            sizes.dataset.dzSizeFitBound = BUILD;
            sizes.addEventListener('input', () => renderChart(section, null, true));
            sizes.addEventListener('change', () => renderChart(section, null, true));
        }
        installMigration(overlay, product);
        installColorEditor(overlay);
    }

    function install() {
        if (installed || typeof window.apiJson !== 'function') return false;
        installed = true;
        if (!document.querySelector('link[data-dz-stage16-5-1-style]')) {
            const style = document.createElement('link');
            style.rel = 'stylesheet';
            style.href = './css/stage16-5-1-product-editor.css?v=16.5.4';
            style.dataset.dzStage16_5_1Style = '16.5.4';
            document.head.appendChild(style);
        }
        const originalApiJson = window.apiJson;
        window.apiJson = async function (path, options) {
            const normalized = pathOf(path);
            const requestOptions = PRODUCT_PATHS.has(normalized) ? mergeSizeFit(options || {}) : options;
            const result = await originalApiJson.call(this, path, requestOptions);
            if (normalized === '/seller-products' && result?.ok) cacheProducts(result.data);
            if (normalized === '/seller-product-variants' && result?.ok) cacheVariants(result.data);
            return result;
        };
        window.apiJson.__dzStage16_5SellerWrapped = true;

        document.addEventListener('click', event => {
            const card = event.target.closest?.('.swp-product-open');
            if (card) pendingProduct = findProductFromCard(card);
            const add = event.target.closest?.('.seller-workspace-primary-action');
            if (add?.closest('[data-seller-workspace-panel="products"]')) pendingProduct = null;
        }, true);
        document.addEventListener('nevo:seller-product-editor-open', () => requestAnimationFrame(() => {
            const overlay = editor();
            const isNewProduct = Boolean(overlay?.querySelector('.swp-delete-button')?.hidden);
            const product = isNewProduct ? null : inferProduct(overlay);
            pendingProduct = null;
            attachEditor(product);
        }));
        document.addEventListener('dz:size-scheme-change', () => {
            const overlay = editor();
            const section = overlay?.querySelector('[data-dz-size-fit-editor]');
            if (section) window.setTimeout(() => renderChart(section, null, true), 0);
        });
        document.addEventListener('dz:seller-taxonomy-sync', () => {
            const overlay = editor();
            const section = overlay?.querySelector('[data-dz-size-fit-editor]');
            if (section) window.setTimeout(() => renderChart(section, null, true), 0);
        });
        document.addEventListener('click', event => {
            const save = event.target.closest?.('.swp-save-button');
            if (!save || !activeMigration || !activeMigration.overlay?.contains(save)) return;
            if (!activeMigration.prepared) {
                event.preventDefault(); event.stopImmediatePropagation();
                window.showToast?.('Сначала распределите старые остатки по цветам.');
                updateMigrationStatus();
                return;
            }
            const diff = migrationDiff();
            if (!diff.length) return;
            event.preventDefault(); event.stopImmediatePropagation();
            updateMigrationStatus();
            window.showToast?.('Распределите остаток отдельно по каждому размеру.');
        }, true);
        document.documentElement.dataset.dzStage16_5Seller = BUILD;
        openSellerLaunchIntent(0);
        return true;
    }

    const SELLER_LAUNCH_VIEWS = new Set(['dashboard', 'products', 'orders', 'stats', 'profile']);

    function openSellerLaunchIntent(attempt) {
        const params = new URLSearchParams(window.location.search);
        if (params.get('page') !== 'seller') return;
        const requested = clean(params.get('seller_view'), 30);
        const view = SELLER_LAUNCH_VIEWS.has(requested) ? requested : 'dashboard';
        if (window.NEVO_SELLER_WORKSPACE && window._currentSellerProfile) {
            window.NEVO_SELLER_WORKSPACE.open(view);
            return;
        }
        if ((attempt || 0) < 180) window.setTimeout(() => openSellerLaunchIntent((attempt || 0) + 1), 75);
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 180) window.setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[stage16.5/seller] apiJson was not ready');
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    else boot(0);
})();
