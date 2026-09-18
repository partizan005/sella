(function () {
    'use strict';

    const BUILD = 'UI16D.2';
    const SHARE_ICON = '<i class="nv-ios-share-icon" data-dz-icon="square-arrow-up"></i>';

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