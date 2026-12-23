/* NEVO shared public configuration. Never put secret keys in browser files. */
(function () {
    'use strict';
    const preview = window.__DZ_VISUAL_PREVIEW__ === true;
    const config = Object.freeze({
        API_URL: preview ? window.location.origin : 'https://nevo-api.twc1.net',
        SUPABASE_URL: preview ? window.location.origin : 'https://afuqlhopqxuxiyrmckwo.supabase.co',
        SUPABASE_KEY: preview ? '' : 'sb_publishable_l0eJswsN_g_DJb5vWelysw_EA55hkpd'
    });
    window.NEVO_CONFIG = config;
    window.API_URL = config.API_URL;
    window.SUPABASE_URL = config.SUPABASE_URL;
    window.SUPABASE_KEY = config.SUPABASE_KEY;
})();
