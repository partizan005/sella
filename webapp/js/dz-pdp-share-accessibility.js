(function () {
    'use strict';

    const BUILD = 'UI16D.2';
    const SHARE_ICON = '<svg class="nv-ios-share-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V3"></path><path d="m7.5 7.5 4.5-4.5 4.5 4.5"></path><path d="M5 11.5V19a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7.5"></path></svg>';

    function createShareButton(doc) {
        const button = doc.createElement('button');
        button.id = 'productShareBtn';
        button.type = 'button';
        button.setAttribute('aria-label', 'Поделиться товаром');
        button.innerHTML = SHARE_ICON;
        button.addEventListener('click', function () {
            if (typeof window.shareProduct === 'function')
                window.shareProduct();
        });
        return button;
    }

    function ensureShareTrigger(doc) {
        const root = doc || document;
        const page = root.getElementById('productPage');
        if (!page)
            return null;

        const existing = root.getElementById('productShareBtn');
        if (existing)
            return existing;

        const media = page.querySelector('.dz-product-media, .nv-product-media');
        if (!media)
            return null;

        let actions = media.querySelector('.product-media-actions');
        if (!actions) {
            actions = root.createElement('div');
            actions.className = 'product-media-actions';
            media.appendChild(actions);
        }

        const button = createShareButton(root);
        actions.appendChild(button);
        return button;
    }

    function restoreAfterProductDecoration() {
        if (typeof document === 'undefined')
            return;
        const run = function () { ensureShareTrigger(document); };
        if (typeof window.queueMicrotask === 'function')
            window.queueMicrotask(run);
        else
            Promise.resolve().then(run);
    }

    function start() {
        if (typeof document === 'undefined')
            return;
        window.addEventListener('dz:buyer-product-opened', restoreAfterProductDecoration);
        restoreAfterProductDecoration();
        document.documentElement.dataset.dzPdpShareAccessibility = BUILD;
    }

    if (typeof document !== 'undefined') {
        if (document.readyState === 'loading')
            document.addEventListener('DOMContentLoaded', start, { once: true });
        else
            start();
    }

    if (typeof window !== 'undefined') {
        window.DZ_PDP_SHARE_ACCESSIBILITY = Object.freeze({
            BUILD: BUILD,
            ensureShareTrigger: ensureShareTrigger
        });
    }
})();