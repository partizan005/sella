/* NEVO Local Icons v1.0 — no CDN, no external dependency */
(function () {
    'use strict';
    const ICONS = {
        home: '<path d="M3 10.8 12 3l9 7.8"/><path d="M5.5 9.8V21h13V9.8"/><path d="M9.2 21v-6.2h5.6V21"/>',
        house: '<path d="M3 10.8 12 3l9 7.8"/><path d="M5.5 9.8V21h13V9.8"/><path d="M9.2 21v-6.2h5.6V21"/>',
        'layout-grid': '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
        watch: '<rect x="7" y="5" width="10" height="14" rx="4"/><path d="M9 5V2h6v3M9 19v3h6v-3"/><path d="M12 8v4l2.5 1.5"/>',
        sparkles: '<path d="m12 3 1.2 3.3L16.5 7.5l-3.3 1.2L12 12l-1.2-3.3-3.3-1.2 3.3-1.2L12 3Z"/><path d="m18.5 13 .8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z"/><path d="m5.5 14 .7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8Z"/>',
        heart: '<path d="M20.7 5.7a5.2 5.2 0 0 0-7.4 0L12 7l-1.3-1.3a5.2 5.2 0 1 0-7.4 7.4L12 21l8.7-7.9a5.2 5.2 0 0 0 0-7.4Z"/>',
        'shopping-bag': '<path d="M5 8h14l-1 13H6L5 8Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/>',
        'circle-user-round': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="9" r="2.5"/><path d="M7.5 18c1.2-2.4 2.8-3.5 4.5-3.5s3.3 1.1 4.5 3.5"/>',
        'user-round': '<circle cx="12" cy="8" r="3.2"/><path d="M5.5 21c.7-4.2 2.9-6.3 6.5-6.3s5.8 2.1 6.5 6.3"/>',
        bell: '<path d="M6.5 9.5a5.5 5.5 0 0 1 11 0c0 5 2 5.2 2 6.5h-15c0-1.3 2-1.5 2-6.5Z"/><path d="M10 19h4"/>',
        'bell-ring': '<path d="M6.5 9.5a5.5 5.5 0 0 1 11 0c0 5 2 5.2 2 6.5h-15c0-1.3 2-1.5 2-6.5Z"/><path d="M10 19h4"/><path d="M3.5 7 2 5.5M20.5 7 22 5.5"/>',
        search: '<circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/>',
        'sliders-horizontal': '<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>',
        x: '<path d="m5 5 14 14M19 5 5 19"/>',
        check: '<path d="m4.5 12.5 4.5 4.5L19.5 6.5"/>',
        'circle-check': '<circle cx="12" cy="12" r="9"/><path d="m7.5 12.5 3 3 6-7"/>',
        'circle-check-big': '<circle cx="12" cy="12" r="9.5"/><path d="m7 12.5 3.2 3.2 6.8-7.2"/>',
        'circle-x': '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
        'chevron-right': '<path d="m9 5 7 7-7 7"/>',
        'chevron-left': '<path d="m15 5-7 7 7 7"/>',
        'chevron-down': '<path d="m5 9 7 7 7-7"/>',
        'arrow-right': '<path d="M4 12h16M14 6l6 6-6 6"/>',
        'arrow-up-right': '<path d="M7 17 17 7M9 7h8v8"/>',
        'square-arrow-up': '<rect x="4" y="5" width="16" height="15" rx="3"/><path d="M12 15V3M8.5 6.5 12 3l3.5 3.5"/>',
        'share-2': '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="m8.3 10.8 7.4-4.5M8.3 13.2l7.4 4.5"/>',
        'more-horizontal': '<circle cx="5" cy="12" r="1.2" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none"/><circle cx="19" cy="12" r="1.2" fill="currentColor" stroke="none"/>',
        image: '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8.5" cy="9" r="1.5"/><path d="m4 17 5-5 3.2 3.2 2.3-2.3L20 18"/>',
        'image-plus': '<rect x="3" y="5" width="14" height="14" rx="3"/><circle cx="8" cy="10" r="1.4"/><path d="m4 17 4-4 3 3 2-2 3 3M19 5v6M16 8h6"/>',
        star: '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z"/>',
        'badge-check': '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"/><path d="m9 12 2 2 4-4"/>',
        'badge-percent': '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"/><path d="m15 9-6 6"/><circle cx="9.5" cy="9.5" r=".65" fill="currentColor" stroke="none"/><circle cx="14.5" cy="14.5" r=".65" fill="currentColor" stroke="none"/>',
        gift: '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M5 12v9h14v-9M12 8v13"/><path d="M12 8H8.5a2.5 2.5 0 1 1 2-4L12 8Zm0 0h3.5a2.5 2.5 0 1 0-2-4L12 8Z"/>',
        truck: '<path d="M3 6h11v10H3zM14 9h4l3 3v4h-7z"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
        'rotate-ccw': '<path d="M4 7v5h5"/><path d="M5.2 11a7.5 7.5 0 1 0 2-5"/>',
        'refresh-ccw': '<path d="M4 7v5h5"/><path d="M5.2 11a7.5 7.5 0 1 0 2-5"/>',
        'refresh-cw': '<path d="M20 7v5h-5"/><path d="M18.8 11a7.5 7.5 0 1 0-2-5"/>',
        'message-circle': '<path d="M20 11.5a8 8 0 0 1-8.4 8L5 21l1.7-5.2A8 8 0 1 1 20 11.5Z"/>',
        'message-square': '<path d="M4 5h16v12H9l-5 4V5Z"/>',
        ruler: '<path d="m4 16 12-12 4 4L8 20H4v-4Z"/><path d="m13 7 4 4M10 10l2 2M7 13l2 2"/>',
        info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
        package: '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v9l8 4 8-4V8M12 12v9"/>',
        'package-check': '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v9l8 4 5-2.5M12 12v9"/><path d="m15.5 15.5 2 2 4-4"/>',
        'package-open': '<path d="m4 9 8 4 8-4M4 9l3-5 5 4 5-4 3 5"/><path d="M4 9v8l8 4 8-4V9M12 13v8"/>',
        'package-search': '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v9l7 3.5M12 12v5"/><circle cx="17" cy="17" r="3"/><path d="m19.2 19.2 2 2"/>',
        store: '<path d="M4 9h16l-1-5H5L4 9Z"/><path d="M5 9v11h14V9M9 20v-6h6v6"/><path d="M4 9c0 2 3 2 4 0 1 2 3 2 4 0 1 2 3 2 4 0 1 2 4 2 4 0"/>',
        sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"/>',
        moon: '<path d="M20 15.5A8 8 0 0 1 8.5 4 8.5 8.5 0 1 0 20 15.5Z"/>',
        pencil: '<path d="m4 20 4.2-1 10.7-10.7-3.2-3.2L5 15.8 4 20Z"/><path d="m14.5 6.3 3.2 3.2"/>',
        'trash-2': '<path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6"/>',
        link: '<path d="M10 13a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2"/><path d="M14 11a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 19.7l1.2-1.2"/>',
        'map-pin': '<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
        'credit-card': '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M3 10h18M7 15h4"/>',
        shield: '<path d="M12 3 20 6v5c0 5-3.5 8.2-8 10-4.5-1.8-8-5-8-10V6l8-3Z"/>',
        'shield-check': '<path d="M12 3 20 6v5c0 5-3.5 8.2-8 10-4.5-1.8-8-5-8-10V6l8-3Z"/><path d="m8.5 12 2.2 2.2 4.8-5"/>',
        instagram: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/>',
        inbox: '<path d="M4 5h16l1 11H15l-2 3h-2l-2-3H3L4 5Z"/><path d="M3 14h5l2 3h4l2-3h5"/>',
        eye: '<path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z"/><circle cx="12" cy="12" r="2.7"/>',
        'eye-off': '<path d="M3 3 21 21"/><path d="M10.6 6.2A9.8 9.8 0 0 1 12 6c6 0 9.5 6 9.5 6a17 17 0 0 1-3.2 3.9M6.4 6.4A17 17 0 0 0 2.5 12s3.5 6 9.5 6a9.5 9.5 0 0 0 3-.5"/><path d="M9.8 9.8a3 3 0 0 0 4.4 4.4"/>',
        plus: '<path d="M12 5v14M5 12h14"/>',
        'plus-circle': '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
        'copy-plus': '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16H3a2 2 0 0 1-2-2V3a2 2 0 0 1 2-2h11a2 2 0 0 1 2 2v1M14 11v6M11 14h6"/>',
        save: '<path d="M5 3h12l2 2v16H5V3Z"/><path d="M8 3v6h8V3M8 21v-7h8v7"/>',
        palette: '<path d="M12 3a9 9 0 0 0 0 18h1.5a2 2 0 0 0 0-4H12a1.5 1.5 0 0 1 0-3h2a7 7 0 0 0-2-11Z"/><circle cx="7" cy="10" r="1" fill="currentColor" stroke="none"/><circle cx="9" cy="6.5" r="1" fill="currentColor" stroke="none"/><circle cx="14" cy="6.5" r="1" fill="currentColor" stroke="none"/><circle cx="17" cy="10" r="1" fill="currentColor" stroke="none"/>',
        'layout-dashboard': '<rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="5" rx="2"/><rect x="13" y="10" width="8" height="11" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/>',
        'chart-no-axes-combined': '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/><path d="m3 8 5-3 5 5 7-7"/>',
        'bar-chart-3': '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
        'mouse-pointer-click': '<path d="m5 3 7 17 2.2-6.2L20 11 5 3Z"/><path d="M16 3v3M21 7h-3M18.5 3.5 17 5"/>',
        'briefcase-business': '<rect x="3" y="7" width="18" height="13" rx="3"/><path d="M9 7V4h6v3M3 12h18M10 12v2h4v-2"/>',
        gem: '<path d="m4 8 4-4h8l4 4-8 13L4 8Z"/><path d="M4 8h16M8 4l4 4 4-4M12 8v13"/>',
        rocket: '<path d="M14 4c4-2 6-1 6-1s1 2-1 6l-6 6-4-4 5-7Z"/><path d="m9 11-4 1-2 3 5 1M13 15l-1 4-3 2-1-5"/><circle cx="15.5" cy="7.5" r="1.5"/>',
        smartphone: '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M10 5h4M11 19h2"/>',
        'wallet-cards': '<path d="M4 6h13a3 3 0 0 1 3 3v9H5a2 2 0 0 1-2-2V6Z"/><path d="M4 6 16 3v3M15 11h6v4h-6a2 2 0 1 1 0-4Z"/>',
        'badge-russian-ruble': '<circle cx="12" cy="12" r="9"/><path d="M9 17V7h4a3 3 0 0 1 0 6H9M8 14h7M8 17h5"/>',
        'receipt-russian-ruble': '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z"/><path d="M9 8h4a2 2 0 0 1 0 4H9M9 14h5M10 6v10"/>',
        'wifi-off': '<path d="M2 2 22 22M5 9a12 12 0 0 1 5-2M14 7a12 12 0 0 1 5 2M8 13a6 6 0 0 1 4-1M16 13a6 6 0 0 1 1 .7M11 17a2 2 0 0 1 3 1"/>',
        'cloud-off': '<path d="M3 3 21 21M8 8a5 5 0 0 1 8.5 3.5A4 4 0 0 1 18 19H8a5 5 0 0 1-2.5-9.3"/>',
        clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        'alert-triangle': '<path d="M12 3 22 20H2L12 3Z"/><path d="M12 9v5M12 17.5h.01"/>',
        ban: '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6 18.4 18.4"/>'
    };
    const ALIASES = {
        'refresh-ccw': 'rotate-ccw',
        'briefcase': 'briefcase-business',
        'bar-chart': 'bar-chart-3'
    };
    function normalizedName(name) {
        return ALIASES[name] || name || 'package';
    }
    function iconMarkup(name) {
        const key = normalizedName(name);
        return ICONS[key] || '<circle cx="12" cy="12" r="8"/><path d="M8 12h8M12 8v8"/>';
    }
    function applySvg(svg, name) {
        const iconName = normalizedName(name);
        svg.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '1.8');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.setAttribute('aria-hidden', 'true');
        svg.setAttribute('focusable', 'false');
        svg.setAttribute('data-nevo-icon', iconName);
        svg.removeAttribute('data-lucide');
        svg.innerHTML = iconMarkup(iconName);
        return svg;
    }
    function replacePlaceholder(node) {
        if (!node || node.nodeType !== 1)
            return null;
        const name = node.getAttribute('data-lucide') || node.getAttribute('data-nevo-icon') || 'package';
        if (node.tagName && node.tagName.toLowerCase() === 'svg') {
            return applySvg(node, name);
        }
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        for (const attr of Array.from(node.attributes || [])) {
            if (attr.name === 'data-lucide' || attr.name === 'data-nevo-icon')
                continue;
            svg.setAttribute(attr.name, attr.value);
        }
        const originalClass = node.getAttribute('class') || '';
        svg.setAttribute('class', (originalClass + ' nevo-icon').trim());
        applySvg(svg, name);
        node.replaceWith(svg);
        return svg;
    }
    function render(root) {
        const scope = root && root.querySelectorAll ? root : document;
        const nodes = [];
        if (scope.matches && scope.matches('i[data-lucide],svg[data-lucide]'))
            nodes.push(scope);
        nodes.push(...scope.querySelectorAll('i[data-lucide],svg[data-lucide]'));
        nodes.forEach(replacePlaceholder);
        return true;
    }
    let scheduled = false;
    const nextFrame = window.requestAnimationFrame
        ? window.requestAnimationFrame.bind(window)
        : function (callback) { return setTimeout(callback, 16); };
    function scheduleRender(root) {
        if (scheduled)
            return true;
        scheduled = true;
        nextFrame(function () {
            scheduled = false;
            render(root || document);
        });
        return true;
    }
    window.NEVO_ICONS = { render, scheduleRender, names: Object.keys(ICONS), version: '1.1.0' };
    window.lucide = window.lucide || {};
    window.lucide.createIcons = function () { return render(document); };
    function initialRender() {
        render(document);
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initialRender, { once: true });
    }
    else {
        initialRender();
    }
    // Observe only newly inserted nodes. Never observe attributes: changing an SVG
    // during rendering must not trigger another render cycle.
    const observer = new MutationObserver(function (mutations) {
        var _a, _b;
        for (const mutation of mutations) {
            for (const node of mutation.addedNodes || []) {
                if (node.nodeType !== 1)
                    continue;
                if (((_a = node.matches) === null || _a === void 0 ? void 0 : _a.call(node, 'i[data-lucide],svg[data-lucide]')) || ((_b = node.querySelector) === null || _b === void 0 ? void 0 : _b.call(node, 'i[data-lucide],svg[data-lucide]'))) {
                    scheduleRender(document);
                    return;
                }
            }
        }
    });
    function startObserver() {
        if (!document.documentElement)
            return;
        observer.observe(document.documentElement, { childList: true, subtree: true });
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', startObserver, { once: true });
    }
    else {
        startObserver();
    }
})();
