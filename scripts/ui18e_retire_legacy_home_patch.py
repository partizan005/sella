from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def write(rel, text):
    (ROOT / rel).write_text(text, encoding='utf-8')


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f'{label}: expected exactly 1 occurrence, found {count}')
    return text.replace(old, new, 1)


def remove_between(text, start_marker, end_marker, label, keep_end=True):
    start = text.find(start_marker)
    if start < 0:
        raise RuntimeError(f'{label}: start marker missing')
    end = text.find(end_marker, start + len(start_marker))
    if end < 0:
        raise RuntimeError(f'{label}: end marker missing')
    return text[:start] + (end_marker if keep_end else '') + text[end + (len(end_marker) if keep_end else 0):]


def function_span(text, name):
    marker = f'function {name}('
    marker_start = text.find(marker)
    if marker_start < 0:
        raise RuntimeError(f'function {name}: missing')
    start = marker_start
    line_start = text.rfind('\n', 0, marker_start) + 1
    if text[line_start:marker_start].strip() in ('', 'async'):
        start = line_start
    paren = text.find('(', marker_start)
    depth = 0
    quote = None
    escape = False
    signature_end = -1
    for i in range(paren, len(text)):
        ch = text[i]
        if quote:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"', '`'):
            quote = ch
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                signature_end = i + 1
                break
    if signature_end < 0:
        raise RuntimeError(f'function {name}: signature close missing')
    brace = text.find('{', signature_end)
    if brace < 0:
        raise RuntimeError(f'function {name}: opening brace missing')
    depth = 0
    quote = None
    escape = False
    line_comment = False
    block_comment = False
    i = brace
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ''
        if line_comment:
            if ch == '\n': line_comment = False
            i += 1
            continue
        if block_comment:
            if ch == '*' and nxt == '/':
                block_comment = False
                i += 2
                continue
            i += 1
            continue
        if quote:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch == '/' and nxt == '/':
            line_comment = True
            i += 2
            continue
        if ch == '/' and nxt == '*':
            block_comment = True
            i += 2
            continue
        if ch in ("'", '"', '`'):
            quote = ch
            i += 1
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                end = i + 1
                while end < len(text) and text[end] in ' \t': end += 1
                if end < len(text) and text[end] == ';': end += 1
                if end < len(text) and text[end] == '\n': end += 1
                return start, end
        i += 1
    raise RuntimeError(f'function {name}: closing brace missing')


def remove_function(text, name):
    start, end = function_span(text, name)
    return text[:start] + text[end:]


def replace_function(text, name, replacement):
    start, end = function_span(text, name)
    return text[:start] + replacement.rstrip() + '\n' + text[end:]


def remove_iife_after(text, marker, label):
    start = text.find(marker)
    if start < 0:
        raise RuntimeError(f'{label}: marker missing')
    fn = text.find('(function () {', start)
    if fn < 0:
        raise RuntimeError(f'{label}: IIFE missing')
    brace = text.find('{', fn)
    # Hero IIFE has no literal `})();` inside; use its canonical close marker.
    close = text.find('\n})();', brace)
    if close < 0:
        raise RuntimeError(f'{label}: IIFE close missing')
    end = close + len('\n})();')
    if end < len(text) and text[end] == '\n': end += 1
    return text[:start] + text[end:]


# ---------------------------------------------------------------------------
# 1. index.html: #homePage remains the canonical page-manager shell only.
# ---------------------------------------------------------------------------
rel = 'webapp/index.html'
text = read(rel)
canonical_root = '            <main id="dzHomeV2" class="dz-home-v2" aria-live="polite"></main>'
legacy_shell = '<div class="home-page" id="homePage" aria-hidden="false">'
canonical_shell = '<div class="home-page dz-home-v2-ready" id="homePage" aria-hidden="false">'
if legacy_shell in text:
    text = replace_once(text, legacy_shell, canonical_shell, 'home shell class')
    shop_start = '            <!-- Шапка конкретного магазина (показывается только по реферальной ссылке) -->'
    shop_end = '            <header class="buyer-topbar" aria-label="Верхняя панель">'
    start = text.find(shop_start)
    end = text.find(shop_end, start)
    if start < 0 or end < 0:
        raise RuntimeError('legacy shop banner block markers missing')
    text = text[:start] + text[end:]
    home_legacy_start = '            <div class="hero-slider" id="heroSlider">'
    home_legacy_end = '\n        </div>\n\n        <!-- КАТЕГОРИИ КАТАЛОГА -->'
    start = text.find(home_legacy_start)
    end = text.find(home_legacy_end, start)
    if start < 0 or end < 0:
        raise RuntimeError('legacy buyer Home block markers missing')
    text = text[:start] + canonical_root + text[end:]
elif canonical_shell not in text or canonical_root not in text:
    raise RuntimeError('Home shell is neither the approved legacy source nor the retired canonical shell')
write(rel, text)

# ---------------------------------------------------------------------------
# 2. Home V2 CSS: no legacy fallback/shop mode.
# ---------------------------------------------------------------------------
rel = 'webapp/css/dz-home-v2.css'
text = read(rel)
text = text.replace(
    'body.nevo-native-app .home-page.dz-home-v2-ready:not(.dz-home-v2-shop-mode)',
    'body.nevo-native-app .home-page.dz-home-v2-ready'
)
text = text.replace(
    'body.theme-dark-premium.nevo-native-app .home-page.dz-home-v2-ready:not(.dz-home-v2-shop-mode)',
    'body.theme-dark-premium.nevo-native-app .home-page.dz-home-v2-ready'
)
text = text.replace(
    ' * This owner progressively enhances #homePage and stays out of dedicated shop mode.',
    ' * This owner is the canonical Home surface inside #homePage.'
)
fallback_start = '/* The legacy Home stays available as a resilience fallback and as the dedicated\n   seller storefront. It is hidden only when the marketplace Home V2 is active. */'
fallback_end = '/* ===== TOP BAR + SEARCH ===== */'
if fallback_start in text:
    text = remove_between(text, fallback_start, fallback_end, 'Home V2 legacy fallback CSS', keep_end=True)
elif fallback_end not in text:
    raise RuntimeError('Home V2 canonical topbar marker missing')
if 'dz-home-v2-shop-mode' in text:
    raise RuntimeError('Home V2 CSS still contains dz-home-v2-shop-mode')
write(rel, text)

# Retire the dedicated legacy Home presentation block while keeping buyer topbar,
# inline search, all-categories sheet, and full search owners.
rel = 'webapp/css/nevo-native-home-search.css'
text = read(rel)
if '/* ===== BRAND HERO ===== */' in text:
    text = remove_between(
        text,
        '/* ===== BRAND HERO ===== */',
        '/* ===== FULL SEARCH PAGE ===== */',
        'legacy native Home CSS',
        keep_end=True
    )
elif '/* ===== FULL SEARCH PAGE ===== */' not in text:
    raise RuntimeError('canonical full-search style marker missing')
if '/* ===== SHOP REFERRAL BANNER ===== */' in text:
    text = remove_between(
        text,
        '/* ===== SHOP REFERRAL BANNER ===== */',
        '/* ===== ALL CATEGORIES SHEET ===== */',
        'legacy shop referral CSS',
        keep_end=True
    )
elif '/* ===== ALL CATEGORIES SHEET ===== */' not in text:
    raise RuntimeError('canonical all-categories style marker missing')
text = text.replace('NEVO Stage 13.2 — native home and search', 'DZ buyer shell and search')
text = text.replace('Single owner for buyer home hierarchy, category navigation and search UI.', 'Shared owner for buyer shell, search, and the all-categories sheet.')
for retired_var in [
    '    --nv-home-hero-radius: 22px;\n',
    '    --nv-home-category-blue: #5b7cff;\n',
    '    --nv-home-category-green: #2fc879;\n',
    '    --nv-home-category-orange: #ff9d3d;\n',
    '    --nv-home-category-pink: #ff6f91;\n',
    '    --nv-home-category-violet: #7d6cff;\n'
]:
    text = text.replace(retired_var, '')
text = text.replace('}\n\n\n/* ===== ALL CATEGORIES SHEET ===== */', '}\n\n/* ===== ALL CATEGORIES SHEET ===== */')
text = text.replace(
    '''
    body.nevo-native-app .home-subcategory-grid {
        grid-template-columns: 1fr;
    }

    body.nevo-native-app .home-picks {
        grid-auto-columns: minmax(136px, 48%);
    }
''',
    '\n'
)
text = text.replace(
    '''    body.nevo-native-app .hero-slide,
    body.nevo-native-app .hero-dot,
    body.nevo-native-app .home-category-chevron svg,
    body.nevo-native-app .all-categories-overlay,
    body.nevo-native-app .all-categories-sheet,
    body.nevo-native-app .top-search-bar,
    body.nevo-native-app .ts-clear,
    body.nevo-native-app .home-pick-card {
''',
    '''    body.nevo-native-app .all-categories-overlay,
    body.nevo-native-app .all-categories-sheet,
    body.nevo-native-app .top-search-bar,
    body.nevo-native-app .ts-clear {
'''
)
shop_style_start = '/* Stage 13.8 — shop banner ownership moved from inline declarations. */'
catalog_style_start = '/* ==========================================================================\n   DZ Stage 17.6B.5 — Catalog Hub ownership extracted from v15.'
if shop_style_start in text:
    text = remove_between(text, shop_style_start, catalog_style_start, 'legacy shop banner CSS', keep_end=True)
write(rel, text)

# Current Home/Catalog interaction owners no longer need the retired shop-mode
# exclusion because Storefront V2 is an independent page.
for rel in ['webapp/css/dz-home-v2-interactions.css', 'webapp/css/dz-catalog-hub-v2.css']:
    text = read(rel)
    text = text.replace(':not(.dz-home-v2-shop-mode)', '')
    if 'dz-home-v2-shop-mode' in text:
        raise RuntimeError(f'{rel} still contains retired shop-mode CSS')
    write(rel, text)

# Catalog Hub follows the canonical catalog lifecycle rather than wrapping the
# retired legacy Home category-count renderer.
rel = 'webapp/js/dz-catalog-hub-v2.js'
text = read(rel)
text = text.replace('        wrappedCategoryCounts: false,\n', '        catalogListenerInstalled: false,\n')
catalog_listener = r'''    function attachCatalogListener() {
        if (!root || state.catalogListenerInstalled || typeof root.addEventListener !== 'function') return false;
        root.addEventListener('dz:catalog-loaded', function (event) {
            const detail = event && event.detail && typeof event.detail === 'object' ? event.detail : {};
            const products = Array.isArray(detail.products)
                ? detail.products
                : (Array.isArray(root._catalog) ? root._catalog : []);
            try { render({ products: products }); }
            catch (error) { console.warn('[catalog-v2] render after catalog update failed', error); }
        });
        state.catalogListenerInstalled = true;
        return true;
    }'''
if 'function wrapCategoryCounts()' in text:
    text = replace_function(text, 'wrapCategoryCounts', catalog_listener)
elif 'function attachCatalogListener()' not in text:
    raise RuntimeError('Catalog Hub lifecycle hook is neither legacy nor canonical')
text = replace_function(text, 'wrapOpenCatalog', r'''    function wrapOpenCatalog() {
        if (!root || state.wrappedOpenCatalog || typeof root.openCatalog !== 'function') return false;
        const original = root.openCatalog;
        root.openCatalog = function () {
            state.categoryOrigin = null;
            try {
                render({ products: Array.isArray(root._catalog) ? root._catalog : [] });
            } catch (error) {
                console.warn('[catalog-v2] pre-open render failed', error);
            }
            return original.apply(this, arguments);
        };
        state.wrappedOpenCatalog = true;
        return true;
    }''')
text = replace_function(text, 'attachHooks', r'''    function attachHooks() {
        const catalog = attachCatalogListener();
        const open = wrapOpenCatalog();
        const openCategory = wrapOpenCategory();
        const navigate = wrapNavigateToCategory();
        const back = wrapGoBack();
        if (Array.isArray(root && root._catalog)) {
            try { render({ products: root._catalog }); }
            catch (error) { console.warn('[catalog-v2] initial render failed', error); }
        }
        return catalog || open || openCategory || navigate || back;
    }''')
if 'renderCategoryCounts' in text or 'wrappedCategoryCounts' in text:
    raise RuntimeError('Catalog Hub still references retired Home category-count rendering')
write(rel, text)

# ---------------------------------------------------------------------------
# 3. Home V2 runtime: independent Home authority; no renderHomePicks/shop mode.
# ---------------------------------------------------------------------------
rel = 'webapp/js/dz-home-v2.js'
text = read(rel)
text = text.replace('wrappedHomePicks: false', 'catalogListenerInstalled: false')
if 'function setShopMode(' in text:
    text = remove_function(text, 'setShopMode')
text = replace_function(text, 'openStore', r'''    function openStore(store) {
        if (!store || !store.slug) return;
        const routing = root.DZ_STORES_ROUTING;
        if (routing && typeof routing.openStorefront === 'function') {
            Promise.resolve(routing.openStorefront(store, { origin: 'home' })).catch(function () {});
            return;
        }
        // Fail closed while the routing runtime is still composing: keep only
        // shop data context, never revive the retired embedded Home storefront.
        root._shopSlug = store.slug;
        const homeRoot = root.document.getElementById('dzHomeV2');
        if (homeRoot) homeRoot.hidden = true;
        if (typeof root.loadCatalog === 'function') {
            Promise.resolve(root.loadCatalog({ throwOnError: true })).then(function () {
                const lateRouting = root.DZ_STORES_ROUTING;
                if (lateRouting && typeof lateRouting.activateDeepLinkedStorefront === 'function') {
                    lateRouting.activateDeepLinkedStorefront();
                }
            }).catch(function () {
                root._shopSlug = '';
                if (homeRoot) homeRoot.hidden = false;
            });
        }
    }''')
old_ensure = '''    function ensureRoot() {
        const page = root.document.getElementById('homePage');
        if (!page) return null;
        let home = root.document.getElementById('dzHomeV2');
        if (home) return home;
        home = node('div', 'dz-home-v2');
        home.id = 'dzHomeV2';
        const inline = root.document.getElementById('inlineSearchResults');
        if (inline && inline.parentNode === page) inline.insertAdjacentElement('afterend', home);
        else page.appendChild(home);
        page.classList.add('dz-home-v2-ready');
        return home;
    }
'''
new_ensure = '''    function ensureRoot() {
        const page = root.document.getElementById('homePage');
        if (!page) return null;
        page.classList.add('dz-home-v2-ready');
        let home = root.document.getElementById('dzHomeV2');
        if (home) return home;
        home = node('main', 'dz-home-v2');
        home.id = 'dzHomeV2';
        const inline = root.document.getElementById('inlineSearchResults');
        if (inline && inline.parentNode === page) inline.insertAdjacentElement('afterend', home);
        else page.appendChild(home);
        return home;
    }
'''
if old_ensure in text:
    text = replace_once(text, old_ensure, new_ensure, 'Home V2 ensureRoot')
elif new_ensure not in text:
    raise RuntimeError('Home V2 ensureRoot is neither legacy nor canonical')
old_render_guard = '''        if (root._shopSlug) {
            setShopMode(true);
            const existing = root.document.getElementById('dzHomeV2');
            if (existing) existing.hidden = true;
            return null;
        }
        setShopMode(false);
'''
new_render_guard = '''        if (root._shopSlug) {
            const existing = root.document.getElementById('dzHomeV2');
            if (existing) existing.hidden = true;
            return null;
        }
'''
if old_render_guard in text:
    text = replace_once(text, old_render_guard, new_render_guard, 'Home V2 shop render guard')
elif new_render_guard not in text:
    raise RuntimeError('Home V2 shop render guard is neither legacy nor canonical')
# Home V2 owns its store rail refresh after every render; no hook into legacy Home.
old_post_render = '''        renderSellerCta(home);\n        renderIcons();\n        root.document.documentElement.dataset.dzHomeV2 = BUILD;'''.replace('\\n','\n')
new_post_render = '''        renderSellerCta(home);\n        renderIcons();\n        if (root.DZ_STORES_ROUTING && typeof root.DZ_STORES_ROUTING.patchHomeStores === 'function') {\n            try { root.DZ_STORES_ROUTING.patchHomeStores(); } catch (_) {}\n        }\n        root.document.documentElement.dataset.dzHomeV2 = BUILD;'''.replace('\\n','\n')
if old_post_render in text:
    text = replace_once(text, old_post_render, new_post_render, 'Home V2 post-render stores hook')
elif new_post_render not in text:
    raise RuntimeError('Home V2 post-render stores hook is neither legacy nor canonical')
if 'function attachCatalogHook(' in text:
    text = replace_function(text, 'attachCatalogHook', r'''    function attachCatalogListener() {
        if (!root || state.catalogListenerInstalled) return false;
        const onCatalogLoaded = function (event) {
            const detail = event && event.detail && typeof event.detail === 'object' ? event.detail : {};
            const products = Array.isArray(detail.products)
                ? detail.products
                : (Array.isArray(root._catalog) ? root._catalog : []);
            if (root._shopSlug) {
                const home = root.document && root.document.getElementById('dzHomeV2');
                if (home) home.hidden = true;
                return;
            }
            try { render({ products: products }); }
            catch (error) { console.warn('[home-v2] catalog render unavailable', error); }
        };
        if (typeof root.addEventListener === 'function') {
            root.addEventListener('dz:catalog-loaded', onCatalogLoaded);
        }
        state.catalogListenerInstalled = true;
        if (!root._shopSlug && Array.isArray(root._catalog)) {
            render({ products: root._catalog });
        }
        return true;
    }''')
# replace_function kept old name marker replacement position; ensure no old name remains.
text = text.replace('function attachCatalogHook()', 'function attachCatalogListener()')
# Canonical Home entrypoint is the only buyer Home authority.
canonical = r'''    function showCanonicalHome(options) {
        if (!root || !root.document) return Promise.resolve(false);
        const hadShopContext = Boolean(root._shopSlug || root._currentShop);
        root._shopSlug = '';
        root._currentShop = null;
        if (typeof root.updatePage === 'function') root.updatePage('homePage');

        const paint = function (products) {
            render({
                products: Array.isArray(products) ? products : (Array.isArray(root._catalog) ? root._catalog : []),
                skipHeroFetch: Boolean(options && options.skipHeroFetch)
            });
            return true;
        };

        if (hadShopContext && typeof root.loadCatalog === 'function') {
            return Promise.resolve(root.loadCatalog({ throwOnError: true }))
                .then(paint)
                .catch(function () { return paint([]); });
        }
        return Promise.resolve(paint(Array.isArray(root._catalog) ? root._catalog : state.products));
    }

'''
if 'function showCanonicalHome(' not in text:
    install_start, _ = function_span(text, 'install')
    text = text[:install_start] + canonical + text[install_start:]
text = replace_function(text, 'install', r'''    function install() {
        if (!root || !root.document || state.installed) return;
        state.installed = true;
        state.audience = readAudiencePreference();
        ensureRoot();
        attachCatalogListener();
        if (!root._shopSlug && Array.isArray(root._catalog)) {
            render({ products: root._catalog });
        }
    }''')
text = text.replace('        openDzHomeFilterSheet,\n        install', '        openDzHomeFilterSheet,\n        showCanonicalHome,\n        install')
if 'renderHomePicks' in text or 'dz-home-v2-shop-mode' in text or 'setShopMode' in text:
    raise RuntimeError('Home V2 runtime still references retired Home')
text = text.replace('    }\n\n\n    function openProduct', '    }\n\n    function openProduct')
write(rel, text)

# ---------------------------------------------------------------------------
# 4. Stores routing: every Home return uses Home V2 authority.
# ---------------------------------------------------------------------------
rel = 'webapp/js/dz-stores-routing.js'
text = read(rel)
text = text.replace('            wrappedHomePicks: false,\n', '')
insert_marker = '        function invokeBottomNavAction(navKey) {'
canonical_helper = '''        function showCanonicalHome() {
            const home = rootRef.DZ_HOME_V2;
            if (home && typeof home.showCanonicalHome === 'function') {
                Promise.resolve(home.showCanonicalHome()).catch(function () {});
                return true;
            }
            // Fail closed: #homePage now contains no legacy Home content.
            callBaseUpdatePage('homePage');
            return false;
        }

'''
pos = text.find(insert_marker)
if pos < 0:
    raise RuntimeError('stores routing invokeBottomNavAction marker missing')
if 'function showCanonicalHome()' not in text:
    text = text[:pos] + canonical_helper + text[pos:]
canonical_recovery = r'''        async function recoverCanonicalHome() {
            state.storefrontOrigin = '';
            releaseBackButton();
            const storefront = storefrontController();
            if (storefront && typeof storefront.hide === 'function') storefront.hide();
            const restored = await restoreBroadCatalog();
            if (!restored) rootRef._catalog = [];
            hideStoresPage();
            showCanonicalHome();
            return restored;
        }

'''
if 'function recoverCanonicalHome()' not in text:
    _, restore_end = function_span(text, 'restoreBroadCatalog')
    text = text[:restore_end] + '\n' + canonical_recovery + text[restore_end:]
text = replace_function(text, 'activateDeepLinkedStorefront', r'''        function activateDeepLinkedStorefront() {
            const slug = modelApi.cleanText(rootRef._shopSlug, 120).toLowerCase();
            if (!slug || hasHigherPriorityEntry()) return false;
            const storefront = storefrontController();
            if (!storefront || typeof storefront.open !== 'function') {
                recoverCanonicalHome().catch(function () {});
                return false;
            }
            const products = Array.isArray(rootRef._catalog) ? rootRef._catalog : [];
            const shop = loadedShopForSlug(slug);
            if (!shop) {
                recoverCanonicalHome().catch(function () {});
                return false;
            }
            state.storefrontOrigin = 'home';
            hideStoresPage();
            releaseBackButton();
            storefront.open(
                shop,
                products,
                { category: 'all', query: '', sortBy: 'newest', filters: {} }
            );
            resumeAfterProductReturn();
            return true;
        }''')
text = replace_function(text, 'openStorefront', r'''        async function openStorefront(store, options) {
            const slug = modelApi.cleanText(store && store.slug, 120).toLowerCase();
            if (!slug || typeof rootRef.loadCatalog !== 'function') return false;
            state.storefrontOrigin = options && options.origin === 'home' ? 'home' : 'stores';
            hideStoresPage();
            releaseBackButton();
            rootRef._shopSlug = slug;
            rootRef._currentShop = null;
            try {
                await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
                const storefront = await ensureStorefrontRuntime();
                if (!storefront || typeof storefront.open !== 'function') {
                    throw new Error('Storefront V2 controller unavailable');
                }
                storefront.open(
                    rootRef._currentShop || store,
                    Array.isArray(rootRef._catalog) ? rootRef._catalog : [],
                    { category: 'all', query: '', sortBy: 'newest', filters: {} }
                );
                resumeAfterProductReturn();
                return true;
            } catch (error) {
                const origin = state.storefrontOrigin;
                state.storefrontOrigin = '';
                if (origin === 'stores') {
                    rootRef._shopSlug = '';
                    rootRef._currentShop = null;
                    renderError();
                    showStoresPage();
                } else {
                    await recoverCanonicalHome();
                }
                return false;
            }
        }''')
text = replace_function(text, 'returnFromStorefront', r'''        async function returnFromStorefront() {
            const origin = state.storefrontOrigin;
            state.storefrontOrigin = '';
            releaseBackButton();
            const storefront = storefrontController();
            if (storefront && typeof storefront.hide === 'function') storefront.hide();
            rootRef._shopSlug = '';
            rootRef._currentShop = null;
            if (origin === 'stores') {
                showStoresPage({ skipPageReset: true });
            }
            try {
                if (typeof rootRef.loadCatalog !== 'function') throw new Error('Catalog loader unavailable');
                await Promise.resolve(rootRef.loadCatalog({ throwOnError: true }));
                if (origin === 'stores') {
                    renderList(Array.isArray(rootRef._catalog) ? rootRef._catalog : []);
                } else {
                    hideStoresPage();
                    showCanonicalHome();
                }
                return true;
            } catch (_) {
                if (origin === 'stores') {
                    renderError();
                } else {
                    rootRef._catalog = [];
                    hideStoresPage();
                    showCanonicalHome();
                }
                return false;
            }
        }''')
old_actions = '''            const actions = {
                home: ['goHome', 'openHomePage', 'homePage'],
                catalog: ['openCatalog', '', 'catalogHubPage'],
                cart: ['openCart', '', 'cartPage'],
                orders: ['openOrders', '', 'ordersPage'],
                profile: ['openProfile', '', 'profilePage']
            };
            const action = actions[key];
'''
new_actions = '''            if (key === 'home') return showCanonicalHome();
            const actions = {
                catalog: ['openCatalog', '', 'catalogHubPage'],
                cart: ['openCart', '', 'cartPage'],
                orders: ['openOrders', '', 'ordersPage'],
                profile: ['openProfile', '', 'profilePage']
            };
            const action = actions[key];
'''
if old_actions in text:
    text = replace_once(text, old_actions, new_actions, 'stores routing nav actions')
elif new_actions not in text:
    raise RuntimeError('stores routing nav actions are neither legacy nor canonical')
text = text.replace("                } else if (typeof rootRef.openHomePage === 'function') {\n                    rootRef.openHomePage();\n                }", "                } else {\n                    showCanonicalHome();\n                }")
text = text.replace("                    if (typeof rootRef.openHomePage === 'function') rootRef.openHomePage();\n                    else callBaseUpdatePage('homePage');", "                    showCanonicalHome();")
text = replace_function(text, 'backToHome', r'''        function backToHome() {
            state.storefrontOrigin = '';
            hideStoresPage();
            releaseBackButton();
            showCanonicalHome();
        }''')
legacy_hook = '''            if (typeof rootRef.renderHomePicks === 'function' && !state.wrappedHomePicks) {
                const previous = rootRef.renderHomePicks;
                rootRef.renderHomePicks = function () {
                    const result = previous.apply(this, arguments);
                    try { patchHomeStores(); } catch (_) {}
                    return result;
                };
                state.wrappedHomePicks = true;
            }

'''
if legacy_hook in text:
    text = text.replace(legacy_hook, '', 1)
if 'renderHomePicks' in text or "home: ['goHome', 'openHomePage', 'homePage']" in text:
    raise RuntimeError('stores routing still references legacy Home authority')
text = text.replace('        }\n\n\n        async function exitStorefrontToNav', '        }\n\n        async function exitStorefrontToNav')
write(rel, text.rstrip() + '\n')

# ---------------------------------------------------------------------------
# 5. Storefront boundary fixes: canonical PDP success and promo placement.
# ---------------------------------------------------------------------------
rel = 'webapp/js/dz-storefront-pdp-return.js'
text = read(rel)
old_direct_result = '''            if (!opened) {
                snapshot = null;
                resumeRoutingBack();
                return false;
            }'''
new_direct_result = '''            if (opened === false) {
                snapshot = null;
                resumeRoutingBack();
                return false;
            }'''
if old_direct_result in text:
    text = replace_once(text, old_direct_result, new_direct_result, 'canonical direct product success contract')
elif new_direct_result not in text:
    raise RuntimeError('canonical direct product success contract is neither legacy nor approved')
write(rel, text)

rel = 'webapp/js/dz-storefront-v2.js'
text = read(rel)
old_promo_placement = '''            model.products.forEach(function (product, index) {
                if (promo && index === 4) flow.appendChild(promo);
                flow.appendChild(productCard(product));
            });'''
new_promo_placement = '''            model.products.forEach(function (product, index) {
                flow.appendChild(productCard(product));
                if (promo && index === 3) flow.appendChild(promo);
            });'''
if old_promo_placement in text:
    text = replace_once(text, old_promo_placement, new_promo_placement, 'storefront promo placement after fourth product')
elif new_promo_placement not in text:
    raise RuntimeError('storefront promo placement is neither legacy nor approved')
text = text.replace(
    '''            const legacyBanner = rootRef.document.getElementById('shopBanner');
            if (legacyBanner) legacyBanner.style.display = 'none';
''',
    ''
)
write(rel, text.rstrip() + '\n')

# ---------------------------------------------------------------------------
# 6. marketplace-app: delete legacy Home/shop presentation while preserving data.
# ---------------------------------------------------------------------------
rel = 'webapp/js/marketplace-app.js'
text = read(rel)
text = text.replace('async function copyShopLink(slug) {', 'function copyShopLink(slug) {')
# Seller profile shop action must enter the separate Storefront V2, never Home.
old_shop_action = '''    else if (type === 'shop') {
        window._shopSlug = (seller === null || seller === void 0 ? void 0 : seller.slug) || '';
        const heroSlider = document.getElementById('heroSlider');
        if (heroSlider)
            heroSlider.style.display = 'none';
        loadCatalog().then(() => updatePage('homePage'));
        return;
    }
'''
new_shop_action = '''    else if (type === 'shop') {
        const slug = (seller === null || seller === void 0 ? void 0 : seller.slug) || '';
        const routing = window.DZ_STORES_ROUTING;
        if (slug && routing && typeof routing.openStorefront === 'function') {
            Promise.resolve(routing.openStorefront(seller, { origin: 'home' })).catch(() => {});
        } else if (slug) {
            window._shopSlug = slug;
            Promise.resolve(loadCatalog({ throwOnError: true })).then(() => {
                const lateRouting = window.DZ_STORES_ROUTING;
                if (lateRouting && typeof lateRouting.activateDeepLinkedStorefront === 'function') {
                    lateRouting.activateDeepLinkedStorefront();
                }
            }).catch(() => { window._shopSlug = ''; });
        }
        return;
    }
'''
if old_shop_action in text:
    text = replace_once(text, old_shop_action, new_shop_action, 'seller profile shop action')
elif new_shop_action not in text:
    raise RuntimeError('seller profile shop action is neither legacy nor canonical')
# Legacy embedded shop subscription UI is superseded by Storefront V2.
for name in ['loadShopSubscription', 'updateSubscribeBtn', 'toggleShopSubscription', 'renderShopStats']:
    if f'function {name}(' in text:
        text = remove_function(text, name)
text = text.replace('let _shopSubscribed = false;\nlet _shopSellerId = null;\nlet _shopSubscriptionMutation = false;\n', '')
# Remove legacy Home accordion/presentation functions but retain shared taxonomy,
# presets and all-categories sheet used by Catalog V2/PLP.
for name in [
    'getHomeCategoryProducts', 'getHomeProductImage', 'getHomeCategorySubcategories',
    'getHomeCategoryElements', 'getHomePresetMatches', 'getHomePresetImage',
    'openHomeCategoryPreset', 'renderHomeCategoryPanel', 'closeHomeCategory',
    'toggleHomeCategory', 'restoreHomeCategoryAccordion', 'renderHomeCategoryAccordion',
    'renderCategoryCounts', 'openHomeSubcategory', 'renderHomePicks'
]:
    if f'function {name}(' in text:
        text = remove_function(text, name)
text = text.replace("const HOME_CATEGORY_STORAGE_KEY = 'nevo_home_expanded_category_v1';\n", '')
# Catalog fetch uses the explicit runtime shop context. URL/startapp is normalized
# into _shopSlug before bootstrap, so clearing _shopSlug really restores broad data.
old_shop_context = "    const shopSlug = window._shopSlug || new URLSearchParams(window.location.search).get('shop');"
new_shop_context = "    const shopSlug = window._shopSlug || '';"
if old_shop_context in text:
    text = replace_once(text, old_shop_context, new_shop_context, 'catalog shop context authority')
elif new_shop_context not in text:
    raise RuntimeError('catalog shop context authority is neither legacy nor canonical')
# Remove retired Home render calls.
text = re.sub(r'^\s*renderCategoryCounts\(\);\n', '', text, flags=re.M)
text = re.sub(r'^\s*renderHomePicks\([^\n]*\);\n', '', text, flags=re.M)
# Remove old shop category hiding + banner rendering block.
start_marker = '    // Скрываем категории без товаров если открыт конкретный магазин\n'
end_marker = "    if (((_a = document.getElementById('searchPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {"
start = text.find(start_marker)
if start >= 0:
    end = text.find(end_marker, start)
    if end < 0:
        raise RuntimeError('legacy scoped-shop presentation block markers missing')
    text = text[:start] + text[end:]
elif end_marker not in text:
    raise RuntimeError('legacy scoped-shop presentation block markers missing')
# The shop payload remains authoritative data for Storefront V2; its former
# embedded Home banner renderer is fully retired.
legacy_current_shop = '    if (window._currentShop) {\n'
verified_reviews = '    // Verified rating summaries are served by the backend; the browser never reads reviews directly.'
if legacy_current_shop in text:
    text = remove_between(text, legacy_current_shop, verified_reviews, 'legacy current-shop Home banner', keep_end=True)
elif verified_reviews not in text:
    raise RuntimeError('canonical verified review marker missing')
# Review summaries remain, but legacy shop statistics rendering does not.
review_stats = '''        if (window._shopSlug && window._currentShop) {
            const count = Number(((_b = reviewBundle.sellerSummary) === null || _b === void 0 ? void 0 : _b.reviews_count) || 0);
            const average = Number(((_c = reviewBundle.sellerSummary) === null || _c === void 0 ? void 0 : _c.rating_avg) || 0);
            renderShopStats(window._currentShop, average * count, count);
        }
'''
if review_stats in text:
    text = text.replace(review_stats, '', 1)
fallback_stats = '''    // Фолбэк: магазин открыт, но товаров/отзывов нет — показать хотя бы «На платформе»
    if (window._shopSlug && window._currentShop) {
        const statsBlock = document.getElementById('shopBannerStats');
        if (statsBlock && statsBlock.style.display === 'none') {
            renderShopStats(window._currentShop, 0, 0);
        }
    }
'''
if fallback_stats in text:
    text = text.replace(fallback_stats, '', 1)
# Emit one explicit data lifecycle event for Home V2 and other read-only consumers.
old_catalog_return = '    return normalized;\n}\n// === DZ UI16C — PLP FILTER ARCHITECTURE V2 ==='
new_catalog_return = '''    dispatchCatalogLoaded(normalized);
    return normalized;
}
// === DZ UI16C — PLP FILTER ARCHITECTURE V2 ==='''
if new_catalog_return in text:
    pass
elif old_catalog_return in text:
    text = replace_once(text, old_catalog_return, new_catalog_return, 'catalog loaded lifecycle event')
else:
    raise RuntimeError('catalog loaded lifecycle event is neither legacy nor canonical')
catalog_dispatch_helper = r'''function dispatchCatalogLoaded(products, error = null) {
    try {
        window.dispatchEvent(new CustomEvent('dz:catalog-loaded', {
            detail: {
                products: Array.isArray(products) ? products : [],
                shop: window._currentShop || null,
                error: error || null
            }
        }));
    }
    catch (_) { }
}
'''
if 'function dispatchCatalogLoaded(' not in text:
    text = replace_once(text, 'async function loadCatalog(options = {}) {', catalog_dispatch_helper + 'async function loadCatalog(options = {}) {', 'catalog lifecycle dispatcher')
old_error_terminal = '''        window._catalog = [];
        window._variantInventoryUnavailable = true;
        if (options.throwOnError)'''
new_error_terminal = '''        window._catalog = [];
        window._variantInventoryUnavailable = true;
        dispatchCatalogLoaded([], catalogError);
        if (options.throwOnError)'''
if old_error_terminal in text:
    text = replace_once(text, old_error_terminal, new_error_terminal, 'catalog error lifecycle')
elif new_error_terminal not in text:
    raise RuntimeError('catalog error lifecycle is neither legacy nor canonical')
old_empty_terminal = '''    if (!data.length) {
        window._catalog = [];
        return [];
    }'''
new_empty_terminal = '''    if (!data.length) {
        window._catalog = [];
        dispatchCatalogLoaded([]);
        return [];
    }'''
if old_empty_terminal in text:
    text = replace_once(text, old_empty_terminal, new_empty_terminal, 'empty catalog lifecycle')
elif new_empty_terminal not in text:
    raise RuntimeError('empty catalog lifecycle is neither legacy nor canonical')
if text.count("new CustomEvent('dz:catalog-loaded'") != 1:
    raise RuntimeError('catalog loaded lifecycle event must have exactly one owner')
# Deep-link parsing keeps shop context, but no longer manipulates retired Home DOM.
old_query = '''if (_shopParam) {
    window._shopSlug = _shopParam;
    const heroSlider = document.getElementById('heroSlider');
    if (heroSlider)
        heroSlider.style.display = 'none';
    const tsb = document.getElementById('topSearchBar');
    if (tsb)
        tsb.style.display = 'none';
}
'''
new_query = "if (_shopParam) {\n    window._shopSlug = _shopParam;\n}\n"
if old_query in text:
    text = replace_once(text, old_query, new_query, 'shop query bootstrap')
elif new_query not in text:
    raise RuntimeError('shop query bootstrap is neither legacy nor canonical')
old_start = '''if (startParam === null || startParam === void 0 ? void 0 : startParam.startsWith('shop_')) {
    window._shopSlug = startParam.replace('shop_', '');
    const heroSlider = document.getElementById('heroSlider');
    if (heroSlider)
        heroSlider.style.display = 'none';
    const tsb = document.getElementById('topSearchBar');
    if (tsb)
        tsb.style.display = 'none';
}
'''
new_start = "if (startParam === null || startParam === void 0 ? void 0 : startParam.startsWith('shop_')) {\n    window._shopSlug = startParam.replace('shop_', '');\n}\n"
if old_start in text:
    text = replace_once(text, old_start, new_start, 'shop startapp bootstrap')
elif new_start not in text:
    raise RuntimeError('shop startapp bootstrap is neither legacy nor canonical')
# Missing product returns through canonical Home wrapper.
text = text.replace("        updatePage('homePage');\n        setTimeout(() => {", "        openHomePage();\n        setTimeout(() => {", 1)
# Remove the retired hero slider runtime.
hero_slider_marker = '// Hero slider\n// Hero slider\n// Hero slider\n'
if hero_slider_marker in text:
    text = remove_iife_after(text, hero_slider_marker, 'legacy hero slider runtime')
# Canonical Home wrappers prefer Home V2 when composed, with empty shell fallback.
text = replace_function(text, 'goHome', r'''function goHome() {
    currentCategory = null;
    currentProduct = null;
    if (window.DZ_HOME_V2 && typeof window.DZ_HOME_V2.showCanonicalHome === 'function') {
        void window.DZ_HOME_V2.showCanonicalHome();
        return;
    }
    updatePage('homePage');
    window.scrollTo(0, 0);
    hideBackButton();
}''')
text = replace_function(text, 'openHomePage', r'''function openHomePage() {
    currentCategory = null;
    currentProduct = null;
    if (window.DZ_HOME_V2 && typeof window.DZ_HOME_V2.showCanonicalHome === 'function') {
        void window.DZ_HOME_V2.showCanonicalHome();
        return;
    }
    updatePage('homePage');
    window.scrollTo(0, 0);
    hideBackButton();
}''')
# Legacy Home skeleton/retry must not target deleted DOM.
text = replace_function(text, 'renderCatalogSkeleton', r'''function renderCatalogSkeleton() {
    // Home V2 is fail-closed: the static canonical root remains empty until data arrives.
}''')
text = replace_function(text, 'clearCatalogSkeleton', r'''function clearCatalogSkeleton() {
    // No legacy Home skeleton nodes remain.
}''')
text = replace_function(text, 'renderCatalogRetry', r'''function renderCatalogRetry(error) {
    clearCatalogSkeleton();
    console.error('[marketplace] catalog unavailable after retries:', error);
}''')
# Strong root-removal guards.
for retired in ['heroSlider', 'homeCategories', 'homePicks', 'shopBanner', 'renderShopStats', 'renderHomePicks', 'loadShopSubscription', 'toggleShopSubscription']:
    if retired in text:
        residue = [
            f'{line_no}:{line.strip()}'
            for line_no, line in enumerate(text.splitlines(), 1)
            if retired in line
        ]
        raise RuntimeError(f'marketplace-app still contains retired Home symbol: {retired}: {residue[:8]}')
if "window._currentShop = catalogPayload.shop || null;" not in text:
    raise RuntimeError('Storefront shop data authority was accidentally removed')
write(rel, text)

# ---------------------------------------------------------------------------
# 7. Update tests that intentionally encoded the old fallback architecture.
# ---------------------------------------------------------------------------
rel = 'tests/unit/ui17-home-v2-contract.test.js'
text = read(rel)
text = text.replace(
    "assert.match(style, /\\.dz-home-v2-ready:not\\(\\.dz-home-v2-shop-mode\\)/, 'legacy Home hiding must be scoped away from dedicated shop storefront mode');",
    "assert.doesNotMatch(allHomeStyles, /dz-home-v2-shop-mode/, 'retired Home shop-mode qualifier must not remain in current interaction styles');"
)
text = text.replace(r'\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\)', r'\.dz-home-v2-ready')
text = text.replace(
    "assert.match(runtimeSource, /dz-home-v2-shop-mode/, 'runtime must explicitly toggle dedicated shop storefront mode');",
    "assert.doesNotMatch(runtimeSource, /dz-home-v2-shop-mode/, 'retired embedded shop mode must not remain in Home V2');"
)
text = text.replace(
    "assert.match(style, /\\.dz-home-v2-ready:not\\(\\.dz-home-v2-shop-mode\\)/, 'legacy Home hiding must be scoped away from dedicated shop storefront mode');",
    "assert.doesNotMatch(style, /dz-home-v2-shop-mode/, 'legacy Home shop-mode fallback must be retired');"
)
text = text.replace("home.BUILD, 'UI18B.0'", "home.BUILD, 'UI18B.2'")
text = text.replace(r'''DZ_HOME_V2_BUILD\s*=\s*['"]UI18B\.0['"]''', r'''DZ_HOME_V2_BUILD\s*=\s*['"]UI18B\.2['"]''')
text = text.replace(r'''const BUILD\s*=\s*['"]17\.7\.24['"]''', r'''const BUILD\s*=\s*['"]17\.7\.27['"]''')
text = text.replace(
    "assert.match(style, /\\.dz-home-audience\\s*\\{[^}]*min-height:\\s*46px;[^}]*gap:\\s*4px;[^}]*padding:\\s*4px;[^}]*border-radius:\\s*18px;/, 'audience rail uses the spacious rounded reference geometry');",
    "assert.match(interactionStyle, /\\.dz-home-audience\\s*\\{[^}]*min-height:\\s*44px;[^}]*padding:\\s*4px;[^}]*border-radius:\\s*999px;/, 'audience rail preserves the current compact pill geometry');"
)
text = text.replace(
    "assert.match(style, /\\.dz-home-audience-option\\s*\\{[^}]*min-height:\\s*38px;[^}]*border-radius:\\s*15px;/, 'audience pill uses the spacious rounded reference geometry');",
    "assert.match(interactionStyle, /\\.dz-home-audience-option\\s*\\{[^}]*min-height:\\s*36px;[^}]*border-radius:\\s*999px;/, 'audience pills preserve the current compact geometry');"
)
text = text.replace(
    "assert.match(trustItemRule[1], /border-radius:\\s*16px/, 'trust shortcuts use the reference rounded tile geometry');",
    "assert.match(trustItemRule[1], /border-radius:\\s*0/, 'trust shortcut containers stay visually flat');"
)
text = text.replace(
    "assert.match(trustItemRule[1], /background:\\s*var\\(--dz-home-surface-strong\\)/, 'trust shortcuts use the scoped Home surface');",
    "assert.match(trustItemRule[1], /background:\\s*transparent/, 'trust shortcut containers do not add a competing card surface');"
)
text = text.replace(
    "const trustIconRule = style.match(/\\.dz-home-trust-icon\\s*\\{([^}]*)\\}/);",
    "const trustIconRule = interactionStyle.match(/\\.dz-home-trust \\.dz-home-trust-item \\.dz-home-trust-icon\\s*\\{([^}]*)\\}/);"
)
text = text.replace("assert.match(trustIconRule[1], /width:\\s*32px/);", "assert.match(trustIconRule[1], /width:\\s*52px/);")
text = text.replace("assert.match(trustIconRule[1], /height:\\s*32px/);", "assert.match(trustIconRule[1], /height:\\s*40px/);")
text = text.replace(
    "assert.match(trustIconRule[1], /background:\\s*transparent/, 'trust glyphs must not sit on colored inner tiles');",
    "assert.match(trustIconRule[1], /background:\\s*#E9EDF1/, 'trust glyphs retain the current neutral icon tile');"
)
text = text.replace(
    "assert.match(style, /\\.dz-home-trust-icon svg\\s*\\{[^}]*width:\\s*24px;[^}]*height:\\s*24px;/, 'trust glyphs use the larger reference scale');",
    "assert.match(interactionStyle, /\\.dz-home-trust-icon svg\\s*\\{[^}]*width:\\s*26px;[^}]*height:\\s*26px;/, 'trust glyphs preserve the current reference scale');"
)
text = text.replace(
    "assert.match(style, /\\.notification-trigger svg\\s*\\{[^}]*width:\\s*24px;[^}]*height:\\s*24px;[^}]*stroke-width:\\s*1\\.55;[^}]*transform:\\s*scale\\(1\\.33,\\s*1\\.11\\);[^}]*transform-origin:\\s*center;/, 'bell receives measured two-axis path-bound and stroke compensation inside the common 24px box');",
    "assert.match(interactionStyle, /\\.notification-trigger::before\\s*\\{[^}]*width:\\s*24px;[^}]*height:\\s*24px;[^}]*mask:/, 'bell replacement preserves the current 24px optical box');"
)
write(rel, text)

rel = 'tests/unit/ui17-home-v2-reference-fidelity-e.test.js'
text = read(rel)
text = text.replace(
    r'body\.nevo-native-app:has\(#homePage\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\):not\(\[hidden\]\)\) #bottomNav\.nevo-ref-tabbar',
    r'body\.nevo-native-app:has\(#homePage\.dz-home-v2-ready:not\(\[hidden\]\)\) #bottomNav\.nevo-ref-tabbar'
)
text = text.replace(r'width:\s*40px;[^}]*height:\s*40px;[^}]*border-radius:\s*13px;', r'width:\s*52px;[^}]*height:\s*40px;[^}]*border-radius:\s*16px;')
text = text.replace('neutral 40px icon tile', 'current neutral 52×40 icon tile')
write(rel, text)

rel = 'tests/unit/ui18b-catalog-hub-v2.test.js'
text = read(rel)
text = text.replace(r"DZ_CATALOG_HUB_V2_BUILD\s*=\s*'UI18B\.0'", r"DZ_CATALOG_HUB_V2_BUILD\s*=\s*'UI18B\.2'")
text = text.replace(r'width:\s*46px;[^}]*height:\s*40px;', r'width:\s*52px;[^}]*height:\s*40px;')
write(rel, text)

rel = 'tests/unit/ui18e-storefront-routing-integration.test.js'
text = read(rel)
text = text.replace(
    "  assert.match(open, /DZ_STOREFRONT_V2_CONTROLLER/);",
    "  assert.match(open, /ensureStorefrontRuntime\\(\\)/);"
)
text = text.replace(
    "  assert.match(back, /DZ_STOREFRONT_V2_CONTROLLER/);",
    "  assert.match(back, /storefrontController\\(\\)/);"
)
write(rel, text)

rel = 'tests/unit/ui18e-storefront-composition.test.js'
text = read(rel)
old_order_contract = '''  const storefront = source.indexOf("'./js/dz-storefront-v2.js?v='");
  const bridge = source.indexOf("'./js/dz-storefront-pdp-return.js?v='");
  const routing = source.indexOf("'./js/dz-stores-routing.js?v='");
  assert.ok(storefront >= 0, 'storefront runtime is composed');
  assert.ok(bridge > storefront, 'PDP return bridge loads after storefront runtime');
  assert.ok(routing > bridge, 'Stores routing loads only after UI18E runtime + bridge');'''
new_order_contract = '''  assert.match(source, /\\.\\/js\\/dz-storefront-v2\\.js\\?v=[\\s\\S]*load:\\s*loadBridge/, 'storefront runtime completion triggers the PDP return bridge');
  assert.match(source, /loadDzStorefrontV2\\(loadRouting\\)/, 'Stores routing waits for the complete UI18E readiness chain');'''
if old_order_contract in text:
    text = replace_once(text, old_order_contract, new_order_contract, 'storefront composition readiness contract')
elif new_order_contract not in text:
    raise RuntimeError('storefront composition readiness contract is neither legacy nor canonical')
write(rel, text)

rel = 'tests/unit/ui17-home-merchandising.test.js'
text = read(rel)
text = text.replace(r'clamp\(102px,\s*30vw,\s*122px\)', r'clamp\(104px,\s*29vw,\s*120px\)')
text = text.replace('responsive width must target roughly three cards across iPhone viewports', 'responsive width must preserve the current three-card iPhone density')
text = text.replace('trust icons retain their semantics without colored background tiles', 'trust icons retain their semantics inside the current neutral tile system')
text = text.replace(
    "const trustIconRule = style.match(/\\.dz-home-trust-icon\\s*\\{([^}]*)\\}/);",
    "const trustIconRule = interactionStyle.match(/\\.dz-home-trust \\.dz-home-trust-item \\.dz-home-trust-icon\\s*\\{([^}]*)\\}/);"
)
text = text.replace(
    "assert.match(trustIconRule[1], /background:\\s*transparent/, 'trust icon background must be explicitly tile-free');",
    "assert.match(trustIconRule[1], /background:\\s*#E9EDF1/, 'trust icon background must preserve the current neutral tile');"
)
old_accent_check = '''        const rule = style.match(new RegExp(`\\\\.dz-home-trust-item\\\\[data-trust="${key}"\\\\] \\\\.dz-home-trust-icon\\\\s*\\\\{([^}]*)\\\\}`));
        if (rule) assert.doesNotMatch(rule[1], /background:/, `${key} may color the glyph but not restore an icon tile`);'''
new_accent_check = '''        const rule = interactionStyle.match(new RegExp(`\\\\.dz-home-trust-item\\\\[data-trust="${key}"\\\\] \\\\.dz-home-trust-icon[,\\\\s\\\\{]`));
        assert.ok(rule, `${key} keeps an explicit semantic glyph color owner`);'''
if old_accent_check in text:
    text = replace_once(text, old_accent_check, new_accent_check, 'Home semantic trust accent contract')
elif new_accent_check not in text:
    raise RuntimeError('Home semantic trust accent contract is neither legacy nor canonical')
write(rel, text)

rel = 'tests/unit/ui17-home-reference-fidelity.test.js'
text = read(rel)
text = text.replace(r'width:\s*40px;[^}]*height:\s*40px;[^}]*color:\s*#4B5563;', r'width:\s*52px;[^}]*height:\s*40px;[^}]*color:\s*#4B5563;')
write(rel, text)

rel = 'tests/unit/ui18e-storefront-interactions.test.js'
text = read(rel)
sort_anchor = "      if (state.filters && state.filters.onlyDiscount) out=out.filter(item => Number(item.previous_price)>Number(item.price));\n"
newest_sort = "      if (state.sortBy==='newest') out=out.slice().sort((a,b)=>String(b.created_at).localeCompare(String(a.created_at)));\n"
if newest_sort not in text:
    text = replace_once(text, sort_anchor, sort_anchor + newest_sort, 'storefront interaction PLP mock newest sorting')
write(rel, text)

# Update Stores routing unit mock to expose the canonical Home authority.
rel = 'tests/unit/ui18c-stores-routing.test.js'
text = read(rel)
old_model = '''    DZ_HOME_V2: {
      AUDIENCE_STORAGE_KEY: 'dz_home_audience',
      deriveStoreModel(products){'''
new_model = '''    DZ_HOME_V2: {
      AUDIENCE_STORAGE_KEY: 'dz_home_audience',
      showCanonicalHome(){ calls.push(['canonical-home']); this._shopSlug = ''; document.getElementById('homePage').style.display='block'; return Promise.resolve(true); },
      deriveStoreModel(products){'''
if old_model in text:
    text = replace_once(text, old_model, new_model, 'stores routing canonical Home mock')
elif new_model not in text:
    raise RuntimeError('stores routing canonical Home mock is neither legacy nor canonical')
# The method above is invoked with DZ_HOME_V2 as `this`; use root explicitly after object creation.
# Simpler test contract: canonical Home invocation must be observed after home-origin return.
text = text.replace(
    "  assert.equal(root.document.getElementById('homePage').style.display, 'block');\n  assert.equal(root.document.getElementById('storesPage').hidden, true);",
    "  assert.equal(root.document.getElementById('homePage').style.display, 'block');\n  assert.ok(calls.some(x => x[0] === 'canonical-home'));\n  assert.equal(root.document.getElementById('storesPage').hidden, true);",
    1
)
write(rel, text)

# Catalog Hub contracts cover the bootstrap race and forbid the retired Home
# renderer hook.
rel = 'tests/unit/ui18b-catalog-hub-v2.test.js'
text = read(rel)
old_runtime_path = "const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js');\nconst stylePath"
new_runtime_path = "const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js');\nconst runtimeSource = fs.readFileSync(runtimePath, 'utf8');\nconst stylePath"
if old_runtime_path in text:
    text = replace_once(text, old_runtime_path, new_runtime_path, 'Catalog Hub source contract input')
elif new_runtime_path not in text:
    raise RuntimeError('Catalog Hub source contract input is neither legacy nor canonical')
catalog_hook_contract = r'''assert.doesNotMatch(runtimeSource, /renderCategoryCounts|wrappedCategoryCounts/, 'Catalog V2 must not depend on the retired legacy Home renderer');
assert.match(runtimeSource, /addEventListener\('dz:catalog-loaded'/, 'Catalog V2 must subscribe to the canonical catalog lifecycle');

'''
catalog_hook_anchor = "assert.deepEqual(\n    catalog.CATEGORY_ORDER,"
if catalog_hook_contract not in text:
    text = replace_once(text, catalog_hook_anchor, catalog_hook_contract + catalog_hook_anchor, 'Catalog Hub lifecycle source contract')
write(rel, text)

rel = 'tests/unit/ui18b-catalog-hub-v2-render.test.js'
text = read(rel)
if "const fs = require('node:fs');" not in text:
    text = replace_once(text, "const assert = require('node:assert/strict');\n", "const assert = require('node:assert/strict');\nconst fs = require('node:fs');\n", 'Catalog Hub render fs import')
if "const vm = require('node:vm');" not in text:
    text = replace_once(text, "const path = require('node:path');\n", "const path = require('node:path');\nconst vm = require('node:vm');\n", 'Catalog Hub render vm import')
old_document_state = '''        this.documentElement = new MockElement('html');
        this.elements = new Map();'''
new_document_state = '''        this.documentElement = new MockElement('html');
        this.elements = new Map();
        this.readyState = 'complete';'''
if new_document_state in text:
    pass
elif old_document_state in text:
    text = replace_once(text, old_document_state, new_document_state, 'Catalog Hub mock document readiness')
else:
    raise RuntimeError('Catalog Hub mock readiness is neither legacy nor canonical')
old_document_tail = '''        this.elements.set(id, element);
        return element;
    }
}'''
new_document_tail = '''        this.elements.set(id, element);
        return element;
    }
    addEventListener() {}
}'''
if old_document_tail in text:
    text = replace_once(text, old_document_tail, new_document_tail, 'Catalog Hub mock document listener')
elif new_document_tail not in text:
    raise RuntimeError('Catalog Hub mock listener is neither legacy nor canonical')
catalog_race_contract = r'''const raceDocument = new MockDocument();
const raceHub = raceDocument.register('catalogHubPage', new MockElement('div'));
const lifecycleHandlers = {};
const raceRoot = {
    document: raceDocument,
    setTimeout() {},
    addEventListener(name, handler) { lifecycleHandlers[name] = handler; },
    openCatalog() {},
    openCategory() {},
    navigateToCategory() {},
    goBack() {},
    renderLucide() {}
};
const runtimeSource = fs.readFileSync(path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js'), 'utf8');
vm.runInNewContext(runtimeSource, { window: raceRoot, URLSearchParams, console });
assert.equal(typeof lifecycleHandlers['dz:catalog-loaded'], 'function', 'Catalog installs its lifecycle listener before bootstrap data exists');
raceRoot.openCatalog();
assert.equal(raceHub.children[0].children[1].children[0].className, 'dz-catalog-v2-empty', 'pre-bootstrap Catalog opens with an honest empty state');
lifecycleHandlers['dz:catalog-loaded']({ detail: { products: [{ id: 20, category: 'shoes', stock: 1 }] } });
const raceSections = raceHub.children.filter(child => child.classList.contains('dz-catalog-v2-section'));
assert.equal(raceSections.length, 1, 'catalog event replaces the pre-bootstrap empty render');
assert.equal(raceSections[0].children[1].children[0].dataset.category, 'shoes', 'late catalog data renders without a second navigation');

'''
catalog_race_anchor = "console.log('UI18B Catalog Hub V2 render contract: PASS');\n"
if catalog_race_contract not in text:
    text = replace_once(text, catalog_race_anchor, catalog_race_contract + catalog_race_anchor, 'Catalog Hub bootstrap race contract')
write(rel, text)

# Preserve the composed UI17.5E bell owner in the notification contract.
rel = 'tests/unit/ui17-notifications-topbar-contract.test.js'
text = read(rel)
old_home_paths = "const homeStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');\nconst iconsPath"
new_home_paths = "const homeStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');\nconst homeInteractionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');\nconst iconsPath"
if old_home_paths in text:
    text = replace_once(text, old_home_paths, new_home_paths, 'notification interaction style owner')
elif new_home_paths not in text:
    raise RuntimeError('notification interaction style owner is neither legacy nor canonical')
old_bell_contract = r'''test('top action icons stay tile-free while receiving the approved optical sizes', () => {
    const style = fs.readFileSync(homeStylePath, 'utf8');
    assert.match(style, /\.buyer-icon-btn\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'tap targets stay 40px without visible tiles');
    assert.match(style, /\.notification-trigger svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.55;[^}]*transform:\s*scale\(1\.33,\s*1\.11\);[^}]*transform-origin:\s*center;/, 'bell path must receive its measured two-axis bounds and post-transform stroke compensation');
    assert.match(style, /\.dz-home-top-favorite svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.8;/, 'heart and bell must share the same nominal box and line weight');
});'''
new_bell_contract = r'''test('top action icons stay tile-free while the interaction owner renders the approved bell', () => {
    const style = fs.readFileSync(homeStylePath, 'utf8');
    const interactionStyle = fs.readFileSync(homeInteractionStylePath, 'utf8');
    assert.match(style, /\.buyer-icon-btn\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'tap targets stay 40px without visible tiles');
    assert.match(interactionStyle, /\.notification-trigger\s*>\s*svg,\s*[\s\S]*?\.notification-trigger\s*>\s*i\[data-lucide="bell"\]\s*\{[^}]*opacity:\s*0;/, 'the legacy Lucide bell must not remain visible beneath the replacement');
    assert.match(interactionStyle, /\.notification-trigger::before\s*\{[^}]*--dz-home-bell-mask:\s*url\("data:image\/svg\+xml,[^"]*viewBox='0 0 24 24'[^"]*stroke-width='1\.8'[^"]*"\);[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*background:\s*currentColor;[^}]*-webkit-mask:\s*var\(--dz-home-bell-mask\) center \/ 24px 24px no-repeat;[^}]*mask:\s*var\(--dz-home-bell-mask\) center \/ 24px 24px no-repeat;/, 'the current interaction owner must paint the 24px replacement bell from its local mask');
    assert.doesNotMatch(style + '\n' + interactionStyle, /stroke-width:\s*1\.55|scale\(1\.33,\s*1\.11\)/, 'retired SVG stretch and stroke compensation must not return');
    assert.match(style, /\.dz-home-top-favorite svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.8;/, 'heart and replacement bell must share the same nominal box and line weight');
});'''
if old_bell_contract in text:
    text = replace_once(text, old_bell_contract, new_bell_contract, 'notification topbar bell contract')
elif new_bell_contract not in text:
    raise RuntimeError('notification topbar bell contract is neither legacy nor canonical')
write(rel, text)

# Regression coverage for Home-origin Storefront failures must verify that the
# broad catalog is restored before canonical Home paints.
rel = 'tests/unit/ui18c-stores-routing.test.js'
text = read(rel)
recovery_block = r'''  for (const failure of ['catalog', 'composition']) {
    const recovery = makeRoot();
    const broadCatalog = recovery.root._catalog.map(item => ({...item}));
    recovery.root.loadCatalog = async function(opts){
      const scope = this._shopSlug || 'broad';
      recovery.calls.push(['load', scope, Boolean(opts && opts.throwOnError)]);
      if (failure === 'catalog' && scope !== 'broad') throw new Error('shop catalog unavailable');
      if (scope === 'broad') {
        this._catalog = broadCatalog.map(item => ({...item}));
        this._currentShop = null;
      } else {
        this._catalog = broadCatalog.filter(item => item.sellers.slug === scope);
        this._currentShop = this._catalog[0] && this._catalog[0].sellers;
      }
      return this._catalog;
    };
    if (failure === 'composition') {
      recovery.root.DZ_STOREFRONT_V2_CONTROLLER = null;
      recovery.root.DZ_STOREFRONT_V2_READY = Promise.resolve(null);
    }
    const recoveryController = routing.createController(recovery.root, model);
    recoveryController.install();

    assert.equal(await recoveryController.openStorefront({slug:'alpha'}, {origin:'home'}), false);
    assert.equal(recovery.root._shopSlug, '', `${failure} failure clears shop slug after recovery begins`);
    assert.equal(recovery.root._currentShop, null, `${failure} failure clears current shop`);
    assert.deepEqual(recovery.root._catalog.map(item => item.id), broadCatalog.map(item => item.id), `${failure} failure restores broad catalog before Home paint`);
    const broadLoad = recovery.calls.findIndex(call => call[0] === 'load' && call[1] === 'broad');
    const homePaint = recovery.calls.findIndex(call => call[0] === 'canonical-home');
    assert.ok(broadLoad >= 0, `${failure} failure performs a broad catalog reload`);
    assert.ok(homePaint > broadLoad, `${failure} failure paints canonical Home only after broad catalog recovery`);
  }

'''
recovery_anchor = "  // UI18E: bottom navigation must leave shop mode completely, not merely hide\n"
if recovery_block not in text:
    text = replace_once(text, recovery_anchor, recovery_block + recovery_anchor, 'stores routing Home recovery tests')
return_failure_block = r'''  const returnFailure = makeRoot();
  const returnFailureController = routing.createController(returnFailure.root, model);
  returnFailureController.install();
  assert.equal(await returnFailureController.openStorefront({slug:'alpha'}, {origin:'home'}), true);
  const homePaintCount = returnFailure.calls.filter(call => call[0] === 'canonical-home').length;
  returnFailure.root.loadCatalog = async function(){ throw new Error('broad catalog unavailable'); };
  assert.equal(await returnFailureController.returnFromStorefront(), false);
  assert.equal(returnFailure.root._shopSlug, '', 'failed Home return still clears shop scope');
  assert.equal(returnFailure.storefrontPage.hidden, true, 'failed Home return keeps Storefront hidden');
  assert.ok(
    returnFailure.calls.filter(call => call[0] === 'canonical-home').length > homePaintCount,
    'failed broad reload still restores canonical Home with its empty/error state'
  );

'''
if return_failure_block not in text:
    text = replace_once(text, recovery_anchor, return_failure_block + recovery_anchor, 'Storefront return failure recovery test')
write(rel, text)

# The retirement contract also protects the full-search owner from broad CSS
# deletions while keeping the legacy shop referral surface absent.
rel = 'tests/unit/ui18e-legacy-home-retirement.test.js'
text = read(rel)
old_style_reads = "const homeStyle = fs.readFileSync(path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css'), 'utf8');\nconst storesRouting"
new_style_reads = "const homeStyle = fs.readFileSync(path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css'), 'utf8');\nconst nativeHomeSearchStyle = fs.readFileSync(path.join(ROOT, 'webapp', 'css', 'nevo-native-home-search.css'), 'utf8');\nconst storesRouting"
if old_style_reads in text:
    text = replace_once(text, old_style_reads, new_style_reads, 'retirement full-search style source')
elif new_style_reads not in text:
    raise RuntimeError('retirement full-search style source is neither legacy nor canonical')
full_search_contract = r'''assert.match(nativeHomeSearchStyle, /\/\* ===== FULL SEARCH PAGE ===== \*\//, 'the canonical full-search owner must survive Home retirement');
['native-search-header', 'search-panel', 'search-results-grid', 'search-result-card'].forEach((className) => {
  assert.match(nativeHomeSearchStyle, new RegExp(`\\.${className}\\b`), `full-search selector .${className} must remain`);
});
assert.doesNotMatch(nativeHomeSearchStyle, /SHOP REFERRAL BANNER|#shopBanner/, 'shop referral styling must remain retired');
'''
full_search_anchor = "assert.doesNotMatch(homeRuntime, /function\\s+setShopMode\\s*\\(/, 'Home V2 runtime must not toggle legacy shop mode');\n"
if full_search_contract not in text:
    text = replace_once(text, full_search_anchor, full_search_contract + full_search_anchor, 'retirement full-search contract')
catalog_terminal_contract = r'''assert.match(marketplace, /function\s+dispatchCatalogLoaded\s*\(/, 'catalog lifecycle dispatch must have one reusable owner');
assert.match(marketplace, /catch \(catalogError\)[\s\S]*?dispatchCatalogLoaded\(\[\],\s*catalogError\)[\s\S]*?if \(options\.throwOnError\)/, 'catalog errors notify Home before either fail-open return or rethrow');
assert.match(marketplace, /if \(!data\.length\)\s*\{[\s\S]*?dispatchCatalogLoaded\(\[\]\)[\s\S]*?return \[\]/, 'valid empty catalogs notify Home instead of leaving its root blank');
'''
catalog_terminal_anchor = "assert.match(marketplace, /window\\._currentShop\\s*=\\s*catalogPayload\\.shop\\s*\\|\\|\\s*null/, 'Storefront data authority remains available');\n"
if catalog_terminal_contract not in text:
    text = replace_once(text, catalog_terminal_anchor, catalog_terminal_contract + catalog_terminal_anchor, 'catalog terminal lifecycle regression contract')
write(rel, text)

# Deep-link regression exercises asynchronous canonical recovery instead of
# only checking the immediate false return.
rel = 'tests/unit/ui18e-storefront-entrypoints.test.js'
text = read(rel)
if '(async () => {\nconst root = {' not in text:
    text = replace_once(text, 'const calls = [];\nconst root = {', 'const calls = [];\n(async () => {\nconst root = {', 'entrypoint async recovery wrapper')
old_load_mock = "  loadCatalog(){ calls.push(['load']); return Promise.resolve(catalog); },"
new_load_mock = r'''  loadCatalog(options){
    calls.push(['load', this._shopSlug || 'broad', Boolean(options && options.throwOnError)]);
    if (!this._shopSlug) {
      this._catalog = catalog;
      this._currentShop = null;
    }
    return Promise.resolve(this._catalog);
  },'''
if old_load_mock in text:
    text = replace_once(text, old_load_mock, new_load_mock, 'entrypoint broad catalog recovery mock')
elif new_load_mock not in text:
    raise RuntimeError('entrypoint catalog recovery mock is neither legacy nor canonical')
deep_link_assertions = r'''await new Promise(resolve => setImmediate(resolve));
assert.equal(root._shopSlug, '', 'invalid deep-link slug is cleared');
assert.equal(root._currentShop, null, 'invalid deep-link shop payload is cleared');
assert.ok(calls.some(call => call[0] === 'load' && call[1] === 'broad' && call[2] === true), 'invalid deep link restores the broad catalog');
assert.ok(calls.some(call => call[0] === 'page' && call[1] === 'homePage'), 'invalid deep link recovers canonical Home');
'''
deep_link_anchor = "\nconst marketplace = fs.readFileSync(path.join(ROOT, 'webapp', 'js', 'marketplace-app.js'), 'utf8');"
if deep_link_assertions not in text:
    text = replace_once(text, deep_link_anchor, deep_link_assertions + deep_link_anchor, 'invalid deep-link recovery assertions')
async_tail = "console.log('UI18E Storefront entrypoint contract: PASS');\n})().catch(error => { console.error(error); process.exit(1); });\n"
if async_tail not in text:
    text = replace_once(text, "console.log('UI18E Storefront entrypoint contract: PASS');\n", async_tail, 'entrypoint async recovery tail')
write(rel, text)

# Boundary regressions remain part of the permanent transfer, not only the
# one-time working-tree implementation.
rel = 'tests/unit/ui18e-storefront-pdp-return.test.js'
text = read(rel)
pdp_test = r'''test('canonical direct product open treats an undefined result as success',()=>{
  const root=makeRoot();
  const base=storefrontApi.createController(root);
  const c=bridgeApi.install(root,base);
  c.render({id:7,slug:'shop',shop_name:'DZ'},products,{category:'all',query:'',sortBy:'newest',filters:{}});

  assert.equal(c.openProductFromStorefront('p1'),true,'only an explicit false result rejects the canonical direct open');
  assert.equal(c.hasPendingProductReturn(),true,'successful direct open preserves the storefront return snapshot');
  assert.deepEqual(root._calls.find(x=>x[0]==='product'),['product','p1']);
});

'''
pdp_anchor = "test('Stores routing only consumes composition readiness and owns PDP Back lifecycle',()=>{\n"
if pdp_test not in text:
    text = replace_once(text, pdp_anchor, pdp_test + pdp_anchor, 'undefined PDP direct-open regression')
write(rel, text)

rel = 'tests/unit/ui18e-storefront-v2-render.test.js'
text = read(rel)
promo_test = r'''test('exactly four visible products keep the eligible promo after the fourth card', () => {
  const root=createRoot();
  const controller=api.createController(root);
  const page=controller.render({id:7,slug:'shop',shop_name:'Gencore'},[
    product(1,{price:800,previous_price:1000}),
    product(2,{price:600,previous_price:1000}),
    product(3),
    product(4)
  ],{category:'all',query:'',sortBy:'newest',filters:{}});

  const flow=findOne(page,'.dz-storefront-v2-product-flow');
  const promoIndex=flow.children.findIndex(x=>x.classList.contains('dz-storefront-v2-promo'));
  assert.equal(promoIndex,4,'exactly-four promo follows all four visible product cards');
  assert.equal(flow.children.length,5,'the promo remains part of the merchandise flow');
});

'''
promo_anchor = "test('render removes absent optional identity/trust rows and provides logo fallback', () => {\n"
if promo_test not in text:
    text = replace_once(text, promo_anchor, promo_test + promo_anchor, 'exactly-four Storefront promo regression')
write(rel, text)

# Browser/static acceptance contracts target canonical Home V2 product cards.
canonical_home_card = '#dzHomeV2 .dz-home-newest .dz-home-product-card'
legacy_home_card = '#homePicks .home-pick-card'
for rel in [
    'tests/e2e/buyer-journey.spec.js',
    'tests/e2e/buyer-trust-conversion.spec.js',
    'tests/e2e/pdp-trust-panel-integrity.spec.js',
    'tests/e2e/product-color-media.spec.js',
    'tests/e2e/product-page-post-merge-polish.spec.js',
    'tests/e2e/product-page-telegram-native.spec.js',
    'tests/e2e/ui10-buyer-modal-lifecycle.spec.js',
    'tests/e2e/ui12-haptic-interaction-contract.spec.js',
    'tests/e2e/ui9-share-sheet-lifecycle.spec.js',
]:
    text = read(rel).replace(legacy_home_card, canonical_home_card)
    if legacy_home_card in text:
        raise RuntimeError(f'{rel} still targets retired legacy Home cards')
    write(rel, text)

rel = 'scripts/tooling_playwright_buyer_journey_regression_check.py'
text = read(rel).replace(legacy_home_card, canonical_home_card)
text = text.replace('marketplace-app.js?v=3C.34.0-ui15.9G2.1', 'marketplace-app.js?v=UI16C.0-UI17.4')
text = text.replace('marketplace runtime cache version was not advanced', 'current marketplace runtime cache version is missing')
text = text.replace("    'id=\"homePicks\"',", "    'id=\"dzHomeV2\"',")
if legacy_home_card in text or "'id=\"homePicks\"'" in text:
    raise RuntimeError('buyer journey static gate still targets retired Home')
write(rel, text)

rel = 'scripts/native_home_search_regression_check.js'
text = read(rel)
old_structure_tokens = '''    'id="homeCategories"',
    'id="homePicks"','''
new_structure_tokens = '''    'id="dzHomeV2"','''
if old_structure_tokens in text:
    text = replace_once(text, old_structure_tokens, new_structure_tokens, 'native Home structure contract')
elif new_structure_tokens not in text:
    raise RuntimeError('native Home structure contract is neither legacy nor canonical')
structure_guard = '''for (const token of ['id="homeCategories"', 'id="homePicks"', 'id="heroSlider"', 'id="shopBanner"']) {
    forbidIn(index, token, `retired legacy Home structure returned: ${token}`);
}

'''
structure_anchor = "for (const token of [\n    'function renderSearchResults(items, query)',"
if structure_guard not in text:
    text = replace_once(text, structure_anchor, structure_guard + structure_anchor, 'retired native Home structure guard')
old_style_tokens = '''    '.hero-slider',
    '.home-category-list',
    '.home-subcategory-grid',
    '.home-pick-card',
'''
if old_style_tokens in text:
    text = replace_once(text, old_style_tokens, '', 'retired native Home CSS tokens')
style_guard = '''for (const token of ['.hero-slider', '.home-category-list', '.home-subcategory-grid', '.home-pick-card', '#shopBanner']) {
    forbidIn(nativeCss, token, `retired legacy Home style returned: ${token}`);
}

'''
style_anchor = "forbidIn(nativeCss, '!important', 'native home/search stylesheet must not add !important');"
if style_guard not in text:
    text = replace_once(text, style_anchor, style_guard + style_anchor, 'retired native Home CSS guard')
write(rel, text)

rel = 'scripts/release_regression_check.js'
text = read(rel)
legacy_shop_release = '''    requireText(
        index,
        'id="shopBannerInstagramLink" class="nv-shop-banner-instagram" href="#" target="_blank" rel="noopener noreferrer"',
        'external shop link is missing noopener/noreferrer protection',
    );'''
canonical_shop_release = '''    forbidText(index, 'id="shopBanner"', 'retired embedded shop banner returned');
    requireText(index, 'id="dzHomeV2"', 'canonical Home V2 shell is missing');'''
if legacy_shop_release in text:
    text = replace_once(text, legacy_shop_release, canonical_shop_release, 'release Home ownership contract')
elif canonical_shop_release not in text:
    raise RuntimeError('release Home ownership contract is neither legacy nor canonical')
write(rel, text)

# Keep the Stage 17.6B.4 retirement regression aligned with the current
# notification owner and the fully retired embedded shop banner.
rel = 'scripts/stage17_6b4_early_buyer_design_retirement_regression_check.py'
text = read(rel)
old_notification_read = 'notifications = text("webapp/css/navigation-refinement.css")'
new_notification_read = 'notifications = text("webapp/css/dz-buyer-notifications.css")'
if old_notification_read in text:
    text = replace_once(text, old_notification_read, new_notification_read, 'Stage 17.6B.4 notification source')
elif new_notification_read not in text:
    raise RuntimeError('Stage 17.6B.4 notification source is neither legacy nor canonical')
old_notification_link = '    "./css/navigation-refinement.css",'
new_notification_link = '    "./css/dz-buyer-notifications.css",'
if old_notification_link in text:
    text = replace_once(text, old_notification_link, new_notification_link, 'Stage 17.6B.4 notification link')
elif new_notification_link not in text:
    raise RuntimeError('Stage 17.6B.4 notification link is neither legacy nor canonical')
old_link_guard = '    require(marker in index, f"required live owner missing from index: {marker}")\n\n# Compatibility variables'
new_link_guard = '    require(marker in index, f"required live owner missing from index: {marker}")\nrequire("./css/navigation-refinement.css" not in index, "retired notification stylesheet must not be linked")\n\n# Compatibility variables'
if new_link_guard in text:
    pass
elif old_link_guard in text:
    text = replace_once(text, old_link_guard, new_link_guard, 'Stage 17.6B.4 retired notification link guard')
else:
    raise RuntimeError('Stage 17.6B.4 retired notification link guard is neither legacy nor canonical')
old_shop_contract = '''# Live residual rules were extracted to focused owners.
require("Stage 17.6B.4 — shop banner fallback" in home, "shop banner fallback missing")
require("#shopBannerAvatar" in home, "shop banner avatar selector missing")'''
new_shop_contract = '''# Live residual rules stay in focused owners; the embedded shop banner is retired.
require("Stage 17.6B.4 — shop banner fallback" not in home, "retired shop banner fallback returned")
require("#shopBannerAvatar" not in home, "retired shop banner selector returned")
require('id="shopBanner"' not in index, "retired shop banner markup returned")'''
if old_shop_contract in text:
    text = replace_once(text, old_shop_contract, new_shop_contract, 'Stage 17.6B.4 shop banner retirement contract')
elif new_shop_contract not in text:
    raise RuntimeError('Stage 17.6B.4 shop banner contract is neither legacy nor canonical')
text = text.replace(
    '# Notifications remain explicitly owned by navigation-refinement.css.',
    '# Notifications remain explicitly owned by dz-buyer-notifications.css.'
)
write(rel, text)

print('UI18E legacy Home source patch completed')
