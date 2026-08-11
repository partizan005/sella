/* NEVO shared public configuration. Never put secret keys in browser files. */
(function () {
    'use strict';
    const config = Object.freeze({
        API_URL: 'https://nevo-api.twc1.net',
        SUPABASE_URL: 'https://afuqlhopqxuxiyrmckwo.supabase.co',
        SUPABASE_KEY: 'sb_publishable_l0eJswsN_g_DJb5vWelysw_EA55hkpd'
    });
    window.NEVO_CONFIG = config;
    window.API_URL = config.API_URL;
    window.SUPABASE_URL = config.SUPABASE_URL;
    window.SUPABASE_KEY = config.SUPABASE_KEY;
})();

/* Stage 16.2G — Telegram-native UI polish bootstrap.
 * Marketplace presentation only; no data or auth authority lives here.
 */
(function () {
    'use strict';
    const path = String(window.location.pathname || '/').toLowerCase();
    const isMarketplace = path === '/' || path.endsWith('/index.html');
    if (!isMarketplace) return;

    if (!document.querySelector('link[data-nevo-stage16-2g-ui]')) {
        const style = document.createElement('link');
        style.rel = 'stylesheet';
        style.href = './css/stage16-2g-telegram-ui.css?v=16.2G.0';
        style.dataset.nevoStage16_2gUi = '16.2G.0';
        document.head.appendChild(style);
    }

    if (!document.querySelector('script[data-nevo-stage16-2g-ui]')) {
        const runtime = document.createElement('script');
        runtime.src = './js/stage16-2g-telegram-ui.js?v=16.2I.1';
        runtime.async = false;
        runtime.dataset.nevoStage16_2gUi = '16.2I.1';
        document.head.appendChild(runtime);
    }
})();
