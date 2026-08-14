from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding='utf-8')


def write(path: str, content: str) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding='utf-8')


def replace_once(path: str, old: str, new: str) -> None:
    text = read(path)
    count = text.count(old)
    if count != 1:
        raise SystemExit(f'{path}: expected 1 occurrence, got {count}: {old[:100]!r}')
    write(path, text.replace(old, new, 1))


def regex_once(path: str, pattern: str, replacement: str) -> None:
    text = read(path)
    next_text, count = re.subn(pattern, replacement, text, count=1, flags=re.S)
    if count != 1:
        raise SystemExit(f'{path}: regex expected 1 match, got {count}: {pattern[:100]!r}')
    write(path, next_text)


CANONICAL = r'''/* Stage 16.5.4 — category-aware single owner for Seller Product Editor variants. */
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
'''
write('webapp/js/stage16-5-2-editor-canonical.js', CANONICAL)

# Runtime cache/version and preload for the new narrow visual layer.
replace_once('webapp/js/runtime-stability.js', "const DZ_STAGE16_5_BUILD = '16.5.3';", "const DZ_STAGE16_5_BUILD = '16.5.4';")
replace_once(
    'webapp/js/runtime-stability.js',
    """        if (!document.querySelector('script[data-dz-stage16-5-seller-loader]')) {""",
    """        if (!document.querySelector('link[data-dz-stage16-5-4-style]')) {
            const sizingStyle = document.createElement('link');
            sizingStyle.rel = 'stylesheet';
            sizingStyle.href = './css/stage16-5-4-category-sizing.css?v=' + encodeURIComponent(DZ_STAGE16_5_BUILD);
            sizingStyle.dataset.dzStage16_5_4Style = DZ_STAGE16_5_BUILD;
            document.head.appendChild(sizingStyle);
        }
        if (!document.querySelector('script[data-dz-stage16-5-seller-loader]')) {"""
)

# Seller size-fit: persist scheme and expand automatic standards without changing inventory authority.
replace_once('webapp/js/stage16-5-seller-size-fit.js', "const BUILD = '16.5.1';", "const BUILD = '16.5.4';")
replace_once(
    'webapp/js/stage16-5-seller-size-fit.js',
    """    const SHOE_STANDARD = Object.freeze({
        '35': '22.5', '36': '23', '37': '23.5', '38': '24.5', '39': '25',
        '40': '25.5', '41': '26.5', '42': '27', '43': '27.5', '44': '28.5',
        '45': '29', '46': '30'
    });

    function automaticSizeChart(category, sizeValues) {
        const rows = [];
        for (const rawSize of (sizeValues || []).slice(0, 40)) {
            const size = clean(rawSize, 50);
            if (!size) continue;
            if (category === 'shoes') {
                const foot_cm = SHOE_STANDARD[size];
                if (foot_cm) rows.push({ size, foot_cm });
                continue;
            }
            if (category === 'clothes') {
                const standard = CLOTHES_STANDARD[size.toUpperCase()];
                if (standard) rows.push({ size, ...standard });
            }
        }
        return { type: category, source: 'dz_standard', rows };
    }
""",
    """    const CLOTHES_RU_WOMEN = Object.freeze({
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

    function automaticSizeChart(category, sizeValues, scheme, audience) {
        const rows = [];
        for (const rawSize of (sizeValues || []).slice(0, 40)) {
            const size = clean(rawSize, 50);
            if (!size) continue;
            if (category === 'shoes' && scheme === 'shoes_eu') {
                const foot_cm = SHOE_STANDARD[size];
                if (foot_cm) rows.push({ size, foot_cm });
                continue;
            }
            if (category === 'clothes' && scheme === 'clothes_intl') {
                const standard = CLOTHES_STANDARD[size.toUpperCase()];
                if (standard) rows.push({ size, ...standard });
                continue;
            }
            if (category === 'clothes' && scheme === 'clothes_ru') {
                const table = audience === 'women' ? CLOTHES_RU_WOMEN : audience === 'men' ? CLOTHES_RU_MEN : null;
                const standard = table && table[size];
                if (standard) rows.push({ size, ...standard });
            }
        }
        return { type: category, source: 'dz_standard', rows };
    }
"""
)
replace_once(
    'webapp/js/stage16-5-seller-size-fit.js',
    """        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const host = section.querySelector('[data-dz-size-chart-host]');""",
    """        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        const audience = clean(fieldByLabel(overlay, 'Для кого')?.value, 30);
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const scheme = clean(overlay.dataset.dzSizeScheme, 40) || (category === 'shoes' ? 'shoes_eu' : category === 'clothes' ? 'clothes_intl' : 'custom');
        const host = section.querySelector('[data-dz-size-chart-host]');"""
)
text = read('webapp/js/stage16-5-seller-size-fit.js')
old_chart = "const chart = automaticSizeChart(category, sizeValues);"
if text.count(old_chart) != 2:
    raise SystemExit(f'webapp/js/stage16-5-seller-size-fit.js: expected 2 chart calls, got {text.count(old_chart)}')
write('webapp/js/stage16-5-seller-size-fit.js', text.replace(old_chart, "const chart = automaticSizeChart(category, sizeValues, scheme, audience);", 1))
replace_once(
    'webapp/js/stage16-5-seller-size-fit.js',
    """        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        if (!['clothes', 'shoes'].includes(category)) return { behavior: '', chart: null };
        const selected = section.querySelector('[data-size-behavior].is-selected');
        const behavior = FIT_VALUES.has(selected?.dataset.sizeBehavior) ? selected.dataset.sizeBehavior : '';
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const chart = automaticSizeChart(category, sizeValues);
        return {
            behavior,
            chart: chart.rows.length ? chart : null
        };""",
    """        const category = clean(fieldByLabel(overlay, 'Категория')?.value, 50);
        const audience = clean(fieldByLabel(overlay, 'Для кого')?.value, 30);
        const scheme = clean(overlay.dataset.dzSizeScheme, 40) || (category === 'shoes' ? 'shoes_eu' : category === 'clothes' ? 'clothes_intl' : category === 'beauty' || category === 'perfume' ? 'none' : 'custom');
        const selected = section.querySelector('[data-size-behavior].is-selected');
        const behavior = ['clothes', 'shoes'].includes(category) && FIT_VALUES.has(selected?.dataset.sizeBehavior) ? selected.dataset.sizeBehavior : '';
        const sizeValues = optionsList(fieldByLabel(overlay, 'Размеры через')?.value);
        const chart = ['clothes', 'shoes'].includes(category) ? automaticSizeChart(category, sizeValues, scheme, audience) : { rows: [] };
        return { behavior, scheme, chart: chart.rows.length ? chart : null };"""
)
replace_once(
    'webapp/js/stage16-5-seller-size-fit.js',
    """        delete extras.size_behavior; delete extras.size_chart;
        if (data.behavior) extras.size_behavior = data.behavior;
        if (data.chart) extras.size_chart = data.chart;""",
    """        delete extras.size_behavior; delete extras.size_chart; delete extras.size_scheme;
        if (data.behavior) extras.size_behavior = data.behavior;
        if (data.scheme) extras.size_scheme = data.scheme;
        if (data.chart) extras.size_chart = data.chart;"""
)
replace_once(
    'webapp/js/stage16-5-seller-size-fit.js',
    """        let section = overlay.querySelector('[data-dz-size-fit-editor]');
        if (!section) {""",
    """        const storedScheme = clean(extra(product).size_scheme, 40);
        if (storedScheme && !overlay.dataset.dzSizeScheme) overlay.dataset.dzSizeScheme = storedScheme;
        let section = overlay.querySelector('[data-dz-size-fit-editor]');
        if (!section) {"""
)
replace_once(
    'webapp/js/stage16-5-seller-size-fit.js',
    """        document.addEventListener('click', event => {
            const save = event.target.closest?.('.swp-save-button');""",
    """        document.addEventListener('dz:size-scheme-change', () => {
            const overlay = editor();
            const section = overlay?.querySelector('[data-dz-size-fit-editor]');
            if (section) window.setTimeout(() => renderChart(section, null, true), 0);
        });
        document.addEventListener('click', event => {
            const save = event.target.closest?.('.swp-save-button');"""
)
replace_once('webapp/js/stage16-5-seller-size-fit.js', "style.href = './css/stage16-5-1-product-editor.css?v=16.5.1';", "style.href = './css/stage16-5-1-product-editor.css?v=16.5.4';")
replace_once('webapp/js/stage16-5-seller-size-fit.js', "style.dataset.dzStage16_5_1Style = '16.5.1';", "style.dataset.dzStage16_5_1Style = '16.5.4';")

# Buyer: remove the oversized fit card and make the existing guide entry the compact fit affordance.
replace_once('webapp/js/stage16-5-buyer-size-fit.js', "const BUILD = '16.5.1';", "const BUILD = '16.5.4';")
regex_once(
    'webapp/js/stage16-5-buyer-size-fit.js',
    r"    function renderFit\(product\) \{.*?\n    \}\n\n    function highlightGuide",
    """    function renderFit(product) {
        document.getElementById('dzProductSizeBehavior')?.remove();
        const link = document.getElementById('sizeGuideLink');
        const config = fit(product);
        if (!link) return;
        if (config) link.dataset.dzFitTitle = config.title;
        else delete link.dataset.dzFitTitle;
    }

    function highlightGuide"""
)
replace_once(
    'webapp/js/stage16-5-buyer-size-fit.js',
    """        if (!data) { link.style.display = 'none'; return; }
        link.replaceChildren();
        const ruler = el('i'); ruler.dataset.lucide = 'ruler'; link.append(ruler, document.createTextNode('Подобрать размер')); link.style.display = 'inline-flex';""",
    """        if (!data) { link.style.display = 'none'; return; }
        const config = fit(product);
        link.replaceChildren();
        const ruler = el('i'); ruler.dataset.lucide = 'ruler';
        const chevron = el('i'); chevron.dataset.lucide = 'chevron-right';
        link.append(ruler, document.createTextNode(config ? config.title : 'Таблица размеров'), chevron);
        link.style.display = 'inline-flex';"""
)
replace_once('webapp/js/stage16-5-buyer-size-fit.js', "        const config = fit(product);\n        const automatic = data.source === 'dz_standard';", "        const automatic = data.source === 'dz_standard';")

# Native destructive confirmation instead of browser confirm.
replace_once('webapp/js/seller-workspace-products.js', "    let discardOverlay = null;\n", "    let discardOverlay = null;\n    let deleteConfirmOverlay = null;\n    let deleteConfirmResolve = null;\n")
replace_once(
    'webapp/js/seller-workspace-products.js',
    """    async function deleteProduct() {
        if (!editorState || !editorState.product || deleteButton.disabled) return;
        const name = clean(editorState.product.name, 100) || 'этот товар';
        if (!window.confirm('Удалить «' + name + '»? Это действие нельзя отменить.')) return;""",
    """    function closeDeleteConfirmation(result) {
        if (!deleteConfirmOverlay) return;
        deleteConfirmOverlay.classList.remove('is-open');
        const resolve = deleteConfirmResolve;
        deleteConfirmResolve = null;
        window.setTimeout(() => { if (deleteConfirmOverlay && !deleteConfirmOverlay.classList.contains('is-open')) deleteConfirmOverlay.hidden = true; }, 180);
        if (resolve) resolve(Boolean(result));
    }

    function ensureDeleteConfirmation() {
        if (deleteConfirmOverlay && deleteConfirmOverlay.isConnected) return deleteConfirmOverlay;
        const overlay = node('div', 'swp-delete-confirm-overlay'); overlay.hidden = true;
        const sheet = node('section', 'swp-delete-confirm-sheet'); sheet.setAttribute('role', 'alertdialog'); sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(node('h3', '', 'Удалить товар?'));
        const message = node('p', ''); message.dataset.swpDeleteConfirmMessage = '1'; sheet.appendChild(message);
        const actions = node('div', 'swp-delete-confirm-actions');
        const cancel = node('button', 'swp-delete-confirm-cancel', 'Отмена');
        const confirm = node('button', 'swp-delete-confirm-submit', 'Удалить товар');
        cancel.type = confirm.type = 'button';
        cancel.addEventListener('click', () => closeDeleteConfirmation(false));
        confirm.addEventListener('click', () => closeDeleteConfirmation(true));
        actions.append(cancel, confirm); sheet.appendChild(actions); overlay.appendChild(sheet);
        overlay.addEventListener('click', event => { if (event.target === overlay) closeDeleteConfirmation(false); });
        document.body.appendChild(overlay); deleteConfirmOverlay = overlay; return overlay;
    }

    function requestDeleteConfirmation(name) {
        const overlay = ensureDeleteConfirmation();
        const message = overlay.querySelector('[data-swp-delete-confirm-message]');
        if (message) message.textContent = `«${name}» исчезнет из магазина. Это действие нельзя отменить.`;
        overlay.hidden = false;
        window.requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
        return new Promise(resolve => { deleteConfirmResolve = resolve; });
    }

    async function deleteProduct() {
        if (!editorState || !editorState.product || deleteButton.disabled) return;
        const name = clean(editorState.product.name, 100) || 'этот товар';
        if (!(await requestDeleteConfirmation(name))) return;"""
)

# Backend category/scheme validation. No schema change.
VALIDATOR = r'''from __future__ import annotations

import re
from aiohttp import web

PRODUCT_PATHS = frozenset({'/add-product', '/update-product'})
INTL_CLOTHES = frozenset({'XXS','XS','S','M','L','XL','XXL','3XL'})
RU_CLOTHES = frozenset(str(value) for value in range(38, 62, 2))


def _sizes(value):
    raw = value if isinstance(value, (list, tuple)) else str(value or '').split(',')
    result, seen = [], set()
    for item in raw[:50]:
        label = str(item or '').strip()[:50]
        key = label.casefold()
        if label and key not in seen:
            seen.add(key); result.append(label)
    return result


def _variant_sizes(value):
    if not isinstance(value, list): return []
    return [str(row.get('size') or '').strip()[:50] for row in value[:200] if isinstance(row, dict) and str(row.get('size') or '').strip()]


def validate_product_size_payload(data: dict) -> str:
    if not isinstance(data, dict): return ''
    category = str(data.get('category') or '').strip()[:50]
    extras = data.get('extra_fields') if isinstance(data.get('extra_fields'), dict) else {}
    scheme = str(extras.get('size_scheme') or '').strip()[:40]
    if not scheme:
        return ''  # compatibility: old admin clients are not silently broken
    audience = str(extras.get('audience') or '').strip()[:30]
    sizes = _sizes(data.get('sizes'))
    values = sizes + _variant_sizes(data.get('variants'))

    allowed = {
        'clothes': {'clothes_intl', 'clothes_ru', 'custom'},
        'shoes': {'shoes_eu', 'custom'},
        'accessories': {'custom'},
        'beauty': {'none'},
        'perfume': {'none'},
    }.get(category)
    if not allowed or scheme not in allowed:
        return 'Система размеров не соответствует категории товара'
    if category == 'clothes' and audience == 'kids' and scheme != 'custom':
        return 'Для детской одежды используйте собственную размерную систему'
    if scheme == 'none':
        return 'Для этой категории размеры не используются' if values else ''
    if scheme == 'custom':
        return ''
    if scheme == 'clothes_intl':
        return '' if all(value.upper() in INTL_CLOTHES for value in values) else 'Для международной одежды доступны размеры XXS–3XL'
    if scheme == 'clothes_ru':
        return '' if all(value in RU_CLOTHES for value in values) else 'Для российской системы одежды используйте размеры 38–60 с шагом 2'
    if scheme == 'shoes_eu':
        minimum, maximum = (24, 38) if audience == 'kids' else (35, 42) if audience == 'women' else (39, 46) if audience == 'men' else (35, 46)
        for value in values:
            if not re.fullmatch(r'\d{2}', value): return 'Для обуви EU используйте только обувные размеры'
            numeric = int(value)
            if numeric < minimum or numeric > maximum: return f'Для выбранного покупателя доступны размеры обуви EU {minimum}–{maximum}'
    return ''


@web.middleware
async def product_size_validation_middleware(request, handler):
    if request.method != 'POST' or request.path not in PRODUCT_PATHS:
        return await handler(request)
    try:
        data = await request.json()
    except Exception:
        return await handler(request)
    # Preserve the existing authentication boundary: invalid/anonymous requests
    # are handled by the original endpoint and never receive validation details.
    try:
        import api
        telegram_id, auth_error = api.parse_and_verify_init_data(data.get('init_data', ''))
    except Exception:
        return await handler(request)
    if auth_error or not telegram_id:
        return await handler(request)
    if request.path == '/update-product' and 'variants' not in data:
        return await handler(request)
    error = validate_product_size_payload(data)
    if error:
        return web.json_response({'ok': False, 'error': error, 'code': 'INVALID_SIZE_SCHEME'}, status=400)
    return await handler(request)
'''
write('bot/product_size_validation.py', VALIDATOR)
replace_once('bot/api_server.py', "from seller_workspace import register_seller_workspace\n", "from seller_workspace import register_seller_workspace\nfrom product_size_validation import product_size_validation_middleware\n")
replace_once('bot/api_server.py', "app.middlewares.append(telegram_only_public_middleware)\n", "app.middlewares.append(telegram_only_public_middleware)\napp.middlewares.append(product_size_validation_middleware)\n")

# Narrow visual layer: fixes duplicate plus, rhythm, size schemes and native destructive sheet.
CSS = r'''/* Stage 16.5.4 — category-aware sizing + Telegram-native destructive confirmation. */
#sellerWorkspacePage .seller-workspace-primary-action {
    position: relative !important;
    background: var(--sn-accent, var(--g-blue, var(--nv-accent, #0a84ff))) !important;
    background-image: none !important;
    color: transparent !important;
    font-size: 0 !important;
    line-height: 0 !important;
}
#sellerWorkspacePage .seller-workspace-primary-action::before,
#sellerWorkspacePage .seller-workspace-primary-action::after {
    content: '' !important;
    position: absolute !important;
    left: 50% !important;
    top: 50% !important;
    width: 18px !important;
    height: 2px !important;
    border-radius: 999px !important;
    background: #fff !important;
    transform: translate(-50%, -50%) !important;
    pointer-events: none !important;
}
#sellerWorkspacePage .seller-workspace-primary-action::after { transform: translate(-50%, -50%) rotate(90deg) !important; }

.swp-editor-sheet .dzv-editor { margin: 12px 0 16px !important; }
.swp-editor-sheet .dzv-block + .dzv-block { margin-top: 2px; }
.swp-editor-sheet .dzv-schemes {
    display: flex;
    gap: 7px;
    overflow-x: auto;
    padding: 0 14px 11px;
    scrollbar-width: none;
}
.swp-editor-sheet .dzv-schemes::-webkit-scrollbar { display: none; }
.swp-editor-sheet .dzv-scheme {
    flex: 0 0 auto;
    min-height: 34px;
    padding: 0 11px;
    border: 0;
    border-radius: 10px;
    background: var(--dzv-fill);
    color: var(--dzv-text);
    font: 500 14px/1 -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
}
.swp-editor-sheet .dzv-scheme.is-selected {
    background: color-mix(in srgb, var(--dzv-accent) 14%, var(--dzv-fill));
    color: var(--dzv-accent);
    font-weight: 600;
}
.swp-editor-sheet .dzv-size-conflict {
    margin: -2px 14px 10px;
    padding: 9px 11px;
    border-radius: 12px;
    background: color-mix(in srgb, #ff9500 12%, transparent);
    color: #ff9f0a;
    font-size: 13px;
    line-height: 1.35;
    font-weight: 550;
}
.swp-editor-sheet .dzv-size-conflict[hidden],
.swp-editor-sheet .dzv-schemes[hidden],
.swp-editor-sheet .dzv-block[hidden] { display: none !important; }

/* Fit becomes a compact entry into the existing guide instead of a full card. */
.dz-product-size-behavior { display: none !important; }
#sizeGuideLink {
    min-height: 30px;
    gap: 4px;
    padding: 4px 0 4px 8px;
    border: 0;
    background: transparent;
    color: var(--accent, #0a84ff);
    font-weight: 600;
}
#sizeGuideLink svg { width: 16px; height: 16px; }

/* Delete stays a neutral Telegram row; red is reserved for text and confirmation. */
.swp-editor-sheet .swp-danger-zone .swp-delete-button {
    background: var(--dzv-surface) !important;
    background-image: none !important;
    color: var(--dzv-red, #ff453a) !important;
}
.swp-delete-confirm-overlay {
    position: fixed;
    inset: 0;
    z-index: 560;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    padding: 0 10px calc(10px + env(safe-area-inset-bottom));
    background: rgba(0,0,0,.34);
    opacity: 0;
    pointer-events: none;
    transition: opacity .18s ease;
}
.swp-delete-confirm-overlay[hidden] { display: none !important; }
.swp-delete-confirm-overlay.is-open { opacity: 1; pointer-events: auto; }
.swp-delete-confirm-sheet {
    width: min(100%, 520px);
    overflow: hidden;
    border-radius: 18px;
    background: var(--surface, #fff);
    color: var(--text, #111);
    transform: translateY(12px);
    transition: transform .18s ease;
}
.swp-delete-confirm-overlay.is-open .swp-delete-confirm-sheet { transform: translateY(0); }
.swp-delete-confirm-sheet h3 {
    margin: 0;
    padding: 17px 18px 5px;
    text-align: center;
    font-size: 17px;
    line-height: 1.25;
}
.swp-delete-confirm-sheet p {
    margin: 0;
    padding: 0 20px 15px;
    color: var(--text-secondary, #8e8e93);
    text-align: center;
    font-size: 13px;
    line-height: 1.4;
}
.swp-delete-confirm-actions { border-top: .5px solid var(--border, rgba(60,60,67,.2)); }
.swp-delete-confirm-actions button {
    width: 100%;
    min-height: 52px;
    border: 0;
    background: transparent;
    font: 500 17px/1 -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
}
.swp-delete-confirm-cancel { color: var(--accent, #0a84ff); }
.swp-delete-confirm-submit {
    border-top: .5px solid var(--border, rgba(60,60,67,.2)) !important;
    color: #ff453a;
    font-weight: 600 !important;
}
html[data-nevo-theme="dark"] .swp-delete-confirm-sheet,
body.theme-dark-premium .swp-delete-confirm-sheet { background: #303034; }
'''
write('webapp/css/stage16-5-4-category-sizing.css', CSS)

# Existing regression evolves with the canonical owner instead of falsely pinning an old build.
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', "const DZ_STAGE16_5_BUILD = '16.5.3'", "const DZ_STAGE16_5_BUILD = '16.5.4'")
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', 'runtime cache build is not 16.5.3', 'runtime cache build is not 16.5.4')
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', "const BUILD = '16.5.2'", "const BUILD = '16.5.4'")
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', 'canonical editor behavior build unexpectedly changed', 'canonical editor behavior build is not 16.5.4')
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', '"COMMON_COLORS" in editor and "COMMON_SIZES" in editor', '"COMMON_COLORS" in editor and "SIZE_SCHEMES" in editor')
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', 'common size/color choices are missing', 'category-aware size/color choices are missing')
replace_once('scripts/stage16_5_2_editor_ai_regression_check.py', 'Stage 16.5.2/16.5.3 canonical editor regression', 'Stage 16.5.2–16.5.4 canonical editor regression')

TEST = r'''from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(path): return (ROOT / path).read_text(encoding='utf-8')
def need(condition, message):
    if not condition: raise SystemExit('STAGE16_5_4_REGRESSION: ' + message)

editor = read('webapp/js/stage16-5-2-editor-canonical.js')
seller = read('webapp/js/stage16-5-seller-size-fit.js')
buyer = read('webapp/js/stage16-5-buyer-size-fit.js')
products = read('webapp/js/seller-workspace-products.js')
runtime = read('webapp/js/runtime-stability.js')
css = read('webapp/css/stage16-5-4-category-sizing.css')
validator = read('bot/product_size_validation.py')
server = read('bot/api_server.py')
workflow = read('.github/workflows/nevo-regression.yml')

need("const BUILD = '16.5.4'" in editor, 'canonical editor build')
need('SIZE_SCHEMES' in editor and 'clothes_intl' in editor and 'clothes_ru' in editor and 'shoes_eu' in editor, 'size schemes')
need("audience === 'kids'" in editor and "category === 'shoes'" in editor, 'category/audience filtering')
need('COMMON_SIZES' not in editor, 'global mixed size list returned')
need('sizingValidation' in editor and 'event.stopImmediatePropagation()' in editor, 'frontend fail-closed validation')
need('dz:size-scheme-change' in editor, 'size scheme event')
need("const BUILD = '16.5.4'" in seller and 'CLOTHES_RU_WOMEN' in seller and 'CLOTHES_RU_MEN' in seller, 'expanded charts')
need('size_scheme' in seller and "automaticSizeChart(category, sizeValues, scheme, audience)" in seller, 'scheme persistence/chart routing')
need("const BUILD = '16.5.4'" in buyer, 'buyer build')
need("document.getElementById('dzProductSizeBehavior')?.remove()" in buyer, 'large buyer fit card not retired')
need("config ? config.title : 'Таблица размеров'" in buyer and "chevron-right" in buyer, 'compact fit guide')
need('window.confirm(' not in products, 'browser confirm still used')
need('requestDeleteConfirmation' in products and 'swp-delete-confirm-overlay' in products, 'native destructive confirmation')
need("DZ_STAGE16_5_BUILD = '16.5.4'" in runtime and 'stage16-5-4-category-sizing.css' in runtime, 'cache/preload')
need('background-image: none !important' in css and '.seller-workspace-primary-action::before' in css, 'single plus owner')
need('.dzv-editor { margin: 12px 0 16px !important; }' in css, 'variant vertical rhythm')
need('.swp-delete-confirm-sheet' in css and 'color: #ff453a' in css, 'Telegram destructive sheet')
need('validate_product_size_payload' in validator and 'INVALID_SIZE_SCHEME' in validator, 'server size validation')
need("'clothes': {'clothes_intl', 'clothes_ru', 'custom'}" in validator, 'clothes schemes backend')
need("'shoes': {'shoes_eu', 'custom'}" in validator, 'shoe schemes backend')
need('product_size_validation_middleware' in server, 'middleware registration')
need('Stage 16.5.4 category-aware sizing regression' in workflow, 'CI step')
need('service_role' not in editor.lower() and 'supabase' not in editor.lower(), 'privileged frontend dependency')
need('new MutationObserver' not in editor and 'setInterval(' not in editor, 'forbidden recurring DOM patching')
print('STAGE16_5_4_CATEGORY_SIZING_REGRESSION_OK')
'''
write('scripts/stage16_5_4_category_sizing_regression_check.py', TEST)

# CI coverage.
replace_once(
    '.github/workflows/nevo-regression.yml',
    """            bot/seller_workspace.py \\
            bot/bot.py \\""",
    """            bot/seller_workspace.py \\
            bot/product_size_validation.py \\
            bot/bot.py \\"""
)
replace_once(
    '.github/workflows/nevo-regression.yml',
    """            scripts/stage16_5_2_editor_ai_regression_check.py""",
    """            scripts/stage16_5_2_editor_ai_regression_check.py \\
            scripts/stage16_5_4_category_sizing_regression_check.py"""
)
replace_once(
    '.github/workflows/nevo-regression.yml',
    """      - name: Stage 16.5.2/16.5.3 canonical editor regression
        run: python scripts/stage16_5_2_editor_ai_regression_check.py""",
    """      - name: Stage 16.5.2–16.5.4 canonical editor regression
        run: python scripts/stage16_5_2_editor_ai_regression_check.py

      - name: Stage 16.5.4 category-aware sizing regression
        run: python scripts/stage16_5_4_category_sizing_regression_check.py"""
)

REPORT = '''# Stage 16.5.4 — Category-Aware Sizing\n\n## Changed\n- Category/audience-aware seller size presets and explicit size schemes.\n- Server-side scheme/category validation for authenticated full product mutations.\n- Automatic size-chart routing for international clothing, RU clothing (men/women), and EU shoes.\n- Compact buyer fit affordance opening the existing size guide.\n- Single plus renderer, corrected variant spacing, Telegram-native delete confirmation.\n\n## Security / architecture\n- No SQL or schema changes. `size_scheme` is stored in existing `extra_fields`.\n- Seller authority remains in existing authenticated backend handlers.\n- Validator preserves legacy clients when `size_scheme` is absent, while current DZ editor sends it explicitly.\n- No Supabase/service-role logic was added to frontend.\n\n## Verification\n- Python and JavaScript syntax via existing Regression Gate.\n- Static regression for category separation, buyer fit compaction, delete confirmation, runtime cache and backend middleware.\n\n## Regression risks\n- Existing legacy inventory migration flow remains unchanged.\n- Quick metadata updates that omit `variants` are not blocked by sizing validation.\n- Custom brand sizes remain possible through the explicit custom scheme.\n'''
write('STAGE16_5_4_REPORT.md', REPORT)

print('STAGE16_5_4_PATCH_APPLIED')
