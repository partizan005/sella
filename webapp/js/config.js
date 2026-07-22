/* NEVO shared public configuration. Never put secret keys in browser files. */
(function () {
    'use strict';
    const config = Object.freeze({
        API_URL: 'https://partizan005-sella-40a6.twc1.net',
        SUPABASE_URL: 'https://afuqlhopqxuxiyrmckwo.supabase.co',
        SUPABASE_KEY: 'sb_publishable_l0eJswsN_g_DJb5vWelysw_EA55hkpd',
        SUPERADMIN_TELEGRAM_ID: '8730894327'
    });
    window.NEVO_CONFIG = config;
    window.API_URL = config.API_URL;
    window.SUPABASE_URL = config.SUPABASE_URL;
    window.SUPABASE_KEY = config.SUPABASE_KEY;
    window.ADMIN_ID = config.SUPERADMIN_TELEGRAM_ID;
})();
