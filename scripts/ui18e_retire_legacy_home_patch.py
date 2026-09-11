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
    start = text.find(marker)
    if start < 0:
        raise RuntimeError(f'function {name}: missing')
    brace = text.find('{', start)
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
text = replace_once(
    text,
    '<div class="home-page" id="homePage" aria-hidden="false">',
    '<div class="home-page dz-home-v2-ready" id="homePage" aria-hidden="false">',
    'home shell class'
)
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
canonical_root = '            <main id="dzHomeV2" class="dz-home-v2" aria-live="polite"></main>'
text = text[:start] + canonical_root + text[end:]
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
fallback_start = '/* The legacy Home stays available as a resilience fallback and as the dedicated\n   seller storefront. It is hidden only when the marketplace Home V2 is active. */'
fallback_end = '/* ===== TOP BAR + SEARCH ===== */'
text = remove_between(text, fallback_start, fallback_end, 'Home V2 legacy fallback CSS', keep_end=True)
if 'dz-home-v2-shop-mode' in text:
    raise RuntimeError('Home V2 CSS still contains dz-home-v2-shop-mode')
write(rel, text)

# Retire the dedicated legacy Home presentation block while keeping buyer topbar,
# inline search, all-categories sheet, and full search owners.
rel = 'webapp/css/nevo-native-home-search.css'
text = read(rel)
text = remove_between(
    text,
    '/* ===== BRAND HERO ===== */',
    '/* ===== ALL CATEGORIES SHEET ===== */',
    'legacy native Home CSS',
    keep_end=True
)
text = text.replace('NEVO Stage 13.2 — native home and search', 'DZ buyer shell and search')
text = text.replace('Single owner for buyer home hierarchy, category navigation and search UI.', 'Shared owner for buyer shell, search, and the all-categories sheet.')
write(rel, text)

# ---------------------------------------------------------------------------
# 3. Home V2 runtime: independent Home authority; no renderHomePicks/shop mode.
# ---------------------------------------------------------------------------
rel = 'webapp/js/dz-home-v2.js'
text = read(rel)
text = text.replace('wrappedHomePicks: false', 'catalogListenerInstalled: false')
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
text = replace_once(text, old_ensure, new_ensure, 'Home V2 ensureRoot')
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
text = replace_once(text, old_render_guard, new_render_guard, 'Home V2 shop render guard')
# Home V2 owns its store rail refresh after every render; no hook into legacy Home.
text = replace_once(
    text,
    '''        renderSellerCta(home);\n        renderIcons();\n        root.document.documentElement.dataset.dzHomeV2 = BUILD;'''.replace('\\n','\n'),
    '''        renderSellerCta(home);\n        renderIcons();\n        if (root.DZ_STORES_ROUTING && typeof root.DZ_STORES_ROUTING.patchHomeStores === 'function') {\n            try { root.DZ_STORES_ROUTING.patchHomeStores(); } catch (_) {}\n        }\n        root.document.documentElement.dataset.dzHomeV2 = BUILD;'''.replace('\\n','\n'),
    'Home V2 post-render stores hook'
)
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
install_start, _ = function_span(text, 'install')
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
text = text[:pos] + canonical_helper + text[pos:]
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
text = replace_once(text, old_actions, new_actions, 'stores routing nav actions')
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
if legacy_hook not in text:
    raise RuntimeError('stores routing legacy renderHomePicks hook missing')
text = text.replace(legacy_hook, '', 1)
if 'renderHomePicks' in text or "home: ['goHome', 'openHomePage', 'homePage']" in text:
    raise RuntimeError('stores routing still references legacy Home authority')
write(rel, text)

# ---------------------------------------------------------------------------
# 5. marketplace-app: delete legacy Home/shop presentation while preserving data.
# ---------------------------------------------------------------------------
rel = 'webapp/js/marketplace-app.js'
text = read(rel)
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
text = replace_once(text, old_shop_action, new_shop_action, 'seller profile shop action')
# Legacy embedded shop subscription UI is superseded by Storefront V2.
for name in ['loadShopSubscription', 'updateSubscribeBtn', 'toggleShopSubscription', 'renderShopStats']:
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
    text = remove_function(text, name)
text = text.replace("const HOME_CATEGORY_STORAGE_KEY = 'nevo_home_expanded_category_v1';\n", '')
# Catalog fetch uses the explicit runtime shop context. URL/startapp is normalized
# into _shopSlug before bootstrap, so clearing _shopSlug really restores broad data.
text = replace_once(
    text,
    "    const shopSlug = window._shopSlug || new URLSearchParams(window.location.search).get('shop');",
    "    const shopSlug = window._shopSlug || '';",
    'catalog shop context authority'
)
# Remove retired Home render calls.
text = re.sub(r'^\s*renderCategoryCounts\(\);\n', '', text, flags=re.M)
text = re.sub(r'^\s*renderHomePicks\([^\n]*\);\n', '', text, flags=re.M)
# Remove old shop category hiding + banner rendering block.
start_marker = '    // Скрываем категории без товаров если открыт конкретный магазин\n'
end_marker = "    if (((_a = document.getElementById('searchPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {"
start = text.find(start_marker)
end = text.find(end_marker, start)
if start < 0 or end < 0:
    raise RuntimeError('legacy scoped-shop presentation block markers missing')
text = text[:start] + text[end:]
# Review summaries remain, but legacy shop statistics rendering does not.
review_stats = '''        if (window._shopSlug && window._currentShop) {
            const count = Number(((_b = reviewBundle.sellerSummary) === null || _b === void 0 ? void 0 : _b.reviews_count) || 0);
            const average = Number(((_c = reviewBundle.sellerSummary) === null || _c === void 0 ? void 0 : _c.rating_avg) || 0);
            renderShopStats(window._currentShop, average * count, count);
        }
'''
if review_stats not in text:
    raise RuntimeError('legacy review shop stats block missing')
text = text.replace(review_stats, '', 1)
fallback_stats = '''    // Фолбэк: магазин открыт, но товаров/отзывов нет — показать хотя бы «На платформе»
    if (window._shopSlug && window._currentShop) {
        const statsBlock = document.getElementById('shopBannerStats');
        if (statsBlock && statsBlock.style.display === 'none') {
            renderShopStats(window._currentShop, 0, 0);
        }
    }
'''
if fallback_stats not in text:
    raise RuntimeError('legacy fallback shop stats block missing')
text = text.replace(fallback_stats, '', 1)
# Emit one explicit data lifecycle event for Home V2 and other read-only consumers.
text = replace_once(
    text,
    '    return normalized;\n}\n// === DZ UI16C — PLP FILTER ARCHITECTURE V2 ===',
    '''    try {
        window.dispatchEvent(new CustomEvent('dz:catalog-loaded', {
            detail: { products: normalized, shop: window._currentShop || null }
        }));
    }
    catch (_) { }
    return normalized;
}
// === DZ UI16C — PLP FILTER ARCHITECTURE V2 ===''',
    'catalog loaded lifecycle event'
)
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
text = replace_once(text, old_query, "if (_shopParam) {\n    window._shopSlug = _shopParam;\n}\n", 'shop query bootstrap')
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
text = replace_once(text, old_start, "if (startParam === null || startParam === void 0 ? void 0 : startParam.startsWith('shop_')) {\n    window._shopSlug = startParam.replace('shop_', '');\n}\n", 'shop startapp bootstrap')
# Missing product returns through canonical Home wrapper.
text = text.replace("        updatePage('homePage');\n        setTimeout(() => {", "        openHomePage();\n        setTimeout(() => {", 1)
# Remove the retired hero slider runtime.
text = remove_iife_after(text, '// Hero slider\n// Hero slider\n// Hero slider\n', 'legacy hero slider runtime')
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
# Strong root-removal guards.
for retired in ['heroSlider', 'homeCategories', 'homePicks', 'shopBanner', 'renderShopStats', 'renderHomePicks', 'loadShopSubscription', 'toggleShopSubscription']:
    if retired in text:
        raise RuntimeError(f'marketplace-app still contains retired Home symbol: {retired}')
if "window._currentShop = catalogPayload.shop || null;" not in text:
    raise RuntimeError('Storefront shop data authority was accidentally removed')
write(rel, text)

# ---------------------------------------------------------------------------
# 6. Update tests that intentionally encoded the old fallback architecture.
# ---------------------------------------------------------------------------
rel = 'tests/unit/ui17-home-v2-contract.test.js'
text = read(rel)
text = text.replace(r'\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\)', r'\.dz-home-v2-ready')
text = text.replace(
    "assert.match(runtimeSource, /dz-home-v2-shop-mode/, 'runtime must explicitly toggle dedicated shop storefront mode');",
    "assert.doesNotMatch(runtimeSource, /dz-home-v2-shop-mode/, 'retired embedded shop mode must not remain in Home V2');"
)
text = text.replace(
    "assert.match(style, /\\.dz-home-v2-ready:not\\(\\.dz-home-v2-shop-mode\\)/, 'legacy Home hiding must be scoped away from dedicated shop storefront mode');",
    "assert.doesNotMatch(style, /dz-home-v2-shop-mode/, 'legacy Home shop-mode fallback must be retired');"
)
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
text = replace_once(text, old_model, new_model, 'stores routing canonical Home mock')
# The method above is invoked with DZ_HOME_V2 as `this`; use root explicitly after object creation.
# Simpler test contract: canonical Home invocation must be observed after home-origin return.
text = text.replace(
    "  assert.equal(root.document.getElementById('homePage').style.display, 'block');\n  assert.equal(root.document.getElementById('storesPage').hidden, true);",
    "  assert.equal(root.document.getElementById('homePage').style.display, 'block');\n  assert.ok(calls.some(x => x[0] === 'canonical-home'));\n  assert.equal(root.document.getElementById('storesPage').hidden, true);",
    1
)
write(rel, text)

print('UI18E legacy Home source patch completed')
