(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) root.DZ_PRODUCT_LIST_CONTROLS = api;
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'PILOT3.1.5';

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

    function actionButton(label, iconName, onClick, extraClass) {
        const button = node('button', 'dz-plp-action' + (extraClass ? ' ' + extraClass : ''));
        button.type = 'button';
        button.append(icon(iconName), node('span', '', label));
        if (typeof onClick === 'function') button.addEventListener('click', onClick);
        return button;
    }

    function createActions(options) {
        const settings = options && typeof options === 'object' ? options : {};
        const actions = node('div', 'dz-plp-actions' + (settings.className ? ' ' + settings.className : ''));
        const filters = actionButton('Фильтры', 'sliders-horizontal', settings.onFilter, settings.filterClass || '');
        filters.setAttribute('aria-label', 'Открыть фильтры');
        const count = Math.max(0, Number(settings.filterCount) || 0);
        if (count) {
            const badge = node('span', 'dz-plp-action-count', count);
            badge.setAttribute('aria-label', count + ' активных');
            filters.appendChild(badge);
        }
        const sort = actionButton('Сортировка · ' + String(settings.sortLabel || 'Новые'), 'arrow-down-up', settings.onSort, settings.sortClass || '');
        sort.setAttribute('aria-label', 'Открыть сортировку');
        actions.append(filters, sort);
        return actions;
    }

    function createChips(options) {
        const settings = options && typeof options === 'object' ? options : {};
        const entries = Array.isArray(settings.entries) ? settings.entries : [];
        const chips = node('div', 'dz-plp-active-chips' + (settings.className ? ' ' + settings.className : ''));
        chips.hidden = entries.length === 0;
        if (!entries.length) return chips;
        chips.setAttribute('aria-label', 'Активные фильтры');
        entries.forEach(function (entry) {
            const chip = node('button', 'dz-plp-chip' + (settings.chipClass ? ' ' + settings.chipClass : ''));
            chip.type = 'button';
            chip.setAttribute('aria-label', 'Убрать фильтр ' + String(entry.label || ''));
            chip.append(node('span', '', entry.label || ''), node('strong', '', '×'));
            chip.addEventListener('click', function () {
                if (typeof settings.onRemove === 'function') settings.onRemove(entry.key, entry);
            });
            chips.appendChild(chip);
        });
        if (entries.length > 1 && typeof settings.onReset === 'function') {
            const reset = node('button', 'dz-plp-chip' + (settings.resetClass ? ' ' + settings.resetClass : ''), 'Сбросить все');
            reset.type = 'button';
            reset.addEventListener('click', settings.onReset);
            chips.appendChild(reset);
        }
        return chips;
    }

    return Object.freeze({ BUILD, createActions, createChips });
});
