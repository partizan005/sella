/* NEVO icon recovery 3C.6.12
   Lucide remains the preferred renderer. This local fallback prevents empty
   icon containers when Telegram WebView cannot reach either CDN. */
(function () {
    const glyphs = {
        home: '⌂', heart: '♡', 'shopping-bag': '▣', 'user-round': '○',
        'circle-user-round': '○', search: '⌕', bell: '◌', 'bell-ring': '◉',
        'chevron-right': '›', 'chevron-left': '‹', 'chevron-down': '⌄',
        plus: '+', 'plus-circle': '⊕', x: '×', check: '✓',
        'circle-check': '✓', 'circle-check-big': '✓', pencil: '✎',
        store: '▦', 'share-2': '↗', package: '□', 'package-check': '✓',
        'package-open': '□', 'package-search': '⌕', truck: '→',
        clock: '◷', eye: '◉', 'eye-off': '⊘', star: '☆',
        image: '▧', 'image-plus': '⊞', trash: '×', 'trash-2': '×',
        save: '□', copy: '▣', 'copy-plus': '⊞', refresh: '↻',
        'refresh-cw': '↻', 'refresh-ccw': '↺', 'rotate-ccw': '↺',
        moon: '◐', sun: '☼', palette: '◒', 'map-pin': '⌖',
        link: '⌁', info: 'i', 'alert-triangle': '!', ban: '⊘',
        shield: '◇', 'shield-check': '✓', 'message-circle': '◌',
        'message-square': '□', 'more-horizontal': '•••',
        'arrow-right': '→', 'arrow-up-right': '↗', 'square-arrow-up': '↥',
        'layout-dashboard': '▦', 'bar-chart-3': '▥',
        'chart-no-axes-combined': '⌁', 'mouse-pointer-click': '⌁',
        smartphone: '▯', ruler: '⌇', gem: '◇', rocket: '↑',
        'cloud-off': '⊘', 'wifi-off': '⊘', 'briefcase-business': '□',
        'credit-card': '▭', 'wallet-cards': '▭',
        'badge-russian-ruble': '₽', 'receipt-russian-ruble': '₽',
        instagram: '◎'
    };

    const style = document.createElement('style');
    style.textContent = `
        html.nevo-icon-fallback i[data-lucide] {
            display: inline-grid !important;
            place-items: center;
            font-style: normal !important;
            line-height: 1 !important;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI Symbol", sans-serif !important;
        }
        html.nevo-icon-fallback i[data-lucide]::before {
            content: attr(data-nevo-icon-glyph);
            font-size: .9em;
            font-weight: 600;
            color: currentColor;
        }
    `;
    document.head.appendChild(style);

    function applyGlyphs(root) {
        (root || document).querySelectorAll?.('i[data-lucide]').forEach((node) => {
            const name = node.getAttribute('data-lucide') || '';
            node.setAttribute('data-nevo-icon-glyph', glyphs[name] || '•');
        });
    }

    function tryLucide() {
        if (!window.lucide?.createIcons) return false;
        try {
            window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
            document.documentElement.classList.remove('nevo-icon-fallback');
            return true;
        } catch (_) {
            return false;
        }
    }

    function enableFallback() {
        applyGlyphs(document);
        if (!tryLucide()) document.documentElement.classList.add('nevo-icon-fallback');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', enableFallback, { once: true });
    } else {
        enableFallback();
    }

    let tries = 0;
    const retry = setInterval(() => {
        tries += 1;
        applyGlyphs(document);
        if (tryLucide() || tries >= 20) clearInterval(retry);
    }, 300);

    const observer = new MutationObserver((mutations) => {
        for (const mutation of mutations) {
            for (const node of mutation.addedNodes || []) {
                if (node.nodeType !== 1) continue;
                if (node.matches?.('i[data-lucide]')) applyGlyphs(node.parentElement || document);
                else if (node.querySelector?.('i[data-lucide]')) applyGlyphs(node);
            }
        }
        if (!tryLucide()) document.documentElement.classList.add('nevo-icon-fallback');
    });
    const startObserver = () => document.body && observer.observe(document.body, { childList: true, subtree: true });
    if (document.body) startObserver();
    else document.addEventListener('DOMContentLoaded', startObserver, { once: true });

    window.addEventListener('pageshow', enableFallback);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) enableFallback(); });
})();
