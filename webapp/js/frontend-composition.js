/* DZ production reconciliation composition entry.
 * Keeps the verified production composition byte-for-byte in
 * frontend-core-composition.js and layers approved buyer UI owners separately.
 */
(function () {
    'use strict';

    const BUILD = 'RECON.1';
    const CORE = './js/frontend-core-composition.js?v=' + BUILD;
    const BUYER = './js/dz-buyer-experience-composition.js?v=' + BUILD;

    function writeScript(src) {
        document.write('<script src="' + src + '"></script>');
    }

    function appendScript(src, onDone) {
        const script = document.createElement('script');
        script.src = src;
        script.async = false;
        if (typeof onDone === 'function') {
            script.addEventListener('load', onDone, { once: true });
            script.addEventListener('error', onDone, { once: true });
        }
        document.head.appendChild(script);
    }

    document.documentElement.dataset.dzFrontendReconciliation = BUILD;

    // index.html loads this entry as a classic parser-blocking script. Preserve
    // production composition ordering exactly in that canonical path.
    if (document.readyState === 'loading') {
        writeScript(CORE);
        writeScript(BUYER);
        return;
    }

    // Fail-open fallback for non-canonical dynamic loads (admin tooling/tests).
    appendScript(CORE, function () {
        appendScript(BUYER);
    });
})();
