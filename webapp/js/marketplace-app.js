var _a;
// ===== ИНИЦИАЛИЗАЦИЯ =====
let tg = null;
let tgUserId = null;
let marketplaceTelegramContext = { initData: '', user: null, userId: null, webApp: null };
let marketplaceTelegramContextInFlight = null;
let marketplaceBootInFlight = null;
let marketplaceRecoveryTimer = null;
let marketplaceLastRecoveryAt = 0;
let marketplaceCatalogReady = false;
let marketplaceCatalogError = null;


function marketplaceSleep(ms) {
    return new Promise(resolve => window.setTimeout(resolve, Math.max(0, Number(ms) || 0)));
}

function waitForMarketplaceDom() {
    if (document.readyState !== 'loading')
        return Promise.resolve();
    return new Promise(resolve => {
        document.addEventListener('DOMContentLoaded', resolve, { once: true });
    });
}

function getMarketplaceWebApp() {
    var _a, _b;
    return ((_a = window.NEVO_TELEGRAM) === null || _a === void 0 ? void 0 : _a.webApp)
        || ((_b = window.Telegram) === null || _b === void 0 ? void 0 : _b.WebApp)
        || tg
        || null;
}

async function refreshMarketplaceTelegramContext(options = {}) {
    const timeoutMs = Math.max(1000, Number(options.timeoutMs || 12000));
    const initData = getTelegramInitData()
        || await waitForTelegramSession({ timeoutMs, intervalMs: 80 });
    const currentWebApp = initTelegramWebApp({
        expand: true,
        disableVerticalSwipes: true,
        hideBackButton: true
    }) || getMarketplaceWebApp();
    if (currentWebApp)
        tg = currentWebApp;
    tgUserId = getTelegramUserId();
    syncAddToHomeAvailability();
    return {
        initData: initData || '',
        user: getTelegramUser(),
        userId: tgUserId,
        webApp: tg
    };
}

async function getMarketplaceTelegramContext(options = {}) {
    const force = Boolean(options.force);
    if (!force && marketplaceTelegramContext.initData)
        return marketplaceTelegramContext;
    if (marketplaceTelegramContextInFlight) {
        const pendingContext = await marketplaceTelegramContextInFlight;
        if (!force || pendingContext.initData)
            return pendingContext;
    }
    marketplaceTelegramContextInFlight = refreshMarketplaceTelegramContext(options)
        .then(context => {
        if (context.initData || context.user || context.webApp)
            marketplaceTelegramContext = context;
        return context;
    })
        .catch(error => {
        console.warn('[marketplace] Telegram context refresh failed:', error);
        return marketplaceTelegramContext;
    })
        .finally(() => {
        marketplaceTelegramContextInFlight = null;
    });
    return marketplaceTelegramContextInFlight;
}

function setMarketplaceLoadingState(isLoading, message = '') {
    const root = document.documentElement;
    root.classList.toggle('nevo-data-loading', Boolean(isLoading));
    if (message && window.NEVO_RUNTIME && typeof window.NEVO_RUNTIME.setStatus === 'function')
        window.NEVO_RUNTIME.setStatus(message);
}

function renderCatalogSkeleton() {
    const picks = document.getElementById('homePicks');
    if (picks) {
        picks.innerHTML = `
            <div class="home-pick-skeleton" aria-hidden="true">
                <span class="home-pick-skeleton-media"></span>
                <span class="home-pick-skeleton-line wide"></span>
                <span class="home-pick-skeleton-line"></span>
            </div>
            <div class="home-pick-skeleton" aria-hidden="true">
                <span class="home-pick-skeleton-media"></span>
                <span class="home-pick-skeleton-line wide"></span>
                <span class="home-pick-skeleton-line"></span>
            </div>`;
    }
    ['Clothes', 'Shoes', 'Beauty', 'Accessories', 'Perfume'].forEach(name => {
        const count = document.getElementById(`catCount${name}`);
        if (!count)
            return;
        count.textContent = '';
        count.classList.add('is-skeleton');
    });
}

function clearCatalogSkeleton() {
    ['Clothes', 'Shoes', 'Beauty', 'Accessories', 'Perfume'].forEach(name => {
        const count = document.getElementById(`catCount${name}`);
        if (count)
            count.classList.remove('is-skeleton');
    });
}

function renderCatalogRetry(error) {
    clearCatalogSkeleton();
    const picks = document.getElementById('homePicks');
    if (picks) {
        picks.innerHTML = `
            <div class="home-load-retry">
                <strong>Не удалось загрузить товары</strong>
                <span>Проверьте соединение и повторите загрузку.</span>
                <button type="button" onclick="retryMarketplaceData()">Повторить</button>
            </div>`;
    }
    console.error('[marketplace] catalog unavailable after retries:', error);
}

async function apiJsonWithRetry(path, options = {}, attempts = 2) {
    let lastError = null;
    for (let attempt = 1; attempt <= Math.max(1, Number(attempts) || 1); attempt += 1) {
        try {
            const result = await apiJson(path, options);
            if (result.ok || result.response.status === 403 || result.response.status === 404)
                return result;
            throw new Error((result.data && result.data.error) || `HTTP ${result.response.status}`);
        }
        catch (error) {
            lastError = error;
            if (attempt < attempts)
                await marketplaceSleep(attempt * 700);
        }
    }
    throw lastError || new Error('API_RETRY_EXHAUSTED');
}

async function loadCatalogWithRetry(options = {}) {
    const attempts = Math.max(1, Number(options.attempts || 3));
    let lastError = null;
    for (let attempt = 1; attempt <= attempts; attempt += 1) {
        try {
            const items = await loadCatalog({ throwOnError: true });
            marketplaceCatalogReady = true;
            marketplaceCatalogError = null;
            clearCatalogSkeleton();
            return items;
        }
        catch (error) {
            lastError = error;
            marketplaceCatalogError = error;
            console.warn(`[marketplace] catalog attempt ${attempt}/${attempts} failed`, error);
            if (attempt < attempts)
                await marketplaceSleep(attempt * 900);
        }
    }
    marketplaceCatalogReady = false;
    renderCatalogRetry(lastError);
    throw lastError || new Error('CATALOG_UNAVAILABLE');
}
function resetBackButton() {
    const backButton = tg === null || tg === void 0 ? void 0 : tg.BackButton;
    if (!backButton)
        return;
    backButton.offClick(goBack);
    backButton.offClick(closeSearch);
    backButton.hide();
}
function updateTelegramBackButton(pageId) {
    const backButton = tg === null || tg === void 0 ? void 0 : tg.BackButton;
    if (!backButton)
        return;
    const shouldShowBack = pageId === 'clothesPage' ||
        pageId === 'beautyPage' ||
        pageId === 'shoesPage' ||
        pageId === 'accessoriesPage' ||
        pageId === 'perfumePage' ||
        pageId === 'favoritesPage' ||
        pageId === 'ordersPage' ||
        pageId === 'sellerWorkspacePage' ||
        pageId === 'returnsPage' ||
        pageId === 'productPage' ||
        pageId === 'orderPage' ||
        pageId === 'searchPage';
    resetBackButton();
    if (shouldShowBack) {
        backButton.show();
        backButton.onClick(pageId === 'searchPage' ? closeSearch : goBack);
    }
}
// Buyer runtime is backend-only. A blocked optional CDN must never stop
// catalog, profile, or Telegram session initialization.
// Heartbeat — verified Telegram presence through the backend only.
setTimeout(async () => {
    try {
        const initData = await waitForTelegramSession({ timeoutMs: 5000 });
        if (!initData)
            return;
        let heartbeatInFlight = false;
        const heartbeat = async () => {
            if (document.visibilityState === 'hidden' || heartbeatInFlight)
                return;
            heartbeatInFlight = true;
            try {
                await apiFetch('/heartbeat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        init_data: getTelegramInitData() || initData
                    })
                });
            }
            catch (e) {
                console.warn('[heartbeat]', e);
            }
            finally {
                heartbeatInFlight = false;
            }
        };
        await heartbeat();
        const heartbeatInterval = setInterval(heartbeat, 20000);
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'visible')
                heartbeat();
        });
        window.addEventListener('focus', heartbeat);
        window.addEventListener('pagehide', () => {
            clearInterval(heartbeatInterval);
        }, { once: true });
    }
    catch (e) {
        console.error('[heartbeat] init', e);
    }
}, 500);
if (!window.NEVO_STORAGE) {
    throw new Error('DZ storage migrations module is unavailable');
}
const ORDER_HISTORY_STORAGE_KEY = window.NEVO_STORAGE.KEYS.orderHistory;
const CART_STORAGE_KEY = window.NEVO_STORAGE.KEYS.cart;
const FAVORITES_STORAGE_KEY = window.NEVO_STORAGE.KEYS.favorites;
const NOTIFICATION_SEEN_KEY = window.NEVO_STORAGE.KEYS.seenNotifications;
const FILTERS_KEY = window.NEVO_STORAGE.KEYS.filters;
const PENDING_CHECKOUT_KEY = window.NEVO_STORAGE.KEYS.pendingCheckout;
const normalizeOrderHistoryStatus = window.NEVO_STORAGE.normalizeOrderHistoryStatus;
const isOrderHistoryDoneStatus = window.NEVO_STORAGE.isOrderHistoryDoneStatus;
const normalizeOrderHistoryItems = window.NEVO_STORAGE.normalizeOrderHistoryItems;
const normalizeOrderHistoryGroup = window.NEVO_STORAGE.normalizeOrderHistoryGroup;
const normalizeOrderHistoryCollection = window.NEVO_STORAGE.normalizeOrderHistoryCollection;
const getOrderHistorySummary = window.NEVO_STORAGE.getOrderHistorySummary;
let favorites = [];
function readCachedFavorites() {
    try {
        const stored = localStorage.getItem(FAVORITES_STORAGE_KEY);
        const parsed = stored ? JSON.parse(stored) : [];
        return Array.isArray(parsed) ? [...new Set(parsed.map(String))] : [];
    }
    catch (_) {
        return [];
    }
}
async function loadFavorites() {
    var _a;
    const initData = getTelegramInitData()
        || await waitForTelegramSession({ timeoutMs: 3000 });
    if (!initData) {
        favorites = readCachedFavorites();
        updateFavBadge();
        updateProfileFavCount();
        return;
    }
    try {
        const loaded = [];
        const pageSize = 200;
        let offset = 0;
        let hasMore = true;
        while (hasMore && offset <= 10000) {
            const { response, data, ok } = await apiJson('/favorites/list', {
                method: 'POST',
                json: { init_data: initData, limit: pageSize, offset }
            });
            if (!ok) {
                throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Favorites request failed: ${response.status}`);
            }
            const pageIds = Array.isArray(data === null || data === void 0 ? void 0 : data.product_ids) ? data.product_ids.map(String) : [];
            loaded.push(...pageIds);
            hasMore = Boolean((_a = data === null || data === void 0 ? void 0 : data.pagination) === null || _a === void 0 ? void 0 : _a.has_more);
            offset += pageSize;
        }
        favorites = [...new Set(loaded)];
        saveFavorites();
    }
    catch (error) {
        console.warn('[favorites] backend load failed:', error);
        favorites = readCachedFavorites();
    }
    updateFavBadge();
    updateProfileFavCount();
}
function saveFavorites() {
    try {
        localStorage.setItem(FAVORITES_STORAGE_KEY, JSON.stringify(favorites));
    }
    catch (error) {
        console.warn('[favorites] local storage unavailable:', error);
    }
}
function isFavorite(productId) {
    return favorites.includes(String(productId));
}
function setFavoriteLocal(productId, enabled) {
    const id = String(productId);
    const current = new Set(favorites.map(String));
    if (enabled)
        current.add(id);
    else
        current.delete(id);
    favorites = [...current];
    saveFavorites();
    updateFavBadge();
    updateProfileFavCount();
}
function refreshFavoriteControls(productId) {
    var _a;
    const id = String(productId);
    const active = isFavorite(id);
    document.querySelectorAll('[data-id]').forEach(button => {
        if (String(button.dataset.id || '') !== id)
            return;
        if (button.classList.contains('fav-btn') || button.classList.contains('home-favorite-btn') || button.classList.contains('search-result-favorite')) {
            button.classList.toggle('active', active);
            button.setAttribute('aria-label', active ? 'Удалить из избранного' : 'Добавить в избранное');
            button.setAttribute('aria-pressed', String(active));
        }
    });
    const productButton = document.getElementById('productFavBtn');
    if (productButton && String(((_a = window._openProduct) === null || _a === void 0 ? void 0 : _a.id) || '') === id) {
        productButton.classList.toggle('active', active);
        productButton.setAttribute('aria-label', active ? 'Удалить из избранного' : 'Добавить в избранное');
        productButton.setAttribute('aria-pressed', String(active));
    }
}
const favoriteMutations = new Set();
async function toggleFavorite(productId) {
    var _a;
    const id = String(productId || '').trim();
    if (!id || favoriteMutations.has(id))
        return;
    const initData = getTelegramInitData();
    const wasFavorite = isFavorite(id);
    const desiredState = !wasFavorite;
    favoriteMutations.add(id);
    setFavoriteLocal(id, desiredState);
    refreshFavoriteControls(id);
    if (!initData) {
        favoriteMutations.delete(id);
        if (desiredState)
            trackEvent(id, 'favorite');
        return;
    }
    try {
        const { response, data, ok } = await apiJson('/favorites/set', {
            method: 'POST',
            json: {
                init_data: initData,
                product_id: id,
                is_favorite: desiredState
            }
        });
        if (!ok) {
            throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Favorite update failed: ${response.status}`);
        }
        const confirmedState = Boolean(data === null || data === void 0 ? void 0 : data.is_favorite);
        setFavoriteLocal(id, confirmedState);
        refreshFavoriteControls(id);
        if (confirmedState && !wasFavorite)
            trackEvent(id, 'favorite');
    }
    catch (error) {
        console.warn('[favorites] backend update failed:', error);
        setFavoriteLocal(id, wasFavorite);
        refreshFavoriteControls(id);
        showToast('Не удалось обновить избранное');
    }
    finally {
        favoriteMutations.delete(id);
        if (((_a = document.getElementById('favoritesPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {
            renderFavoritesPage();
        }
    }
}
function onFavClick(event, productId) {
    var _a;
    event.stopPropagation();
    toggleFavorite(productId);
    const btn = event.currentTarget;
    btn.classList.toggle('active', isFavorite(productId));
    if (((_a = document.getElementById('favoritesPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {
        renderFavoritesPage();
    }
}
function onFavBtnClick() {
    var _a;
    const product = window._openProduct;
    if (!product)
        return;
    toggleFavorite(product.id);
    const btn = document.getElementById('productFavBtn');
    if (btn)
        btn.classList.toggle('active', isFavorite(product.id));
    document.querySelectorAll('.fav-btn').forEach(b => {
        if (String(b.dataset.id) === String(product.id)) {
            b.classList.toggle('active', isFavorite(product.id));
        }
    });
    if (((_a = document.getElementById('favoritesPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {
        renderFavoritesPage();
    }
}
function shareProduct() {
    const product = window._openProduct;
    if (!product)
        return;
    window._shareMode = 'product';
    const titleEl = document.querySelector('#shareSheet .share-sheet-title');
    if (titleEl)
        titleEl.innerText = 'Поделиться товаром';
    try {
        trackEvent(product.id, 'share');
    }
    catch (_a) { }
    openShareSheet();
}
function openShareSheet() {
    const sheet = document.getElementById('shareSheet');
    if (!sheet)
        return;
    const nativeBtn = document.getElementById('shareNativeBtn');
    if (nativeBtn)
        nativeBtn.style.display = (typeof navigator.share === 'function') ? 'flex' : 'none';
    sheet.classList.add('visible');
}
function closeShareSheet() {
    const sheet = document.getElementById('shareSheet');
    if (sheet)
        sheet.classList.remove('visible');
}
function openSizeGuide() {
    const m = document.getElementById('sizeGuideModal');
    if (!m)
        return;
    m.classList.add('open');
    if (window.renderLucide)
        window.renderLucide();
}
function closeSizeGuide() {
    const m = document.getElementById('sizeGuideModal');
    if (m)
        m.classList.remove('open');
}
function _shareProductData() {
    const product = window._openProduct;
    if (!product)
        return null;
    return {
        url: `https://nevo-api.twc1.net/share/product/${encodeURIComponent(String(product.id || ''))}`,
        text: `${product.name} — ${Number(product.price).toLocaleString()} ₽`,
        title: product.name || 'DZ',
    };
}
function shareToWhatsApp() {
    const d = _shareData();
    if (!d)
        return;
    const url = `https://wa.me/?text=${encodeURIComponent(d.text + '\n' + d.url)}`;
    tg.openLink(url, { try_browser: true });
    closeShareSheet();
}
function shareToTelegram() {
    const d = _shareData();
    if (!d)
        return;
    tg.openTelegramLink(`https://t.me/share/url?url=${encodeURIComponent(d.url)}&text=${encodeURIComponent(d.text)}`);
    closeShareSheet();
}
async function nativeShare() {
    const d = _shareData();
    if (!d)
        return;
    try {
        await navigator.share({ title: d.title, text: d.text, url: d.url });
    }
    catch (e) { }
    closeShareSheet();
}
function copyProductLink() {
    const product = window._openProduct;
    if (!product)
        return;
    const url = `https://nevo-api.twc1.net/share/product/${encodeURIComponent(String(product.id || ''))}`;
    try {
        trackEvent(product.id, 'share');
    }
    catch (_a) { }
    if (navigator.clipboard) {
        navigator.clipboard.writeText(url).then(() => showToast('Ссылка скопирована'));
    }
    else {
        const el = document.createElement('textarea');
        el.value = url;
        document.body.appendChild(el);
        el.select();
        document.execCommand('copy');
        document.body.removeChild(el);
        showToast('Ссылка скопирована');
    }
}
function copyShareLink() {
    if (window._shareMode === 'shop') {
        const d = _shareShopData();
        if (!d)
            return;
        if (navigator.clipboard) {
            navigator.clipboard.writeText(d.url).then(() => showToast('Ссылка скопирована'));
        }
        else {
            const el = document.createElement('textarea');
            el.value = d.url;
            document.body.appendChild(el);
            el.select();
            document.execCommand('copy');
            document.body.removeChild(el);
            showToast('Ссылка скопирована');
        }
    }
    else {
        copyProductLink();
    }
}
window._shareMode = 'product';
function shareShop() {
    const shop = window._currentShop;
    if (!shop || !shop.slug) {
        showToast('Магазин недоступен для шаринга');
        return;
    }
    window._shareMode = 'shop';
    window._shareShopSlug = shop.slug;
    window._shareShopName = shop.shop_name || 'DZ';
    const titleEl = document.querySelector('#shareSheet .share-sheet-title');
    if (titleEl)
        titleEl.innerText = 'Поделиться магазином';
    openShareSheet();
}
function shareShopBySlug(slug) {
    if (!slug) {
        showToast('Магазин недоступен для шаринга');
        return;
    }
    window._shareMode = 'shop';
    window._shareShopSlug = slug;
    window._shareShopName = 'DZ';
    const titleEl = document.querySelector('#shareSheet .share-sheet-title');
    if (titleEl)
        titleEl.innerText = 'Поделиться магазином';
    openShareSheet();
}
function _shareShopData() {
    const slug = window._shareShopSlug || (window._currentShop && window._currentShop.slug);
    if (!slug)
        return null;
    const name = window._shareShopName || (window._currentShop && window._currentShop.shop_name) || 'DZ';
    return {
        url: `https://nevo-api.twc1.net/share/shop/${encodeURIComponent(String(slug || ''))}`,
        text: `${name} — магазин на DZ`,
        title: name,
    };
}
function _shareData() {
    return window._shareMode === 'shop' ? _shareShopData() : _shareProductData();
}
let cart = [];
const BUY_NOW_BACKUP_KEY = 'nevo_buy_now_cart_backup_v1';
let buyNowMode = false;
let buyNowCartBackup = null;
let buyNowReturnCategory = null;
let currentCategory = null;
let currentProduct = null;
let productReturnState = null;
let selectedSize = null;
let selectedColor = null;
let orderHistory = [];
/* ... existing unchanged marketplace runtime omitted intentionally by this write would be unsafe ... */
