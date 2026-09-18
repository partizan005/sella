/* DZ Icon Authority — LAUNCH-3C. Local, dependency-free, single source of truth. */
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
        ban: '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6 18.4 18.4"/>',
        'image-up': '<rect x="3" y="5" width="14" height="14" rx="3"/><circle cx="8" cy="10" r="1.4"/><path d="m4 17 4-4 3 3 2-2 3 3M19 12V4M16 7l3-3 3 3"/>',
        'panel-top': '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 9h18"/>',
        play: '<path d="m8 5 11 7-11 7V5Z"/>',
        eraser: '<path d="m7 20-4-4L14.5 4.5a2.1 2.1 0 0 1 3 0l2 2a2.1 2.1 0 0 1 0 3L9 20H7Z"/><path d="m11 8 5 5M6 20h13"/>',
        'file-pen-line': '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h8"/><path d="M14 3v5h5"/><path d="m14.5 17.5 4.8-4.8a1.8 1.8 0 0 1 2.5 2.5L17 20l-4 1 1-3.5Z"/>',
        'list-checks': '<path d="m3 6 1.5 1.5L7 5M10 6h11M3 12l1.5 1.5L7 11M10 12h11M3 18l1.5 1.5L7 17M10 18h11"/>',
        'list-plus': '<path d="M8 6h13M8 12h8M8 18h6M3 6h.01M3 12h.01M3 18h.01M19 15v6M16 18h6"/>',
        'package-plus': '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v9l8 4 4-2M12 12v9M18 14v6M15 17h6"/>',
        'package-x': '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v9l8 4 4-2M12 12v9M16 15l5 5M21 15l-5 5"/>',
        video: '<rect x="3" y="5" width="14" height="14" rx="3"/><path d="m17 10 4-2v8l-4-2v-4Z"/>',
        'circle-alert': '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5M12 16.5h.01"/>',
        'external-link': '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
        'list-filter': '<path d="M4 6h16M6 12h12M9 18h6"/>',
        radio: '<circle cx="12" cy="12" r="3"/><path d="M7.8 7.8a6 6 0 0 0 0 8.4M16.2 7.8a6 6 0 0 1 0 8.4M4.3 4.3a11 11 0 0 0 0 15.4M19.7 4.3a11 11 0 0 1 0 15.4"/>',
        'scroll-text': '<path d="M6 3h12v16a2 2 0 0 1-2 2H7a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Z"/><path d="M4 17h10v2a2 2 0 0 0 2 2M9 8h6M9 12h6"/>',
        'settings-2': '<path d="M4 6h8M16 6h4M4 12h3M11 12h9M4 18h10M18 18h2"/><circle cx="14" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>',
        'shield-alert': '<path d="M12 3 20 6v5c0 5-3.5 8.2-8 10-4.5-1.8-8-5-8-10V6l8-3Z"/><path d="M12 8v5M12 16.5h.01"/>',
        'shield-question': '<path d="M12 3 20 6v5c0 5-3.5 8.2-8 10-4.5-1.8-8-5-8-10V6l8-3Z"/><path d="M9.8 9.5a2.4 2.4 0 0 1 4.6.9c0 1.8-2.4 2-2.4 3.5M12 17h.01"/>',
        'user-round-check': '<circle cx="10" cy="8" r="3"/><path d="M4.5 20c.7-4 2.6-6 5.5-6 1.1 0 2 .2 2.8.6"/><path d="m15 17 2 2 4-4"/>',
        'user-round-plus': '<circle cx="10" cy="8" r="3"/><path d="M4.5 20c.7-4 2.6-6 5.5-6 1.1 0 2 .2 2.8.6M18 14v6M15 17h6"/>',
        footprints: '<path d="M7.5 3.5c1.8.5 2.7 2.5 2.1 4.5S7.2 11 5.5 10.5 2.8 8 3.4 6s2.4-3 4.1-2.5ZM16.5 13.5c1.8.5 2.7 2.5 2.1 4.5s-2.4 3-4.1 2.5-2.7-2.5-2.1-4.5 2.4-3 4.1-2.5Z"/><path d="M11 6.5c2.3 1.5 3.5 3.4 3.6 5.8M9.5 12c-2 1.1-3.1 2.6-3.3 4.5"/>',
        shirt: '<path d="m8 4-5 3 3 5 2-1v10h8V11l2 1 3-5-5-3a4 4 0 0 1-8 0Z"/>',
        'arrow-up-down': '<path d="M8 4v16M5 7l3-3 3 3M16 20V4M13 17l3 3 3-3"/>',
        'receipt-text': '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z"/><path d="M9 8h6M9 12h6M9 16h4"/>',
        'nav-home': '<path class="nevo-tg-fill" d="M13.05 3.75a1.5 1.5 0 0 1 1.9 0l9.15 7.55c.68.56.28 1.66-.6 1.66h-1.25v8.82a2 2 0 0 1-2 2h-4.1v-6.35h-4.3v6.35h-4.1a2 2 0 0 1-2-2v-8.82H4.5c-.88 0-1.28-1.1-.6-1.66l9.15-7.55Z"/>',
        'nav-catalog': '<rect class="nevo-tg-fill" x="3.6" y="3.6" width="8.7" height="8.7" rx="2.55"/><rect class="nevo-tg-fill" x="15.7" y="3.6" width="8.7" height="8.7" rx="2.55"/><rect class="nevo-tg-fill" x="3.6" y="15.7" width="8.7" height="8.7" rx="2.55"/><rect class="nevo-tg-fill" x="15.7" y="15.7" width="8.7" height="8.7" rx="2.55"/>',
        'nav-cart': '<path class="nevo-tg-stroke" d="M3.4 5.1h2.75l2.18 10.55a2.7 2.7 0 0 0 2.65 2.15h8.72a2.7 2.7 0 0 0 2.62-2.02l1.62-6.55H7.05"/><circle class="nevo-tg-fill" cx="11.15" cy="22.7" r="1.8"/><circle class="nevo-tg-fill" cx="20.55" cy="22.7" r="1.8"/>',
        'nav-orders': '<path class="nevo-tg-fill" d="M7 3.1h14a2.35 2.35 0 0 1 2.35 2.35v18.2a1.1 1.1 0 0 1-1.7.92l-3.2-2.08-3.82 2.2a1.25 1.25 0 0 1-1.25 0l-3.82-2.2-3.2 2.08a1.1 1.1 0 0 1-1.71-.92V5.45A2.35 2.35 0 0 1 7 3.1Z"/><path class="nevo-tg-cut" d="M9.4 9.6h9.2M9.4 14h7.3"/>',
        'nav-profile': '<circle class="nevo-tg-fill" cx="14" cy="8.4" r="4.55"/><path class="nevo-tg-fill" d="M4.7 24.25c.55-5.25 4.16-8.3 9.3-8.3s8.75 3.05 9.3 8.3a.85.85 0 0 1-.85.95H5.55a.85.85 0 0 1-.85-.95Z"/>',
        'brand-telegram': '<path fill="currentColor" stroke="none" d="M21.7 3.4 18.5 19c-.2 1.1-.9 1.4-1.8.9l-4.9-3.6-2.4 2.3c-.3.3-.5.5-1 .5l.4-5 9.1-8.2c.4-.4-.1-.6-.6-.2L6 12.8 1.2 11.3c-1-.3-1-1 .2-1.5L20.1 2.6c.9-.3 1.8.2 1.6.8Z"/>',
        'brand-whatsapp': '<path fill="currentColor" stroke="none" d="M12.05 2a9.8 9.8 0 0 0-8.42 14.82L2 22l5.3-1.58A9.92 9.92 0 1 0 12.05 2Zm0 17.95a8 8 0 0 1-4.08-1.12l-.29-.17-3.15.94.96-3.06-.19-.31a8.03 8.03 0 1 1 6.75 3.72Zm4.4-6.02c-.24-.12-1.43-.71-1.65-.79-.22-.08-.38-.12-.54.12-.16.24-.62.79-.76.95-.14.16-.28.18-.52.06-.24-.12-1.01-.37-1.93-1.19-.71-.64-1.2-1.42-1.34-1.66-.14-.24-.02-.37.1-.49.11-.11.24-.28.36-.42.12-.14.16-.24.24-.4.08-.16.04-.3-.02-.42-.06-.12-.54-1.3-.74-1.78-.2-.47-.39-.4-.54-.41h-.46c-.16 0-.42.06-.64.3-.22.24-.84.82-.84 2 0 1.18.86 2.32.98 2.48.12.16 1.69 2.58 4.1 3.62.57.25 1.02.4 1.37.51.58.18 1.1.16 1.51.1.46-.07 1.43-.58 1.63-1.15.2-.56.2-1.04.14-1.14-.06-.1-.22-.16-.46-.28Z"/>'
,
        'profile-telegram-id': '<path d="M21.7 3.4 18.5 19c-.2 1.1-.9 1.4-1.8.9l-4.9-3.6-2.4 2.3c-.3.3-.5.5-1 .5l.4-5 9.1-8.2c.4-.4-.1-.6-.6-.2L6 12.8 1.2 11.3c-1-.3-1-1 .2-1.5L20.1 2.6c.9-.3 1.8.2 1.6.8Z" fill="currentColor"/>',
        'profile-orders-overview': '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v8l8 4 8-4V8"/><path d="M12 12v8"/>',
        'profile-order-processing': '<path d="m4 9 8-4 8 4-8 4-8-4Z"/><path d="M4 9v8l8 4 8-4V9"/><path d="M16.5 4.5h4v4"/><path d="m20.5 4.5-4 4"/>',
        'profile-order-delivery': '<path d="M3 6h11v10H3z"/><path d="M14 9h4l3 3v4h-7z"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
        'profile-order-received': '<path d="M12 3 4 7v5c0 4.7 3.1 7.7 8 9 4.9-1.3 8-4.3 8-9V7l-8-4Z"/><path d="m8.5 12 2.3 2.3 4.8-5"/>',
        'profile-order-return': '<path d="M8 7H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3"/><path d="m8 4-3 3 3 3"/><path d="M16 12h-4a3 3 0 0 0-3 3v1"/>',
        'profile-favorite': '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',
        'profile-seller-entry': '<path d="M4 10v10h16V10"/><path d="M3 4h18l-1 6a3 3 0 0 1-5 1.8A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.2A3 3 0 0 1 4 10L3 4Z"/><path d="M9 20v-5h6v5"/>',
        'profile-support': '<path d="M4 13v-2a8 8 0 0 1 16 0v2"/><path d="M4 13h3v6H5a2 2 0 0 1-2-2v-2a2 2 0 0 1 1-2Z"/><path d="M20 13h-3v6h2a2 2 0 0 0 2-2v-2a2 2 0 0 0-1-2Z"/>',
        'profile-settings': '<circle cx="12" cy="12" r="3.5"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
        'profile-seller-store-fallback': '<path d="M4 10v9h16v-9"/><path d="M3 5h18l-1 5a3 3 0 0 1-5 1.6A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.4A3 3 0 0 1 4 10L3 5Z"/><path d="M9 19v-4h6v4"/>',
        'profile-seller-open-shop': '<path d="M7 17 17 7"/><path d="M9 7h8v8"/>',
        'profile-seller-products': '<path d="M6 8h12l1 13H5L6 8Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/>',
        'profile-seller-orders': '<path d="m4 8 8-4 8 4-8 4-8-4Z"/><path d="M4 8v8l8 4 8-4V8"/><path d="M12 12v8"/>',
        'profile-seller-stats': '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M22 20V8"/><path d="m4 9 6-5 6 8 6-5"/>',
        'profile-seller-reviews': '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z"/>',
        'profile-seller-finance': '<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M16 10h5v5h-5a2.5 2.5 0 0 1 0-5Z"/>',
        'profile-seller-subscription': '<path d="m3 7 4 4 5-7 5 7 4-4-2 12H5L3 7Z"/>',
        'profile-seller-store': '<path d="M4 10v10h16V10"/><path d="M3 4h18l-1 6a3 3 0 0 1-5 1.8A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.2A3 3 0 0 1 4 10L3 4Z"/>',
        'profile-seller-promo': '<path d="M10 13a5 5 0 0 0 7.1.1l2-2a5 5 0 0 0-7.1-7.1l-1.1 1.1"/><path d="M14 11a5 5 0 0 0-7.1-.1l-2 2A5 5 0 0 0 12 20l1.1-1.1"/>',
        'profile-seller-help': '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.7 2.7 0 1 1 4.3 2.2c-1 .7-1.8 1.1-1.8 2.3"/><path d="M12 17h.01"/>',
        'profile-seller-support': '<path d="M21 12a8 8 0 0 1-8 8H8l-5 2 1.7-4.3A8 8 0 1 1 21 12Z"/><path d="M8 12h.01M12 12h.01M16 12h.01"/>',
        'orders-refresh': '<path d="M20 6v5h-5"></path><path d="M4 18v-5h5"></path> <path d="M6.1 9a7 7 0 0 1 11.6-2.6L20 11"></path> <path d="M17.9 15a7 7 0 0 1-11.6 2.6L4 13"></path>',
        'orders-search': '<circle cx="11" cy="11" r="7"></circle><path d="m20 20-4-4"></path>',
        'orders-filter': '<path d="M4 7h10"></path><path d="M18 7h2"></path><circle cx="16" cy="7" r="2"></circle><path d="M4 17h2"></path><path d="M10 17h10"></path><circle cx="8" cy="17" r="2"></circle>',
        'pdp-share': '<path d="M12 15V3"></path> <path d="m7.5 7.5 4.5-4.5 4.5 4.5"></path> <path d="M5 11.5V19a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7.5"></path>',
        'share-whatsapp': '<path d="M17.5 14.4c-.3-.1-1.7-.8-2-.9-.3-.1-.5-.1-.6.1l-.9 1c-.2.2-.3.2-.6.1-.3-.1-1.2-.4-2.3-1.4-.9-.8-1.4-1.8-1.6-2.1-.2-.3 0-.4.1-.6l.4-.5c.1-.2.2-.3.3-.5.1-.2 0-.3 0-.4-.1-.1-.6-1.4-.8-2-.2-.5-.4-.4-.6-.5h-.5c-.2 0-.4.1-.6.3-.2.2-.8.8-.8 1.9 0 1.1.8 2.2.9 2.4.1.1 1.6 2.4 3.8 3.4 1.3.6 1.9.6 2.5.5.4-.1 1.4-.6 1.6-1.1.2-.6.2-1 .1-1.1-.1-.1-.3-.2-.4-.3zM12 2C6.5 2 2 6.5 2 12c0 1.9.5 3.7 1.5 5.3L2 22l4.8-1.5c1.5.8 3.3 1.3 5.2 1.3 5.5 0 10-4.5 10-10S17.5 2 12 2z"/>',
        'share-telegram': '<path d="M21.5 4.5L2.5 11.5c-.7.3-.7 1.3 0 1.6l4.8 1.8 1.8 5.7c.2.7 1.1.9 1.6.4l2.7-2.5 4.7 3.5c.7.5 1.7.1 1.9-.7l3.5-15.3c.2-1-.8-1.8-1.7-1.5zM9.8 14.6l-.5 4.1-1.4-4.5L18 7.7l-8.2 6.9z"/>',
        'action-close': '<path d="m6.5 6.5 11 11M17.5 6.5l-11 11"/>',
        'action-share': '<path d="M12 3v12M7.5 7.5 12 3l4.5 4.5"/><path d="M6 11H4.8A1.8 1.8 0 0 0 3 12.8v6.4A1.8 1.8 0 0 0 4.8 21h14.4a1.8 1.8 0 0 0 1.8-1.8v-6.4a1.8 1.8 0 0 0-1.8-1.8H18"/>',
        'action-refresh': '<path d="M20 7v5h-5"/><path d="M19 12a7 7 0 1 1-2.05-4.95L20 10"/>',
        'action-support': '<path d="M4 13v-2a8 8 0 0 1 16 0v2"/><path d="M4 13h3v6H5a2 2 0 0 1-2-2v-2a2 2 0 0 1 1-2ZM20 13h-3v6h2a2 2 0 0 0 2-2v-2a2 2 0 0 0-1-2Z"/>',
        'home-bell-mask': '<path d="M18 8a6 6 0 0 0-12 0c0 6.5-4 7.2-4 9h20c0-1.8-4-2.5-4-9"/><path d="M9.8 21a2.4 2.4 0 0 0 4.4 0"/>',
        'plp-filter-mask': '<path d="M4 6h10M18 6h2M4 12h3M11 12h9M4 18h8M16 18h4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><circle cx="16" cy="6" r="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="9" cy="12" r="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="14" cy="18" r="2" fill="none" stroke="currentColor" stroke-width="2"/>',
        'plp-sort-mask': '<path d="M8 4v16M5 7l3-3 3 3M16 20V4M13 17l3 3 3-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
        'profile-receipt-mask': '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z"/><path d="M9 8h6M9 12h6M9 16h4"/>'
    };
    const ALIASES = Object.freeze({
        'refresh-ccw': 'rotate-ccw',
        'briefcase': 'briefcase-business',
        'bar-chart': 'bar-chart-3',
        'dashboard': 'layout-dashboard',
        'products': 'shopping-bag',
        'orders': 'package',
        'stats': 'bar-chart-3',
        'profile': 'store',
        'share': 'square-arrow-up',
        'box': 'package',
        'chevron': 'chevron-right',
        'ellipsis': 'more-horizontal',
        'triangle-alert': 'alert-triangle'
    });

    const META = Object.freeze({
        'nav-home': { viewBox: '0 0 28 28' },
        'nav-catalog': { viewBox: '0 0 28 28' },
        'nav-cart': { viewBox: '0 0 28 28' },
        'nav-orders': { viewBox: '0 0 28 28' },
        'nav-profile': { viewBox: '0 0 28 28' }
    });

    const CSS_MASKS = Object.freeze({
        '--dz-icon-home-bell-mask': 'home-bell-mask',
        '--dz-icon-plp-filter-mask': 'plp-filter-mask',
        '--dz-icon-plp-sort-mask': 'plp-sort-mask',
        '--dz-icon-profile-receipt-mask': 'profile-receipt-mask'
    });

    const UNKNOWN_MARKUP = '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.8 2.8 0 0 1 5.2 1.4c0 2-2.7 2.1-2.7 4M12 18h.01"/>';
    const warnedMissing = new Set();

    function cleanName(name) {
        return String(name || '').trim().toLowerCase();
    }

    function resolve(name) {
        const requested = cleanName(name);
        if (!requested) return null;
        const canonical = ALIASES[requested] || requested;
        return Object.prototype.hasOwnProperty.call(ICONS, canonical) ? canonical : null;
    }

    function has(name) {
        return resolve(name) !== null;
    }

    function warnMissing(name) {
        const requested = cleanName(name) || '(empty)';
        if (warnedMissing.has(requested)) return;
        warnedMissing.add(requested);
        if (window.console && typeof window.console.warn === 'function') {
            window.console.warn('[DZ_ICONS] unknown icon:', requested);
        }
    }

    function metadata(name) {
        return META[name] || {};
    }

    function applySvg(svg, requestedName, options) {
        const opts = options || {};
        const requested = cleanName(requestedName);
        const canonical = resolve(requested);
        const iconName = canonical || 'unknown';
        const meta = metadata(canonical);
        const markup = canonical ? ICONS[canonical] : UNKNOWN_MARKUP;

        if (!canonical) warnMissing(requested);

        svg.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
        svg.setAttribute('viewBox', opts.viewBox || meta.viewBox || '0 0 24 24');
        svg.setAttribute('fill', opts.fill || 'none');
        svg.setAttribute('stroke', opts.stroke || 'currentColor');
        svg.setAttribute('stroke-width', String(opts.strokeWidth || 1.8));
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.setAttribute('aria-hidden', opts.ariaHidden === false ? 'false' : 'true');
        svg.setAttribute('focusable', 'false');
        svg.setAttribute('data-dz-icon', iconName);
        svg.removeAttribute('data-lucide');
        svg.removeAttribute('data-nevo-icon');
        if (!canonical) svg.setAttribute('data-dz-icon-missing', requested || 'unknown');
        else svg.removeAttribute('data-dz-icon-missing');
        svg.innerHTML = markup;
        return svg;
    }

    function create(name, options) {
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        const opts = options || {};
        if (opts.className) svg.setAttribute('class', String(opts.className));
        if (opts.width != null) svg.setAttribute('width', String(opts.width));
        if (opts.height != null) svg.setAttribute('height', String(opts.height));
        return applySvg(svg, name, opts);
    }

    function placeholderName(node) {
        return node.getAttribute('data-dz-icon')
            || node.getAttribute('data-lucide')
            || node.getAttribute('data-nevo-icon')
            || '';
    }

    function replacePlaceholder(node) {
        if (!node || node.nodeType !== 1) return null;
        const name = placeholderName(node);
        if (node.tagName && node.tagName.toLowerCase() === 'svg') return applySvg(node, name);

        const svg = create(name);
        for (const attr of Array.from(node.attributes || [])) {
            if (attr.name === 'data-dz-icon' || attr.name === 'data-lucide' || attr.name === 'data-nevo-icon') continue;
            svg.setAttribute(attr.name, attr.value);
        }
        const originalClass = node.getAttribute('class') || '';
        svg.setAttribute('class', (originalClass + ' dz-icon').trim());
        node.replaceWith(svg);
        return svg;
    }

    function render(root) {
        const scope = root && root.querySelectorAll ? root : document;
        const selector = 'i[data-dz-icon],svg[data-dz-icon],i[data-lucide],svg[data-lucide],i[data-nevo-icon],svg[data-nevo-icon]';
        const nodes = [];
        if (scope.matches && scope.matches(selector)) nodes.push(scope);
        nodes.push(...scope.querySelectorAll(selector));
        nodes.forEach(replacePlaceholder);
        return nodes.length;
    }

    const pendingRoots = new Set();
    let scheduled = false;
    const nextFrame = window.requestAnimationFrame
        ? window.requestAnimationFrame.bind(window)
        : function (callback) { return setTimeout(callback, 16); };

    function scheduleRender(root) {
        pendingRoots.add(root && root.querySelectorAll ? root : document);
        if (scheduled) return true;
        scheduled = true;
        nextFrame(function () {
            scheduled = false;
            const roots = Array.from(pendingRoots);
            pendingRoots.clear();
            roots.forEach(render);
        });
        return true;
    }

    function maskUrl(name) {
        const canonical = resolve(name);
        if (!canonical) {
            warnMissing(name);
            return 'none';
        }
        const meta = metadata(canonical);
        const markup = ICONS[canonical]
            .replace(/currentColor/g, 'black')
            .replace(/class="[^"]*"/g, '');
        const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + (meta.viewBox || '0 0 24 24') + '" fill="none" stroke="black" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + markup + '</svg>';
        return 'url("data:image/svg+xml,' + encodeURIComponent(svg) + '")';
    }

    function installCssMasks() {
        const style = document.documentElement && document.documentElement.style;
        if (!style || typeof style.setProperty !== 'function') return false;
        for (const [property, iconName] of Object.entries(CSS_MASKS)) {
            style.setProperty(property, maskUrl(iconName));
        }
        return true;
    }

    function initialRender() {
        installCssMasks();
        render(document);
    }

    window.renderLucide = function () { return scheduleRender(document); };
    window.lucide = window.lucide || {};
    window.lucide.createIcons = function () { return render(document); };

    window.DZ_ICONS = Object.freeze({
        version: 'LAUNCH3C.0',
        has,
        resolve,
        create,
        render,
        scheduleRender,
        maskUrl,
        installCssMasks,
        names: Object.freeze(Object.keys(ICONS)),
        aliases: ALIASES
    });

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initialRender, { once: true });
    } else {
        initialRender();
    }

    const observer = new MutationObserver(function (mutations) {
        for (const mutation of mutations) {
            for (const node of mutation.addedNodes || []) {
                if (node.nodeType !== 1) continue;
                const selector = 'i[data-dz-icon],svg[data-dz-icon],i[data-lucide],svg[data-lucide],i[data-nevo-icon],svg[data-nevo-icon]';
                if (node.matches?.(selector) || node.querySelector?.(selector)) {
                    scheduleRender(node);
                    return;
                }
            }
        }
    });

    function startObserver() {
        if (document.documentElement) {
            observer.observe(document.documentElement, { childList: true, subtree: true });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', startObserver, { once: true });
    } else {
        startObserver();
    }
})();
