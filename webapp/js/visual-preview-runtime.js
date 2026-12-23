/* Visual preview runtime for the Vercel Preview deployment of DZ.
   Demo-only: keeps every request on the preview origin, strips the Vercel
   share token from the address bar and remaps Supabase storage images to
   bundled demo assets. Inactive on production hosts. */
(function () {
    'use strict';

    var PREVIEW_HOST = /^sella-[a-z0-9-]+-partizan005s-projects\.vercel\.app$/i;
    var forced = window.__DZ_VISUAL_PREVIEW__ === true;
    if (!forced && !PREVIEW_HOST.test(window.location.hostname)) {
        return;
    }
    window.__DZ_VISUAL_PREVIEW__ = true;

    // Static demo API endpoints (see webapp/vercel.json rewrites).
    var DEMO_PATHS = {
        '/public/home': true, '/public/categories': true, '/public/catalog': true,
        '/public-catalog': true, '/public/product-media': true, '/my-orders': true,
        '/favorites/list': true, '/seller-products': true, '/seller-orders': true,
        '/seller-returns/list': true, '/seller-product-variants': true,
        '/seller-analytics': true, '/seller/taxonomy': true, '/seller/profile': true,
        '/shop-subscriptions/status': true, '/notification-preferences': true,
        '/heartbeat': true, '/track-event': true, '/reviews/public': true
    };

    try {
        document.documentElement.setAttribute('data-dz-visual-preview', '1');
    } catch (error) { /* ignore */ }

    try {
        var contrastSheet = document.createElement('link');
        contrastSheet.rel = 'stylesheet';
        contrastSheet.href = '/css/visual-preview-contrast.css?v=2';
        document.head.appendChild(contrastSheet);
    } catch (error) { /* ignore */ }

    // Never keep the Vercel share token in the visible URL, history or share text.
    try {
        var current = new URL(window.location.href);
        if (current.searchParams.has('_vercel_share')) {
            current.searchParams.delete('_vercel_share');
            window.history.replaceState(
                window.history.state,
                '',
                current.pathname + (current.search || '') + (current.hash || '')
            );
        }
    } catch (error) { /* ignore */ }

    try {
        if (!document.querySelector('meta[name="referrer"]')) {
            var referrerMeta = document.createElement('meta');
            referrerMeta.setAttribute('name', 'referrer');
            referrerMeta.setAttribute('content', 'no-referrer');
            (document.head || document.documentElement).appendChild(referrerMeta);
        }
    } catch (error) { /* ignore */ }

    // Same-origin only. Vercel Deployment Protection needs the bypass cookie
    // on same-origin API requests, so credentials are kept for our origin.
    var nativeFetch = typeof window.fetch === 'function' ? window.fetch.bind(window) : null;
    if (nativeFetch) {
        window.fetch = function (input, init) {
            var rawUrl = typeof input === 'string' ? input : (input && input.url ? input.url : '');
            var target;
            try {
                target = new URL(rawUrl, window.location.href);
            } catch (error) {
                return Promise.reject(new Error('VISUAL_PREVIEW_SAME_ORIGIN_ONLY'));
            }
            if (target.origin !== window.location.origin) {
                return Promise.reject(new Error('VISUAL_PREVIEW_SAME_ORIGIN_ONLY'));
            }
            var options = {};
            if (init) {
                for (var key in init) {
                    if (Object.prototype.hasOwnProperty.call(init, key)) {
                        options[key] = init[key];
                    }
                }
            }
            if (!options.credentials || options.credentials === 'omit') {
                options.credentials = 'same-origin';
            }
            // Demo API is read-only static JSON: answer POST reads (favorites,
            // reviews, heartbeat) with GET instead of a write that would fail.
            var method = options.method ? String(options.method).toUpperCase() : 'GET';
            if (method !== 'GET' && method !== 'HEAD' && DEMO_PATHS[target.pathname] === true) {
                options.method = 'GET';
                delete options.body;
            }
            return nativeFetch(input, options);
        };
    }
    if (typeof navigator.sendBeacon === 'function') {
        var nativeBeacon = navigator.sendBeacon.bind(navigator);
        navigator.sendBeacon = function (url, data) {
            try {
                if (new URL(String(url), window.location.href).origin === window.location.origin) {
                    return nativeBeacon(url, data);
                }
            } catch (error) { /* ignore */ }
            return false;
        };
    }

    var STORAGE_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';

    function previewAsset(url) {
        var value = String(url || '');
        if (value.indexOf(STORAGE_HOST) === -1) {
            return url;
        }
        var lower = value.toLowerCase();
        if (lower.indexOf('hero-clothes') !== -1) return '/assets/banners/hero-clothes.jpg';
        if (lower.indexOf('hero-beauty') !== -1) return '/assets/banners/hero-beauty.jpg';
        if (lower.indexOf('hero-perfume') !== -1) return '/assets/banners/hero-perfume.jpg';
        if (lower.indexOf('shoes') !== -1) return '/assets/categories/shoes.jpg';
        if (lower.indexOf('beauti') !== -1) return '/assets/categories/beauty.jpg';
        if (lower.indexOf('acces') !== -1) return '/assets/categories/accessories.jpg';
        if (lower.indexOf('parfem') !== -1 || lower.indexOf('perfume') !== -1) return '/assets/categories/perfume.jpg';
        return '/assets/categories/clothes.jpg';
    }

    var URL_ATTRS = ['src', 'data-src', 'poster'];

    function scrubStyle(element) {
        var style = element.getAttribute('style');
        if (!style || style.indexOf(STORAGE_HOST) === -1) {
            return;
        }
        element.setAttribute('style', style.replace(/url\((['"]?)([^)]+?)\1\)/g, function (match, quote, value) {
            var mapped = previewAsset(value);
            return mapped === value ? match : 'url(' + quote + mapped + quote + ')';
        }));
    }

    function scrubElement(element) {
        if (!element || element.nodeType !== 1) {
            return;
        }
        for (var i = 0; i < URL_ATTRS.length; i += 1) {
            var attr = URL_ATTRS[i];
            var value = element.getAttribute(attr);
            if (value && value.indexOf(STORAGE_HOST) !== -1) {
                element.setAttribute(attr, previewAsset(value));
            }
        }
        var srcset = element.getAttribute('srcset');
        if (srcset && srcset.indexOf(STORAGE_HOST) !== -1) {
            element.setAttribute('srcset', srcset.replace(/https:\/\/[^\s,]+/g, function (url) {
                return previewAsset(url);
            }));
        }
        scrubStyle(element);
    }

    function scrubTree(root) {
        if (!root || root.nodeType !== 1) {
            return;
        }
        scrubElement(root);
        var nodes = root.querySelectorAll('img,source,video,[style],[data-src]');
        for (var i = 0; i < nodes.length; i += 1) {
            scrubElement(nodes[i]);
        }
    }

    var startScrubbing = function () {
        scrubTree(document.documentElement);
        if (typeof MutationObserver !== 'function') {
            return;
        }
        var observer = new MutationObserver(function (mutations) {
            for (var i = 0; i < mutations.length; i += 1) {
                var mutation = mutations[i];
                if (mutation.type === 'attributes') {
                    scrubElement(mutation.target);
                    continue;
                }
                for (var j = 0; j < mutation.addedNodes.length; j += 1) {
                    scrubTree(mutation.addedNodes[j]);
                }
            }
        });
        observer.observe(document.documentElement, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ['src', 'srcset', 'style', 'data-src', 'poster']
        });
    };

    startScrubbing();
})();
