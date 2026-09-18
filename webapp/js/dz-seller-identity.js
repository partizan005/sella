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
        if (!window.DZ_ICONS || typeof window.DZ_ICONS.create !== 'function') {
            throw new Error('DZ icon authority unavailable');
        }
        const svg = window.DZ_ICONS.create('store', { width: '55%', height: '55%' });
        svg.setAttribute('data-dz-seller-store-fallback', '1');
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
