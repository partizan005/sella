/* Stage 16.5.4 — category-aware single owner for Seller Product Editor variants. */
(function () {
    'use strict';

    const BUILD = '16.5.4';
    const SIZE_SCHEMES = Object.freeze({
        clothes_intl: Object.freeze({ label: 'Международная', category: 'clothes', choices: ['XXS','XS','S','M','L','XL','XXL','3XL'] }),
        clothes_ru: Object.freeze({ label: 'Российская', category: 'clothes', choices: ['38','40','42','44','46','48','50','52','54','56','58','60'] }),
        shoes_eu: Object.freeze({ label: 'EU', category: 'shoes', choices: ['24','25','26','27','28','29','30','31','32','33','34','35','36','37','38','39','40','41','42','43','44','45','46'] }),
        custom: Object.freeze({ label: 'Своя', category: '*', choices: [] }),
        none: Object.freeze({ label: 'Без размеров', category: '*', choices: [] })
    });
    const COMMON_COLORS = Object.freeze([
        ['Чёрный', '#111111'], ['Белый', '#ffffff'], ['Бежевый', '#d6c4aa'],
        ['Коричневый', '#8b5e3c'], ['Серый', '#8e8e93'], ['Синий', '#3478f6'],
        ['Голубой', '#64b5f6'], ['Зелёный', '#34c759'], ['Красный', '#ff3b30'],
        ['Розовый', '#ff8fab'], ['Хаки', '#78866b']
    ]);
    const colorHexes = new Map(COMMON_COLORS.map(([name, hex]) => [name.toLocaleLowerCase('ru-RU'), hex]));

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 100);
    }

    function list(value) {
        const seen = new Set();
        return String(value || '').split(',').map(item => clean(item, 50)).filter(item => {
            const key = item.toLocaleLowerCase('ru-RU');
            if (!item || seen.has(key)) return false;
            seen.add(key);
            return true;
        }).slice(0, 40);
    }

    function node(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text != null) element.textContent = String(text);
        return element;
    }

    function haptic() {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (feedback && typeof feedback.selectionChanged === 'function') feedback.selectionChanged();
        } catch (_) {}
    }

    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
    }

    function sheet() {
        const value = document.querySelector('.swp-editor-sheet');
        if (!value || value.closest('.swp-editor-overlay')?.hidden) return null;
        return value;
    }

    function fieldByPrefix(host, prefix) {
        const expected = String(prefix || '').toLocaleLowerCase('ru-RU');
        return Array.from(host.querySelectorAll('.swp-field')).find(field => {
            const label = field.querySelector(':scope > span');
            const text = clean(label && label.textContent, 100).toLocaleLowerCase('ru-RU');
            return text.startsWith(expected);
        }) || null;
    }

    function fieldValue(host, prefix) {
        return clean(fieldByPrefix(host, prefix)?.querySelector('input,select,textarea')?.value, 80);
    }

    function sizingContext(host) {
        return {
            category: fieldValue(host, 'Категория'),
            audience: fieldValue(host, 'Для кого'),
            subcategory: fieldValue(host, 'Подкатегория')
        };
    }

    function schemeOptions(host) {
        const { category, audience } = sizingContext(host);
        if (category === 'clothes') {
            if (audience === 'kids') return ['custom'];
            return ['clothes_intl', 'clothes_ru', 'custom'];
        }
        if (category === 'shoes') return ['shoes_eu', 'custom'];
        if (category === 'accessories') return ['custom'];
        if (category === 'beauty' || category === 'perfume') return ['none'];
        return ['custom'];
    }

    function choicesForScheme(host, scheme) {
        const { audience } = sizingContext(host);
        if (scheme === 'shoes_eu') {
            if (audience === 'kids') return SIZE_SCHEMES.shoes_eu.choices.filter(value => Number(value) >= 24 && Number(value) <= 38);
            if (audience === 'women') return SIZE_SCHEMES.shoes_eu.choices.filter(value => Number(value) >= 35 && Number(value) <= 42);
            if (audience === 'men') return SIZE_SCHEMES.shoes_eu.choices.filter(value => Number(value) >= 39 && Number(value) <= 46);
            return SIZE_SCHEMES.shoes_eu.choices.filter(value => Number(value) >= 35);
        }
        if (scheme === 'clothes_ru') {
            if (audience === 'women') return SIZE_SCHEMES.clothes_ru.choices.filter(value => Number(value) <= 56);
            if (audience === 'men') return SIZE_SCHEMES.clothes_ru.choices.filter(value => Number(value) >= 44);
        }
        return (SIZE_SCHEMES[scheme]?.choices || []).slice();
    }

    function defaultScheme(host) {
        return schemeOptions(host)[0] || 'custom';
    }

    function inferScheme(host, values) {
        const options = schemeOptions(host);
        if (!values.length) return defaultScheme(host);
        for (const scheme of options) {
            if (scheme === 'custom' || scheme === 'none') continue;
            const allowed = new Set(choicesForScheme(host, scheme).map(value => value.toLocaleLowerCase('ru-RU')));
            if (values.every(value => allowed.has(value.toLocaleLowerCase('ru-RU')))) return scheme;
        }
        return options.includes('custom') ? 'custom' : defaultScheme(host);
    }

    function currentScheme(host) {
        const overlay = host.closest('.swp-editor-overlay');
        const options = schemeOptions(host);
        const stored = clean(overlay?.dataset.dzSizeScheme, 40);
        if (stored && options.includes(stored)) return stored;
        return inferScheme(host, list(rawSources(host)?.sizes?.value));
    }

    function setScheme(host, scheme) {
        const overlay = host.closest('.swp-editor-overlay');
        const next = schemeOptions(host).includes(scheme) ? scheme : defaultScheme(host);
        if (overlay) overlay.dataset.dzSizeScheme = next;
        const canonical = host.querySelector('[data-dzv-editor]');
        if (canonical) canonical.dataset.dzSizeScheme = next;
        document.dispatchEvent(new CustomEvent('dz:size-scheme-change', { detail: { scheme: next } }));
        return next;
    }

    function sizingValidation(host) {
        const sources = rawSources(host);
        if (!sources) return '';
        const values = list(sources.sizes.value);
        const scheme = currentScheme(host);
        const { category } = sizingContext(host);
        if (scheme === 'none') {
            return values.length ? 'Для выбранной категории размеры не используются. Удалите старые размеры.' : '';
        }
        if (scheme === 'custom') return '';
        const allowed = new Set(choicesForScheme(host, scheme).map(value => value.toLocaleLowerCase('ru-RU')));
        const invalid = values.filter(value => !allowed.has(value.toLocaleLowerCase('ru-RU')));
        if (!invalid.length) return '';
        const categoryLabel = category === 'shoes' ? 'обуви' : 'одежды';
        return `Размеры ${invalid.join(', ')} не подходят для выбранной системы ${categoryLabel}.`;
    }

    function rebuildButton(host) {
        return Array.from(host.querySelectorAll('button')).find(button =>
            clean(button.textContent, 140).startsWith('Перестроить варианты')
        ) || null;
    }

    function inventorySection(host) {
        return Array.from(host.querySelectorAll('.swp-section')).find(section =>
            clean(section.querySelector('.swp-section-title')?.textContent, 120) === 'Размеры, цвета и остатки'
        ) || null;
    }

    function rawSources(host) {
        const sizeField = fieldByPrefix(host, 'Размеры');
        const colorField = fieldByPrefix(host, 'Цвета');
        const sizes = sizeField && sizeField.querySelector('input');
        const colors = colorField && colorField.querySelector('input');
        const rebuild = rebuildButton(host);
        if (!sizeField || !colorField || !sizes || !colors || !rebuild) return null;
        const sizeLabel = sizeField.querySelector(':scope > span');
        const colorLabel = colorField.querySelector(':scope > span');
        if (sizeLabel) sizeLabel.textContent = 'Размеры через запятую';
        if (colorLabel) colorLabel.textContent = 'Цвета через запятую';
        sizeField.classList.add('swe-source-field', 'dzv-source-field');
        colorField.classList.add('swe-source-field', 'dzv-source-field');
        rebuild.classList.add('swe-source-field', 'dzv-source-field');
        sizeField.querySelector('[data-dz-color-editor]')?.remove();
        colorField.querySelector('[data-dz-color-editor]')?.remove();
        return { sizeField, colorField, sizes, colors, rebuild };
    }

    function isLegacy(host) {
        return Boolean(host.querySelector('[data-dz-legacy-inventory]'));
    }

    function markLegacyDirty(host) {
        const overlay = host.closest('.swp-editor-overlay');
        if (!overlay || !isLegacy(host)) return;
        overlay.dataset.dzvLegacyDirty = '1';
        const notice = host.querySelector('[data-dz-legacy-inventory]');
        if (notice) notice.dataset.dzLegacyPrepared = '0';
    }

    function normalizeStockLabels(host) {
        const sources = rawSources(host);
        if (!sources) return;
        const sizes = list(sources.sizes.value);
        const colors = list(sources.colors.value);
        if (sizes.length || colors.length) return;
        const inventory = inventorySection(host);
        if (!inventory) return;
        const summary = inventory.querySelector('.swp-variant-summary');
        if (summary) summary.textContent = 'Общий остаток';
        inventory.querySelectorAll('.swp-variant-row').forEach(row => {
            if (clean(row.dataset.size, 50) || clean(row.dataset.color, 50)) return;
            const label = row.querySelector(':scope > span');
            if (label) label.textContent = 'Общий остаток';
        });
    }

    function syncSource(host, source, values) {
        source.value = values.join(',');
        source.dispatchEvent(new Event('input', { bubbles: true }));
        const sources = rawSources(host);
        if (!sources) return;
        if (isLegacy(host)) markLegacyDirty(host);
        else sources.rebuild.click();
        window.setTimeout(() => normalizeStockLabels(host), 0);
    }

    function colorHex(value) {
        const key = clean(value, 50).toLocaleLowerCase('ru-RU');
        if (/^#[0-9a-f]{6}$/i.test(key)) return key;
        return colorHexes.get(key) || '#c7c7cc';
    }

    function selectedChip(value, kind, remove) {
        const button = node('button', 'dzv-selected-chip');
        button.type = 'button';
        button.setAttribute('aria-label', `Убрать ${value}`);
        if (kind === 'color') {
            const dot = node('i', 'dzv-color-dot');
            dot.style.setProperty('--dzv-color', colorHex(value));
            button.appendChild(dot);
        }
        button.append(document.createTextNode(value), node('span', 'dzv-remove', '×'));
        button.addEventListener('click', event => { event.preventDefault(); remove(); haptic(); });
        return button;
    }

    function choice(value, kind, active, select) {
        const button = node('button', 'dzv-choice' + (active ? ' is-selected' : ''));
        button.type = 'button';
        button.setAttribute('aria-pressed', active ? 'true' : 'false');
        if (kind === 'color') {
            const dot = node('i', 'dzv-color-dot');
            dot.style.setProperty('--dzv-color', colorHex(value));
            button.appendChild(dot);
        }
        button.appendChild(node('span', '', value));
        if (active) button.appendChild(node('span', 'dzv-check', '✓'));
        button.addEventListener('click', event => { event.preventDefault(); select(); haptic(); });
        return button;
    }

    function buildBlock(host, kind, source) {
        const block = node('section', 'dzv-block');
        block.dataset.dzvKind = kind;
        const title = node('div', 'dzv-title', kind === 'size' ? 'Размеры' : 'Цвета');
        const help = node('div', 'dzv-help');
        const schemeHost = node('div', 'dzv-schemes');
        const selectedHost = node('div', 'dzv-selected');
        const choicesHost = node('div', 'dzv-choices');
        const conflict = node('div', 'dzv-size-conflict');
        const custom = node('div', 'dzv-custom');
        const entry = node('input', 'dzv-custom-text');
        entry.type = 'text'; entry.maxLength = 50; entry.autocomplete = 'off';
        entry.placeholder = kind === 'size' ? 'Свой размер' : 'Например: Молочный';
        custom.appendChild(entry);
        let picker = null;
        if (kind === 'color') {
            picker = node('input', 'dzv-color-picker'); picker.type = 'color'; picker.value = '#635BFF'; picker.title = 'Выбрать свой оттенок'; custom.appendChild(picker);
        }
        const add = node('button', 'dzv-add', 'Добавить'); add.type = 'button'; custom.appendChild(add);
        block.append(title, help);
        if (kind === 'size') block.appendChild(schemeHost);
        block.append(selectedHost, choicesHost);
        if (kind === 'size') block.appendChild(conflict);
        block.appendChild(custom);

        const render = () => {
            const values = list(source.value);
            const selected = new Set(values.map(value => value.toLocaleLowerCase('ru-RU')));
            const scheme = kind === 'size' ? currentScheme(host) : '';
            if (kind === 'size') {
                const options = schemeOptions(host);
                schemeHost.replaceChildren();
                schemeHost.hidden = options.length <= 1;
                options.forEach(id => {
                    const button = node('button', 'dzv-scheme' + (id === scheme ? ' is-selected' : ''), SIZE_SCHEMES[id]?.label || id);
                    button.type = 'button'; button.setAttribute('aria-pressed', id === scheme ? 'true' : 'false');
                    button.addEventListener('click', event => { event.preventDefault(); setScheme(host, id); render(); haptic(); });
                    schemeHost.appendChild(button);
                });
                const { category } = sizingContext(host);
                help.textContent = scheme === 'none'
                    ? 'Для этой категории размер не используется.'
                    : scheme === 'custom'
                        ? 'Введите размеры бренда вручную.'
                        : category === 'shoes'
                            ? 'Показываем только обувные размеры для выбранного покупателя.'
                            : 'Показываем только размеры одежды выбранной системы.';
                block.hidden = scheme === 'none' && values.length === 0;
                conflict.textContent = sizingValidation(host);
                conflict.hidden = !conflict.textContent;
            } else {
                help.textContent = 'Выберите популярный цвет или добавьте свой оттенок.';
            }

            selectedHost.replaceChildren();
            if (!values.length) selectedHost.appendChild(node('span', 'dzv-empty', kind === 'size' ? 'Размеры не выбраны' : 'Цвета не выбраны'));
            else values.forEach(value => selectedHost.appendChild(selectedChip(value, kind, () => {
                syncSource(host, source, list(source.value).filter(item => item.toLocaleLowerCase('ru-RU') !== value.toLocaleLowerCase('ru-RU')));
                render();
            })));

            choicesHost.replaceChildren();
            const allChoices = kind === 'size' ? choicesForScheme(host, scheme) : COMMON_COLORS.map(item => item[0]);
            allChoices.forEach(value => {
                const key = value.toLocaleLowerCase('ru-RU');
                const active = selected.has(key);
                choicesHost.appendChild(choice(value, kind, active, () => {
                    const current = list(source.value);
                    const next = active ? current.filter(item => item.toLocaleLowerCase('ru-RU') !== key) : [...current, value].slice(0, 40);
                    syncSource(host, source, next); render();
                }));
            });
        };

        const commitCustom = () => {
            const typed = clean(entry.value, 50).replace(/,$/, '').trim();
            const value = typed || (kind === 'color' ? String(picker?.value || '').toUpperCase() : '');
            if (!value) return;
            if (kind === 'size') {
                if (currentScheme(host) === 'none') { toast('Для этой категории размер не используется.'); return; }
                setScheme(host, 'custom');
            }
            const current = list(source.value);
            if (!current.some(item => item.toLocaleLowerCase('ru-RU') === value.toLocaleLowerCase('ru-RU'))) {
                if (kind === 'color' && typed && picker?.value) colorHexes.set(value.toLocaleLowerCase('ru-RU'), String(picker.value));
                syncSource(host, source, [...current, value].slice(0, 40));
            }
            entry.value = ''; render(); haptic();
        };
        add.addEventListener('click', event => { event.preventDefault(); commitCustom(); });
        entry.addEventListener('keydown', event => {
            if (event.key !== 'Enter' && event.key !== ',') return;
            event.preventDefault(); commitCustom();
        });
        source.addEventListener('input', render);
        render();
        return block;
    }

    function bindContext(host) {
        const overlay = host.closest('.swp-editor-overlay');
        const category = fieldByPrefix(host, 'Категория')?.querySelector('select');
        const audience = fieldByPrefix(host, 'Для кого')?.querySelector('select');
        if (category && category.dataset.dzvCategoryBound !== BUILD) {
            category.dataset.dzvCategoryBound = BUILD;
            category.addEventListener('change', () => {
                if (overlay) { overlay.dataset.dzForceDefaultScheme = '1'; delete overlay.dataset.dzSizeScheme; }
                window.setTimeout(() => mount(host), 0);
            });
        }
        if (audience && audience.dataset.dzvAudienceBound !== BUILD) {
            audience.dataset.dzvAudienceBound = BUILD;
            audience.addEventListener('change', () => window.setTimeout(() => mount(host), 0));
        }
    }

    function mount(host) {
        if (!host) return;
        const inventory = inventorySection(host);
        const sources = rawSources(host);
        if (!inventory || !sources) return;
        inventory.querySelectorAll('.swe-variant-editor').forEach(item => item.remove());
        sources.colorField.querySelector('[data-dz-color-editor]')?.remove();

        const overlay = host.closest('.swp-editor-overlay');
        const options = schemeOptions(host);
        let scheme = clean(overlay?.dataset.dzSizeScheme, 40);
        if (overlay?.dataset.dzForceDefaultScheme === '1') {
            scheme = defaultScheme(host); delete overlay.dataset.dzForceDefaultScheme;
        } else if (!options.includes(scheme)) {
            scheme = inferScheme(host, list(sources.sizes.value));
        }
        setScheme(host, scheme);

        inventory.querySelector('[data-dzv-editor]')?.remove();
        const canonical = node('div', 'dzv-editor');
        canonical.dataset.dzvEditor = BUILD;
        canonical.dataset.dzSizeScheme = currentScheme(host);
        canonical.append(buildBlock(host, 'size', sources.sizes), buildBlock(host, 'color', sources.colors));
        const title = inventory.querySelector('.swp-section-title');
        const intro = inventory.querySelector('.s2h-section-intro');
        if (intro && intro.nextSibling) inventory.insertBefore(canonical, intro.nextSibling);
        else if (title && title.nextSibling) inventory.insertBefore(canonical, title.nextSibling);
        else inventory.prepend(canonical);

        if (sources.rebuild.dataset.dzvNormalizeBound !== BUILD) {
            sources.rebuild.dataset.dzvNormalizeBound = BUILD;
            sources.rebuild.addEventListener('click', () => window.setTimeout(() => normalizeStockLabels(host), 0));
        }
        bindContext(host);
        normalizeStockLabels(host);
        document.documentElement.dataset.dzStage16_5_4Editor = BUILD;
    }

    function scheduleMount() {
        [0, 80, 220, 520].forEach(delay => window.setTimeout(() => mount(sheet()), delay));
    }

    function loadCss() {
        if (!document.querySelector('link[data-dz-stage16-5-2-style]')) {
            const base = document.createElement('link'); base.rel = 'stylesheet';
            base.href = './css/stage16-5-2-editor-canonical.css?v=' + encodeURIComponent(BUILD);
            base.dataset.dzStage16_5_2Style = BUILD; document.head.appendChild(base);
        }
        if (!document.querySelector('link[data-dz-stage16-5-4-style]')) {
            const style = document.createElement('link'); style.rel = 'stylesheet';
            style.href = './css/stage16-5-4-category-sizing.css?v=' + encodeURIComponent(BUILD);
            style.dataset.dzStage16_5_4Style = BUILD; document.head.appendChild(style);
        }
    }

    function install() {
        loadCss();
        document.addEventListener('nevo:seller-product-editor-open', scheduleMount);
        document.addEventListener('click', event => {
            const host = sheet();
            if (!host) return;
            if (event.target?.closest?.('.dz-legacy-start')) {
                const overlay = host.closest('.swp-editor-overlay');
                if (overlay) overlay.dataset.dzvLegacyDirty = '0';
                window.setTimeout(() => normalizeStockLabels(host), 0);
                return;
            }
            const save = event.target?.closest?.('.swp-save-button');
            if (!save) return;
            const validation = sizingValidation(host);
            if (validation) {
                event.preventDefault(); event.stopImmediatePropagation(); toast(validation); return;
            }
            const overlay = host.closest('.swp-editor-overlay');
            if (overlay?.dataset.dzvLegacyDirty === '1') {
                event.preventDefault(); event.stopImmediatePropagation();
                toast('После изменения размеров или цветов снова нажмите «Распределить по цветам».');
            }
        }, true);
        scheduleMount();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
    else install();
})();
