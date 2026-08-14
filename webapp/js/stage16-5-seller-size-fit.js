/* Stage 16.5 — Seller Workspace size/fit editor and legacy inventory migration UX. */
(function () {
    'use strict';

    const BUILD = '16.5.0';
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

    function chartMapFromProduct(product, category) {
        const chart = extra(product).size_chart;
        const map = new Map();
        if (!chart || typeof chart !== 'object' || !Array.isArray(chart.rows) || (chart.type && chart.type !== category)) return map;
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
        const sizes = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const host = section.querySelector('[data-dz-size-chart-host]');
        const intro = section.querySelector('[data-dz-size-chart-intro]');
        if (!host || !intro) return;
        const values = chartMapFromProduct(product, category);
        if (preserve) chartMapFromDom(section).forEach((value, key) => values.set(key, value));
        host.replaceChildren();
        section.hidden = !['clothes', 'shoes'].includes(category);
        if (section.hidden) return;
        if (!sizes.length) {
            intro.textContent = 'Сначала укажите размеры товара — строки сетки появятся автоматически.';
            host.appendChild(el('div', 'dz-size-chart-empty', 'Размеры пока не добавлены.'));
            return;
        }
        intro.textContent = category === 'shoes'
            ? 'Укажите длину стопы для каждого размера. Пустые строки покупателю не показываются.'
            : 'Укажите реальные мерки этой модели. Пустые значения покупателю не показываются.';
        const table = el('div', 'dz-size-chart-editor-table');
        const head = el('div', 'dz-size-chart-editor-row is-head' + (category === 'shoes' ? ' is-shoes' : ''));
        head.appendChild(el('span', '', 'Размер'));
        if (category === 'shoes') head.appendChild(el('span', '', 'Стопа, см'));
        else head.append(el('span', '', 'Грудь'), el('span', '', 'Талия'), el('span', '', 'Бёдра'));
        table.appendChild(head);
        sizes.forEach(size => {
            const saved = values.get(size.toLocaleLowerCase('ru-RU')) || {};
            const row = el('div', 'dz-size-chart-editor-row' + (category === 'shoes' ? ' is-shoes' : ''));
            row.dataset.sizeChartRow = size;
            row.appendChild(el('strong', '', size));
            if (category === 'shoes') row.appendChild(chartInput('foot_cm', saved.foot_cm, '24.5'));
            else row.append(chartInput('chest', saved.chest, '84–88'), chartInput('waist', saved.waist, '64–68'), chartInput('hips', saved.hips, '90–94'));
            table.appendChild(row);
        });
        host.appendChild(table);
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
        if (!['clothes', 'shoes'].includes(category)) return { behavior: '', chart: null };
        const selected = section.querySelector('[data-size-behavior].is-selected');
        const behavior = FIT_VALUES.has(selected?.dataset.sizeBehavior) ? selected.dataset.sizeBehavior : '';
        const rows = Array.from(section.querySelectorAll('[data-size-chart-row]')).map(row => {
            const size = clean(row.dataset.sizeChartRow, 50);
            if (!size) return null;
            if (category === 'shoes') {
                const foot_cm = measurement(row.querySelector('[data-chart-field="foot_cm"]')?.value);
                return foot_cm ? { size, foot_cm } : null;
            }
            const chest = measurement(row.querySelector('[data-chart-field="chest"]')?.value);
            const waist = measurement(row.querySelector('[data-chart-field="waist"]')?.value);
            const hips = measurement(row.querySelector('[data-chart-field="hips"]')?.value);
            return (chest || waist || hips) ? { size, chest, waist, hips } : null;
        }).filter(Boolean).slice(0, 40);
        return { behavior, chart: rows.length ? { type: category, rows } : null };
    }

    function mergeSizeFit(options) {
        if (!options?.json || typeof options.json !== 'object') return options;
        const data = readSizeFitPayload();
        if (!data) return options;
        const next = { ...options, json: { ...options.json } };
        const extras = next.json.extra_fields && typeof next.json.extra_fields === 'object' && !Array.isArray(next.json.extra_fields)
            ? { ...next.json.extra_fields } : {};
        delete extras.size_behavior; delete extras.size_chart;
        if (data.behavior) extras.size_behavior = data.behavior;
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
        const diff = migrationDiff();
        const assigned = assignedStockBySize(activeMigration.overlay);
        const oldTotal = [...activeMigration.old.values()].reduce((sum, value) => sum + value, 0);
        const newTotal = [...assigned.values()].reduce((sum, value) => sum + value, 0);
        activeMigration.status.classList.toggle('is-ok', diff.length === 0);
        activeMigration.status.classList.toggle('is-warning', diff.length > 0);
        activeMigration.status.textContent = diff.length === 0
            ? `Распределение совпадает: ${newTotal} из ${oldTotal} шт.`
            : `Проверьте распределение: было ${oldTotal} шт., сейчас указано ${newTotal} шт.`;
    }

    function installMigration(overlay, product) {
        activeMigration = null;
        const id = product?.id != null ? String(product.id) : '';
        if (!id) return;
        const old = oldStockBySize(variantsByProduct.get(id) || []);
        if (!old.size) return;
        const inventory = Array.from(overlay.querySelectorAll('.swp-section')).find(section =>
            clean(section.querySelector('.swp-section-title')?.textContent, 100) === 'Размеры, цвета и остатки');
        if (!inventory) return;
        let notice = inventory.querySelector('[data-dz-legacy-inventory]');
        if (!notice) {
            notice = el('div', 'dz-legacy-inventory'); notice.dataset.dzLegacyInventory = BUILD;
            const title = inventory.querySelector('.swp-section-title');
            title?.insertAdjacentElement('afterend', notice);
        }
        notice.replaceChildren(el('strong', '', 'Нужно распределить старый остаток'));
        notice.appendChild(el('p', '', 'Количество хранится общим пулом по размеру. Укажите реальные остатки отдельно для каждого цвета — DZ не распределяет их автоматически.'));
        const chips = el('div', 'dz-legacy-inventory-chips');
        old.forEach((stock, size) => chips.appendChild(el('span', '', `${size} — ${stock} шт.`)));
        const status = el('div', 'dz-legacy-inventory-status');
        notice.append(chips, status);
        const rebuild = Array.from(inventory.querySelectorAll('button')).find(button => clean(button.textContent, 120).startsWith('Перестроить варианты'));
        rebuild?.click();
        activeMigration = { id, overlay, old, status };
        updateMigrationStatus();
        const host = inventory.querySelector('.swp-variant-grid');
        if (host && host.dataset.dzLegacyBound !== BUILD) {
            host.dataset.dzLegacyBound = BUILD;
            host.addEventListener('input', updateMigrationStatus);
        }
    }

    function attachEditor(product) {
        const overlay = editor();
        const scroll = overlay?.querySelector('.swp-editor-scroll');
        if (!overlay || !scroll) return;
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
    }

    function install() {
        if (installed || typeof window.apiJson !== 'function') return false;
        installed = true;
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
            attachEditor(inferProduct(overlay));
            pendingProduct = null;
        }));
        document.addEventListener('click', event => {
            const save = event.target.closest?.('.swp-save-button');
            if (!save || !activeMigration || !activeMigration.overlay?.contains(save)) return;
            const diff = migrationDiff();
            if (!diff.length) return;
            const lines = diff.slice(0, 12).map(item => `${item.size}: было ${item.oldStock}, указано ${item.newStock}`).join('\n');
            const more = diff.length > 12 ? `\n…ещё ${diff.length - 12}` : '';
            if (!window.confirm(`Проверьте распределение старого остатка:\n${lines}${more}\n\nСохранить новые количества?`)) {
                event.preventDefault(); event.stopImmediatePropagation();
            }
        }, true);
        document.documentElement.dataset.dzStage16_5Seller = BUILD;
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 180) window.setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[stage16.5/seller] apiJson was not ready');
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    else boot(0);
})();
