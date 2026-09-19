'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (relative) => fs.readFileSync(path.join(root, relative), 'utf8');
const fail = (message) => {
  console.error(`STAGE_16_1_FAIL: ${message}`);
  process.exitCode = 1;
};
const assert = (condition, message) => {
  if (!condition) fail(message);
};

const migration = read('sql/20260810_stage16_1_home_control_plane.sql');
const backend = read('bot/control_plane.py');
const apiServer = read('bot/api_server.py');
const apiClient = read('webapp/js/api-client.js');
const composition = read('webapp/js/frontend-composition.js');
const coreComposition = read('webapp/js/frontend-core-composition.js');
const runtime = read('webapp/js/control-plane-runtime.js');
const css = read('webapp/css/nevo-control-plane.css');
const indexHtml = read('webapp/index.html');
const marketplace = read('webapp/js/marketplace-app.js');
const superadmin = read('webapp/superadmin.html');

// Schema ownership: browser roles must not receive direct Control Plane access.
assert(migration.includes('create table if not exists public.home_banners'), 'home_banners table missing');
assert(migration.includes('create table if not exists public.control_media_assets'), 'control_media_assets table missing');
assert(migration.includes('alter table public.home_banners enable row level security'), 'home_banners RLS missing');
assert(migration.includes('revoke all privileges on table public.home_banners from anon, authenticated'), 'home_banners browser revoke missing');
assert(migration.includes('revoke all privileges on table public.control_media_assets from anon, authenticated'), 'control media browser revoke missing');
assert((migration.match(/'system', 'system'/g) || []).length === 1, 'seed actor marker changed');

// Trusted backend ownership and explicit endpoints.
assert(backend.includes('async def public_home('), 'public Home endpoint handler missing');
assert(backend.includes('/public/home'), 'public Home route missing');
assert(backend.includes('/control/home/banners/list'), 'Control list route missing');
assert(backend.includes('/control/home/banners/save'), 'Control save route missing');
assert(backend.includes('/control/media/upload'), 'Control media route missing');
assert(backend.includes('parse_and_verify_init_data'), 'Telegram initData verification missing');
assert(backend.includes('ADMIN_CHAT_ID'), 'superadmin authority check missing');
assert(backend.includes('home_banner.update'), 'banner audit event missing');
assert(backend.includes('control_media.upload'), 'media audit event missing');
assert(backend.includes('expected_version'), 'optimistic concurrency marker missing');
assert(backend.includes('fallback_required'), 'public fallback contract missing');
assert(!backend.includes('SUPABASE_SERVICE_ROLE_KEY'), 'Control module must reuse backend secret owner instead of reading another key');

// Runtime registration must happen before AppRunner freezes aiohttp routes.
assert(apiServer.includes('from control_plane import register_control_plane'), 'Control module import missing');
assert(apiServer.indexOf('register_control_plane(app)') < apiServer.indexOf('web.AppRunner('), 'Control routes registered too late');

// Shared browser bootstrap: no duplication into the legacy large UI owners.
assert(coreComposition.includes('control-plane-runtime.js?v=SUPERADMIN2D.1'), 'Control Plane browser bootstrap missing');
assert(runtime.includes("apiJson('/public/home'"), 'buyer does not read public Home API');
assert(runtime.includes("apiJson('/control/home/banners/list'"), 'superadmin list request missing');
assert(runtime.includes("apiJson('/control/home/banners/save'"), 'superadmin save request missing');
assert(runtime.includes("apiFetch('/control/media/upload'"), 'superadmin media upload missing');
assert(runtime.includes('window.getTelegramInitData()'), 'superadmin requests do not carry Telegram initData');
const directSupabaseClientPattern = /(?:createClient\s*\(|\bsupabase\s*\.\s*(?:from|rpc|storage)\s*\(|\.from\s*\(\s*['"](?:home_banners|control_media_assets)['"])/i;
assert(!directSupabaseClientPattern.test(runtime), 'browser Control Plane must not access Supabase directly');
assert(!runtime.includes('.innerHTML'), 'Control Plane runtime must not render remote data with innerHTML');

// Availability fallback: the current three hardcoded hero slots stay in HTML.
const fallbackTitles = [
  'Двигайся красиво. Носи достойно.',
  'Уход и beauty',
  'Аромат, который остаётся в памяти'
];
fallbackTitles.forEach((title) => assert(indexHtml.includes(title), `fallback banner missing: ${title}`));
assert((indexHtml.match(/class="hero-slide(?: active)?"/g) || []).length === 3, 'buyer fallback must retain exactly three hero slides');
assert(marketplace.includes('// Hero slider'), 'existing slider owner missing');
assert(superadmin.includes('DZ — Центр управления'), 'canonical Control Center shell missing');

// Canonical visual direction: opaque native surfaces only.
assert(!/backdrop-filter\s*:/i.test(css), 'Liquid Glass/backdrop blur added to Control Plane');
assert(!/!important/i.test(css), 'Control Plane CSS must not use !important');
assert(css.includes('var(--tg-theme-bg-color'), 'Control Plane must use Telegram-native theme surfaces');

const neutralMarker = '/* SUPERADMIN-2D.1 — local neutral Home Control Plane ownership. */';
const neutralStart = css.indexOf(neutralMarker);
const neutralCss = neutralStart >= 0 ? css.slice(neutralStart) : '';
assert(neutralStart >= 0, 'SUPERADMIN-2D.1 neutral Home ownership missing');
assert(neutralCss.includes('--dz-home-control-accent: var(--sa-text'), 'Home accent is not theme-aware neutral text');
assert(neutralCss.includes('--dz-home-control-secondary: color-mix('), 'Home secondary contrast token missing');
assert(neutralCss.includes('--dz-home-control-soft: color-mix('), 'Home neutral soft surface missing');
assert(neutralCss.includes('--dz-home-control-fill: color-mix('), 'Home modal fill is not theme-aware');
assert(!/--(?:nv|sa)-accent/.test(neutralCss), 'shared purple accent leaked into scoped neutral ownership');
assert(neutralCss.includes('body.superadmin-app .nevo-control-home-panel'), 'Home panel scope missing');
assert(neutralCss.includes('body.superadmin-app > .nevo-control-editor-overlay'), 'Home editor scope missing');
assert(neutralCss.includes('.nevo-control-banner-kicker'), 'Hero/promo kicker override missing');
assert(neutralCss.includes('.nevo-control-promo-mark'), 'promo gift override missing');
assert(neutralCss.includes('.nevo-control-banner-edit'), 'edit/pencil override missing');
assert(neutralCss.includes('.nevo-control-field input:focus'), 'neutral editor focus state missing');
assert(neutralCss.includes('.nevo-control-primary-button:disabled'), 'neutral editor disabled state missing');
assert(!/(?:\.dz-home|#homePage|\.seller-|\.orders-|\.taxonomy-|\.category-|\.notification-)/i.test(neutralCss), 'neutral Home override leaks into frozen UI');
assert(runtime.includes("const BUILD = 'SUPERADMIN2D.1'"), 'Control Plane runtime cache key not advanced');
assert(superadmin.includes('frontend-composition.js?v=SUPERADMIN2D.1'), 'Superadmin composition cache key not advanced');
assert(composition.includes("const BUILD = 'RECON.7-SUPERADMIN2D1'"), 'composition cache key not advanced');
assert(coreComposition.includes("control-plane-runtime.js?v=SUPERADMIN2D.1"), 'Control Plane loader cache key not advanced');
assert(indexHtml.includes('frontend-composition.js?v=SUPERADMIN2D.0'), 'buyer composition cache key changed outside scope');

if (!process.exitCode) {
  console.log('STAGE_16_1_OK');
  console.log('schema=protected');
  console.log('backend=trusted');
  console.log('buyer_fallback=preserved');
  console.log('superadmin=server_mutations_only');
  console.log('ui=telegram_native_opaque');
}
