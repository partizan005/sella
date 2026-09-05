/* DZ UI-11 — canonical seller identity fallback owner.
 * Presentation only: logo -> real shop initial -> neutral store icon.
 * No seller authority, business mutation, or backend state lives here.
 */
(function () {
    'use strict';

    const BUILD = 'UI11.0';

    function clean(value) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim();
    }

    function safeLogoUrl(value) {
        const raw = clean(value);
        if (!raw) return '';
        if (typeof window.safeHttpsUrl === 'function') {
            return String(window.safeHttpsUrl(raw) || '');
        }
        try {
            const url = new URL(raw, window.location && window.location.origin ? window.location.origin : undefined);
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) {
            return '';
        }
    }

    function resolve(seller) {
        const value = seller || {};
        const logoUrl = safeLogoUrl(value.logo);
        if (logoUrl) return { kind: 'image', url: logoUrl };

        const shopName = clean(value.shop_name);
        if (shopName) return { kind: 'initial', text: shopName.slice(0, 1).toUpperCase() };

        return { kind: 'icon', icon: 'store' };
    }

    function storeIcon() {
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('width', '55%');
        svg.setAttribute('height', '55%');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '1.8');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.setAttribute('aria-hidden', 'true');
        svg.setAttribute('focusable', 'false');
        svg.setAttribute('data-dz-seller-store-fallback', '1');

        const roof = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        roof.setAttribute('d', 'M4 10v9h16v-9');
        const awning = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        awning.setAttribute('d', 'M3 5h18l-1 5a3 3 0 0 1-5 1.6A3.6 3.6 0 0 1 12 13a3.6 3.6 0 0 1-3-1.4A3 3 0 0 1 4 10L3 5Z');
        const door = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        door.setAttribute('d', 'M9 19v-4h6v4');
        svg.append(roof, awning, door);
        return svg;
    }

    function render(target, seller) {
        if (!target) return null;
        const resolved = resolve(seller);
        target.replaceChildren();
        target.setAttribute('data-dz-seller-identity-kind', resolved.kind);

        if (resolved.kind === 'image') {
            const image = document.createElement('img');
            image.src = resolved.url;
            image.alt = '';
            image.loading = 'lazy';
            image.addEventListener('error', () => {
                render(target, Object.assign({}, seller || {}, { logo: '' }));
            }, { once: true });
            target.appendChild(image);
        } else if (resolved.kind === 'initial') {
            target.textContent = resolved.text;
        } else {
            target.appendChild(storeIcon());
        }
        return resolved;
    }

    window.DZ_SELLER_IDENTITY = Object.freeze({
        build: BUILD,
        resolve,
        render
    });
})();
