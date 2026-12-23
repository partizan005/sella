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
        pageId === 'discountsPage' ||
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
// Вызывается с карточки в каталоге
function onFavClick(event, productId) {
    var _a;
    event.stopPropagation();
    toggleFavorite(productId);
    // Обновляем кнопку на карточке
    const btn = event.currentTarget;
    btn.classList.toggle('active', isFavorite(productId));
    // Если страница избранного открыта — перерисовываем
    if (((_a = document.getElementById('favoritesPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {
        renderFavoritesPage();
    }
}
// Вызывается с нижней панели на странице товара
function onFavBtnClick() {
    var _a;
    const product = window._openProduct;
    if (!product)
        return;
    toggleFavorite(product.id);
    // Обновляем иконку в action bar
    const btn = document.getElementById('productFavBtn');
    if (btn)
        btn.classList.toggle('active', isFavorite(product.id));
    // Обновляем кнопку на карточке в каталоге если видна
    document.querySelectorAll('.fav-btn').forEach(b => {
        if (String(b.dataset.id) === String(product.id)) {
            b.classList.toggle('active', isFavorite(product.id));
        }
    });
    // Если страница избранного открыта — перерисовываем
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
    // Показываем "Ещё..." только если в браузере есть Web Share API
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
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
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
        url: `${DZ_PREVIEW_MODE ? window.location.origin : 'https://nevo-api.twc1.net'}/share/product/${encodeURIComponent(String(product.id || ''))}`,
        text: `${product.name} — ${buyerProductPriceSummary(product).varies ? 'от ' : ''}${buyerProductPriceSummary(product).min.toLocaleString('ru-RU')} ₽`,
        title: product.name || 'DZ',
    };
}
function shareToWhatsApp() {
    const d = _shareData();
    if (!d)
        return;
    // wa.me работает универсально — открывает приложение если установлено, иначе веб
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
    catch (e) {
        // Пользователь отменил — это норм
    }
    closeShareSheet();
}
function copyProductLink() {
    const product = window._openProduct;
    if (!product)
        return;
    const url = `${DZ_PREVIEW_MODE ? window.location.origin : 'https://nevo-api.twc1.net'}/share/product/${encodeURIComponent(String(product.id || ''))}`;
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
// Универсальное копирование ссылки (товар или магазин)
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
// === Шеринг магазина (переиспользует тот же bottom-sheet) ===
// _shareMode: 'product' (по умолчанию) или 'shop'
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
// Шеринг магазина по slug (для профиля продавца, когда магазин не «открыт»)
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
        url: `${DZ_PREVIEW_MODE ? window.location.origin : 'https://nevo-api.twc1.net'}/share/shop/${encodeURIComponent(String(slug || ''))}`,
        text: `${name} — магазин на DZ`,
        title: name,
    };
}
// Возвращает данные в зависимости от текущего режима шеринга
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
let discountLandingState = {
    homeScrollY: 0,
    audience: 'all',
    minDiscountPercent: 1,
    subtitle: 'На товары со сниженной ценой',
    category: 'all',
    sortBy: 'discount'
};
let selectedSize = null;
let selectedColor = null;
let orderHistory = [];
function loadOrderHistory() {
    try {
        const parsed = window.NEVO_STORAGE.readJson(
            localStorage,
            ORDER_HISTORY_STORAGE_KEY,
            [],
            { sensitive: true }
        );
        const normalized = normalizeOrderHistoryCollection(parsed);
        const persisted = window.NEVO_STORAGE.sanitizeOrderHistoryForStorage(normalized);
        orderHistory = normalizeOrderHistoryCollection(persisted);
        if (JSON.stringify(parsed) !== JSON.stringify(persisted))
            localStorage.setItem(ORDER_HISTORY_STORAGE_KEY, JSON.stringify(persisted));
    }
    catch (error) {
        console.error('[order-history] load failed:', error);
        orderHistory = [];
    }
    queueMicrotask(updateNotificationBadge);
}
function saveOrderHistory() {
    orderHistory = normalizeOrderHistoryCollection(orderHistory);
    try {
        localStorage.setItem(
            ORDER_HISTORY_STORAGE_KEY,
            JSON.stringify(window.NEVO_STORAGE.sanitizeOrderHistoryForStorage(orderHistory))
        );
    }
    catch (error) {
        console.warn('[order-history] local cache write failed:', error);
    }
    updateNotificationBadge();
}
function formatOrderHistoryDate(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime()))
        return '';
    return date.toLocaleString('ru-RU', {
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit'
    });
}
function getStatusClass(status) {
    if (!status)
        return 'order-status-pending';
    const s = status.toLowerCase();
    if (s.includes('отмен'))
        return 'order-status-cancelled';
    if (s.includes('выполн') || s.includes('готов') || s.includes('завершён') || s.includes('завершен') || s.includes('доставл'))
        return 'order-status-done';
    if (s.includes('отправл') || s.includes('пути'))
        return 'order-status-shipped';
    if (s.includes('принят') || s.includes('сборк'))
        return 'order-status-accepted';
    return 'order-status-pending';
}
function formatBuyerOrderNumber(value) {
    const raw = String(value || '').trim();
    if (!raw)
        return '';
    const display = raw.replace(/^NV-/i, '');
    return `#${display}`;
}
function getBuyerOrderStatusMeta(status) {
    const normalized = normalizeOrderHistoryStatus(status);
    const statusClass = getStatusClass(normalized);
    if (statusClass === 'order-status-cancelled')
        return { text: 'Отменён', icon: 'circle-x', className: statusClass };
    if (statusClass === 'order-status-done')
        return { text: 'Выполнен', icon: 'badge-check', className: statusClass };
    if (statusClass === 'order-status-shipped')
        return { text: 'Отправлен', icon: 'truck', className: statusClass };
    return { text: 'В сборке', icon: 'package-check', className: statusClass };
}
function getOrderCancellationContext(subOrder) {
    const statusClass = getStatusClass(String((subOrder && subOrder.status) || ''));
    if (statusClass !== 'order-status-cancelled')
        return '';
    const reason = String((subOrder && (subOrder.inventoryReleaseReason || subOrder.inventory_release_reason)) || '').trim();
    return reason === 'seller_cancelled' ? 'Отменён продавцом' : '';
}
function isCancelledOnlyOrderGroup(group) {
    const subOrders = Array.isArray(group && group.subOrders) ? group.subOrders : [];
    return Boolean(subOrders.length) && subOrders.every(sub =>
        getStatusClass(String((sub && sub.status) || '')) === 'order-status-cancelled');
}
let currentOrderTab = 'all';
let currentOrderSearch = '';
let currentOrderDeliveryFilter = 'all';

function getOrderGroupState(group) {
    const subOrders = Array.isArray(group && group.subOrders) ? group.subOrders : [];
    const states = subOrders.map(sub => getStatusClass(String((sub && sub.status) || '')));
    if (group && group.allDone)
        return 'done';
    if (states.some(state => state === 'order-status-shipped'))
        return 'delivery';
    if (states.length && states.every(state =>
        state === 'order-status-done' || state === 'order-status-cancelled'))
        return 'done';
    return 'processing';
}

function getOrderSearchText(group) {
    const parts = [
        String((group && group.id) || ''),
        String((group && group.checkoutId) || ''),
        String((group && group.address) || '')
    ];
    const subOrders = Array.isArray(group && group.subOrders) ? group.subOrders : [];
    subOrders.forEach(sub => {
        parts.push(String((sub && sub.id) || ''));
        parts.push(String((sub && sub.shopName) || ''));
        (Array.isArray(sub && sub.items) ? sub.items : []).forEach(item => {
            parts.push(String((item && item.name) || ''));
            parts.push(String((item && item.brand) || ''));
        });
    });
    return parts.join(' ').toLocaleLowerCase('ru-RU');
}

function orderMatchesDeliveryFilter(group) {
    if (currentOrderDeliveryFilter === 'all')
        return true;
    const method = String((group && group.deliveryMethod) || '').toLocaleLowerCase('ru-RU');
    if (currentOrderDeliveryFilter === 'pickup')
        return method === 'pickup';
    return method !== 'pickup';
}

function switchOrderTab(tab) {
    const allowed = new Set(['all', 'processing', 'delivery', 'done']);
    currentOrderTab = allowed.has(tab) ? tab : 'all';
    const tabs = {
        all: 'tabAll',
        processing: 'tabProcessing',
        delivery: 'tabDelivery',
        done: 'tabDone'
    };
    Object.entries(tabs).forEach(([key, id]) => {
        const node = document.getElementById(id);
        if (!node)
            return;
        const selected = key === currentOrderTab;
        node.classList.toggle('is-active', selected);
        node.setAttribute('aria-selected', selected ? 'true' : 'false');
    });
    hapticSelection();
    renderOrderHistory();
}

function setOrderSearch(value) {
    currentOrderSearch = String(value || '').trim().toLocaleLowerCase('ru-RU');
    const clear = document.getElementById('orderSearchClear');
    if (clear)
        clear.hidden = !currentOrderSearch;
    renderOrderHistory();
}

function clearOrderSearch() {
    currentOrderSearch = '';
    const input = document.getElementById('orderSearchInput');
    if (input)
        input.value = '';
    const clear = document.getElementById('orderSearchClear');
    if (clear)
        clear.hidden = true;
    renderOrderHistory();
}

function toggleOrderFilterSheet() {
    const overlay = document.getElementById('orderFilterOverlay');
    if (!overlay)
        return;
    const open = !overlay.classList.contains('is-open');
    overlay.classList.toggle('is-open', open);
    overlay.setAttribute('aria-hidden', open ? 'false' : 'true');
    hapticSelection();
}

function closeOrderFilterSheet() {
    const overlay = document.getElementById('orderFilterOverlay');
    if (!overlay)
        return;
    overlay.classList.remove('is-open');
    overlay.setAttribute('aria-hidden', 'true');
}

function handleOrderFilterBackdrop(event) {
    const overlay = document.getElementById('orderFilterOverlay');
    if (overlay && event && event.target === overlay)
        closeOrderFilterSheet();
}

function setOrderDeliveryFilter(value) {
    currentOrderDeliveryFilter = value === 'pickup' || value === 'delivery' ? value : 'all';
    document.querySelectorAll('[data-order-delivery-filter]').forEach(button => {
        button.classList.toggle('is-active', button.dataset.orderDeliveryFilter === currentOrderDeliveryFilter);
    });
    const dot = document.getElementById('orderFilterDot');
    if (dot)
        dot.hidden = currentOrderDeliveryFilter === 'all';
    hapticSelection();
    renderOrderHistory();
}

function resetOrderFilters() {
    currentOrderDeliveryFilter = 'all';
    document.querySelectorAll('[data-order-delivery-filter]').forEach(button => {
        button.classList.toggle('is-active', button.dataset.orderDeliveryFilter === 'all');
    });
    const dot = document.getElementById('orderFilterDot');
    if (dot)
        dot.hidden = true;
    clearOrderSearch();
    closeOrderFilterSheet();
}
function renderOrderHistoryUnsafe() {
    const container = document.getElementById('orderTabContent');
    if (!container)
        return;

    orderHistory = normalizeOrderHistoryCollection(orderHistory);

    const stateCounts = { all: orderHistory.length, processing: 0, delivery: 0, done: 0 };
    orderHistory.forEach(order => {
        const state = getOrderGroupState(order);
        if (stateCounts[state] !== undefined)
            stateCounts[state] += 1;
    });
    const countTargets = {
        allOrdersCount: stateCounts.all,
        processingOrdersCount: stateCounts.processing,
        deliveryOrdersCount: stateCounts.delivery,
        doneOrdersCount: stateCounts.done
    };
    Object.entries(countTargets).forEach(([id, value]) => {
        const target = document.getElementById(id);
        if (target)
            target.textContent = String(value);
    });

    const filtered = orderHistory.filter(order => {
        const state = getOrderGroupState(order);
        if (currentOrderTab !== 'all' && state !== currentOrderTab)
            return false;
        if (currentOrderSearch && !getOrderSearchText(order).includes(currentOrderSearch))
            return false;
        return orderMatchesDeliveryFilter(order);
    });

    if (!filtered.length) {
        const labels = {
            all: 'Заказов пока нет',
            processing: 'Заказов в обработке нет',
            delivery: 'Заказов в доставке нет',
            done: 'Завершённых заказов нет'
        };
        const filteredMode = Boolean(currentOrderSearch || currentOrderDeliveryFilter !== 'all');
        container.innerHTML = `
            <section class="nv-orders-empty">
                <span class="nv-orders-empty-icon"><i data-dz-icon="package-search" aria-hidden="true"></i></span>
                <h2>${labels[currentOrderTab] || labels.all}</h2>
                <p>${filteredMode
                    ? 'Попробуйте изменить поиск или сбросить фильтры.'
                    : 'Здесь появятся ваши покупки и их статусы.'}</p>
                ${filteredMode
                    ? '<button type="button" onclick="resetOrderFilters()">Сбросить фильтры</button>'
                    : '<button type="button" onclick="goHome()">Перейти в каталог</button>'}
            </section>`;
        if (window.DZ_ICONS)
            window.DZ_ICONS?.render(document);
        return;
    }

    const deliveryLabel = method => ({
        pickup: 'Самовывоз',
        ozon: 'Доставка Озон',
        cdek: 'СДЭК'
    }[method] || 'Получение уточняется');
    const paymentLabel = method => ({
        online: 'Онлайн',
        on_delivery: 'При получении',
        ask_seller: 'Уточнить у продавца'
    }[method] || 'Оплата уточняется');
    const shortCheckout = value => value
        ? `#${String(value).replace(/-/g, '').slice(0, 7).toUpperCase()}`
        : '';

    container.innerHTML = filtered.map(group => {
        const subOrders = Array.isArray(group.subOrders) ? group.subOrders : [];
        const groupKey = String(group.checkoutId || group.id || '');
        const itemsCount = subOrders.reduce((sum, sub) => sum + (sub.items || []).reduce((itemSum, item) => itemSum + (Number(item.qty) || 1), 0), 0);
        const shopCount = Math.max(1, Number(group.shopCount) || subOrders.length || 1);
        const cancelledOnly = isCancelledOnlyOrderGroup(group);

        const subOrdersHtml = subOrders.map(sub => {
            const statusMeta = getBuyerOrderStatusMeta(sub.status);
            const statusClass = statusMeta.className;
            const statusStep = getOrderStatusStep(sub.status);
            const cancelled = statusClass === 'order-status-cancelled';
            const cancellationContext = getOrderCancellationContext(sub);
            const contactTelegramId = getOrderSellerTelegramId(sub);
            const itemsHtml = (sub.items || []).map((item, itemIndex) => {
                const productId = resolveReviewProductId(item);
                const photoUrl = safeHttpsUrl(item.photo || (Array.isArray(item.photos) ? item.photos[0] : null));
                const variants = [item.size ? `Размер ${item.size}` : '', item.color || ''].filter(Boolean);
                const canReview = Boolean(item._reviewCompleted && productId);
                const canReturn = statusClass === 'order-status-done' && Boolean(productId);
                return `
                    <article class="nv-order-item">
                        <button class="nv-order-item-media" type="button" ${productId ? `onclick="openProductDirect(${inlineJsArg(String(productId))})"` : 'disabled'} aria-label="Открыть товар">
                            ${photoUrl
                                ? `<img src="${escHtml(photoUrl)}" alt="" loading="lazy" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><span class="nv-order-item-placeholder" hidden><i data-dz-icon="image"></i></span>`
                                : '<span class="nv-order-item-placeholder"><i data-dz-icon="image"></i></span>'}
                        </button>
                        <div class="nv-order-item-copy">
                            <strong>${escHtml(item.name || 'Товар')}</strong>
                            ${variants.length ? `<span>${escHtml(variants.join(' · '))}</span>` : ''}
                            <span>${Number(item.qty) || 1} шт. · ${Number(item.price || 0).toLocaleString()} ₽</span>
                            ${canReview ? `<button class="nv-order-review-action" type="button" onclick="openOrderItemReview(${inlineJsArg(String(item._orderId || sub.id))}, ${inlineJsArg(String(productId))})"><i data-dz-icon="star"></i>${item._reviewSaved ? 'Изменить отзыв' : 'Оценить товар'}</button>` : ''}
                            ${canReturn ? `<button class="nv-order-review-action" type="button" onclick="openReturnRequestForOrder(${inlineJsArg(String(sub.id))}, ${itemIndex})"><i data-dz-icon="rotate-ccw"></i>Возврат или обмен</button>` : ''}
                        </div>
                    </article>`;
            }).join('');

            return `
                <section class="nv-suborder">
                    <header class="nv-suborder-head">
                        <div>
                            <span>Магазин</span>
                            <strong>${escHtml(sub.shopName || 'Магазин')}</strong>
                        </div>
                        <span class="order-history-status ${statusClass}"><i data-dz-icon="${statusMeta.icon}" aria-hidden="true"></i><span>${escHtml(statusMeta.text)}</span></span>
                    </header>
                    ${cancelled ? '' : `<div class="nv-order-progress" data-step="${statusStep}" aria-label="Этап заказа: ${statusStep} из 3">
                        <span><i data-dz-icon="package-check"></i><small>В сборке</small></span>
                        <span><i data-dz-icon="truck"></i><small>Отправлен</small></span>
                        <span><i data-dz-icon="badge-check"></i><small>Завершён</small></span>
                    </div>`}
                    ${cancellationContext ? `<div class="nv-order-cancel-context"><i data-dz-icon="info" aria-hidden="true"></i><span>${escHtml(cancellationContext)}</span></div>` : ''}
                    <div class="nv-order-items">${itemsHtml}</div>
                    <footer class="nv-suborder-foot">
                        <span>Заказ ${escHtml(formatBuyerOrderNumber(sub.id))}</span>
                        <strong>${Number(sub.total || 0).toLocaleString()} ₽</strong>
                    </footer>
                    ${contactTelegramId ? `<button class="nv-order-contact" type="button" onclick="contactSellerFromOrder(${inlineJsArg(contactTelegramId)})"><i data-dz-icon="message-circle"></i>Написать продавцу</button>` : ''}
                </section>`;
        }).join('');

        const address = String(group.address || '').trim();
        return `
            <article class="nv-order-card">
                <header class="nv-order-card-head">
                    <div>
                        <span>${formatOrderHistoryDate(group.createdAt)}</span>
                        <strong>${itemsCount} ${getRussianItemWord(itemsCount)} · ${shopCount} ${shopCount === 1 ? 'магазин' : shopCount >= 2 && shopCount <= 4 ? 'магазина' : 'магазинов'}</strong>
                    </div>
                    ${group.checkoutId ? `<code>${shortCheckout(group.checkoutId)}</code>` : ''}
                </header>
                ${subOrdersHtml}
                <section class="nv-order-meta">
                    <div><i data-dz-icon="map-pin"></i><span><strong>${escHtml(deliveryLabel(group.deliveryMethod))}</strong>${address ? `<small>${escHtml(address)}</small>` : ''}</span></div>
                    <div><i data-dz-icon="credit-card"></i><span><strong>${escHtml(paymentLabel(group.paymentMethod))}</strong><small>Способ оплаты</small></span></div>
                </section>
                <footer class="nv-order-card-total">
                    <span>Итого</span>
                    <strong>${Number(group.totalAmount || group.total || 0).toLocaleString()} ₽</strong>
                </footer>
                ${getOrderGroupState(group) === 'done' ? `<button class="nv-order-repeat" type="button" onclick="repeatOrderGroup(${inlineJsArg(groupKey)})"><i data-dz-icon="${cancelledOnly ? 'shopping-bag' : 'rotate-ccw'}"></i>${cancelledOnly ? 'Добавить товары снова' : 'Повторить заказ'}</button>` : ''}
            </article>`;
    }).join('');

    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function renderOrderHistoryFailure(container, error) {
    console.error('[order-history] render isolated:', error);
    container.innerHTML = `
        <div class="order-history-error" role="status">
            <div class="order-history-error__icon" aria-hidden="true">!</div>
            <div class="order-history-error__title">Не удалось загрузить историю заказов</div>
            <div class="order-history-error__text">Каталог и остальные разделы продолжают работать.</div>
            <button type="button" class="order-history-error__retry" onclick="retryOrderHistoryRender()">Повторить</button>
        </div>`;
}
function retryOrderHistoryRender() {
    loadOrderHistory();
    renderOrderHistory();
}
function renderOrderHistory() {
    const container = document.getElementById('orderTabContent');
    if (!container)
        return;
    try {
        renderOrderHistoryUnsafe();
    }
    catch (error) {
        renderOrderHistoryFailure(container, error);
    }
}
function resolveReviewProductId(item) {
    const directId = String((item === null || item === void 0 ? void 0 : item.id) || (item === null || item === void 0 ? void 0 : item.product_id) || '').trim();
    if (directId)
        return directId;
    const productName = String((item === null || item === void 0 ? void 0 : item.name) || '').trim().toLocaleLowerCase('ru-RU');
    if (!productName)
        return null;
    const matches = (window._catalog || []).filter(product => String((product === null || product === void 0 ? void 0 : product.name) || '').trim().toLocaleLowerCase('ru-RU') === productName);
    return matches.length === 1 ? String(matches[0].id) : null;
}
function findOrderReviewItem(orderId, productId) {
    const targetOrderId = String(orderId || '');
    const targetProductId = String(productId || '');
    for (const group of (orderHistory || [])) {
        for (const sub of (group.subOrders || [])) {
            if (String(sub.id || '') !== targetOrderId)
                continue;
            const item = (sub.items || []).find(candidate => String(resolveReviewProductId(candidate) || '') === targetProductId);
            if (item)
                return { group, sub, item };
        }
    }
    return null;
}
async function openOrderItemReview(orderId, productId) {
    const target = findOrderReviewItem(orderId, productId);
    if (!target) {
        showToast('Не удалось найти товар в заказе');
        return;
    }
    const reviewInitData = await waitForTelegramSession({ timeoutMs: 5000 });
    if (!reviewInitData) {
        showToast('Не удалось получить сессию Telegram. Откройте приложение заново');
        return;
    }
    let existingReview = null;
    try {
        const { response, data, ok } = await apiJson('/reviews/check', {
            method: 'POST',
            json: {
                init_data: reviewInitData,
                items: [{ order_id: String(orderId), product_id: String(productId) }],
                // Backward compatibility during a rolling backend deployment.
                product_names: [String(target.item.name || 'Товар')]
            }
        });
        if (!ok)
            throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Review check failed: ${response.status}`);
        existingReview = ((data === null || data === void 0 ? void 0 : data.reviews) || []).find(review => String(review.order_id) === String(orderId)
            && String(review.product_id) === String(productId)) || null;
    }
    catch (error) {
        console.warn('[openOrderItemReview] review check failed', error);
    }
    const catalogProduct = getCatalogProduct(productId);
    const product = catalogProduct || {
        id: String(productId),
        name: target.item.name || 'Товар',
        photo: target.item.photo || null,
        photos: Array.isArray(target.item.photos) ? target.item.photos : []
    };
    openSingleReviewModal({ product, orderId: String(orderId), existingReview });
}
function closeReviewModal() {
    const modal = document.getElementById('rateModal');
    if (!modal)
        return;
    modal.classList.remove('is-open');
    document.body.classList.remove('nv-modal-open');
    window.setTimeout(() => modal.remove(), 180);
}
function getOrderStatusStep(status) {
    const value = String(status || '').toLocaleLowerCase('ru-RU');
    if (value.includes('отмен'))
        return 0;
    if (value.includes('выполн') || value.includes('доставл') || value.includes('заверш'))
        return 3;
    if (value.includes('отправ') || value.includes('пути'))
        return 2;
    return 1;
}
function getOrderSellerTelegramId(subOrder) {
    const direct = String(subOrder && subOrder.sellerTelegramId || '').trim();
    if (direct)
        return direct;
    const items = Array.isArray(subOrder === null || subOrder === void 0 ? void 0 : subOrder.items) ? subOrder.items : [];
    const item = items.find(candidate => candidate && candidate.seller_telegram_id);
    return item ? String(item.seller_telegram_id || '') : '';
}
async function refreshBuyerOrders() {
    const container = document.getElementById('orderTabContent');
    const refreshButton = document.getElementById('ordersRefreshButton');
    if (refreshButton && refreshButton.disabled)
        return;
    if (refreshButton) {
        refreshButton.disabled = true;
        refreshButton.classList.add('is-loading');
        refreshButton.setAttribute('aria-busy', 'true');
    }
    if (container)
        container.innerHTML = '<div class="nv-orders-loading"><span></span><span></span><span></span></div>';
    hapticImpact('light');
    try {
        await loadOrdersFromSupabase();
        renderOrderHistory();
    }
    finally {
        if (refreshButton) {
            refreshButton.disabled = false;
            refreshButton.classList.remove('is-loading');
            refreshButton.removeAttribute('aria-busy');
        }
    }
}
function findOrderGroup(groupKey) {
    const target = String(groupKey || '');
    return (orderHistory || []).find(group => String(group.checkoutId || group.id || '') === target) || null;
}
function repeatOrderGroup(groupKey) {
    const group = findOrderGroup(groupKey);
    if (!group) {
        showToast('Не удалось найти заказ');
        return;
    }
    let added = 0;
    let skipped = 0;
    for (const sub of (group.subOrders || [])) {
        for (const item of (sub.items || [])) {
            const productId = resolveReviewProductId(item);
            const product = productId ? getCatalogProduct(productId) : null;
            if (!product) {
                skipped += 1;
                continue;
            }
            const quantity = Math.max(1, Math.min(20, Number(item.qty) || 1));
            for (let index = 0; index < quantity; index += 1) {
                const before = cart.reduce((sum, candidate) => sum + (Number(candidate.qty) || 0), 0);
                addToCart(product, { size: item.size || null, color: item.color || null, silent: true });
                const after = cart.reduce((sum, candidate) => sum + (Number(candidate.qty) || 0), 0);
                if (after > before)
                    added += 1;
                else
                    skipped += 1;
            }
        }
    }
    if (!added) {
        hapticNotification('warning');
        showToast('Товары из заказа сейчас недоступны');
        return;
    }
    hapticNotification('success');
    showToast(skipped ? `Добавлено ${added}, недоступно ${skipped}` : 'Заказ добавлен в корзину');
    openCart();
}
function addOrderToHistory(order) {
    orderHistory.unshift(order);
    saveOrderHistory();
    renderOrderHistory();
}
function openProductDirect(productId) {
    const product = (window._catalog || [])
        .find(p => String(p.id) === String(productId));
    if (product) {
        openProduct(product);
        const favBtn = document.getElementById('productFavBtn');
        if (favBtn) {
            favBtn.classList.toggle('active', isFavorite(product.id));
            favBtn.onclick = onFavBtnClick;
        }
    }
}
let storageMigrationResult = { ok: false, repaired: [], backups: [], error: 'not-started' };
try {
    storageMigrationResult = window.NEVO_STORAGE.runMigrations(window.localStorage);
}
catch (error) {
    storageMigrationResult = { ok: false, repaired: [], backups: [], error: String(error && error.message ? error.message : error) };
}
if (!storageMigrationResult.ok) {
    console.warn('[storage] migration unavailable:', storageMigrationResult.error);
}
else if (storageMigrationResult.repaired.length || storageMigrationResult.backups.length) {
    console.info('[storage] migration completed', storageMigrationResult);
}
loadOrderHistory();
loadCart();
function getNotificationOrderKey(order) {
    return String((order === null || order === void 0 ? void 0 : order.id) || (order === null || order === void 0 ? void 0 : order.order_id) || (order === null || order === void 0 ? void 0 : order.createdAt) || (order === null || order === void 0 ? void 0 : order.created_at) || '');
}
function getSeenNotificationKeys() {
    try {
        const stored = JSON.parse(localStorage.getItem(NOTIFICATION_SEEN_KEY) || '[]');
        return new Set(Array.isArray(stored) ? stored.map(String) : []);
    }
    catch (_) {
        return new Set();
    }
}
function getNotificationOrders() {
    return (Array.isArray(orderHistory) ? orderHistory : [])
        .filter(order => getNotificationOrderKey(order))
        .slice()
        .sort((a, b) => {
        const aDate = new Date(a.createdAt || a.created_at || 0).getTime() || 0;
        const bDate = new Date(b.createdAt || b.created_at || 0).getTime() || 0;
        return bDate - aDate;
    })
        .slice(0, 12);
}
function updateNotificationBadge() {
    const badge = document.getElementById('notificationBadge');
    if (!badge)
        return;
    const seen = getSeenNotificationKeys();
    const unread = getNotificationOrders()
        .filter(order => !seen.has(getNotificationOrderKey(order)))
        .length;
    badge.textContent = unread > 9 ? '9+' : String(unread);
    badge.hidden = unread === 0;
}
function markCurrentNotificationsSeen() {
    const keys = getNotificationOrders()
        .map(getNotificationOrderKey)
        .filter(Boolean);
    localStorage.setItem(NOTIFICATION_SEEN_KEY, JSON.stringify(keys));
    updateNotificationBadge();
}
function createNotificationElement(order) {
    const item = document.createElement('article');
    item.className = 'notification-item';
    const icon = document.createElement('div');
    icon.className = 'notification-item-icon';
    const iconNode = document.createElement('i');
    const singleSubStatus = Array.isArray(order.subOrders) && order.subOrders.length === 1
        ? order.subOrders[0].status
        : '';
    const rawStatus = String(singleSubStatus || order.status || (order.allDone ? 'done' : 'pending'));
    const status = rawStatus === 'mixed' ? 'Статусы обновлены' : normalizeOrderHistoryStatus(rawStatus);
    const statusLower = status.toLowerCase();
    const completed = Boolean(order.allDone) || statusLower.includes('выполн') || statusLower.includes('достав') || statusLower.includes('заверш');
    iconNode.setAttribute('data-dz-icon', completed ? 'package-check' : 'package');
    icon.appendChild(iconNode);
    const body = document.createElement('div');
    body.className = 'notification-item-body';
    const top = document.createElement('div');
    top.className = 'notification-item-top';
    const title = document.createElement('strong');
    title.textContent = completed ? 'Заказ завершён' : 'Статус заказа';
    const time = document.createElement('time');
    time.textContent = formatOrderHistoryDate(order.createdAt || order.created_at);
    top.append(title, time);
    const text = document.createElement('p');
    const orderId = formatBuyerOrderNumber(order.id || order.order_id || '');
    text.textContent = `${orderId ? `Заказ ${orderId}: ` : ''}${status}`;
    const meta = document.createElement('span');
    meta.className = 'notification-item-meta';
    meta.textContent = order.summary || getOrderHistorySummary(order.items || []) || 'Подробности доступны в профиле';
    body.append(top, text, meta);
    item.append(icon, body);
    item.addEventListener('click', () => {
        closeNotifications();
        openProfile();
    });
    return item;
}
function renderNotifications() {
    var _a;
    const list = document.getElementById('notificationList');
    if (!list)
        return;
    list.replaceChildren();
    const systemItem = document.createElement('article');
    systemItem.className = 'notification-item notification-item-system';
    const systemIcon = document.createElement('div');
    systemIcon.className = 'notification-item-icon';
    const bell = document.createElement('i');
    bell.setAttribute('data-dz-icon', 'bell-ring');
    systemIcon.appendChild(bell);
    const systemBody = document.createElement('div');
    systemBody.className = 'notification-item-body';
    const systemTop = document.createElement('div');
    systemTop.className = 'notification-item-top';
    const systemTitle = document.createElement('strong');
    systemTitle.textContent = 'Всё важное — здесь';
    systemTop.appendChild(systemTitle);
    const systemText = document.createElement('p');
    systemText.textContent = 'Здесь будут появляться изменения статусов заказов и важные сообщения приложения.';
    systemBody.append(systemTop, systemText);
    systemItem.append(systemIcon, systemBody);
    list.appendChild(systemItem);
    const orders = getNotificationOrders();
    if (orders.length) {
        orders.forEach(order => list.appendChild(createNotificationElement(order)));
    }
    else {
        const empty = document.createElement('div');
        empty.className = 'notification-empty';
        const emptyIcon = document.createElement('i');
        emptyIcon.setAttribute('data-dz-icon', 'inbox');
        const emptyTitle = document.createElement('strong');
        emptyTitle.textContent = 'Новых событий пока нет';
        const emptyText = document.createElement('span');
        emptyText.textContent = 'После оформления заказа его изменения появятся здесь.';
        empty.append(emptyIcon, emptyTitle, emptyText);
        list.appendChild(empty);
    }
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function openNotifications() {
    const overlay = document.getElementById('notificationOverlay');
    if (!overlay)
        return;
    renderNotifications();
    overlay.classList.add('open');
    overlay.setAttribute('aria-hidden', 'false');
    document.body.classList.add('notification-open');
    markCurrentNotificationsSeen();
}
function closeNotifications() {
    const overlay = document.getElementById('notificationOverlay');
    if (!overlay)
        return;
    overlay.classList.remove('open');
    overlay.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('notification-open');
}
function handleNotificationBackdrop(event) {
    var _a;
    if (((_a = event.target) === null || _a === void 0 ? void 0 : _a.id) === 'notificationOverlay')
        closeNotifications();
}
document.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
        closeAllCategoriesSheet();
    }
});
// ===== НАВИГАЦИЯ =====
const NAV_VISIBLE_PAGES = new Set([
    'homePage', 'catalogHubPage', 'clothesPage', 'beautyPage', 'shoesPage',
    'accessoriesPage', 'perfumePage', 'discountsPage', 'cartPage', 'profilePage', 'sellerWorkspacePage', 'favoritesPage', 'ordersPage'
]);
const NAV_ACTIVE_KEYS = {
    homePage: 'home',
    catalogHubPage: 'catalog',
    clothesPage: 'catalog',
    beautyPage: 'catalog',
    shoesPage: 'catalog',
    accessoriesPage: 'catalog',
    perfumePage: 'catalog',
    discountsPage: 'catalog',
    cartPage: 'cart',
    profilePage: 'profile',
    sellerWorkspacePage: 'profile',
    favoritesPage: 'profile',
    ordersPage: 'orders'
};
const NAV_ICON_ANIMATION_MS = 560;
let bottomNavAnimationsBound = false;

function prefersReducedNavigationMotion() {
    return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

function findBottomNavItem(target) {
    let node = target;
    while (node && node !== document) {
        if (node.classList && node.classList.contains('nevo-ref-tabbar-item'))
            return node;
        node = node.parentNode;
    }
    return null;
}

function playBottomNavIconAnimation(navKey, options = {}) {
    const nav = document.getElementById('bottomNav');
    if (!nav || !navKey)
        return;
    const item = nav.querySelector(`.nevo-ref-tabbar-item[data-nav="${navKey}"]`);
    if (!item)
        return;
    if (options.haptic !== false)
        hapticSelection();
    if (prefersReducedNavigationMotion())
        return;
    item.classList.remove('is-animating');
    // Restart the same semantic SVG animation on repeated taps.
    void item.offsetWidth;
    item.classList.add('is-animating');
    window.clearTimeout(Number(item.dataset.animationTimer || 0));
    const timer = window.setTimeout(() => {
        item.classList.remove('is-animating');
        delete item.dataset.animationTimer;
    }, NAV_ICON_ANIMATION_MS);
    item.dataset.animationTimer = String(timer);
}

function animateBottomNavBadge(badge, nextCount) {
    if (!badge)
        return;
    const previousCount = Number(badge.dataset.count || 0);
    badge.dataset.count = String(Math.max(0, Number(nextCount) || 0));
    if (nextCount <= previousCount || prefersReducedNavigationMotion())
        return;
    badge.classList.remove('is-bumping');
    void badge.offsetWidth;
    badge.classList.add('is-bumping');
    window.setTimeout(() => badge.classList.remove('is-bumping'), 460);
}

function bindBottomNavAnimations() {
    if (bottomNavAnimationsBound)
        return;
    const nav = document.getElementById('bottomNav');
    if (!nav)
        return;
    bottomNavAnimationsBound = true;
    nav.addEventListener('click', event => {
        const item = findBottomNavItem(event.target);
        if (!item || !nav.contains(item))
            return;
        const navKey = String(item.dataset.nav || '');
        playBottomNavIconAnimation(navKey);
    });
}

if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', bindBottomNavAnimations, { once: true });
else
    bindBottomNavAnimations();
let searchQuery = '';
let searchListeningBound = false;
let searchTimer = null;
function buildOrderHistoryEntry(nameValue, phoneValue, addressValue, total, items) {
    const id = `NV-${Date.now().toString(36).toUpperCase()}`;
    const normalizedItems = normalizeOrderHistoryItems(items);
    const normalizedTotal = Number(total) || normalizedItems.reduce((sum, item) => sum + item.price * item.qty, 0);
    const firstItem = normalizedItems[0] || {};
    const status = normalizeOrderHistoryStatus('pending');
    const subOrder = {
        id,
        sellerId: firstItem.sellerId || firstItem.seller_id || null,
        shopName: firstItem.shopName || firstItem.shop_name || 'Магазин',
        items: normalizedItems,
        total: normalizedTotal,
        status,
        rawStatus: 'pending'
    };
    return {
        checkoutId: null,
        createdAt: new Date().toISOString(),
        name: nameValue,
        phone: phoneValue,
        address: addressValue,
        deliveryMethod: null,
        paymentMethod: null,
        subOrders: [subOrder],
        totalAmount: normalizedTotal,
        shopCount: 1,
        allDone: false,
        id,
        items: normalizedItems,
        total: normalizedTotal,
        status,
        summary: getOrderHistorySummary(normalizedItems)
    };
}
function updatePage(pageId) {
    const pageIds = [
        'homePage', 'catalogHubPage', 'clothesPage', 'beautyPage', 'shoesPage',
        'accessoriesPage', 'perfumePage', 'dynamicCategoryPage', 'discountsPage', 'favoritesPage', 'profilePage',
        'sellerWorkspacePage', 'ordersPage', 'returnsPage', 'searchPage',
        'productPage', 'cartPage', 'orderPage', 'orderSuccessPage'
    ];

    pageIds.forEach(id => {
        const el = document.getElementById(id);
        if (!el)
            return;
        const active = id === pageId;
        el.hidden = !active;
        el.style.display = active ? 'block' : 'none';
        el.setAttribute('aria-hidden', active ? 'false' : 'true');
    });

    syncBottomNavState(pageId);
    updateTelegramBackButton(pageId);
    updateProductActionBar(pageId === 'productPage');

    if (pageId === 'searchPage')
        document.body.classList.add('search-mode');
    else
        document.body.classList.remove('search-mode');

    if (pageId === 'profilePage')
        renderOrderHistory();

    requestAnimationFrame(resetBuyerHorizontalViewport);
}
function showPage(pageId) {
    updatePage(pageId);
}
function goHome() {
    applyTheme();
    document.body.classList.remove('search-mode');
    document.getElementById('toast').style.display = 'none';
    currentCategory = null;
    currentProduct = null;
    updatePage('homePage');
}
function openAllShops() {
    window.location.href = DZ_PREVIEW_MODE ? '/index.html' : 'https://sella-chi.vercel.app';
}
function openHomePage() {
    applyTheme();
    document.body.classList.remove('search-mode');
    currentCategory = null;
    currentProduct = null;
    updatePage('homePage');
}
function openCatalog() {
    applyTheme();
    document.body.classList.remove('search-mode');
    currentCategory = 'catalog';
    currentProduct = null;
    updatePage('catalogHubPage');
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
function openSearch() {
    currentCategory = null;
    currentProduct = null;
    const input = document.getElementById('searchInput');
    // Фокус ДО смены страницы — на мобильных focus работает только синхронно в обработчике тапа
    if (input) {
        input.value = searchQuery;
        try {
            input.focus({ preventScroll: true });
        }
        catch (e) {
            try {
                input.focus();
            }
            catch (_) { }
        }
    }
    document.body.classList.add('search-mode');
    updatePage('searchPage');
    // Повторный фокус после рендера страницы (подстраховка)
    if (input) {
        requestAnimationFrame(() => { try {
            input.focus({ preventScroll: true });
        }
        catch (e) { } });
    }
    renderSearchResults(getSearchMatches(searchQuery), searchQuery);
    syncFullSearchClearButton();
    hapticSelection();
}
function closeSearch() {
    const input = document.getElementById('searchInput');
    if (input)
        input.blur();
    document.body.classList.remove('search-mode');
    goHome();
}
function openCart() {
    applyTheme();
    hideCartToast();
    updatePage('cartPage');
    const cp = document.getElementById('cartPage');
    if (cp)
        cp.style.display = 'block';
    renderCart();
    resetReferenceViewport('cartPage');
}
function renderProfileAvatar(user) {
    const avatarEl = document.getElementById('profileAvatar');
    if (!avatarEl)
        return;
    avatarEl.replaceChildren();
    const initials = String((user === null || user === void 0 ? void 0 : user.first_name) || '?').trim().slice(0, 1).toUpperCase() || '?';
    const photoUrl = String((user === null || user === void 0 ? void 0 : user.photo_url) || '').trim();
    if (photoUrl) {
        try {
            const parsed = new URL(photoUrl);
            if (parsed.protocol === 'https:' || parsed.protocol === 'http:') {
                const image = document.createElement('img');
                image.alt = '';
                image.decoding = 'async';
                image.referrerPolicy = 'no-referrer';
                image.src = parsed.href;
                image.addEventListener('error', () => {
                    avatarEl.replaceChildren(document.createTextNode(initials));
                }, { once: true });
                avatarEl.appendChild(image);
                return;
            }
        }
        catch (_) { }
    }
    avatarEl.textContent = initials;
}
let profileNotificationPreferenceEnabled = true;
let profileNotificationPreferenceLoaded = false;
let profileNotificationMutationPending = false;

function syncProfileWriteAccessUI(options = {}) {
    const row = document.getElementById('profileWriteAccessCard');
    const toggle = document.getElementById('profileNotificationToggle');
    const switchLabel = document.getElementById('profileNotificationSwitch');
    const webApp = getMarketplaceWebApp();
    const supported = typeof (webApp === null || webApp === void 0 ? void 0 : webApp.requestWriteAccess) === 'function';
    const writeAccessGranted = options.granted === true
        || (typeof hasTelegramWriteAccess === 'function' && hasTelegramWriteAccess());
    const loading = options.loading === true || profileNotificationMutationPending;
    const effectiveEnabled = supported
        && writeAccessGranted
        && profileNotificationPreferenceEnabled;
    if (row) {
        row.classList.toggle('is-enabled', effectiveEnabled);
        row.classList.toggle('is-unsupported', !supported);
        row.classList.toggle('is-loading', loading || !profileNotificationPreferenceLoaded);
    }
    if (toggle) {
        toggle.checked = effectiveEnabled;
        toggle.disabled = !supported || loading || !profileNotificationPreferenceLoaded;
        toggle.setAttribute('aria-checked', effectiveEnabled ? 'true' : 'false');
    }
    if (switchLabel) {
        switchLabel.classList.toggle('is-disabled', !supported);
        switchLabel.title = supported
            ? (effectiveEnabled ? 'Выключить уведомления DZ' : 'Включить уведомления DZ')
            : 'Обновите Telegram для этой функции';
    }
}

async function loadProfileNotificationPreference(initData) {
    const session = String(initData || getTelegramInitData() || '').trim();
    if (!session) {
        profileNotificationPreferenceLoaded = true;
        syncProfileWriteAccessUI();
        return;
    }
    try {
        const { response, data, ok } = await apiJson('/notification-preferences', {
            method: 'POST',
            json: { init_data: session }
        });
        if (!ok) {
            if (response.status !== 503)
                console.warn('[profile] notification preference rejected:', response.status, data);
            throw new Error('Notification preference unavailable');
        }
        profileNotificationPreferenceEnabled = data.order_updates_enabled !== false;
    }
    catch (error) {
        console.warn('[profile] notification preference failed:', error);
        profileNotificationPreferenceEnabled = true;
    }
    finally {
        profileNotificationPreferenceLoaded = true;
        syncProfileWriteAccessUI();
    }
}

async function saveProfileNotificationPreference(enabled) {
    const initData = String(getTelegramInitData() || '').trim();
    if (!initData)
        throw new Error('Telegram session unavailable');
    const { response, data, ok } = await apiJson('/notification-preferences', {
        method: 'POST',
        json: {
            init_data: initData,
            order_updates_enabled: enabled === true
        }
    });
    if (!ok)
        throw new Error((data === null || data === void 0 ? void 0 : data.error) || `HTTP ${response.status}`);
    profileNotificationPreferenceEnabled = data.order_updates_enabled !== false;
    profileNotificationPreferenceLoaded = true;
    return profileNotificationPreferenceEnabled;
}

async function requestProfileWriteAccess() {
    if (typeof requestTelegramWriteAccess !== 'function') {
        syncProfileWriteAccessUI();
        showToast('Обновите Telegram для этой функции');
        return false;
    }
    if (typeof hasTelegramWriteAccess === 'function' && hasTelegramWriteAccess())
        return true;
    hapticImpact('light');
    const result = await requestTelegramWriteAccess();
    if (!result.supported) {
        hapticNotification('warning');
        showToast('Обновите Telegram для этой функции');
        return false;
    }
    if (!result.granted) {
        hapticNotification('warning');
        showToast('Разрешение не выдано');
        return false;
    }
    return true;
}

async function toggleProfileNotifications(enabled) {
    if (profileNotificationMutationPending)
        return;
    const previousPreference = profileNotificationPreferenceEnabled;
    profileNotificationPreferenceEnabled = enabled === true;
    profileNotificationMutationPending = true;
    syncProfileWriteAccessUI({ loading: true });
    try {
        if (enabled) {
            const granted = await requestProfileWriteAccess();
            if (!granted) {
                profileNotificationPreferenceEnabled = previousPreference;
                return;
            }
        }
        await saveProfileNotificationPreference(enabled);
        hapticNotification('success');
        showToast(enabled ? 'Уведомления включены' : 'Уведомления выключены');
    }
    catch (error) {
        profileNotificationPreferenceEnabled = previousPreference;
        console.warn('[profile] notification toggle failed:', error);
        hapticNotification('warning');
        showToast('Не удалось изменить уведомления');
    }
    finally {
        profileNotificationMutationPending = false;
        syncProfileWriteAccessUI();
    }
}

function getSellerPlanLabel(plan) {
    const key = String(plan || 'free').trim().toLowerCase();
    return ({
        free: 'Старт',
        business: 'Бизнес',
        basic: 'Бизнес',
        pro: 'Pro',
        vip: 'VIP'
    })[key] || 'Старт';
}
function formatSellerProfileDate(value) {
    const date = new Date(value || 0);
    if (!value || Number.isNaN(date.getTime()))
        return '';
    return date.toLocaleDateString('ru-RU', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
    });
}
function formatSellerMetric(value, options = {}) {
    const number = Number(value || 0);
    if (!Number.isFinite(number))
        return '0';
    if (options.currency) {
        if (Math.abs(number) >= 1000000)
            return `${(number / 1000000).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} млн ₽`;
        if (Math.abs(number) >= 1000)
            return `${Math.round(number / 1000).toLocaleString('ru-RU')} тыс. ₽`;
        return `${Math.round(number).toLocaleString('ru-RU')} ₽`;
    }
    if (Math.abs(number) >= 1000000)
        return `${(number / 1000000).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} млн`;
    if (Math.abs(number) >= 1000)
        return `${(number / 1000).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} тыс.`;
    return Math.round(number).toLocaleString('ru-RU');
}
function renderSellerProfileLogo(seller) {
    const target = document.getElementById('profileSellerLogo');
    if (!target)
        return;
    const identity = window.DZ_SELLER_IDENTITY;
    if (!identity || typeof identity.render !== 'function') {
        target.replaceChildren();
        return;
    }
    identity.render(target, seller);
}
function renderSellerWorkspace(seller) {
    if (!seller)
        return;
    window._currentSellerProfile = seller;
    const block = document.getElementById('profileSellerBlock');
    const hero = document.getElementById('profileSellerHero');
    const name = document.getElementById('profileSellerName');
    const meta = document.getElementById('profileSellerMeta');
    const statusText = document.getElementById('profileSellerStatusText');
    const statusDot = document.getElementById('profileSellerStatusDot');
    const planBadge = document.getElementById('profileSellerPlanBadge');
    const plan = String(seller.plan || 'free').trim().toLowerCase();
    const planLabel = getSellerPlanLabel(plan);
    const active = seller.active === true && String(seller.status || 'active').toLowerCase() === 'active';
    const expiry = formatSellerProfileDate(seller.plan_expires_at);
    const slug = String(seller.slug || '').trim();
    if (block)
        block.style.display = 'block';
    syncProfileRoleTabs({ hasSeller: true, restore: true });
    if (hero) {
        hero.dataset.plan = plan;
        hero.classList.toggle('is-inactive', !active);
    }
    if (name)
        name.textContent = String(seller.shop_name || 'Мой магазин');
    if (meta) {
        meta.textContent = slug ? `@${slug}` : 'Витрина продавца DZ';
    }
    if (statusText)
        statusText.textContent = active ? 'Онлайн' : 'Требует внимания';
    if (statusDot)
        statusDot.classList.toggle('is-inactive', !active);
    if (planBadge) {
        planBadge.textContent = planLabel;
        planBadge.dataset.plan = plan;
    }
    renderSellerProfileLogo(seller);
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function setSellerMetric(id, value) {
    const target = document.getElementById(id);
    if (target)
        target.textContent = value;
}
async function loadSellerProfileMetrics(seller) {
    const initData = getTelegramInitData();
    if (!initData || !(seller === null || seller === void 0 ? void 0 : seller.id))
        return;
    setSellerMetric('profileSellerProducts', '…');
    setSellerMetric('profileSellerOrders', '…');
    setSellerMetric('profileSellerRevenue', '…');
    setSellerMetric('profileSellerViews', '…');
    try {
        const { response, data, ok } = await apiJson('/seller-analytics', {
            method: 'POST',
            json: {
                init_data: initData,
                seller_id: seller.id
            }
        });
        if (!ok) {
            if (response.status !== 404)
                console.warn('[profile] seller analytics rejected:', response.status, data);
            throw new Error('Seller analytics unavailable');
        }
        const summary = data.summary || {};
        const productStats = data.product_stats || {};
        setSellerMetric('profileSellerProducts', formatSellerMetric(Object.keys(productStats).length));
        setSellerMetric('profileSellerOrders', formatSellerMetric(summary.orders));
        setSellerMetric('profileSellerRevenue', formatSellerMetric(summary.revenue, { currency: true }));
        setSellerMetric('profileSellerViews', formatSellerMetric(summary.views));
    }
    catch (error) {
        console.warn('[profile] seller metrics failed:', error);
        setSellerMetric('profileSellerProducts', '—');
        setSellerMetric('profileSellerOrders', '—');
        setSellerMetric('profileSellerRevenue', '—');
        setSellerMetric('profileSellerViews', '—');
    }
}
function shareCurrentSellerShop() {
    const slug = String((window._currentSellerProfile === null || window._currentSellerProfile === void 0 ? void 0 : window._currentSellerProfile.slug) || '').trim();
    if (!slug) {
        showToast('Ссылка магазина ещё не готова');
        return;
    }
    shareShopBySlug(slug);
}
const PROFILE_ROLE_STORAGE_KEY = 'nevo_profile_role';
const profileRoleScrollPositions = { personal: 0, shop: 0 };
let profileSellerVerified = false;

function readProfileRolePreference() {
    try {
        return localStorage.getItem(PROFILE_ROLE_STORAGE_KEY) === 'shop' ? 'shop' : 'personal';
    }
    catch (_) {
        return 'personal';
    }
}

function resetReferenceViewport(pageId) {
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
            document.documentElement.scrollLeft = 0;
            document.body.scrollLeft = 0;
            const page = document.getElementById(pageId);
            if (page) {
                page.scrollTop = 0;
                page.scrollLeft = 0;
            }
        });
    });
}

function openReferencePlaceholder(label) {
    hapticSelection();
    showToast(`«${String(label || 'Раздел')}» — в разработке`);
}

function openSellerWorkspace() {
    if (!profileSellerVerified) {
        showToast('Магазин продавца ещё не доступен');
        return;
    }
    currentCategory = null;
    currentProduct = null;
    updatePage('sellerWorkspacePage');
    resetReferenceViewport('sellerWorkspacePage');
    hapticSelection();
}

function setProfileRoleTab(tab, options = {}) {
    if (tab === 'shop') {
        openSellerWorkspace();
        return;
    }
    const page = document.getElementById('profilePage');
    if (page)
        page.dataset.profileRole = 'personal';
}

function syncProfileRoleTabs(options = {}) {
    profileSellerVerified = options.hasSeller === true;
    const entry = document.getElementById('profileSellerEntry');
    if (entry)
        entry.hidden = !profileSellerVerified;
    const page = document.getElementById('profilePage');
    if (page)
        page.dataset.profileRole = 'personal';
}

async function openProfile() {
    currentCategory = null;
    currentProduct = null;
    updatePage('profilePage');
    resetReferenceViewport('profilePage');
    const profilePage = document.getElementById('profilePage');
    if (profilePage)
        profilePage.classList.add('is-profile-loading');
    const profileLoadingGuard = window.setTimeout(() => {
        if (profilePage)
            profilePage.classList.remove('is-profile-loading');
    }, 20000);
    const profileName = document.getElementById('profileName');
    const profileUsername = document.getElementById('profileUsername');
    if (profileName && profileName.textContent.trim() === 'Профиль')
        profileName.textContent = 'Загружаем профиль';
    if (profileUsername && !profileUsername.textContent)
        profileUsername.textContent = 'Проверяем Telegram-сессию';
    const telegramContext = await getMarketplaceTelegramContext({ force: true, timeoutMs: 12000 });
    const profileInitData = telegramContext.initData
        || getTelegramInitData()
        || await waitForTelegramSession({ timeoutMs: 12000, intervalMs: 80 });
    const tgU = getTelegramUser() || telegramContext.user;
    if (tgU) {
        const nameEl = document.getElementById('profileName');
        const usernameEl = document.getElementById('profileUsername');
        if (nameEl)
            nameEl.textContent = tgU.first_name + (tgU.last_name ? ' ' + tgU.last_name : '');
        if (usernameEl)
            usernameEl.textContent = tgU.username ? '@' + tgU.username : 'Аккаунт Telegram';
        renderProfileAvatar(tgU);
    }
    profileNotificationPreferenceLoaded = false;
    syncProfileWriteAccessUI();
    const notificationPreferenceTask = loadProfileNotificationPreference(profileInitData);
    // Only validated initData is authoritative. Client-side user parsing may be
    // late or unavailable and must never suppress backend session verification.
    if (!tgUserId)
        tgUserId = getTelegramUserId();
    // Seller and superadmin controls come from one backend-verified session.
    // Browser-side Telegram IDs are never an authorization source.
    const superAdminBlock = document.getElementById('profileSuperAdminBlock');
    const sellerBlock = document.getElementById('profileSellerBlock');
    if (superAdminBlock)
        superAdminBlock.style.display = 'none';
    if (sellerBlock)
        sellerBlock.style.display = 'none';
    syncProfileRoleTabs({ hasSeller: false, restore: false });
    if (profileInitData) {
        const sellerTask = apiJsonWithRetry('/verify-seller', {
            method: 'POST',
            json: { init_data: profileInitData }
        }, 2);
        const superadminTask = apiJsonWithRetry('/superadmin-data', {
            method: 'POST',
            json: { init_data: profileInitData }
        }, 2);
        const [sellerResult, superadminResult] = await Promise.allSettled([
            sellerTask,
            superadminTask
        ]);
        let verifiedByBackend = false;
        let verifiedTelegramId = null;
        if (sellerResult.status === 'fulfilled') {
            const { response, data, ok } = sellerResult.value;
            if (ok && (data === null || data === void 0 ? void 0 : data.seller)) {
                verifiedByBackend = true;
                verifiedTelegramId = data.telegram_id || verifiedTelegramId;
                const sellerData = data.seller;
                renderSellerWorkspace(sellerData);
                loadSellerProfileMetrics(sellerData).catch(error => {
                    console.warn('[profile] seller metrics task failed:', error);
                });
            }
            else if (response.status !== 404) {
                console.error('[profile] verify-seller rejected:', response.status, data);
            }
        }
        else {
            console.error('[profile] verify-seller failed:', sellerResult.reason);
        }
        if (superadminResult.status === 'fulfilled') {
            const { response, data, ok } = superadminResult.value;
            if (ok) {
                verifiedByBackend = true;
                if (superAdminBlock)
                    superAdminBlock.style.display = 'block';
            }
            else if (response.status !== 403) {
                console.error('[profile] superadmin verification rejected:', response.status, data);
            }
        }
        else {
            console.error('[profile] superadmin verification failed:', superadminResult.reason);
        }
        tgUserId = verifiedTelegramId
            ? String(verifiedTelegramId)
            : (getTelegramUserId() || tgUserId);
        if (!verifiedByBackend) {
            const usernameEl = document.getElementById('profileUsername');
            if (usernameEl && !usernameEl.textContent) {
                usernameEl.textContent = 'Не удалось подтвердить Telegram-сессию';
            }
        }
    }
    else {
        console.warn('[profile] Telegram initData is unavailable');
        const nameEl = document.getElementById('profileName');
        const usernameEl = document.getElementById('profileUsername');
        if (nameEl)
            nameEl.textContent = 'Профиль';
        if (usernameEl)
            usernameEl.textContent = 'Повторяем подключение к Telegram…';
        scheduleMarketplaceRecovery('profile-session-missing');
    }
    renderThemePicker();
    const profileTasks = await Promise.allSettled([
        loadOrdersFromSupabase(),
        loadFavorites(),
        notificationPreferenceTask
    ]);
    profileTasks.forEach(result => {
        if (result.status === 'rejected')
            console.warn('[profile] optional profile data failed:', result.reason);
    });
    renderOrderHistory();
    updateProfileFavCount();
    updateProfileOrderCount();
    window.clearTimeout(profileLoadingGuard);
    if (profilePage)
        profilePage.classList.remove('is-profile-loading');
}
async function loadOrdersFromSupabase() {
    var _a, _b;
    try {
        if (!hasTelegramSession())
            return;
        const res = await apiFetch('/my-orders', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ init_data: getTelegramInitData() })
        });
        if (!res.ok)
            return;
        const result = await res.json();
        if (!result.ok || !result.orders)
            return;
        // Visible order status normalization is owned by NEVO_STORAGE.
        // === ГРУППИРОВКА ПО checkout_id ===
        // Заказы с одним checkout_id (один акт оформления) → объединяем
        // в одну родительскую карточку с массивом sub-orders по магазинам.
        // Старые заказы без checkout_id → каждый сам себе родитель (legacy).
        const groups = new Map();
        for (const order of result.orders) {
            const key = order.checkout_id || `legacy_${order.id}`;
            const reviewCompleted = ['done', 'Выполнен', '✔️ Выполнен'].includes(String(order.status || ''));
            const subOrder = {
                id: order.id,
                sellerId: order.seller_id,
                sellerTelegramId: order.seller_telegram_id,
                shopName: order.shop_name || ((_b = (_a = order.items) === null || _a === void 0 ? void 0 : _a[0]) === null || _b === void 0 ? void 0 : _b.shop_name) || 'Магазин',
                items: (order.items || []).map(item => (Object.assign(Object.assign({}, item), { _orderId: String(order.id || ''), _sellerId: String(order.seller_id || ''), _reviewCompleted: reviewCompleted }))),
                total: order.total,
                status: normalizeOrderHistoryStatus(order.status),
                rawStatus: order.status,
                inventoryReleaseReason: String(order.inventory_release_reason || '').trim()
            };
            if (!groups.has(key)) {
                groups.set(key, {
                    checkoutId: order.checkout_id || null,
                    createdAt: order.created_at,
                    name: order.buyer_name,
                    phone: order.buyer_phone,
                    address: order.buyer_address,
                    deliveryMethod: order.delivery_method,
                    paymentMethod: order.payment_method,
                    subOrders: [],
                    totalAmount: 0
                });
            }
            const g = groups.get(key);
            g.subOrders.push(subOrder);
            g.totalAmount += Number(subOrder.total) || 0;
            if (!g.createdAt || order.created_at < g.createdAt)
                g.createdAt = order.created_at;
        }
        orderHistory = Array.from(groups.values()).map(g => {
            const allDone = g.subOrders.every(s => isOrderHistoryDoneStatus(s.status));
            const flatStatus = g.subOrders.length === 1 ? g.subOrders[0].status : 'mixed';
            return {
                // Новые поля для объединённой карточки
                checkoutId: g.checkoutId,
                createdAt: g.createdAt,
                name: g.name,
                phone: g.phone,
                address: g.address,
                deliveryMethod: g.deliveryMethod,
                paymentMethod: g.paymentMethod,
                subOrders: g.subOrders,
                totalAmount: g.totalAmount,
                shopCount: g.subOrders.length,
                allDone: allDone,
                // Совместимость со старым рендером (пока Заход 3 не сделаем)
                id: g.subOrders[0].id,
                items: g.subOrders.flatMap(s => s.items),
                total: g.totalAmount,
                status: flatStatus,
                summary: g.subOrders.flatMap(s => s.items).map(i => `${i.name} × ${i.qty}`).join(', ')
            };
        }).sort((a, b) => (b.createdAt || '').localeCompare(a.createdAt || ''));
        saveOrderHistory();
        renderOrderHistory();
        updateProfileOrderCount();
    }
    catch (e) {
        console.warn('[loadOrdersFromSupabase]', e);
    }
}
function goBack() {
    var _a;
    const sellerWorkspacePage = document.getElementById('sellerWorkspacePage');
    if (sellerWorkspacePage && sellerWorkspacePage.style.display !== 'none') {
        openProfile();
        return;
    }
    if ((_a = document.getElementById('allCategoriesOverlay')) === null || _a === void 0 ? void 0 : _a.classList.contains('open')) {
        closeAllCategoriesSheet();
        return;
    }
    if (buyNowMode && currentCategory === 'order') {
        const returnCategory = buyNowReturnCategory;
        restoreBuyNowCart();
        currentCategory = returnCategory;
        currentProduct = window._openProduct || currentProduct;
        updatePage('productPage');
        return;
    }
    if (currentProduct) {
        currentProduct = null;
        if (currentCategory === 'search') {
            openSearch();
            restoreProductReturnPosition('searchPage');
        }
        else if (currentCategory === 'favorites') {
            updatePage('favoritesPage');
            renderFavoritesPage();
            restoreProductReturnPosition('favoritesPage');
        }
        else if (window._cartReturnToCart) {
            window._cartReturnToCart = false;
            currentCategory = null;
            openCart();
        }
        else if (currentCategory === 'clothes') {
            updatePage('clothesPage');
            restoreProductReturnPosition('clothesPage');
        }
        else if (currentCategory === 'beauty') {
            updatePage('beautyPage');
            restoreProductReturnPosition('beautyPage');
        }
        else if (currentCategory === 'shoes') {
            updatePage('shoesPage');
            restoreProductReturnPosition('shoesPage');
        }
        else if (currentCategory === 'accessories') {
            updatePage('accessoriesPage');
            restoreProductReturnPosition('accessoriesPage');
        }
        else if (currentCategory === 'perfume') {
            updatePage('perfumePage');
            restoreProductReturnPosition('perfumePage');
        }
        else if (currentCategory === 'discounts') {
            updatePage('discountsPage');
            renderDiscountsPage();
            restoreProductReturnPosition('discountsPage');
        }
        else if (buyerCategoryPageId(currentCategory) === 'dynamicCategoryPage') {
            configureDynamicCategoryPage(currentCategory);
            updatePage('dynamicCategoryPage');
            loadProducts(currentCategory);
            restoreProductReturnPosition('dynamicCategoryPage');
        }
        else {
            openHomePage();
            restoreProductReturnPosition('homePage');
        }
    }
    else if (currentCategory === 'order') {
        currentCategory = null;
        openCart();
    }
    else if (currentCategory === 'orders') {
        currentCategory = null;
        openProfile();
    }
    else if (currentCategory === 'discounts') {
        closeDiscountsLanding();
    }
    else {
        openHomePage();
    }
}
function searchMediaUrl(value) {
    const raw = String(value || '').trim();
    if (!raw)
        return '';
    if (raw.charAt(0) === '/' && raw.charAt(1) !== '/') {
        try {
            return new URL(raw, window.location.origin).href;
        }
        catch (_) {
            return '';
        }
    }
    return safeHttpsUrl(raw);
}
function getSearchCategoryModels() {
    const products = Array.isArray(window._catalog) ? window._catalog : [];
    const api = window.DZ_HOME_V2;
    const list = api && typeof api.deriveCategoryModel === 'function'
        ? (api.deriveCategoryModel(products, 'all') || [])
        : [];
    const visible = list.filter(category => category && category.key && Number(category.count) > 0);
    if (visible.length)
        return visible;
    const seen = new Set();
    const fallback = [];
    products.forEach(item => {
        const key = String((item && item.category) || '').trim();
        if (!key || seen.has(key))
            return;
        seen.add(key);
        fallback.push({
            key: key,
            label: typeof formatCategoryLabel === 'function' ? formatCategoryLabel(key) : key,
            count: products.filter(product => String((product && product.category) || '') === key).length,
            image: '',
        });
    });
    return fallback;
}
function getSearchStoreModels() {
    const products = Array.isArray(window._catalog) ? window._catalog : [];
    const api = window.DZ_HOME_V2;
    if (api && typeof api.deriveStoreModel === 'function')
        return api.deriveStoreModel(products, 'all') || [];
    return [];
}
function getPopularSearchQueries() {
    const candidates = ['Кроссовки', 'Худи', 'Сумка', 'Парфюм', 'Косметика', 'Лукбук'];
    return candidates.filter(term => getSearchMatches(term).length > 0);
}
function getPopularSearchProducts(limit) {
    const products = Array.isArray(window._catalog) ? window._catalog : [];
    return products.filter(item => item && item.id && item.name).slice(0, limit || 6);
}
function openSearchLandingProduct(productId) {
    hapticSelection();
    const item = (Array.isArray(window._catalog) ? window._catalog : []).find(product => String(product.id) === String(productId));
    if (!item)
        return;
    const input = document.getElementById('searchInput');
    if (input) {
        input.blur();
        input.readOnly = true;
        setTimeout(() => { input.readOnly = false; }, 150);
    }
    document.body.classList.remove('search-mode');
    const searchPage = document.getElementById('searchPage');
    if (searchPage)
        searchPage.style.display = 'none';
    currentCategory = 'search';
    captureProductReturnState('searchPage', 'search');
    openProductDetail(item);
}
function renderSearchLanding(results) {
    const categories = getSearchCategoryModels();
    const popular = getPopularSearchQueries();
    const popularProducts = getPopularSearchProducts(6);
    const popularProductCards = popularProducts.map(item => {
        const imageUrl = safeHttpsUrl(item.photo || ((item.photos || [])[0] || ''));
        const categoryLabel = typeof formatCategoryLabel === 'function'
            ? formatCategoryLabel(item.category)
            : String(item.category || 'Каталог');
        return `
            <div class="search-result-card" onclick="openSearchLandingProduct(${inlineJsArg(item.id)})">
                <div class="search-result-img">
                    ${imageUrl
                        ? `<img src="${escHtml(imageUrl)}" alt="${escHtml(item.name || 'Товар')}" loading="lazy">`
                        : `<div class="home-pick-placeholder">${escHtml(item.icon || '•')}</div>`}
                </div>
                <div class="search-result-body">
                    <div class="search-result-tag">${escHtml(categoryLabel)}</div>
                    ${item.brand ? `<div class="product-brand">${escHtml(item.brand)}</div>` : ''}
                    <div class="search-result-name">${escHtml(item.name || 'Товар')}</div>
                    <div class="search-result-price">${Number(item.price || 0).toLocaleString('ru-RU')} ₽</div>
                </div>
                <span class="search-result-chevron" aria-hidden="true">›</span>
            </div>`;
    }).join('');
    const categoryCards = categories.map(category => {
        const image = searchMediaUrl(category.image);
        return `
            <button class="search-landing-category" type="button" onclick="runSearchSuggestion(${inlineJsArg(category.label)})">
                <span class="search-landing-category-media">
                    ${image ? `<img src="${escHtml(image)}" alt="" loading="lazy">` : `<i data-dz-icon="shopping-bag"></i>`}
                </span>
                <span class="search-landing-category-name">${escHtml(category.label)}</span>
                <span class="search-landing-category-count">${escHtml(formatProductCount(category.count))}</span>
            </button>`;
    }).join('');
    results.innerHTML = `
        <div class="search-landing">
            <section class="search-landing-block" aria-label="Категории">
                <div class="search-landing-head">
                    <h2>Категории</h2>
                    <button class="search-landing-all" type="button" onclick="openAllCategoriesSheet()">Все категории ›</button>
                </div>
                <div class="search-landing-categories">${categoryCards || '<div class="search-landing-empty">Категории появятся после загрузки каталога</div>'}</div>
            </section>
            <section class="search-landing-block" aria-label="Популярные товары">
                <div class="search-landing-head"><h2>Популярные товары</h2></div>
                ${popularProducts.length
                    ? `<div class="search-results-grid">${popularProductCards}</div>`
                    : '<div class="search-landing-empty">Товары появятся после загрузки каталога</div>'}
            </section>
            <section class="search-landing-block" aria-label="Популярные запросы">
                <div class="search-landing-head"><h2>Популярные запросы</h2></div>
                ${popular.length
                    ? `<div class="search-suggestions search-landing-chips">${popular.map(term => `<button class="search-suggestion-chip" type="button" onclick="runSearchSuggestion(${inlineJsArg(term)})">${escHtml(term)}</button>`).join('')}</div>`
                    : '<div class="search-landing-empty">Популярные запросы появятся после загрузки каталога</div>'}
            </section>
        </div>`;
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function openSearchCategory(key) {
    if (!key)
        return;
    hapticSelection();
    document.body.classList.remove('search-mode');
    const searchPage = document.getElementById('searchPage');
    if (searchPage)
        searchPage.style.display = 'none';
    if (typeof openCategory === 'function')
        openCategory(key);
}
function openSearchStore(slug) {
    if (!slug)
        return;
    hapticSelection();
    document.body.classList.remove('search-mode');
    const searchPage = document.getElementById('searchPage');
    if (searchPage)
        searchPage.style.display = 'none';
    const routing = window.DZ_STORES_ROUTING;
    if (routing && typeof routing.openStorefront === 'function') {
        Promise.resolve(routing.openStorefront({ slug: slug }, { origin: 'search' })).catch(() => { });
        return;
    }
    if (typeof openAllShops === 'function')
        openAllShops();
}
function renderSearchResults(items, query) {
    const results = document.getElementById('searchResults');
    if (!results)
        return;
    const list = items || [];
    const text = String(query || '').trim();
    if (!text) {
        renderSearchLanding(results);
        return;
    }
    const normalizedQuery = normalizeSearchQuery(text);
    const categories = getSearchCategoryModels().filter(category => {
        const label = normalizeSearchQuery(category.label);
        const key = normalizeSearchQuery(category.key);
        return label.includes(normalizedQuery) || key.includes(normalizedQuery);
    });
    const stores = getSearchStoreModels().filter(store => {
        const name = normalizeSearchQuery(store && store.name);
        const slug = normalizeSearchQuery(store && store.slug);
        return name.includes(normalizedQuery) || slug.includes(normalizedQuery);
    });
    if (!list.length && !categories.length && !stores.length) {
        results.innerHTML = `
            <div class="search-result-empty">
                <div class="search-result-empty-icon"><i data-dz-icon="package-search"></i></div>
                <div class="search-result-empty-title">Ничего не найдено</div>
                <div class="search-result-empty-text">Проверьте написание или попробуйте более общий запрос.</div>
                <div class="search-suggestions">
                    <button class="search-suggestion-chip" type="button" onclick="clearFullSearch()">Очистить поиск</button>
                </div>
            </div>
        `;
        if (window.DZ_ICONS)
            window.DZ_ICONS?.render(document);
        return;
    }
    const total = list.length + categories.length + stores.length;
    const countLabel = total === 1 ? '1 результат' : `${total} результатов`;
    const productSection = list.length
        ? `
            <section class="search-group" aria-label="Товары">
                <div class="search-group-title">Товары <span class="search-group-count">${list.length}</span></div>
                <div class="search-results-grid">
                    ${list.map((item, index) => {
                        const imageUrl = safeHttpsUrl(item.photo || ((item.photos || [])[0] || ''));
                        const categoryLabel = typeof formatCategoryLabel === 'function'
                            ? formatCategoryLabel(item.category)
                            : String(item.category || 'Каталог');
                        const favorite = isFavorite(item.id);
                        return `
                            <div class="search-result-card" onclick="openSearchResult(${index})">
                                <div class="search-result-img">
                                    ${imageUrl
                                        ? `<img src="${escHtml(imageUrl)}" alt="${escHtml(item.name || 'Товар')}" loading="lazy">`
                                        : `<div class="home-pick-placeholder">${escHtml(item.icon || '•')}</div>`}
                                </div>
                                <div class="search-result-body">
                                    <div class="search-result-tag">${escHtml(categoryLabel)}</div>
                                    ${item.brand ? `<div class="product-brand">${escHtml(item.brand)}</div>` : ''}
                                    <div class="search-result-name">${escHtml(item.name || 'Товар')}</div>
                                    <div class="search-result-price">${Number(item.price || 0).toLocaleString('ru-RU')} ₽</div>
                                </div>
                                <button
                                    class="search-result-favorite ${favorite ? 'active' : ''}"
                                    type="button"
                                    data-id="${escHtml(String(item.id || ''))}"
                                    onclick="onFavClick(event, ${inlineJsArg(item.id)})"
                                    aria-label="${favorite ? 'Удалить из избранного' : 'Добавить в избранное'}"
                                >
                                    <i data-dz-icon="heart"></i>
                                </button>
                                <span class="search-result-chevron" aria-hidden="true">›</span>
                            </div>
                        `;
                    }).join('')}
                </div>
            </section>`
        : '';
    const categorySection = categories.length
        ? `
            <section class="search-group" aria-label="Категории">
                <div class="search-group-title">Категории <span class="search-group-count">${categories.length}</span></div>
                <div class="search-group-categories">
                    ${categories.map(category => {
                        const image = searchMediaUrl(category.image);
                        return `
                            <button class="search-category-result" type="button" onclick="openSearchCategory(${inlineJsArg(category.key)})">
                                <span class="search-group-media">
                                    ${image ? `<img src="${escHtml(image)}" alt="" loading="lazy">` : `<i data-dz-icon="shopping-bag"></i>`}
                                </span>
                                <span class="search-group-body">
                                    <span class="search-group-name">${escHtml(category.label)}</span>
                                    <span class="search-group-meta">${escHtml(formatProductCount(category.count))}</span>
                                </span>
                                <span class="search-result-chevron" aria-hidden="true">›</span>
                            </button>`;
                    }).join('')}
                </div>
            </section>`
        : '';
    const storeSection = stores.length
        ? `
            <section class="search-group" aria-label="Магазины">
                <div class="search-group-title">Магазины <span class="search-group-count">${stores.length}</span></div>
                <div class="search-group-stores">
                    ${stores.map(store => {
                        const image = searchMediaUrl(store.logo);
                        return `
                            <button class="search-store-result" type="button" onclick="openSearchStore(${inlineJsArg(store.slug)})">
                                <span class="search-group-media search-group-media--store">
                                    ${image ? `<img src="${escHtml(image)}" alt="" loading="lazy">` : `<i data-dz-icon="store"></i>`}
                                </span>
                                <span class="search-group-body">
                                    <span class="search-group-name">${escHtml(store.name || 'Магазин')}</span>
                                    <span class="search-group-meta">${escHtml(formatProductCount(store.productCount || 0))}${store.showRating ? ` · ★ ${Number(store.rating).toFixed(1)}` : ''}</span>
                                </span>
                                <span class="search-result-chevron" aria-hidden="true">›</span>
                            </button>`;
                    }).join('')}
                </div>
            </section>`
        : '';
    results.innerHTML = `
        <div class="search-native-summary">${escHtml(countLabel)}</div>
        ${productSection}
        ${categorySection}
        ${storeSection}
    `;
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function formatCategoryLabel(category) {
    const row = buyerTaxonomyCategory(category);
    return row && row.title ? String(row.title) : String(category || 'Каталог');
}
function normalizeSearchQuery(value) {
    return String(value || '').trim().toLowerCase();
}
function getSearchMatches(query) {
    const normalizedQuery = normalizeSearchQuery(query);
    if (!normalizedQuery)
        return [];
    const categoryNames = {
        'обувь': 'shoes', 'обув': 'shoes',
        'одежда': 'clothes', 'одежд': 'clothes',
        'косметика': 'beauty', 'косметик': 'beauty',
        'аксессуары': 'accessories', 'аксессуар': 'accessories',
        'парфюм': 'perfume', 'парфюмерия': 'perfume', 'духи': 'perfume'
    };
    const registry = window.DZ_TAXONOMY_REGISTRY;
    if (registry && typeof registry.getAll === 'function') {
        registry.getAll().forEach(row => {
            const title = normalizeSearchQuery(row && row.title);
            if (title) categoryNames[title] = String(row.code || '');
        });
    }
    const matchedCat = categoryNames[normalizedQuery] || null;
    return (window._catalog || []).filter(item => {
        const name = String(item.name || '').toLowerCase();
        const brand = String(item.brand || '').toLowerCase();
        const category = String(item.category || '').toLowerCase();
        const description = String(item.description || '').toLowerCase();
        const article = String(item.article || '').toLowerCase();
        const textMatch = (name.includes(normalizedQuery) ||
            brand.includes(normalizedQuery) ||
            article.includes(normalizedQuery));
        if (textMatch)
            return true;
        if (matchedCat)
            return category === matchedCat;
        return false;
    });
}
function runSearch(query) {
    searchQuery = query;
    renderSearchResults(getSearchMatches(query), query);
    syncFullSearchClearButton();
}
function syncFullSearchClearButton() {
    const input = document.getElementById('searchInput');
    const clearButton = document.getElementById('nativeSearchClear');
    if (clearButton)
        clearButton.hidden = !String((input === null || input === void 0 ? void 0 : input.value) || '').trim();
}
function clearFullSearch() {
    const input = document.getElementById('searchInput');
    searchQuery = '';
    if (input) {
        input.value = '';
        input.focus();
    }
    renderSearchResults([], '');
    syncFullSearchClearButton();
    hapticSelection();
}
function runSearchSuggestion(query) {
    const value = String(query || '').trim();
    const input = document.getElementById('searchInput');
    if (input) {
        input.value = value;
        input.focus();
    }
    hapticSelection();
    runSearch(value);
}
function openSearchWithQuery(query) {
    searchQuery = String(query || '').trim();
    openSearch();
}
// === Поиск: строка на главной открывает отдельный экран поиска ===
let _inlineSearchTimer = null;
function openSearchFromTopBar() {
    if (document.body.classList.contains('search-mode'))
        return;
    const input = document.getElementById('topSearchInput');
    const box = document.getElementById('inlineSearchResults');
    if (box) {
        box.classList.remove('open');
        box.innerHTML = '';
    }
    const pendingQuery = input ? input.value.trim() : '';
    if (input) {
        if (input.readOnly) {
            input.blur();
        }
    }
    if (pendingQuery) {
        openSearchWithQuery(pendingQuery);
        return;
    }
    openSearch();
}
function bindInlineSearch() {
    const input = document.getElementById('topSearchInput');
    const bar = document.getElementById('topSearchBar');
    if (!input || input._bound)
        return;
    input._bound = true;
    const previewInline = window.__DZ_VISUAL_PREVIEW__ === true;
    input.readOnly = !previewInline;
    if (previewInline) {
        input.addEventListener('input', () => renderInlineResults(input.value));
    } else {
        const openFromBar = (event) => {
            if (event && event.target && event.target.closest && event.target.closest('[data-dz-home-filter]'))
                return;
            if (event)
                event.preventDefault();
            openSearchFromTopBar();
        };
        input.addEventListener('focus', () => {
            bar.classList.remove('search-hidden');
            openSearchFromTopBar();
        });
        input.addEventListener('click', openFromBar);
        bar.addEventListener('click', openFromBar);
    }
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            openSearchWithQuery(input.value);
        }
    });
}
function renderInlineResults(query) {
    const box = document.getElementById('inlineSearchResults');
    if (!box)
        return;
    const q = (query || '').trim();
    if (!q) {
        box.classList.remove('open');
        box.innerHTML = '';
        return;
    }
    searchQuery = q;
    const matches = getSearchMatches(q);
    if (!matches.length) {
        box.innerHTML = '<div class="inline-search-empty">Ничего не найдено</div>';
        box.classList.add('open');
        return;
    }
    box.innerHTML = matches.slice(0, 8).map((item, i) => {
        const photo = (item.photos && item.photos[0]) || item.photo || '';
        const price = item.price ? `${Number(item.price).toLocaleString('ru-RU')} ₽` : '';
        const brand = item.brand ? escHtml(item.brand) : '';
        const meta = [brand, price].filter(Boolean).join(' · ');
        const img = photo
            ? `<img src="${escHtml(safeHttpsUrl(photo))}" alt="" loading="lazy">`
            : `<div class="inline-search-result-ph"><i data-dz-icon="image" class="lucide-action"></i></div>`;
        return `
            <div class="inline-search-result-item" onclick="openInlineResult(${i})">
                ${img}
                <div class="inline-search-result-info">
                    <div class="inline-search-result-name">${escHtml(item.name || '')}</div>
                    ${meta ? `<div class="inline-search-result-meta">${meta}</div>` : ''}
                </div>
            </div>`;
    }).join('');
    box.classList.add('open');
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
function openInlineResult(index) {
    const matches = getSearchMatches(searchQuery);
    const item = matches[index];
    if (!item)
        return;
    const input = document.getElementById('topSearchInput');
    if (input)
        input.blur();
    const box = document.getElementById('inlineSearchResults');
    if (box)
        box.classList.remove('open');
    currentCategory = 'search';
    captureProductReturnState('searchPage', 'search');
    openProductDetail(item);
}
function clearInlineSearch() {
    const input = document.getElementById('topSearchInput');
    const bar = document.getElementById('topSearchBar');
    const box = document.getElementById('inlineSearchResults');
    if (input) {
        input.value = '';
        input.focus();
    }
    if (bar)
        bar.classList.remove('has-text');
    if (box) {
        box.classList.remove('open');
        box.innerHTML = '';
    }
}
function openSearchResult(index) {
    hapticSelection();
    const matches = getSearchMatches(searchQuery);
    const item = matches[index];
    if (!item)
        return;
    const input = document.getElementById('searchInput');
    if (input) {
        input.blur();
        input.readOnly = true;
        setTimeout(() => { input.readOnly = false; }, 150);
    }
    document.body.classList.remove('search-mode');
    const searchPage = document.getElementById('searchPage');
    if (searchPage)
        searchPage.style.display = 'none';
    currentCategory = 'search';
    captureProductReturnState('searchPage', 'search');
    openProductDetail(item);
}
function bindSearchInput() {
    const input = document.getElementById('searchInput');
    if (!input || searchListeningBound)
        return;
    searchListeningBound = true;
    input.addEventListener('input', () => {
        syncFullSearchClearButton();
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => runSearch(input.value), 120);
    });
    input.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            event.preventDefault();
            closeSearch();
        }
    });
    syncFullSearchClearButton();
}
function syncBottomNavState(pageId) {
    const bottomNav = document.getElementById('bottomNav');
    if (!bottomNav)
        return;
    bottomNav.classList.toggle('hidden', !NAV_VISIBLE_PAGES.has(pageId) || pageId === 'searchPage');
    bottomNav.querySelectorAll('.nevo-ref-tabbar-item').forEach(item => {
        item.classList.remove('active');
        item.removeAttribute('aria-current');
    });
    const activeKey = NAV_ACTIVE_KEYS[pageId];
    if (activeKey) {
        const activeItem = bottomNav.querySelector(`.nevo-ref-tabbar-item[data-nav="${activeKey}"]`);
        if (activeItem) {
            activeItem.classList.add('active');
            activeItem.setAttribute('aria-current', 'page');
        }
    }
}
function syncOrderHistoryFromCart(nameValue, phoneValue, addressValue) {
    const items = cart.map(item => { var _a; return ({ name: item.name, qty: item.qty, price: item.price, photo: item.photo || ((_a = item.photos) === null || _a === void 0 ? void 0 : _a[0]) || null }); });
    const total = cart.reduce((sum, item) => sum + item.price * item.qty, 0);
    const order = buildOrderHistoryEntry(nameValue, phoneValue, addressValue, total, items);
    addOrderToHistory(order);
    return order;
}
let _favPrevPage = null;
function openSellerLink(type) {
    const seller = window._currentSellerProfile;
    const base = DZ_PREVIEW_MODE ? '/admin.html?v=3C.18.0' : 'https://sella-chi.vercel.app/admin.html?v=3C.18.0';
    let url = '';
    if (type === 'admin')
        url = `${base}&tab=dashboard`;
    else if (type === 'products')
        url = `${base}&tab=products`;
    else if (type === 'orders')
        url = `${base}&tab=orders`;
    else if (type === 'stats')
        url = `${base}&tab=stats`;
    else if (type === 'profile')
        url = `${base}&tab=profile`;
    else if (type === 'subscription')
        url = `${base}&tab=profile&sheet=subscription`;
    else if (type === 'shop') {
        window._shopSlug = (seller === null || seller === void 0 ? void 0 : seller.slug) || '';
        const heroSlider = document.getElementById('heroSlider');
        if (heroSlider)
            heroSlider.style.display = 'none';
        loadCatalog().then(() => updatePage('homePage'));
        return;
    }
    else if (type === 'add')
        url = `${base}&tab=products&action=add-product`;
    else if (type === 'superadmin')
        url = DZ_PREVIEW_MODE ? '/superadmin.html?v=3C.22.0' : 'https://sella-chi.vercel.app/superadmin.html?v=3C.22.0';
    if (url)
        window.location.href = url;
}
function addToHomeScreen() {
    const webApp = getMarketplaceWebApp();
    if (typeof (webApp === null || webApp === void 0 ? void 0 : webApp.addToHomeScreen) === 'function') {
        webApp.addToHomeScreen();
    }
    else {
        showToast('Обновите Telegram для использования этой функции');
    }
}
function syncAddToHomeAvailability() {
    const row = document.getElementById('addToHomeRow');
    if (!row)
        return;
    const webApp = getMarketplaceWebApp();
    const supported = typeof (webApp === null || webApp === void 0 ? void 0 : webApp.addToHomeScreen) === 'function';
    row.style.display = supported ? 'flex' : 'none';
}
// Public catalog startup must never depend on Telegram SDK availability.
syncAddToHomeAvailability();
function canonicalStorefrontOwnsShopUi() {
    return Boolean(
        window.DZ_CANONICAL_STOREFRONT ||
        window.DZ_STOREFRONT_V2_CONTROLLER ||
        (document.documentElement && document.documentElement.dataset && document.documentElement.dataset.dzStorefrontV2)
    );
}
function hideLegacyShopUi() {
    const banner = document.getElementById('shopBanner');
    const actions = document.getElementById('shopActionsBlock');
    const subscribe = document.getElementById('shopSubscribeBlock');
    if (banner) {
        banner.style.display = 'none';
        banner.setAttribute('aria-hidden', 'true');
    }
    if (actions) actions.style.display = 'none';
    if (subscribe) subscribe.style.display = 'none';
}
let _shopSubscribed = false;
let _shopSellerId = null;
let _shopSubscriptionMutation = false;
async function loadShopSubscription(sellerId) {
    if (canonicalStorefrontOwnsShopUi()) {
        hideLegacyShopUi();
        return;
    }
    _shopSellerId = sellerId;
    _shopSubscribed = false;
    updateSubscribeBtn();
    // Блок действий (поделиться всегда доступно) показываем когда открыт магазин
    const actionsBlock = document.getElementById('shopActionsBlock');
    if (actionsBlock)
        actionsBlock.style.display = 'block';
    const initData = getTelegramInitData();
    if (!initData || !sellerId)
        return;
    const block = document.getElementById('shopSubscribeBlock');
    if (block)
        block.style.display = 'block';
    try {
        const { response, data, ok } = await apiJson('/shop-subscriptions/status', {
            method: 'POST',
            json: { init_data: initData, seller_id: String(sellerId) }
        });
        if (!ok) {
            throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Subscription status failed: ${response.status}`);
        }
        if (String(_shopSellerId) !== String(sellerId))
            return;
        _shopSubscribed = Boolean(data === null || data === void 0 ? void 0 : data.subscribed);
        updateSubscribeBtn();
    }
    catch (error) {
        console.warn('[shop-subscriptions] status failed:', error);
    }
}
function updateSubscribeBtn() {
    if (canonicalStorefrontOwnsShopUi()) {
        hideLegacyShopUi();
        return;
    }
    const btn = document.getElementById('shopSubscribeBtn');
    const text = document.getElementById('shopSubscribeText');
    const icon = document.getElementById('shopSubscribeIcon');
    if (!btn || !text || !icon)
        return;
    btn.disabled = _shopSubscriptionMutation;
    btn.style.opacity = _shopSubscriptionMutation ? '0.65' : '1';
    if (_shopSubscribed) {
        btn.style.background = 'color-mix(in srgb, var(--accent) 12%, transparent)';
        text.innerText = _shopSubscriptionMutation ? 'Обновляем…' : 'Вы подписаны';
        icon.innerHTML = '<polyline points="20 6 9 17 4 12"/>';
    }
    else {
        btn.style.background = 'none';
        text.innerText = _shopSubscriptionMutation ? 'Обновляем…' : 'Подписаться на магазин';
        icon.innerHTML = '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>';
    }
}
async function toggleShopSubscription() {
    const initData = getTelegramInitData();
    if (!initData || !_shopSellerId || _shopSubscriptionMutation)
        return;
    const sellerId = String(_shopSellerId);
    const previousState = _shopSubscribed;
    const desiredState = !previousState;
    _shopSubscriptionMutation = true;
    _shopSubscribed = desiredState;
    updateSubscribeBtn();
    try {
        const { response, data, ok } = await apiJson('/shop-subscriptions/set', {
            method: 'POST',
            json: {
                init_data: initData,
                seller_id: sellerId,
                subscribed: desiredState
            }
        });
        if (!ok) {
            throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Subscription update failed: ${response.status}`);
        }
        if (String(_shopSellerId) !== sellerId)
            return;
        _shopSubscribed = Boolean(data === null || data === void 0 ? void 0 : data.subscribed);
        showToast(_shopSubscribed ? 'Вы подписались на магазин ✓' : 'Вы отписались от магазина');
    }
    catch (error) {
        console.warn('[shop-subscriptions] update failed:', error);
        if (String(_shopSellerId) === sellerId)
            _shopSubscribed = previousState;
        showToast('Ошибка, попробуйте ещё раз');
    }
    finally {
        _shopSubscriptionMutation = false;
        updateSubscribeBtn();
    }
}
function copyShopLink(slug) {
    if (!slug)
        return;
    const url = `https://t.me/nevo_app_bot/nevo?startapp=shop_${encodeURIComponent(String(slug || ''))}`;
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
async function fetchReviewBundle({ productIds = [], sellerId = null, includeReviews = false, limit = 50, offset = 0 } = {}) {
    const normalizedIds = [...new Set((productIds || []).map(id => String(id || '').trim()).filter(Boolean))];
    const summaries = {};
    let sellerSummary = null;
    let reviews = [];
    const chunks = [];
    for (let index = 0; index < normalizedIds.length; index += 100) {
        chunks.push(normalizedIds.slice(index, index + 100));
    }
    if (!chunks.length)
        chunks.push([]);
    for (let index = 0; index < chunks.length; index += 1) {
        const chunk = chunks[index];
        const { response, data, ok } = await apiJson('/reviews/public', {
            method: 'POST',
            timeoutMs: 12000,
            json: {
                product_ids: chunk,
                seller_id: index === 0 ? sellerId : null,
                include_reviews: includeReviews && normalizedIds.length === 1 && index === 0,
                limit,
                offset
            }
        });
        if (!ok)
            throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Reviews unavailable: ${response.status}`);
        Object.assign(summaries, (data === null || data === void 0 ? void 0 : data.summaries) || {});
        if (index === 0) {
            sellerSummary = (data === null || data === void 0 ? void 0 : data.seller_summary) || null;
            reviews = Array.isArray(data === null || data === void 0 ? void 0 : data.reviews) ? data.reviews : [];
        }
    }
    return { summaries, sellerSummary, reviews };
}
async function applyReviewSummaries(products, sellerId = null) {
    const list = Array.isArray(products) ? products : [];
    if (!list.length && !sellerId)
        return { sellerSummary: null };
    const bundle = await fetchReviewBundle({
        productIds: list.map(product => product.id),
        sellerId,
        includeReviews: false
    });
    list.forEach(product => {
        const summary = bundle.summaries[String(product.id)] || null;
        const count = Number((summary === null || summary === void 0 ? void 0 : summary.reviews_count) || 0);
        product._reviewCount = count;
        product._avgStars = count > 0 ? Number(summary.rating_avg || 0).toFixed(1) : null;
    });
    return bundle;
}
// Статистика магазина: три мини-блока (рейтинг / отзывов / на платформе)
function renderShopStats(shop, totalStars, totalCount) {
    const statsBlock = document.getElementById('shopBannerStats');
    if (!statsBlock || !shop)
        return;
    const pluralRev = (n) => {
        const m10 = n % 10, m100 = n % 100;
        if (m10 === 1 && m100 !== 11)
            return 'отзыв';
        if (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20))
            return 'отзыва';
        return 'отзывов';
    };
    const ratingEl = document.getElementById('shopStatRating');
    const ratingValEl = document.getElementById('shopStatRatingValue');
    const bannerRatingEl = document.getElementById('shopBannerRating');
    const bannerRatingValEl = document.getElementById('shopBannerRatingValue');
    const reviewsEl = document.getElementById('shopStatReviews');
    const reviewsValEl = document.getElementById('shopStatReviewsValue');
    const reviewsLabelEl = document.getElementById('shopStatReviewsLabel');
    const reviewsDivider = document.getElementById('shopStatReviewsDivider');
    const sinceValEl = document.getElementById('shopStatSinceValue');
    if (totalCount > 0) {
        const avg = (totalStars / totalCount).toFixed(1);
        if (ratingValEl)
            ratingValEl.innerText = avg;
        if (ratingEl)
            ratingEl.style.display = 'block';
        if (bannerRatingValEl)
            bannerRatingValEl.innerText = `${avg} ★ · ${totalCount} ${pluralRev(totalCount)}`;
        if (bannerRatingEl)
            bannerRatingEl.style.display = 'block';
        if (reviewsValEl)
            reviewsValEl.innerText = totalCount;
        if (reviewsLabelEl)
            reviewsLabelEl.innerText = pluralRev(totalCount);
        if (reviewsEl)
            reviewsEl.style.display = 'block';
        if (reviewsDivider)
            reviewsDivider.style.display = 'block';
    }
    else {
        if (ratingEl)
            ratingEl.style.display = 'none';
        if (bannerRatingEl)
            bannerRatingEl.style.display = 'none';
        if (reviewsEl)
            reviewsEl.style.display = 'none';
        if (reviewsDivider)
            reviewsDivider.style.display = 'none';
    }
    if (sinceValEl && shop.created_at) {
        const year = new Date(shop.created_at).getFullYear();
        sinceValEl.innerText = year || '—';
    }
    statsBlock.style.display = 'block';
}
function openFavorites(fromPage) {
    _favPrevPage = fromPage || null;
    currentCategory = 'favorites';
    currentProduct = null;
    updatePage('favoritesPage');
    renderFavoritesPage();
}
function renderFavoritesPage() {
    const grid = document.getElementById('favoritesGrid');
    if (!grid)
        return;
    const catalog = window._catalog || [];
    const items = catalog.filter(item => isFavorite(item.id));
    if (!items.length) {
        grid.innerHTML = `
            <div class="nv-catalog-empty">
                <span class="nv-catalog-empty-icon"><i data-dz-icon="heart"></i></span>
                <strong>Пока ничего не сохранено</strong>
                <span>Нажмите на сердце возле товара, и он появится в этой подборке.</span>
                <button type="button" onclick="goHome()">Перейти в каталог</button>
            </div>`;
        if (window.DZ_ICONS)
            window.DZ_ICONS.render(document);
        return;
    }
    grid.innerHTML = items.map(item => renderCatalogProductCard(item, {
        openAction: `openFavProduct(${inlineJsArg(item.id)})`,
        favoriteLabel: 'Удалить из избранного'
    })).join('');
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
function openFavProduct(productId) {
    const product = (window._catalog || []).find(p => String(p.id) === String(productId));
    if (!product)
        return;
    currentCategory = 'favorites';
    captureProductReturnState('favoritesPage', 'favorites');
    openProductDetail(product);
}
function buyerTaxonomyCategory(code) {
    const registry = window.DZ_TAXONOMY_REGISTRY;
    return registry && typeof registry.get === 'function'
        ? registry.get(String(code || '').trim())
        : null;
}
function buyerCategoryPageId(category) {
    const pageMap = {
        clothes: 'clothesPage',
        beauty: 'beautyPage',
        shoes: 'shoesPage',
        accessories: 'accessoriesPage',
        perfume: 'perfumePage',
        discounts: 'discountsPage'
    };
    return pageMap[category] || (buyerTaxonomyCategory(category) ? 'dynamicCategoryPage' : '');
}
function buyerCategoryGridId(category) {
    const pageMap = {
        clothes: 'clothesGrid',
        beauty: 'beautyGrid',
        shoes: 'shoesGrid',
        accessories: 'accessoriesGrid',
        perfume: 'perfumeGrid',
        discounts: 'discountsGrid'
    };
    return pageMap[category] || (buyerTaxonomyCategory(category) ? 'dynamicCategoryGrid' : '');
}
function buyerCategoryProductType(category) {
    const row = buyerTaxonomyCategory(category);
    return row && row.product_type ? String(row.product_type) : String(category || 'generic');
}
function configureDynamicCategoryPage(category) {
    const row = buyerTaxonomyCategory(category);
    if (!row) return false;
    const page = document.getElementById('dynamicCategoryPage');
    const title = document.getElementById('dynamicCategoryTitle');
    const summary = document.getElementById('dynamicCategorySummary');
    const image = document.getElementById('dynamicCategoryImage');
    const search = document.getElementById('dynamicCategorySearch');
    const searchLabel = document.getElementById('dynamicCategorySearchLabel');
    if (!page || !title || !summary || !image || !search || !searchLabel) return false;
    page.dataset.catalogCategory = row.code;
    title.textContent = row.title;
    summary.textContent = row.summary || 'Товары магазинов DZ.';
    const imageUrl = typeof safeHttpsUrl === 'function' ? safeHttpsUrl(row.image_url) : row.image_url;
    image.src = imageUrl || '';
    image.hidden = !imageUrl;
    search.setAttribute('aria-label', 'Искать в ' + row.title);
    searchLabel.textContent = 'Искать в ' + row.title.toLocaleLowerCase('ru-RU');
    return true;
}
function navigateToCategory(type, options = {}) {
    currentCategory = type;
    currentProduct = null;
    if (typeof activeFilters !== 'undefined') {
        activeFilters.subcategory = options.subcategory || '';
        activeFilters.presetKey = options.presetKey || '';
        activeFilters.presetLabel = options.presetLabel || '';
        activeFilters.sortBy = options.sortBy || activeFilters.sortBy || 'newest';
        activeFilters.halalOnly = Boolean(options.halalOnly);
        activeFilters.pickupOnly = Boolean(options.pickupOnly);
        activeFilters.pickupCity = options.pickupCity || '';
        activeFilters.onlyDiscount = Boolean(options.onlyDiscount);
        activeFilters.inStock = Boolean(options.inStock);
    }
    const pageId = buyerCategoryPageId(type);
    if (!pageId)
        return;
    if (pageId === 'dynamicCategoryPage' && !configureDynamicCategoryPage(type))
        return;
    closeAllCategoriesSheet();
    updatePage(pageId);
    loadProducts(type);
}
function openCategory(type) {
    navigateToCategory(type);
}

function normalizeDiscountLandingAudience(value) {
    const normalized = String(value || '').trim().toLowerCase();
    return ['men', 'women', 'kids', 'all'].includes(normalized) ? normalized : 'all';
}
function discountLandingCategoryLabel(code) {
    const fallback = {
        clothes: 'Одежда',
        shoes: 'Обувь',
        beauty: 'Косметика',
        accessories: 'Аксессуары',
        perfume: 'Парфюм'
    };
    const row = buyerTaxonomyCategory(code);
    return row && row.title ? String(row.title) : (fallback[code] || String(code || 'Категория'));
}
function isDiscountLandingEligible(item) {
    const discount = buyerProductDiscount(item);
    if (discount < discountLandingState.minDiscountPercent) return false;
    const homeRuntime = window.DZ_HOME_V2;
    if (homeRuntime && typeof homeRuntime.eligibleForHome === 'function') {
        return homeRuntime.eligibleForHome(item, discountLandingState.audience);
    }
    const stock = totalStock(item);
    return discount > 0 && (stock > 0 || (item && item.stock == null && !item.size_stock));
}
function sortDiscountLandingItems(items) {
    const result = items.slice();
    switch (discountLandingState.sortBy) {
        case 'price_asc':
            return result.sort((a, b) => buyerProductPriceSummary(a).min - buyerProductPriceSummary(b).min);
        case 'price_desc':
            return result.sort((a, b) => buyerProductPriceSummary(b).min - buyerProductPriceSummary(a).min);
        case 'newest':
            return result.sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')));
        case 'discount':
        default:
            return result.sort((a, b) => buyerProductDiscount(b) - buyerProductDiscount(a));
    }
}
function formatDiscountLandingCount(value) {
    const count = Math.max(0, Math.trunc(Number(value) || 0));
    const mod10 = count % 10;
    const mod100 = count % 100;
    const form = mod10 === 1 && mod100 !== 11
        ? 'товар'
        : (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? 'товара' : 'товаров');
    return count + ' ' + form;
}
function renderDiscountsFilters(allItems, filteredItems) {
    const host = document.getElementById('discountsFilters');
    if (!host) return;
    const categories = Array.from(new Set(allItems.map(item => String(item.category || '')).filter(Boolean)))
        .sort((a, b) => discountLandingCategoryLabel(a).localeCompare(discountLandingCategoryLabel(b), 'ru'));
    if (discountLandingState.category !== 'all' && !categories.includes(discountLandingState.category)) {
        discountLandingState.category = 'all';
    }
    const categoryChips = [
        '<button class="filter-chip ' + (discountLandingState.category === 'all' ? 'active' : '') + '" type="button" onclick="setDiscountLandingFilter(\'category\',\'all\')">Все</button>',
        ...categories.map(code => '<button class="filter-chip ' + (discountLandingState.category === code ? 'active' : '') + '" type="button" onclick="setDiscountLandingFilter(\'category\',' + inlineJsArg(code) + ')">' + escHtml(discountLandingCategoryLabel(code)) + '</button>')
    ].join('');
    host.innerHTML = `
        <div class="filter-chips">${categoryChips}</div>
        <div class="filter-row native-discounts-filter-row">
            <select class="filter-sort" aria-label="Сортировка скидок" onchange="setDiscountLandingFilter('sortBy', this.value)">
                <option value="discount" ${discountLandingState.sortBy === 'discount' ? 'selected' : ''}>Скидка выше</option>
                <option value="newest" ${discountLandingState.sortBy === 'newest' ? 'selected' : ''}>Сначала новые</option>
                <option value="price_asc" ${discountLandingState.sortBy === 'price_asc' ? 'selected' : ''}>Цена ↑</option>
                <option value="price_desc" ${discountLandingState.sortBy === 'price_desc' ? 'selected' : ''}>Цена ↓</option>
            </select>
        </div>
    `;
}
async function renderDiscountsPage(catalogOverride) {
    const grid = document.getElementById('discountsGrid');
    if (!grid) return [];
    const catalog = Array.isArray(catalogOverride)
        ? catalogOverride
        : (Array.isArray(window._catalog) ? window._catalog : await loadCatalog());
    const eligible = (catalog || []).filter(isDiscountLandingEligible);
    const filtered = sortDiscountLandingItems(
        discountLandingState.category === 'all'
            ? eligible
            : eligible.filter(item => String(item.category || '') === discountLandingState.category)
    );
    const summary = document.getElementById('discountsSummary');
    const visibleMaxDiscount = filtered.reduce(
        (max, item) => Math.max(max, buyerProductDiscount(item)),
        0
    );
    if (summary) {
        summary.textContent = formatDiscountLandingCount(filtered.length)
            + (visibleMaxDiscount ? ' · до −' + visibleMaxDiscount + '%' : '');
    }
    window._products = window._products || {};
    window._products.discounts = filtered;
    renderDiscountsFilters(eligible, filtered);
    if (!filtered.length) {
        grid.innerHTML = `
            <div class="nv-catalog-empty">
                <span class="nv-catalog-empty-icon"><i data-dz-icon="package-search"></i></span>
                <strong>Скидок по этому фильтру нет</strong>
                <span>Выберите другую категорию или вернитесь ко всем скидкам.</span>
                <button type="button" onclick="resetDiscountLandingFilters()">Показать все скидки</button>
            </div>`;
        if (window.DZ_ICONS) window.DZ_ICONS.render(document);
        return [];
    }
    renderProductsGrid(grid, filtered, 'discounts');
    return filtered;
}
function setDiscountLandingFilter(key, value) {
    if (key === 'category') {
        discountLandingState.category = String(value || 'all');
    } else if (key === 'sortBy' && ['discount', 'newest', 'price_asc', 'price_desc'].includes(String(value || ''))) {
        discountLandingState.sortBy = String(value);
    }
    renderDiscountsPage();
}
function resetDiscountLandingFilters() {
    discountLandingState.category = 'all';
    discountLandingState.sortBy = 'discount';
    renderDiscountsPage();
}
function openDiscountsLanding(options = {}) {
    const threshold = Number(options.minDiscountPercent);
    discountLandingState = {
        homeScrollY: Math.max(0, Math.round(window.scrollY || 0)),
        audience: normalizeDiscountLandingAudience(options.audience),
        minDiscountPercent: Number.isInteger(threshold) && threshold >= 1 && threshold <= 99 ? threshold : 1,
        subtitle: String(options.subtitle || 'На товары со сниженной ценой').trim(),
        category: 'all',
        sortBy: 'discount'
    };
    currentCategory = 'discounts';
    currentProduct = null;
    updatePage('discountsPage');
    window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
    renderDiscountsPage();
    try {
        if (tg && tg.HapticFeedback) tg.HapticFeedback.selectionChanged();
    } catch (_) {}
}
function closeDiscountsLanding() {
    const returnY = Math.max(0, Number(discountLandingState.homeScrollY || 0));
    currentCategory = null;
    currentProduct = null;
    updatePage('homePage');
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            window.scrollTo({ top: returnY, left: 0, behavior: 'auto' });
        });
    });
}

// ===== ТЕМА =====
const SUN_ICON = `<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M2 12h2M20 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>`;
const MOON_ICON = `<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>`;
function getThemeAppearanceMode() {
    try {
        const savedMode = localStorage.getItem('nevo_theme_mode');
        if (['system', 'light', 'dark'].includes(savedMode))
            return savedMode;
        return localStorage.getItem('nevo_theme') ? (localStorage.getItem('nevo_theme') === 'theme-dark-premium' ? 'dark' : 'light') : 'system';
    }
    catch (_) {
        return 'system';
    }
}
function resolveThemeAppearance(mode) {
    if (mode === 'system') {
        const telegramScheme = window.Telegram && window.Telegram.WebApp
            ? window.Telegram.WebApp.colorScheme
            : '';
        const prefersDark = telegramScheme
            ? telegramScheme === 'dark'
            : Boolean(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
        return prefersDark ? 'theme-dark-premium' : 'theme-neutral';
    }
    return mode === 'dark' ? 'theme-dark-premium' : 'theme-neutral';
}
function updateThemeAppearanceUI(mode, resolvedTheme) {
    const value = document.getElementById('themeAppearanceValue');
    const labelIcon = document.getElementById('themeToggleIcon');
    const labels = { system: 'Авто', light: 'Светлая', dark: 'Тёмная' };
    if (value)
        value.textContent = labels[mode] || labels.light;
    if (labelIcon)
        labelIcon.innerHTML = resolvedTheme === 'theme-dark-premium' ? MOON_ICON : SUN_ICON;
    document.querySelectorAll('[data-theme-mode]').forEach(option => {
        const active = option.getAttribute('data-theme-mode') === mode;
        option.classList.toggle('is-active', active);
        option.setAttribute('aria-checked', active ? 'true' : 'false');
    });
}
function syncTelegramThemeChrome(resolvedMode) {
    const webApp = window.Telegram && window.Telegram.WebApp;
    if (!webApp)
        return;
    const palette = resolvedMode === 'dark'
        ? { header: '#18181a', background: '#18181a', bottom: '#1c1c1e' }
        : { header: '#f2f2f7', background: '#f2f2f7', bottom: '#ffffff' };
    try {
        if (typeof webApp.setHeaderColor === 'function')
            webApp.setHeaderColor(palette.header);
        if (typeof webApp.setBackgroundColor === 'function')
            webApp.setBackgroundColor(palette.background);
        if (typeof webApp.setBottomBarColor === 'function')
            webApp.setBottomBarColor(palette.bottom);
    }
    catch (error) {
        console.warn('[theme] Telegram chrome sync unavailable:', error);
    }
}
function applyTheme(themeOrMode) {
    let mode = getThemeAppearanceMode();
    if (themeOrMode === 'theme-dark-premium' || themeOrMode === 'dark')
        mode = 'dark';
    else if (themeOrMode === 'theme-neutral' || themeOrMode === 'light')
        mode = 'light';
    else if (themeOrMode === 'system')
        mode = 'system';
    const resolvedTheme = resolveThemeAppearance(mode);
    const resolvedMode = resolvedTheme === 'theme-dark-premium' ? 'dark' : 'light';
    try {
        localStorage.setItem('nevo_theme_mode', mode);
        localStorage.setItem('nevo_theme', resolvedTheme);
    }
    catch (error) {
        console.warn('[theme] local storage unavailable:', error);
    }
    document.documentElement.setAttribute('data-nevo-theme', resolvedMode);
    document.documentElement.setAttribute('data-nevo-theme-mode', mode);
    document.documentElement.style.colorScheme = resolvedMode;
    document.body.classList.remove('theme-neutral', 'theme-dark-premium', 'theme-soft-beauty');
    document.body.classList.add(resolvedTheme);
    document.body.setAttribute('data-nevo-theme', resolvedMode);
    document.body.setAttribute('data-nevo-theme-mode', mode);
    const metaThemeColor = document.getElementById('nevoThemeColorMeta');
    if (metaThemeColor)
        metaThemeColor.setAttribute('content', resolvedMode === 'dark' ? '#18181a' : '#f2f2f7');
    syncTelegramThemeChrome(resolvedMode);
    updateThemeAppearanceUI(mode, resolvedTheme);
}
function toggleTheme(isDark) {
    applyTheme(isDark ? 'dark' : 'light');
}
function renderThemePicker() {
    const mode = getThemeAppearanceMode();
    updateThemeAppearanceUI(mode, resolveThemeAppearance(mode));
}
function openThemeAppearanceSheet() {
    renderThemePicker();
    const control = document.getElementById('themeInlineControl');
    if (!control)
        return;
    try {
        control.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    catch (_) { }
    const activeOption = control.querySelector('.theme-inline-option.is-active');
    if (activeOption) {
        window.setTimeout(() => {
            try { activeOption.focus({ preventScroll: true }); } catch (_) { }
        }, 180);
    }
}
function closeThemeAppearanceSheet() {
    // Compatibility no-op: PILOT-3.1.6A retired the theme bottom sheet.
    document.body.classList.remove('theme-appearance-open');
}
function handleThemeAppearanceBackdrop() {
    // Compatibility no-op: there is no theme overlay anymore.
}
function setThemeAppearance(mode) {
    if (!['system', 'light', 'dark'].includes(mode))
        return;
    applyTheme(mode);
    if (window.NevoHaptics)
        window.NevoHaptics.selection();
}
if (window.Telegram && window.Telegram.WebApp && typeof window.Telegram.WebApp.onEvent === 'function') {
    window.Telegram.WebApp.onEvent('themeChanged', () => {
        if (getThemeAppearanceMode() === 'system')
            applyTheme('system');
    });
}
if (window.matchMedia) {
    const systemThemeQuery = window.matchMedia('(prefers-color-scheme: dark)');
    const handleSystemThemeChange = () => {
        if (getThemeAppearanceMode() === 'system')
            applyTheme('system');
    };
    if (typeof systemThemeQuery.addEventListener === 'function')
        systemThemeQuery.addEventListener('change', handleSystemThemeChange);
    else if (typeof systemThemeQuery.addListener === 'function')
        systemThemeQuery.addListener(handleSystemThemeChange);
}
installCatalogHorizontalGuard();
resetBuyerHorizontalViewport();
updatePage('homePage');
// Постоянная подсказка в строке поиска на главной
(function () {
    const input = document.getElementById('topSearchInput');
    if (!input)
        return;
    input.placeholder = 'Искать товары, бренды и магазины…';
})();
// Скрытие строки поиска при скролле вниз, показ при скролле вверх (как Ozon)
(function () {
    const bar = document.getElementById('topSearchBar');
    if (!bar)
        return;
    let lastY = window.scrollY || 0;
    let ticking = false;
    function onScroll() {
        const y = window.scrollY || 0;
        if (bar.style.display === 'none') {
            lastY = y;
            ticking = false;
            return;
        }
        // не прячем если юзер печатает / есть текст / результаты открыты
        const input = document.getElementById('topSearchInput');
        const box = document.getElementById('inlineSearchResults');
        if ((input && (document.activeElement === input || input.value)) ||
            (box && box.classList.contains('open'))) {
            lastY = y;
            ticking = false;
            return;
        }
        const delta = y - lastY;
        if (y < 40) {
            bar.classList.remove('search-hidden');
        }
        else if (delta > 6) {
            bar.classList.add('search-hidden');
        }
        else if (delta < -6) {
            bar.classList.remove('search-hidden');
        }
        lastY = y;
        ticking = false;
    }
    window.addEventListener('scroll', () => {
        if (!ticking) {
            ticking = true;
            requestAnimationFrame(onScroll);
        }
    }, { passive: true });
})();
renderOrderHistory();
bindSearchInput();
bindInlineSearch();
// Читаем shop из URL (для обратной совместимости)
const _shopParam = new URLSearchParams(window.location.search).get('shop');
if (_shopParam) {
    window._shopSlug = _shopParam;
    const heroSlider = document.getElementById('heroSlider');
    if (heroSlider)
        heroSlider.style.display = 'none';
    const tsb = document.getElementById('topSearchBar');
    if (tsb)
        tsb.style.display = 'none';
}
// Читаем startapp и резервный URL-параметр ДО loadCatalog
const startParam = ((_a = tg === null || tg === void 0 ? void 0 : tg.initDataUnsafe) === null || _a === void 0 ? void 0 : _a.start_param) || null;
const directProductQuery = new URLSearchParams(window.location.search).get('product');
const directProductHashMatch = window.location.hash.match(/^#product_(.+)$/);
const directProductHash = directProductHashMatch
    ? decodeURIComponent(directProductHashMatch[1])
    : null;
const requestedProductId = (startParam === null || startParam === void 0 ? void 0 : startParam.startsWith('product_'))
    ? startParam.slice('product_'.length)
    : (directProductQuery || directProductHash);
if (startParam === null || startParam === void 0 ? void 0 : startParam.startsWith('shop_')) {
    window._shopSlug = startParam.replace('shop_', '');
    const heroSlider = document.getElementById('heroSlider');
    if (heroSlider)
        heroSlider.style.display = 'none';
    const tsb = document.getElementById('topSearchBar');
    if (tsb)
        tsb.style.display = 'none';
}
async function bootstrapMarketplace(options = {}) {
    await waitForMarketplaceDom();
    setMarketplaceLoadingState(true, 'ЗАГРУЖАЕМ КАТАЛОГ');
    renderCatalogSkeleton();
    const telegramTask = getMarketplaceTelegramContext({
        force: Boolean(options.forceSession),
        timeoutMs: 12000
    });
    const catalogTask = loadCatalogWithRetry({ attempts: 3 });
    const favoritesTask = telegramTask
        .then(() => loadFavorites())
        .catch(error => console.warn('[marketplace] favorites bootstrap skipped:', error));
    const results = await Promise.allSettled([catalogTask, telegramTask, favoritesTask]);
    const catalogResult = results[0];
    if (catalogResult.status === 'rejected') {
        console.error('[marketplace] catalog bootstrap failed:', catalogResult.reason);
    }
    setMarketplaceLoadingState(false);
    const pageParam = new URLSearchParams(window.location.search).get('page');
    if (pageParam === 'profile') {
        openProfile();
        return;
    }
    if (pageParam === 'orders') {
        openOrders();
        return;
    }
    if (requestedProductId) {
        console.log('OPEN PRODUCT:', requestedProductId);
        const product = (window._catalog || []).find(item => String(item.id) === String(requestedProductId));
        if (product) {
            openProductDetail(product);
            return;
        }
        updatePage('homePage');
        setTimeout(() => {
            var _a, _b;
            const popup = (_b = (_a = window.Telegram) === null || _a === void 0 ? void 0 : _a.WebApp) === null || _b === void 0 ? void 0 : _b.showPopup;
            if (typeof popup === 'function') {
                popup({
                    title: 'Товар недоступен',
                    message: 'Он был удалён, скрыт продавцом или закончилась подписка магазина.',
                    buttons: [{ type: 'ok', text: 'В каталог' }]
                });
            }
            else {
                showToast('Товар сейчас недоступен');
            }
        }, 250);
        return;
    }
    // shop_ уже обработан до loadCatalog — остаёмся на главной магазина
    if (startParam) {
        console.log('STARTAPP:', startParam);
    }
}
async function startMarketplace(options = {}) {
    if (marketplaceBootInFlight)
        return marketplaceBootInFlight;
    marketplaceBootInFlight = bootstrapMarketplace(options)
        .catch(error => {
        console.error('[marketplace] fatal bootstrap error:', error);
        renderCatalogRetry(error);
        try {
            showToast('Не удалось загрузить данные');
        }
        catch (_) { }
        return [];
    })
        .finally(() => {
        marketplaceBootInFlight = null;
    });
    return marketplaceBootInFlight;
}

function retryMarketplaceData() {
    renderCatalogSkeleton();
    return startMarketplace({ force: true, forceSession: true });
}

function scheduleMarketplaceRecovery(reason) {
    const now = Date.now();
    if (now - marketplaceLastRecoveryAt < 2500)
        return;
    marketplaceLastRecoveryAt = now;
    if (marketplaceRecoveryTimer !== null)
        window.clearTimeout(marketplaceRecoveryTimer);
    marketplaceRecoveryTimer = window.setTimeout(() => {
        marketplaceRecoveryTimer = null;
        const sessionMissing = !getTelegramInitData();
        const catalogMissing = !marketplaceCatalogReady || !Array.isArray(window._catalog);
        if (sessionMissing || catalogMissing) {
            console.info('[marketplace] recovery start:', reason);
            startMarketplace({ force: true, forceSession: true });
        }
    }, 180);
}

window.retryMarketplaceData = retryMarketplaceData;
window.NEVO_MARKETPLACE_BOOT = waitForMarketplaceDom()
    .then(() => startMarketplace({ forceSession: true }));

document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible')
        scheduleMarketplaceRecovery('visibilitychange');
});
window.addEventListener('pageshow', () => scheduleMarketplaceRecovery('pageshow'));
window.addEventListener('focus', () => scheduleMarketplaceRecovery('focus'));
let nevoActionMenuPage = 'homePage';

function getNevoVisiblePageForMenu() {
    const ids = [
        'homePage', 'catalogHubPage', 'clothesPage', 'beautyPage', 'shoesPage',
        'accessoriesPage', 'perfumePage', 'discountsPage', 'favoritesPage', 'productPage',
        'cartPage', 'ordersPage', 'profilePage', 'sellerWorkspacePage',
        'orderPage', 'orderSuccessPage'
    ];
    return ids.find(id => {
        const node = document.getElementById(id);
        return node && node.style.display === 'block';
    }) || 'homePage';
}

function openMenu() {
    const overlay = document.getElementById('nevoActionMenuOverlay');
    if (!overlay) {
        showToast('Меню временно недоступно');
        return;
    }
    nevoActionMenuPage = getNevoVisiblePageForMenu();
    const closeText = document.getElementById('nevoActionMenuCloseText');
    if (closeText)
        closeText.textContent = nevoActionMenuPage === 'homePage' ? 'Закрыть DZ' : 'Назад';
    overlay.classList.add('is-open');
    overlay.setAttribute('aria-hidden', 'false');
    document.body.classList.add('nevo-action-menu-open');
    hapticSelection();
}

function closeNevoActionMenu() {
    const overlay = document.getElementById('nevoActionMenuOverlay');
    if (!overlay)
        return;
    overlay.classList.remove('is-open');
    overlay.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('nevo-action-menu-open');
}

function handleNevoActionMenuBackdrop(event) {
    if (event && event.target === event.currentTarget)
        closeNevoActionMenu();
}

async function runNevoActionMenuAction(action) {
    closeNevoActionMenu();

    if (action === 'share') {
        if (nevoActionMenuPage === 'productPage' && typeof shareProduct === 'function') {
            shareProduct();
            return;
        }
        if (window._shopSlug && typeof shareShop === 'function') {
            shareShop();
            return;
        }
        if (navigator.share) {
            try {
                await navigator.share({
                    title: 'DZ',
                    text: 'DZ — marketplace внутри Telegram',
                    url: window.location.href
                });
                return;
            }
            catch (_) { }
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
            try {
                await navigator.clipboard.writeText(window.location.href);
                showToast('Ссылка скопирована');
                return;
            }
            catch (_) { }
        }
        showToast('Не удалось поделиться ссылкой');
        return;
    }

    if (action === 'refresh') {
        location.reload();
        return;
    }

    if (action === 'support') {
        const webApp = getMarketplaceWebApp();
        try {
            if (webApp && typeof webApp.openTelegramLink === 'function') {
                webApp.openTelegramLink('https://t.me/nevo_app_bot');
                return;
            }
        }
        catch (_) { }
        window.location.href = 'https://t.me/nevo_app_bot';
        return;
    }

    if (action === 'close') {
        if (nevoActionMenuPage === 'homePage') {
            const webApp = getMarketplaceWebApp();
            if (webApp && typeof webApp.close === 'function')
                webApp.close();
            return;
        }
        goBack();
    }
}
// ===== SUPABASE =====
function normalizeCategory(value) {
    const raw = String(value || '').trim().toLowerCase();
    if (['clothes', 'одежда', 'wear', 'fashion'].includes(raw))
        return 'clothes';
    if (['beauty', 'косметика', 'cosmetics', 'makeup'].includes(raw))
        return 'beauty';
    if (['shoes', 'обувь', 'footwear'].includes(raw))
        return 'shoes';
    if (['accessories', 'аксессуары', 'accessory'].includes(raw))
        return 'accessories';
    if (['perfume', 'парфюм', 'fragrance'].includes(raw))
        return 'perfume';
    return 'clothes';
}
function normalizeSizes(value) {
    return String(value || '')
        .split(',')
        .map(s => s.trim())
        .filter(Boolean);
}
const HOME_CATEGORY_STORAGE_KEY = 'nevo_home_expanded_category_v1';
const DZ_PREVIEW_MODE = window.__DZ_VISUAL_PREVIEW__ === true;
const HOME_CATEGORY_CONFIG = {
    clothes: {
        label: 'Одежда',
        summary: 'Мужская · Женская · Верхняя',
        image: DZ_PREVIEW_MODE ? '/assets/categories/clothes.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2',
        elementSuffix: 'Clothes'
    },
    shoes: {
        label: 'Обувь',
        summary: 'Кроссовки · Ботинки · Сандалии',
        image: DZ_PREVIEW_MODE ? '/assets/categories/shoes.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2',
        elementSuffix: 'Shoes'
    },
    beauty: {
        label: 'Косметика',
        summary: 'Уход · Макияж · Для волос',
        image: DZ_PREVIEW_MODE ? '/assets/categories/beauty.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2',
        elementSuffix: 'Beauty'
    },
    accessories: {
        label: 'Аксессуары',
        summary: 'Сумки · Часы · Украшения',
        image: DZ_PREVIEW_MODE ? '/assets/categories/accessories.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2',
        elementSuffix: 'Accessories'
    },
    perfume: {
        label: 'Парфюм',
        summary: 'Женские · Мужские · Унисекс',
        image: DZ_PREVIEW_MODE ? '/assets/categories/perfume.jpg' : 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2',
        elementSuffix: 'Perfume'
    }
};
function getCategoryCount(categoryKey) {
    const catalog = window._catalog || [];
    return catalog.filter(item => item.category === categoryKey).length;
}
function formatProductCount(count) {
    const mod10 = count % 10;
    const mod100 = count % 100;
    if (mod100 >= 11 && mod100 <= 14)
        return `${count} товаров`;
    if (mod10 === 1)
        return `${count} товар`;
    if (mod10 >= 2 && mod10 <= 4)
        return `${count} товара`;
    return `${count} товаров`;
}
function getHomeCategoryProducts(categoryKey) {
    return (window._catalog || []).filter(item => item.category === categoryKey);
}
function getHomeProductImage(product, fallback) {
    const candidates = [
        product === null || product === void 0 ? void 0 : product.photo,
        ...(Array.isArray(product === null || product === void 0 ? void 0 : product.photos) ? product.photos : [])
    ];
    for (const candidate of candidates) {
        const safe = safeHttpsUrl(candidate);
        if (safe)
            return safe;
    }
    return fallback;
}
function getHomeCategorySubcategories(categoryKey) {
    const config = HOME_CATEGORY_CONFIG[categoryKey];
    const products = getHomeCategoryProducts(categoryKey);
    const groups = new Map();
    products.forEach(product => {
        const value = String(product.subcategory || '').trim();
        if (!value)
            return;
        if (!groups.has(value)) {
            groups.set(value, {
                value,
                count: 0,
                image: getHomeProductImage(product, config.image)
            });
        }
        groups.get(value).count += 1;
    });
    return [...groups.values()]
        .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value, 'ru'))
        .slice(0, 4);
}
function getHomeCategorySummary(categoryKey) {
    const config = HOME_CATEGORY_CONFIG[categoryKey];
    const presets = (HOME_CATEGORY_PRESETS === null || HOME_CATEGORY_PRESETS === void 0 ? void 0 : HOME_CATEGORY_PRESETS[categoryKey]) || [];
    if (!presets.length)
        return config.summary;
    return presets.slice(0, 3).map(item => item.label).join(' · ');
}
function getHomeCategoryElements(categoryKey) {
    const config = HOME_CATEGORY_CONFIG[categoryKey];
    if (!config)
        return {};
    const item = document.getElementById(`categoryBtn${config.elementSuffix}`);
    const row = (item === null || item === void 0 ? void 0 : item.querySelector('.home-category-row')) || null;
    const panel = document.getElementById(`homeCategoryPanel${config.elementSuffix}`);
    const summary = document.getElementById(`catSummary${config.elementSuffix}`);
    const count = document.getElementById(`catCount${config.elementSuffix}`);
    return { item, row, panel, summary, count };
}
const HOME_CATEGORY_PRESETS = {
    clothes: [
        { key: 'men', label: 'Мужская', audience: 'men' },
        { key: 'women', label: 'Женская', audience: 'women' },
        { key: 'outerwear', label: 'Верхняя одежда', subcategories: ['Куртки', 'Пальто', 'Пуховики'] },
        { key: 'homewear', label: 'Домашняя одежда', subcategories: ['Домашняя одежда', 'Пижамы', 'Халаты'] }
    ],
    shoes: [
        { key: 'sneakers', label: 'Кроссовки', subcategories: ['Кроссовки'] },
        { key: 'boots', label: 'Ботинки', subcategories: ['Ботинки', 'Сапоги'] },
        { key: 'summer', label: 'Летняя обувь', subcategories: ['Сандалии', 'Босоножки', 'Сланцы'] },
        { key: 'home', label: 'Домашняя обувь', subcategories: ['Тапочки', 'Домашняя обувь'] }
    ],
    beauty: [
        { key: 'care', label: 'Уход', subcategories: ['Уход за лицом'] },
        { key: 'makeup', label: 'Макияж', subcategories: ['Макияж'] },
        { key: 'hair', label: 'Для волос', subcategories: ['Уход за волосами'] },
        { key: 'body', label: 'Для тела', subcategories: ['Уход за телом'] }
    ],
    accessories: [
        { key: 'bags', label: 'Сумки', subcategories: ['Сумки', 'Кошельки', 'Рюкзаки'] },
        { key: 'jewelry', label: 'Украшения', subcategories: ['Украшения'] },
        { key: 'watches', label: 'Часы', subcategories: ['Часы'] },
        { key: 'glasses', label: 'Очки', subcategories: ['Очки'] }
    ],
    perfume: [
        { key: 'women', label: 'Женские', subcategories: ['Женский'] },
        { key: 'men', label: 'Мужские', subcategories: ['Мужской'] },
        { key: 'unisex', label: 'Унисекс', subcategories: ['Унисекс'] },
        { key: 'niche', label: 'Нишевые', subcategories: ['Селективная', 'Нишевые'] }
    ]
};
function normalizeHomeCategoryText(value) {
    return String(value || '')
        .toLowerCase()
        .replace(/ё/g, 'е')
        .trim();
}
function getProductAudience(product) {
    var _a;
    return String(((_a = product === null || product === void 0 ? void 0 : product.extra_fields) === null || _a === void 0 ? void 0 : _a.audience) || '').trim().toLowerCase();
}
const PRODUCT_DETAIL_EXTRA_FIELDS = Object.freeze({
    audience: Object.freeze({
        label: 'Для кого',
        values: Object.freeze({
            men: 'Мужской',
            women: 'Женский',
            unisex: 'Унисекс',
            kids: 'Детский'
        })
    }),
    volume_ml: Object.freeze({ label: 'Объём (мл/г)' }),
    concentration: Object.freeze({ label: 'Концентрация' }),
    season: Object.freeze({ label: 'Сезон' }),
    fit: Object.freeze({ label: 'Посадка' }),
    insole_cm: Object.freeze({ label: 'Стелька (см)' }),
    expiry_months: Object.freeze({ label: 'Срок годности (мес)' })
});
function formatProductDetailExtraField(key, rawValue) {
    var _a;
    const config = PRODUCT_DETAIL_EXTRA_FIELDS[String(key || '').trim()];
    // Неизвестные extra_fields могут быть служебными: покупателю их не показываем.
    if (!config || rawValue === null || rawValue === undefined)
        return null;
    if (typeof rawValue === 'object')
        return null;
    const value = String(rawValue).trim();
    if (!value)
        return null;
    const normalizedValue = value.toLowerCase();
    const displayValue = ((_a = config.values) === null || _a === void 0 ? void 0 : _a[normalizedValue]) || value;
    return [config.label, displayValue];
}
function matchesHomeCategoryPreset(product, categoryKey, presetKey) {
    const preset = (HOME_CATEGORY_PRESETS[categoryKey] || [])
        .find(item => item.key === presetKey);
    if (!preset || (product === null || product === void 0 ? void 0 : product.category) !== categoryKey)
        return false;
    if (preset.audience) {
        return getProductAudience(product) === preset.audience;
    }
    if (Array.isArray(preset.subcategories)) {
        const subcategory = String((product === null || product === void 0 ? void 0 : product.subcategory) || '').trim();
        return preset.subcategories.includes(subcategory);
    }
    return false;
}
function getHomePresetMatches(categoryKey, preset) {
    return getHomeCategoryProducts(categoryKey)
        .filter(product => matchesHomeCategoryPreset(product, categoryKey, preset.key));
}
function getHomePresetImage(categoryKey, preset) {
    const config = HOME_CATEGORY_CONFIG[categoryKey];
    const match = getHomePresetMatches(categoryKey, preset)[0];
    return match ? getHomeProductImage(match, config.image) : config.image;
}
function openHomeCategoryPreset(categoryKey, presetKey) {
    const preset = (HOME_CATEGORY_PRESETS[categoryKey] || [])
        .find(item => item.key === presetKey);
    if (!preset) {
        openCategory(categoryKey);
        return;
    }
    closeAllCategoriesSheet();
    navigateToCategory(categoryKey, {
        presetKey,
        presetLabel: preset.label
    });
}
function renderHomeCategoryPanel(categoryKey) {
    var _a;
    const config = HOME_CATEGORY_CONFIG[categoryKey];
    const { panel } = getHomeCategoryElements(categoryKey);
    if (!config || !panel)
        return;
    const presets = HOME_CATEGORY_PRESETS[categoryKey] || [];
    const tiles = presets.map(preset => `
        <button class="home-subcategory-card" type="button" onclick="openHomeCategoryPreset(${inlineJsArg(categoryKey)}, ${inlineJsArg(preset.key)})">
            <span class="home-subcategory-image">
                <img src="${escHtml(getHomePresetImage(categoryKey, preset))}" alt="" loading="eager" decoding="async">
            </span>
            <span class="home-subcategory-name">${escHtml(preset.label)}</span>
        </button>
    `).join('');
    panel.innerHTML = `
        <div class="home-subcategory-grid">${tiles}</div>
        <button class="home-category-open-all" type="button" onclick="openCategory(${inlineJsArg(categoryKey)})">
            <span>Смотреть всю категорию</span>
            <i data-dz-icon="arrow-right"></i>
        </button>
    `;
    if (window.DZ_ICONS) {
        window.DZ_ICONS?.render(document);
    }
}
function closeHomeCategory(categoryKey, options = {}) {
    const { item, row, panel } = getHomeCategoryElements(categoryKey);
    if (!item || !row || !panel)
        return;
    item.classList.remove('expanded', 'loading');
    row.setAttribute('aria-expanded', 'false');
    panel.hidden = true;
    if (!options.skipPersist) {
        try {
            if (localStorage.getItem(HOME_CATEGORY_STORAGE_KEY) === categoryKey) {
                localStorage.removeItem(HOME_CATEGORY_STORAGE_KEY);
            }
        }
        catch (_) { }
    }
}
function toggleHomeCategory(categoryKey, options = {}) {
    hapticSelection();
    const config = HOME_CATEGORY_CONFIG[categoryKey];
    const { item, row, panel } = getHomeCategoryElements(categoryKey);
    if (!config || !item || !row || !panel)
        return;
    const isExpanded = item.classList.contains('expanded');
    if (isExpanded && !options.forceOpen) {
        closeHomeCategory(categoryKey);
        return;
    }
    Object.keys(HOME_CATEGORY_CONFIG).forEach(key => {
        if (key !== categoryKey) {
            closeHomeCategory(key, { skipPersist: true });
        }
    });
    // Render while hidden, then reveal the completed layout.
    // This prevents the skeleton/image flash visible in Telegram WebView.
    renderHomeCategoryPanel(categoryKey);
    item.classList.remove('loading');
    item.classList.add('expanded');
    row.setAttribute('aria-expanded', 'true');
    panel.hidden = false;
    if (!options.skipPersist) {
        try {
            localStorage.setItem(HOME_CATEGORY_STORAGE_KEY, categoryKey);
        }
        catch (_) { }
    }
}
function restoreHomeCategoryAccordion() {
    let saved = '';
    try {
        saved = localStorage.getItem(HOME_CATEGORY_STORAGE_KEY) || '';
    }
    catch (_) { }
    if (!HOME_CATEGORY_CONFIG[saved])
        return;
    if (getCategoryCount(saved) === 0)
        return;
    const { item } = getHomeCategoryElements(saved);
    if (!item || item.style.display === 'none')
        return;
    toggleHomeCategory(saved, {
        forceOpen: true,
        skipPersist: true,
        instant: true
    });
}
function renderHomeCategoryAccordion(options = {}) {
    Object.entries(HOME_CATEGORY_CONFIG).forEach(([categoryKey, config]) => {
        const { summary, count } = getHomeCategoryElements(categoryKey);
        if (summary)
            summary.textContent = getHomeCategorySummary(categoryKey);
        if (count)
            count.textContent = formatProductCount(getCategoryCount(categoryKey));
        const { item } = getHomeCategoryElements(categoryKey);
        if (item === null || item === void 0 ? void 0 : item.classList.contains('expanded')) {
            renderHomeCategoryPanel(categoryKey);
        }
    });
    if (options.restore) {
        restoreHomeCategoryAccordion();
    }
}
function renderCategoryCounts() {
    renderHomeCategoryAccordion({ restore: true });
}
function openHomeSubcategory(categoryKey, subcategory) {
    closeAllCategoriesSheet();
    navigateToCategory(categoryKey, { subcategory });
}
function renderAllCategoriesSheet() {
    var _a;
    const list = document.getElementById('allCategoriesList');
    if (!list)
        return;
    const entries = Object.entries(HOME_CATEGORY_CONFIG)
        .filter(([categoryKey]) => getCategoryCount(categoryKey) > 0 || !window._shopSlug);
    list.innerHTML = entries.map(([categoryKey, config]) => `
        <button class="all-category-row" type="button" onclick="openCategory(${inlineJsArg(categoryKey)})">
            <span class="all-category-image">
                <img src="${escHtml(config.image)}" alt="" loading="lazy">
            </span>
            <span class="all-category-copy">
                <strong>${escHtml(config.label)}</strong>
                <small>${escHtml(getHomeCategorySummary(categoryKey))}</small>
                <em>${formatProductCount(getCategoryCount(categoryKey))}</em>
            </span>
            <i data-dz-icon="chevron-right"></i>
        </button>
    `).join('');
    if (window.DZ_ICONS) {
        window.DZ_ICONS?.render(document);
    }
}
function openAllCategoriesSheet() {
    const overlay = document.getElementById('allCategoriesOverlay');
    if (!overlay)
        return;
    renderAllCategoriesSheet();
    overlay.classList.add('open');
    overlay.setAttribute('aria-hidden', 'false');
    document.body.classList.add('all-categories-open');
}
function closeAllCategoriesSheet() {
    const overlay = document.getElementById('allCategoriesOverlay');
    if (!overlay)
        return;
    overlay.classList.remove('open');
    overlay.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('all-categories-open');
}
function handleAllCategoriesBackdrop(event) {
    var _a;
    if (((_a = event.target) === null || _a === void 0 ? void 0 : _a.id) === 'allCategoriesOverlay') {
        closeAllCategoriesSheet();
    }
}
const COLOR_HEX = {
    'Белый': '#FFFFFF', 'Чёрный': '#0a0a0a', 'Серый': '#888888', 'Бежевый': '#E8DCC4',
    'Коричневый': '#6F4E37', 'Красный': '#C0392B', 'Бордовый': '#722F37', 'Розовый': '#F5A0B7',
    'Оранжевый': '#E67E22', 'Жёлтый': '#F4D03F', 'Зелёный': '#27AE60', 'Хаки': '#7C7A4F',
    'Голубой': '#85C1E9', 'Синий': '#2874A6', 'Тёмно-синий': '#1B2631', 'Фиолетовый': '#7D3C98',
    'Золотой': '#D4AF37', 'Серебряный': '#C0C0C0'
};
function renderColorSwatches(colorsStr) {
    if (!colorsStr)
        return '';
    const arr = String(colorsStr).split(',').map(c => c.trim()).filter(Boolean);
    if (!arr.length)
        return '';
    const visible = arr.slice(0, 4);
    const more = arr.length - visible.length;
    return `<div class="color-swatches">
        ${visible.map(c => `<span class="color-swatch" style="background:${COLOR_HEX[c] || '#bbb'};" title="${escHtml(c)}"></span>`).join('')}
        ${more > 0 ? `<span class="color-more">+${more}</span>` : ''}
    </div>`;
}
function computeDiscount(price, prev) {
    const p = parseFloat(price), o = parseFloat(prev);
    if (!o || !p || o <= p)
        return 0;
    return Math.round((1 - p / o) * 100);
}
function exactProductVariants(item) {
    return Array.isArray(item === null || item === void 0 ? void 0 : item.variants)
        ? item.variants.filter(variant => !variant.is_unassigned)
        : [];
}
function canonicalVariantKey(value) {
    return String(value || '').trim().toLocaleLowerCase('ru-RU');
}
function getExactProductVariant(item, size, color) {
    const sizeKey = canonicalVariantKey(size);
    const colorKey = canonicalVariantKey(color);
    return exactProductVariants(item).find(variant => canonicalVariantKey(variant.size) === sizeKey
        && canonicalVariantKey(variant.color) === colorKey) || null;
}
function variantOptionStock(item, size = undefined, color = undefined) {
    const variants = exactProductVariants(item);
    if (item === null || item === void 0 ? void 0 : item._variantsLoaded) {
        const seenSources = new Set();
        return variants.reduce((sum, variant) => {
            if (size !== undefined && canonicalVariantKey(variant.size) !== canonicalVariantKey(size))
                return sum;
            if (color !== undefined && canonicalVariantKey(variant.color) !== canonicalVariantKey(color))
                return sum;
            // Legacy products may temporarily expose several colors backed by one
            // shared stock pool. Count that pool only once when no exact color is selected.
            const sourceKey = variant.stock_pool_id
                ? `pool:${variant.stock_pool_id}`
                : `variant:${variant.id || `${canonicalVariantKey(variant.size)}:${canonicalVariantKey(variant.color)}`}`;
            if (seenSources.has(sourceKey))
                return sum;
            seenSources.add(sourceKey);
            return sum + Math.max(0, Number(variant.stock) || 0);
        }, 0);
    }
    // Compatibility only while the Stage 4.2 migration is rolling out.
    const sizes = normalizeSizes(item === null || item === void 0 ? void 0 : item.sizes);
    if (sizes.length) {
        const sizeStock = (item === null || item === void 0 ? void 0 : item.size_stock) && typeof item.size_stock === 'object'
            ? item.size_stock
            : {};
        if (size !== undefined)
            return Math.max(0, Number(sizeStock[size]) || 0);
        return sizes.reduce((sum, option) => sum + Math.max(0, Number(sizeStock[option]) || 0), 0);
    }
    return Math.max(0, Number(item === null || item === void 0 ? void 0 : item.stock) || 0);
}
function totalStock(item) {
    return variantOptionStock(item);
}
async function fetchPublicCatalogPayload(shopSlug = '') {
    const slug = String(shopSlug || '').trim();
    const catalogPath = slug
        ? `/public-catalog?shop=${encodeURIComponent(slug)}`
        : '/public-catalog';
    const catalogResponse = await apiFetch(catalogPath, {
        method: 'GET',
        timeoutMs: 15000
    });
    const catalogPayload = await catalogResponse.json();
    if (!catalogResponse.ok || !(catalogPayload === null || catalogPayload === void 0 ? void 0 : catalogPayload.ok)) {
        throw new Error((catalogPayload === null || catalogPayload === void 0 ? void 0 : catalogPayload.error) || `HTTP ${catalogResponse.status}`);
    }
    return catalogPayload;
}

function normalizePublicCatalogPayload(catalogPayload) {
    const data = Array.isArray(catalogPayload === null || catalogPayload === void 0 ? void 0 : catalogPayload.products)
        ? catalogPayload.products
        : [];
    const variantRows = Array.isArray(catalogPayload === null || catalogPayload === void 0 ? void 0 : catalogPayload.variants)
        ? catalogPayload.variants
        : [];
    const variantsByProduct = new Map();
    variantRows.forEach(variant => {
        const key = String(variant.product_id);
        if (!variantsByProduct.has(key))
            variantsByProduct.set(key, []);
        variantsByProduct.get(key).push(variant);
    });
    const now = new Date();
    return data
        .filter(item => {
        var _a;
        const s = item.sellers;
        if (((_a = item === null || item === void 0 ? void 0 : item.extra_fields) === null || _a === void 0 ? void 0 : _a.is_published) === false)
            return false;
        if (!s)
            return true;
        if (s.active === false)
            return false;
        if (s.plan_expires_at && new Date(s.plan_expires_at) < now)
            return false;
        return true;
    })
        .map(item => {
        const s = item.sellers || {};
        return Object.assign(Object.assign({}, item), {
            category: normalizeCategory(item.category),
            variants: variantsByProduct.get(String(item.id)) || [],
            _variantsLoaded: true,
            pickup_city: s.pickup_city || null,
            pickup_address: s.pickup_address || null
        });
    });
}

async function loadStoreCatalogSnapshot(shopSlug) {
    const slug = String(shopSlug || '').trim();
    if (!slug)
        throw new Error('SHOP_SLUG_REQUIRED');
    const catalogPayload = await fetchPublicCatalogPayload(slug);
    const normalized = normalizePublicCatalogPayload(catalogPayload);
    const shop = catalogPayload.shop || null;
    try {
        await applyReviewSummaries(normalized, shop && shop.id ? shop.id : null);
    }
    catch (error) {
        console.warn('[reviews] storefront snapshot summaries unavailable', error);
        normalized.forEach(product => {
            product._avgStars = null;
            product._reviewCount = 0;
        });
    }
    return { products: normalized, shop };
}

async function loadCatalog(options = {}) {
    var _a, _b, _c;
    const shopSlug = window._shopSlug || new URLSearchParams(window.location.search).get('shop');
    let catalogPayload;
    try {
        catalogPayload = await fetchPublicCatalogPayload(shopSlug);
    }
    catch (catalogError) {
        console.error('public catalog load failed:', catalogError);
        window._catalog = [];
        window._variantInventoryUnavailable = true;
        if (options.throwOnError)
            throw catalogError;
        renderCategoryCounts();
        renderHomePicks([]);
        showToast('Каталог временно недоступен');
        return [];
    }
    const normalized = normalizePublicCatalogPayload(catalogPayload);
    window._variantInventoryUnavailable = false;
    window._currentShop = catalogPayload.shop || null;
    if (!normalized.length) {
        window._catalog = [];
        renderCategoryCounts();
        renderHomePicks([]);
        return [];
    }
    window._catalog = normalized;
    syncCartWithCatalog();
    window._products = window._products || {};
    window._products.clothes = normalized.filter(item => item.category === 'clothes');
    window._products.beauty = normalized.filter(item => item.category === 'beauty');
    window._products.shoes = normalized.filter(item => item.category === 'shoes');
    window._products.accessories = normalized.filter(item => item.category === 'accessories');
    window._products.perfume = normalized.filter(item => item.category === 'perfume');
    renderCategoryCounts();
    renderHomePicks(normalized);
    // Скрываем категории без товаров если открыт конкретный магазин
    if (window._shopSlug) {
        const hasClothes = normalized.some(i => i.category === 'clothes');
        const hasBeauty = normalized.some(i => i.category === 'beauty');
        const hasShoes = normalized.some(i => i.category === 'shoes');
        const hasAccessories = normalized.some(i => i.category === 'accessories');
        const hasPerfume = normalized.some(i => i.category === 'perfume');
        const btnClothes = document.getElementById('categoryBtnClothes');
        const btnBeauty = document.getElementById('categoryBtnBeauty');
        const btnShoes = document.getElementById('categoryBtnShoes');
        const btnAccessories = document.getElementById('categoryBtnAccessories');
        const btnPerfume = document.getElementById('categoryBtnPerfume');
        if (btnClothes)
            btnClothes.style.display = hasClothes ? '' : 'none';
        if (btnBeauty)
            btnBeauty.style.display = hasBeauty ? '' : 'none';
        if (btnShoes)
            btnShoes.style.display = hasShoes ? '' : 'none';
        if (btnAccessories)
            btnAccessories.style.display = hasAccessories ? '' : 'none';
        if (btnPerfume)
            btnPerfume.style.display = hasPerfume ? '' : 'none';
    }
    if (((_a = document.getElementById('searchPage')) === null || _a === void 0 ? void 0 : _a.style.display) === 'block') {
        renderSearchResults(getSearchMatches(searchQuery), searchQuery);
    }
    const discountsPage = document.getElementById('discountsPage');
    if (discountsPage && discountsPage.style.display === 'block') {
        renderDiscountsPage(normalized);
    }
    if (window._currentShop) {
        const shop = window._currentShop;
        const shopKicker = document.getElementById('shopKicker');
        const shopTitle = document.getElementById('shopTitle');
        const shopSubtitle = document.getElementById('shopSubtitle');
        if (shopKicker)
            shopKicker.innerText = shop.shop_name;
        if (shopTitle)
            shopTitle.innerText = shop.shop_name;
        if (shopSubtitle)
            shopSubtitle.innerText = shop.description || '';
        document.getElementById('allShopsBtn').style.display = 'block';
        // Показываем красивую шапку магазина
        const banner = document.getElementById('shopBanner');
        if (banner) {
            const avatarEl = document.getElementById('shopBannerAvatar');
            const safeShopLogo = safeHttpsUrl(shop.logo);
            if (safeShopLogo) {
                avatarEl.innerHTML = `<img src="${escHtml(safeShopLogo)}" style="width:100%;height:100%;object-fit:cover;border-radius:50%;">`;
            }
            else {
                avatarEl.innerHTML = '';
                avatarEl.innerText = shop.shop_name.charAt(0).toUpperCase();
            }
            document.getElementById('shopBannerName').innerText = shop.shop_name;
            document.getElementById('shopBannerDesc').innerText = shop.description || '';
            const igBlock = document.getElementById('shopBannerInstagram');
            const igLink = document.getElementById('shopBannerInstagramLink');
            const safeInstagramUrl = safeHttpsUrl(shop.instagram);
            if (safeInstagramUrl && igBlock && igLink) {
                igLink.href = safeInstagramUrl;
                igLink.rel = 'noopener noreferrer';
                igBlock.style.display = 'block';
            }
            else if (igBlock) {
                igBlock.style.display = 'none';
            }
            // Рейтинг, доставка, возврат
            const infoBlock = document.getElementById('shopBannerInfo');
            const deliveryEl = document.getElementById('shopBannerDelivery');
            const returnEl = document.getElementById('shopBannerReturn');
            const ratingBlock = document.getElementById('shopBannerRating');
            const ratingVal = document.getElementById('shopBannerRatingValue');
            if (deliveryEl) {
                deliveryEl.innerText = shop.delivery_info || 'Условия доставки уточняйте у продавца.';
            }
            if (returnEl) {
                returnEl.innerText = shop.return_policy || 'Возврат и обмен осуществляются продавцом согласно законодательству РФ. Условия уточняйте перед оформлением заказа.';
            }
            if (ratingBlock)
                ratingBlock.style.display = 'none';
            if (ratingVal)
                ratingVal.innerText = '';
            if (infoBlock)
                infoBlock.style.display = 'block';
            if (canonicalStorefrontOwnsShopUi()) {
                hideLegacyShopUi();
            } else {
                loadShopSubscription(shop.id);
                banner.style.display = 'block';
                // Legacy fallback only when the canonical Storefront runtime is unavailable.
                const hero = document.getElementById('homeHero');
                if (hero)
                    hero.style.display = 'none';
            }
        }
    }
    // Verified rating summaries are served by the backend; the browser never reads reviews directly.
    try {
        const sellerId = window._shopSlug && window._currentShop
            ? window._currentShop.id
            : null;
        const reviewBundle = await applyReviewSummaries(normalized, sellerId);
        window._catalog = normalized;
        Object.keys(window._products || {}).forEach(cat => {
            window._products[cat] = normalized.filter(item => item.category === cat);
        });
        if (window._shopSlug && window._currentShop) {
            const count = Number(((_b = reviewBundle.sellerSummary) === null || _b === void 0 ? void 0 : _b.reviews_count) || 0);
            const average = Number(((_c = reviewBundle.sellerSummary) === null || _c === void 0 ? void 0 : _c.rating_avg) || 0);
            renderShopStats(window._currentShop, average * count, count);
        }
    }
    catch (error) {
        console.warn('[reviews] catalog summaries unavailable', error);
        normalized.forEach(product => {
            product._avgStars = null;
            product._reviewCount = 0;
        });
    }
    // Фолбэк: магазин открыт, но товаров/отзывов нет — показать хотя бы «На платформе»
    if (window._shopSlug && window._currentShop) {
        const statsBlock = document.getElementById('shopBannerStats');
        if (statsBlock && statsBlock.style.display === 'none') {
            renderShopStats(window._currentShop, 0, 0);
        }
    }
    return normalized;
}
// === ФИЛЬТРЫ КАТАЛОГА ===
let activeFilters = (() => {
    try {
        const s = JSON.parse(localStorage.getItem(FILTERS_KEY) || '{}');
        return { subcategory: '', presetKey: '', presetLabel: '', sortBy: s.sortBy || 'newest', halalOnly: false, pickupOnly: false, pickupCity: '', onlyDiscount: false, inStock: false };
    }
    catch (_a) {
        return { subcategory: '', presetKey: '', presetLabel: '', sortBy: 'newest', halalOnly: false, pickupOnly: false, pickupCity: '', onlyDiscount: false, inStock: false };
    }
})();
function countActiveFilters() {
    let n = 0;
    if (activeFilters.subcategory || activeFilters.presetKey)
        n++;
    if (activeFilters.halalOnly)
        n++;
    if (activeFilters.pickupCity)
        n++;
    if (activeFilters.onlyDiscount)
        n++;
    if (activeFilters.inStock)
        n++;
    if (activeFilters.sortBy !== 'newest')
        n++;
    return n;
}
function resetFilters() {
    activeFilters = { subcategory: '', presetKey: '', presetLabel: '', sortBy: 'newest', halalOnly: false, pickupOnly: false, pickupCity: '', onlyDiscount: false, inStock: false };
    try {
        localStorage.setItem(FILTERS_KEY, JSON.stringify({ sortBy: 'newest' }));
    }
    catch (_a) { }
}
function setFilter(key, value) {
    activeFilters[key] = value;
    if (key === 'subcategory') {
        activeFilters.presetKey = '';
        activeFilters.presetLabel = '';
    }
    if (key === 'sortBy') {
        try {
            localStorage.setItem(FILTERS_KEY, JSON.stringify({ sortBy: value }));
        }
        catch (_a) { }
    }
    if (currentCategory && buyerCategoryPageId(currentCategory)) {
        loadProducts(currentCategory);
    }
}
function resetCategoryPresetFilter() {
    activeFilters.presetKey = '';
    activeFilters.presetLabel = '';
    if (currentCategory && buyerCategoryPageId(currentCategory)) {
        loadProducts(currentCategory);
    }
}
function applyCategoryFilters(items) {
    let result = [...items];
    if (activeFilters.presetKey) {
        result = result.filter(item => matchesHomeCategoryPreset(item, currentCategory, activeFilters.presetKey));
    }
    if (activeFilters.subcategory) {
        result = result.filter(i => i.subcategory === activeFilters.subcategory);
    }
    if (activeFilters.halalOnly)
        result = result.filter(i => i.is_halal);
    if (activeFilters.pickupCity)
        result = result.filter(i => i.pickup_city === activeFilters.pickupCity);
    if (activeFilters.onlyDiscount)
        result = result.filter(i => i.previous_price && Number(i.previous_price) > Number(i.price));
    if (activeFilters.inStock)
        result = result.filter(i => {
            const stk = totalStock(i);
            return i._variantsLoaded
                ? stk > 0
                : (stk > 0 || (i.stock === null && !i.size_stock) || (i.stock === undefined && !i.size_stock));
        });
    switch (activeFilters.sortBy) {
        case 'price_asc':
            result.sort((a, b) => buyerProductPriceSummary(a).min - buyerProductPriceSummary(b).min);
            break;
        case 'price_desc':
            result.sort((a, b) => buyerProductPriceSummary(b).min - buyerProductPriceSummary(a).min);
            break;
        case 'discount':
            result.sort((a, b) => buyerProductDiscount(b) - buyerProductDiscount(a));
            break;
        case 'newest':
        default:
            result.sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')));
            break;
    }
    return result;
}
function renderCategoryFilters(category, allItems, filteredCount) {
    const pageEl = document.getElementById(buyerCategoryPageId(category));
    const grid = document.getElementById(buyerCategoryGridId(category));
    if (!pageEl || !grid)
        return;
    const filterId = buyerCategoryPageId(category) === 'dynamicCategoryPage'
        ? 'dynamicCategoryFilters'
        : category + 'Filters';
    let bar = document.getElementById(filterId);
    if (!bar) {
        bar = document.createElement('div');
        bar.id = filterId;
        bar.className = 'category-filters';
        grid.parentNode.insertBefore(bar, grid);
    }
    const subs = [...new Set(allItems.map(i => i.subcategory).filter(Boolean))].sort();
    const cities = [...new Set(allItems.map(i => i.pickup_city).filter(Boolean))].sort();
    const productType = buyerCategoryProductType(category);
    const isBeautyOrPerfume = productType === 'beauty' || productType === 'perfume';
    const activeCount = countActiveFilters();
    const subChips = subs.length > 0
        ? `<div class="filter-chips">
            ${activeFilters.presetKey
            ? `<button class="filter-chip active" onclick="resetCategoryPresetFilter()">${escHtml(activeFilters.presetLabel)} · Сбросить</button>`
            : `<button class="filter-chip ${!activeFilters.subcategory ? 'active' : ''}" onclick="setFilter('subcategory','')">Все</button>`}
            ${subs.map(s => `<button class="filter-chip ${activeFilters.subcategory === s ? 'active' : ''}" onclick="setFilter('subcategory',${inlineJsArg(s)})">${escHtml(s)}</button>`).join('')}
        </div>` : '';
    bar.innerHTML = `
        ${subChips}
        <div class="filter-row">
            <select class="filter-sort" onchange="setFilter('sortBy', this.value)">
                <option value="newest" ${activeFilters.sortBy === 'newest' ? 'selected' : ''}>Сначала новые</option>
                <option value="price_asc" ${activeFilters.sortBy === 'price_asc' ? 'selected' : ''}>Цена ↑</option>
                <option value="price_desc" ${activeFilters.sortBy === 'price_desc' ? 'selected' : ''}>Цена ↓</option>
                <option value="discount" ${activeFilters.sortBy === 'discount' ? 'selected' : ''}>Скидка ↓</option>
            </select>
            <button class="filter-toggle ${activeFilters.onlyDiscount ? 'active' : ''}" onclick="setFilter('onlyDiscount', ${!activeFilters.onlyDiscount})">% Скидки</button>
            <button class="filter-toggle ${activeFilters.inStock ? 'active' : ''}" onclick="setFilter('inStock', ${!activeFilters.inStock})">В наличии</button>
            ${isBeautyOrPerfume ? `<button class="filter-toggle ${activeFilters.halalOnly ? 'active' : ''}" onclick="setFilter('halalOnly', ${!activeFilters.halalOnly})">☪ Халяль</button>` : ''}
            ${cities.length ? `<select class="filter-sort" onchange="setFilter('pickupCity', this.value)">
                <option value="" ${!activeFilters.pickupCity ? 'selected' : ''}>📍 Любой город</option>
                ${cities.map(c => `<option value="${escHtml(c)}" ${activeFilters.pickupCity === c ? 'selected' : ''}>📍 ${escHtml(c)}</option>`).join('')}
            </select>` : ''}
        </div>
        <div class="filter-meta">
            <span>Найдено: ${filteredCount}</span>
            ${activeCount > 0 ? `<button class="filter-reset" onclick="resetFilters();loadProducts(${inlineJsArg(category)});">Сбросить фильтры (${activeCount})</button>` : ''}
        </div>
    `;
}
function formatRubles(value) {
    const number = Number(value || 0);
    const safeNumber = Number.isFinite(number) ? Math.round(number) : 0;
    return `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(safeNumber)} ₽`;
}

function buyerProductPriceSummary(product) {
    const api = window.DZ_PRODUCT_CARD;
    if (api && typeof api.priceSummary === 'function') {
        return api.priceSummary(product);
    }
    const fallback = Math.max(0, Number(product && product.price) || 0);
    return { min: fallback, max: fallback, varies: false, count: 1 };
}
function buyerProductEffectivePrice(product, size, color) {
    const api = window.DZ_PRODUCT_CARD;
    if (api && typeof api.resolvePrice === 'function') {
        return api.resolvePrice(product, size, color);
    }
    return Math.max(0, Number(product && product.price) || 0);
}
function buyerProductDiscount(product) {
    const summary = buyerProductPriceSummary(product);
    if (summary.varies) return 0;
    return computeDiscount(summary.min, product && product.previous_price);
}
function renderSelectedProductPrice(product) {
    const priceEl = document.getElementById('productPrice');
    if (!priceEl || !product) return;
    const sizes = normalizeSizes(product.sizes);
    const colors = normalizeProductColors(product);
    const selectionComplete = (!sizes.length || selectedSize) && (!colors.length || selectedColor);
    const summary = buyerProductPriceSummary(product);
    const currentPrice = selectionComplete
        ? buyerProductEffectivePrice(product, selectedSize, selectedColor)
        : summary.min;
    const prefix = !selectionComplete && summary.varies ? 'от ' : '';
    const previous = !summary.varies && product.previous_price && Number(product.previous_price) > Number(currentPrice)
        ? Number(product.previous_price)
        : null;
    const discount = previous ? computeDiscount(currentPrice, previous) : 0;
    priceEl.innerHTML = `
        <span class="nv-product-current-price">${prefix}${formatRubles(currentPrice)}</span>
        ${previous ? `<span class="nv-product-old-price">${formatRubles(previous)}</span>` : ''}
        ${discount > 0 ? `<span class="nv-product-discount">−${discount}%</span>` : ''}
    `;
}

function resetBuyerHorizontalViewport() {
    const scrollingElement = document.scrollingElement || document.documentElement;
    if (scrollingElement && scrollingElement.scrollLeft !== 0)
        scrollingElement.scrollLeft = 0;
    if (document.documentElement.scrollLeft !== 0)
        document.documentElement.scrollLeft = 0;
    if (document.body && document.body.scrollLeft !== 0)
        document.body.scrollLeft = 0;
    document.querySelectorAll('.native-catalog-page, .native-products-grid').forEach(element => {
        if (element.scrollLeft !== 0)
            element.scrollLeft = 0;
    });
}

function installCatalogHorizontalGuard() {
    if (window.__nevoCatalogHorizontalGuardInstalled)
        return;
    window.__nevoCatalogHorizontalGuardInstalled = true;
    let tracking = false;
    let allowHorizontalRail = false;
    let startX = 0;
    let startY = 0;
    const allowedRailSelector = '.filter-chips, .filter-row, .home-picks, .nv-size-guide-scroll, .photo-slider';
    document.addEventListener('touchstart', event => {
        const touch = event.touches && event.touches[0];
        const target = event.target instanceof Element ? event.target : null;
        const catalogPage = target && target.closest('.native-catalog-page');
        tracking = Boolean(touch && catalogPage);
        allowHorizontalRail = Boolean(target && target.closest(allowedRailSelector));
        if (!tracking)
            return;
        startX = touch.clientX;
        startY = touch.clientY;
    }, { passive: true });
    document.addEventListener('touchmove', event => {
        if (!tracking || allowHorizontalRail || !event.touches || !event.touches[0])
            return;
        const touch = event.touches[0];
        const deltaX = touch.clientX - startX;
        const deltaY = touch.clientY - startY;
        if (Math.abs(deltaX) > Math.abs(deltaY) + 5)
            event.preventDefault();
    }, { passive: false });
    const finishGesture = () => {
        if (tracking)
            resetBuyerHorizontalViewport();
        tracking = false;
        allowHorizontalRail = false;
    };
    document.addEventListener('touchend', finishGesture, { passive: true });
    document.addEventListener('touchcancel', finishGesture, { passive: true });
    window.addEventListener('resize', resetBuyerHorizontalViewport, { passive: true });
    window.addEventListener('orientationchange', resetBuyerHorizontalViewport, { passive: true });
}

function renderCommercePhoto(item, options = {}) {
    const photo = safeHttpsUrl(item && item.photo);
    const alt = String(options.alt || (item && item.name) || 'Товар');
    const placeholder = String(options.placeholder || (item && item.icon) || '🛍');
    const mode = ['preview', 'cart', 'detail'].includes(options.mode)
        ? options.mode
        : 'preview';
    if (!photo)
        return `<span class="nv-catalog-placeholder nv-commerce-photo-placeholder nv-commerce-photo-placeholder--${mode}" aria-hidden="true">${escHtml(placeholder)}</span>`;
    return `<img class="nv-commerce-photo-image nv-commerce-photo-image--${mode}" src="${escHtml(photo)}" alt="${escHtml(alt)}" loading="lazy" decoding="async">`;
}

function getVisibleBuyerPageId() {
    const pageIds = [
        'homePage', 'catalogHubPage', 'clothesPage', 'beautyPage', 'shoesPage',
        'accessoriesPage', 'perfumePage', 'dynamicCategoryPage', 'discountsPage', 'favoritesPage', 'searchPage',
        'cartPage', 'profilePage', 'ordersPage'
    ];
    return pageIds.find(pageId => {
        const page = document.getElementById(pageId);
        return page && !page.hidden && page.style.display !== 'none';
    }) || 'homePage';
}

function captureProductReturnState(pageId = getVisibleBuyerPageId(), category = currentCategory) {
    productReturnState = {
        pageId,
        category: category || null,
        scrollY: Math.max(0, Math.round(window.scrollY || 0))
    };
    try {
        const nextState = Object.assign({}, window.history.state || {}, {
            nevoProductReturn: productReturnState
        });
        window.history.replaceState(nextState, document.title);
    }
    catch (_) { }
}

function restoreProductReturnPosition(expectedPageId) {
    const saved = productReturnState || (window.history.state && window.history.state.nevoProductReturn);
    if (!saved || (expectedPageId && saved.pageId !== expectedPageId))
        return;
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            window.scrollTo({ left: 0, top: Number(saved.scrollY || 0), behavior: 'auto' });
        });
    });
}

function renderCatalogProductCard(item, options = {}) {
    const discount = computeDiscount(item.price, item.previous_price);
    const stock = totalStock(item);
    const hasStock = item._variantsLoaded
        ? stock > 0
        : (stock > 0 || (!item.stock && !item.size_stock));
    const openAction = String(options.openAction || '');
    const favoriteLabel = String(options.favoriteLabel || 'В избранное');
    const rating = item._avgStars
        ? `<div class="nv-catalog-rating"><i data-dz-icon="star"></i><span>${escHtml(item._avgStars)}</span>${item._reviewCount ? `<small>${Number(item._reviewCount)} ${pluralReviews(Number(item._reviewCount))}</small>` : ''}</div>`
        : '';
    return `
        <article class="product-card nv-catalog-card${hasStock ? '' : ' is-unavailable'}" onclick="${openAction}">
            <div class="product-img nv-catalog-media">
                ${renderCommercePhoto(item)}
                ${discount > 0 ? `<span class="discount-badge">−${discount}%</span>` : ''}
                ${item.video_url ? '<span class="nv-catalog-video" aria-label="Есть видео"><i data-dz-icon="play"></i></span>' : ''}
                ${!hasStock ? '<span class="out-of-stock-overlay"><span class="out-of-stock-label">Нет в наличии</span></span>' : ''}
                <button class="fav-btn ${isFavorite(item.id) ? 'active' : ''}" data-id="${escHtml(item.id)}" type="button" onclick="onFavClick(event, ${inlineJsArg(item.id)})" aria-label="${escHtml(favoriteLabel)}" aria-pressed="${isFavorite(item.id) ? 'true' : 'false'}">
                    <i data-dz-icon="heart"></i>
                </button>
            </div>
            <div class="product-info nv-catalog-card-body">
                ${item.brand ? `<div class="product-brand">${escHtml(item.brand)}</div>` : ''}
                <div class="product-name">${escHtml(item.name)}</div>
                ${rating}
                <div class="nv-catalog-card-footer">
                    <div class="product-price">
                        <span>${formatRubles(item.price)}</span>
                        ${item.previous_price && Number(item.previous_price) > Number(item.price)
                            ? `<span class="old-price">${formatRubles(item.previous_price)}</span>` : ''}
                    </div>
                </div>
            </div>
        </article>`;
}
function renderProductsGrid(grid, items, category) {
    if (!items || items.length === 0) {
        grid.innerHTML = `
            <div class="nv-catalog-empty">
                <span class="nv-catalog-empty-icon"><i data-dz-icon="package-search"></i></span>
                <strong>Ничего не найдено</strong>
                <span>Попробуйте изменить фильтры или открыть другую категорию.</span>
                <button type="button" onclick="resetFilters();loadProducts(${inlineJsArg(category)});">Сбросить фильтры</button>
            </div>`;
        if (window.DZ_ICONS)
            window.DZ_ICONS.render(document);
        return;
    }
    const cardApi = window.DZ_PRODUCT_CARD || null;
    if (cardApi && typeof cardApi.create === 'function') {
        const cards = items.map((item, index) => cardApi.create(item, {
            surface: 'catalog',
            hasStock: function (product) {
                const stock = totalStock(product);
                return product && product._variantsLoaded
                    ? stock > 0
                    : (stock > 0 || (!product.stock && !product.size_stock));
            },
            isFavorite: function (product) { return isFavorite(product.id); },
            onFavorite: function (event, product) { onFavClick(event, product.id); },
            onOpen: function () { openProductById(category, index); }
        }));
        grid.replaceChildren(...cards);
    } else {
        grid.innerHTML = items.map((item, index) => renderCatalogProductCard(item, {
            openAction: `openProductById(${inlineJsArg(category)}, ${index})`
        })).join('');
    }
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
    fetchAndApplyRatings(items, category);
}
async function loadProducts(category) {
    const gridId = buyerCategoryGridId(category);
    const grid = document.getElementById(gridId);
    if (!grid)
        return;
    const catalog = window._catalog || await loadCatalog();
    const allInCat = (catalog || []).filter(item => item.category === category);
    if (allInCat.length === 0) {
        grid.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-secondary)">Товары не найдены</div>';
        const bar = document.getElementById(
            buyerCategoryPageId(category) === 'dynamicCategoryPage'
                ? 'dynamicCategoryFilters'
                : category + 'Filters'
        );
        if (bar)
            bar.innerHTML = '';
        return;
    }
    const filtered = applyCategoryFilters(allInCat);
    window._products = window._products || {};
    window._products[category] = filtered;
    renderCategoryFilters(category, allInCat, filtered.length);
    renderProductsGrid(grid, filtered, category);
}
async function fetchAndApplyRatings(products, category) {
    try {
        await applyReviewSummaries(products);
        if (window._products)
            window._products[category] = products;
    }
    catch (error) {
        console.warn('[reviews] category summaries unavailable', error);
    }
}
function renderHomePicks(items) {
    var _a, _b;
    const picks = document.getElementById('homePicks');
    if (!picks)
        return;
    const list = (items || [])
        .slice()
        .sort((a, b) => {
        const aDate = new Date(a.created_at || 0).getTime() || 0;
        const bDate = new Date(b.created_at || 0).getTime() || 0;
        return bDate - aDate;
    })
        .slice(0, 4);
    if (list.length === 0) {
        picks.innerHTML = `
                    <div class="home-empty-state">
                        <i data-dz-icon="package-open"></i>
                        <strong>Новинок пока нет</strong>
                        <span>Свежие товары появятся здесь после добавления магазинами.</span>
                    </div>
                `;
        if (window.DZ_ICONS)
            window.DZ_ICONS?.render(document);
        return;
    }
    picks.innerHTML = list.map(item => {
        const catalogIndex = (window._catalog || []).findIndex(product => String(product.id) === String(item.id));
        const discount = computeDiscount(item.price, item.previous_price);
        const favorite = isFavorite(item.id);
        const previousPrice = Number(item.previous_price) > Number(item.price)
            ? `<span class="home-pick-old-price">${formatRubles(item.previous_price)}</span>`
            : '';
        return `
                    <article class="home-pick-card" onclick="openProductByCatalogIndex(${catalogIndex})">
                        <div class="home-pick-media">
                            ${discount > 0 ? `<span class="home-discount-badge">−${discount}%</span>` : ''}
                            <button
                                class="home-favorite-btn ${favorite ? 'active' : ''}"
                                type="button"
                                data-id="${escHtml(String(item.id || ''))}"
                                onclick="onFavClick(event, ${inlineJsArg(item.id)})"
                                aria-label="${favorite ? 'Удалить из избранного' : 'Добавить в избранное'}"
                            >
                                <i data-dz-icon="heart"></i>
                            </button>
                            ${renderCommercePhoto(item, { placeholder: item.icon || '🛍' })}
                        </div>
                        <div class="home-pick-body">
                            ${item.brand ? `<div class="home-pick-brand">${escHtml(item.brand)}</div>` : ''}
                            <div class="home-pick-name">${escHtml(item.name || 'Товар')}</div>
                            <div class="home-pick-price-row">
                                <span class="home-pick-price">${formatRubles(item.price)}</span>
                                ${previousPrice}
                            </div>
                        </div>
                    </article>
                `;
    }).join('');
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function addToCartByCatalogIndex(index) {
    const item = (window._catalog || [])[index];
    if (!item)
        return;
    addToCart(item);
}
function updateProductActionBar(show) {
    const bar = document.getElementById('productActionBar');
    if (!bar)
        return;
    bar.style.display = show ? 'block' : 'none';
}
function openProductByCatalogIndex(index) {
    const item = (window._catalog || [])[index];
    if (!item)
        return;
    captureProductReturnState('homePage', null);
    openProductDetail(item);
}
function openProductById(category, index) {
    var _a, _b;
    const item = (_b = (_a = window._products) === null || _a === void 0 ? void 0 : _a[category]) === null || _b === void 0 ? void 0 : _b[index];
    if (!item)
        return;
    captureProductReturnState(buyerCategoryPageId(category) || 'homePage', category);
    openProductDetail(item);
}
function addToCartById(category, index) {
    var _a, _b;
    const item = (_b = (_a = window._products) === null || _a === void 0 ? void 0 : _a[category]) === null || _b === void 0 ? void 0 : _b[index];
    if (!item)
        return;
    addToCart(item);
}
// ===== СТРАНИЦА ТОВАРА =====
function getSelectedProductOptions(product) {
    const sizesEl = document.getElementById('productSizes');
    const colorsEl = document.getElementById('productColors');
    const hasSizes = sizesEl && sizesEl.style.display !== 'none' && sizesEl.children.length > 0;
    const hasColors = colorsEl && colorsEl.style.display !== 'none' && colorsEl.children.length > 0;
    if (hasSizes && !selectedSize) {
        const title = document.getElementById('sizesTitle');
        if (title) {
            title.classList.add('select-required');
            title.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        const hasAvailableSize = Array.from(sizesEl.querySelectorAll('[data-variant-size]'))
            .some(button => !button.disabled);
        showToast(hasAvailableSize ? 'Выберите размер' : 'Нет доступных размеров');
        return null;
    }
    if (hasColors && !selectedColor) {
        const title = document.getElementById('colorsTitle');
        if (title) {
            title.classList.add('select-required');
            title.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        showToast('Выберите цвет');
        return null;
    }
    const availability = getVariantAvailability(product, selectedSize, selectedColor);
    if (!availability.ok) {
        showToast(availability.error);
        return null;
    }
    return {
        size: availability.size,
        color: availability.color
    };
}
function cloneCartSnapshot(items) {
    return JSON.parse(JSON.stringify(Array.isArray(items) ? items : []));
}
function resolveProductVariantDisplayImage(product, color) {
    const mappedPhotos = getProductColorPhotos(product, color);
    if (mappedPhotos.length)
        return mappedPhotos[0];
    const primary = String(product?.photo || '').trim();
    if (primary)
        return primary;
    if (Array.isArray(product?.photos)) {
        const fallback = product.photos
            .map(value => String(value || '').trim())
            .find(Boolean);
        if (fallback)
            return fallback;
    }
    return null;
}
function buildBuyNowItem(product, options) {
    var _a, _b;
    const shopName = ((_a = product.sellers) === null || _a === void 0 ? void 0 : _a.shop_name) || product.seller_username || 'Магазин';
    const shopSlug = ((_b = product.sellers) === null || _b === void 0 ? void 0 : _b.slug) || null;
    return {
        product_id: product.id,
        seller_id: product.seller_id || null,
        seller_username: product.seller_username || null,
        shop_name: shopName,
        shop_slug: shopSlug,
        name: product.name,
        brand: product.brand || null,
        price: buyerProductEffectivePrice(product, options.size, options.color),
        previous_price: buyerProductPriceSummary(product).varies
            ? null
            : (product.previous_price ? Number(product.previous_price) : null),
        photo: resolveProductVariantDisplayImage(product, options.color),
        qty: 1,
        size: options.size || null,
        color: options.color || null
    };
}
function restoreBuyNowCart() {
    if (!buyNowMode && !buyNowCartBackup)
        return false;
    cart = cloneCartSnapshot(buyNowCartBackup || []);
    buyNowMode = false;
    buyNowCartBackup = null;
    buyNowReturnCategory = null;
    try {
        sessionStorage.removeItem(BUY_NOW_BACKUP_KEY);
    }
    catch (_) { }
    saveCart();
    updateCartBadge();
    return true;
}
function startBuyNow(product, options) {
    if (buyNowMode)
        restoreBuyNowCart();
    buyNowCartBackup = cloneCartSnapshot(cart);
    buyNowReturnCategory = currentCategory;
    buyNowMode = true;
    try {
        sessionStorage.setItem(BUY_NOW_BACKUP_KEY, JSON.stringify(buyNowCartBackup));
    }
    catch (_) { }
    cart = [buildBuyNowItem(product, options)];
    openOrder();
}
function addCurrentProductToCart(openCheckout = false) {
    const product = window._openProduct;
    if (!product)
        return;
    const options = getSelectedProductOptions(product);
    if (!options)
        return;
    if (openCheckout) {
        startBuyNow(product, options);
        return;
    }
    addToCart(product, options);
}
const productColorMediaCache = new Map();
const productColorMediaInFlight = new Map();
let activeProductPhotos = [];

function getGeneralProductPhotos(product) {
    const photos = Array.isArray(product?.photos)
        ? product.photos.map(value => String(value || '').trim()).filter(Boolean)
        : [];
    const cover = String(product?.photo || '').trim();
    if (photos.length || cover)
        return [...new Set([cover, ...photos].filter(Boolean))];
    const primary = String(product?.photo || '').trim();
    return primary ? [primary] : [];
}

function normalizeBuyerColorMedia(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value))
        return {};
    const normalized = {};
    Object.entries(value).forEach(([rawColor, rawGallery]) => {
        const color = String(rawColor || '').trim();
        if (!color || !Array.isArray(rawGallery))
            return;
        const gallery = [...new Set(rawGallery
            .map(url => String(url || '').trim())
            .filter(Boolean))].slice(0, 5);
        if (gallery.length)
            normalized[color] = gallery;
    });
    return normalized;
}

function getProductColorPhotos(product, color) {
    const productId = String(product?.id || '').trim();
    const colorKey = String(color || '').trim().toLocaleLowerCase('ru-RU');
    if (!productId || !colorKey || !productColorMediaCache.has(productId))
        return [];
    const mapping = productColorMediaCache.get(productId) || {};
    const matchedKey = Object.keys(mapping).find(key => String(key || '').trim().toLocaleLowerCase('ru-RU') === colorKey);
    const gallery = matchedKey ? mapping[matchedKey] : null;
    return Array.isArray(gallery) ? [...gallery] : [];
}

function resolveProductMediaFit(width, height) {
    const safeWidth = Number(width || 0);
    const safeHeight = Number(height || 0);
    if (!safeWidth || !safeHeight)
        return 'contain';
    const ratio = safeWidth / safeHeight;
    const frameRatio = 4 / 5;
    const portraitCoverMinRatio = 2 / 3;
    const cropSafePortrait = ratio >= portraitCoverMinRatio && ratio < frameRatio;
    const landscape = ratio >= 1.1;
    return (cropSafePortrait || landscape) ? 'cover' : 'contain';
}

function classifyProductMediaFit(media) {
    if (!media)
        return;
    const slide = media.closest && media.closest('.photo-slide');
    if (!slide)
        return;
    const width = Number(media.naturalWidth || media.videoWidth || 0);
    const height = Number(media.naturalHeight || media.videoHeight || 0);
    if (!width || !height) {
        slide.classList.add('is-media-ready');
        return;
    }
    const fit = resolveProductMediaFit(width, height);
    slide.dataset.dzMediaFit = fit;
    slide.removeAttribute('data-dz-media-backdrop-source');
    if (fit === 'contain' && media.tagName === 'IMG') {
        const source = String(media.currentSrc || media.src || '').trim();
        if (source)
            slide.dataset.dzMediaBackdropSource = source;
    }
    slide.classList.add('is-media-ready');
    const slideIndex = Number(slide.dataset.index);
    const backdrop = document.getElementById('productMediaBackdrop');
    const backdropBusy = Boolean(productMediaBackdropSettleTimer || (backdrop && backdrop.classList.contains('is-dragging')));
    if (Number.isInteger(slideIndex) && slideIndex === currentPhotoIndex && !backdropBusy)
        normalizeProductMediaBackdrop(slideIndex);
}

function bindProductMediaFit(rootEl) {
    if (!rootEl || !rootEl.querySelectorAll)
        return;
    rootEl.querySelectorAll('.photo-slide img').forEach(image => {
        const sync = () => classifyProductMediaFit(image);
        if (image.complete) {
            if (image.naturalWidth) sync();
            else image.closest('.photo-slide')?.classList.add('is-media-ready');
            return;
        }
        image.addEventListener('load', sync, { once: true });
        image.addEventListener('error', () => {
            image.closest('.photo-slide')?.classList.add('is-media-ready');
        }, { once: true });
    });
    rootEl.querySelectorAll('.photo-slide video').forEach(video => {
        const sync = () => classifyProductMediaFit(video);
        if (video.readyState >= 1 && video.videoWidth)
            sync();
        else {
            video.addEventListener('loadedmetadata', sync, { once: true });
            video.addEventListener('error', () => {
                video.closest('.photo-slide')?.classList.add('is-media-ready');
            }, { once: true });
        }
    });
}

function renderProductMedia(product, photos, options = {}) {
    const oldImgEl = document.getElementById('productImg');
    const cleanImgEl = oldImgEl.cloneNode(false);
    oldImgEl.parentNode.replaceChild(cleanImgEl, oldImgEl);
    const productImgEl = document.getElementById('productImg');
    const allPhotos = Array.isArray(photos)
        ? photos.map(value => String(value || '').trim()).filter(Boolean)
        : [];
    activeProductPhotos = [...allPhotos];
    // Собираем медиа: видео первым (если есть), потом фотки
    const mediaSlides = [];
    const photosFirst = Boolean(options.photosFirst);
    if (photosFirst)
        allPhotos.forEach(p => mediaSlides.push({ type: 'photo', url: p }));
    if (product.video_url)
        mediaSlides.push({ type: 'video', url: product.video_url });
    if (!photosFirst)
        allPhotos.forEach(p => mediaSlides.push({ type: 'photo', url: p }));
    currentPhotoIndex = 0;
    if (mediaSlides.length > 0) {
        cancelProductMediaBackdropSettle();
        productImgEl.innerHTML = `
            <div class="dz-product-media-backdrop" id="productMediaBackdrop" aria-hidden="true">
                <div class="dz-product-media-backdrop-layer is-current" data-dz-backdrop-current></div>
                <div class="dz-product-media-backdrop-layer is-target" data-dz-backdrop-target></div>
            </div>
            <div class="photo-slider" id="photoSlider">
                ${mediaSlides.map((m, i) => {
            if (m.type === 'video') {
                return `
                            <div class="photo-slide ${i === 0 ? 'active' : ''}" data-index="${i}">
                                <video src="${escHtml(safeHttpsUrl(m.url))}" controls playsinline preload="metadata" style="width:100%;height:100%;object-fit:cover;background:#000;border-radius:inherit;"></video>
                            </div>`;
            }
            const photoIdx = allPhotos.indexOf(m.url);
            return `
                        <div class="photo-slide ${i === 0 ? 'active' : ''}" data-index="${i}">
                            <img src="${escHtml(safeHttpsUrl(m.url))}" alt="${escHtml(product.name)}" onclick="openFullscreen(${photoIdx})" style="cursor:zoom-in;">
                        </div>`;
        }).join('')}
            </div>

            ${mediaSlides.length > 1 ? `
                <div class="photo-dots">
                    ${mediaSlides.map((m, i) => `
                        <button
                            class="photo-dot ${i === 0 ? 'active' : ''}"
                            type="button"
                            onclick="goToPhoto(${i})"
                            style="${m.type === 'video' ? 'background:rgba(255,255,255,0.85);' : ''}"
                            ${m.type === 'video' ? 'aria-label="Видео"' : ''}>
                            ${m.type === 'video' ? '<span style="font-size:7px;color:#000;line-height:1;">▶</span>' : ''}
                        </button>
                    `).join('')}
                </div>
            ` : ''}
        `;
        productImgEl.style.position = 'relative';
        bindProductMediaFit(productImgEl);
        normalizeProductMediaBackdrop(currentPhotoIndex);
        if (mediaSlides.length > 1) {
            initSwipe(productImgEl, mediaSlides.length);
        }
    }
    else {
        productImgEl.innerHTML = `<div style="font-size:80px;">🛍</div>`;
    }
    window.dispatchEvent(new CustomEvent('dz:buyer-product-media-changed', {
        detail: {
            product,
            color: selectedColor || null,
            photos: [...activeProductPhotos],
            mapped: Boolean(options.photosFirst)
        }
    }));
}

async function ensureProductColorMedia(product) {
    const productId = String(product?.id || '').trim();
    if (!productId)
        return {};
    if (productColorMediaCache.has(productId))
        return productColorMediaCache.get(productId);
    if (productColorMediaInFlight.has(productId))
        return productColorMediaInFlight.get(productId);

    const request = apiJson(`/public/product-media?product_id=${encodeURIComponent(productId)}`)
        .then(({ data, ok }) => {
            const responseProductId = String(data?.product_id || '').trim();
            const mapping = ok && responseProductId === productId
                ? normalizeBuyerColorMedia(data?.color_media)
                : {};
            productColorMediaCache.set(productId, mapping);
            return mapping;
        })
        .catch(error => {
            console.warn('[product-color-media] lazy media unavailable:', error);
            const fallback = {};
            productColorMediaCache.set(productId, fallback);
            return fallback;
        })
        .finally(() => {
            productColorMediaInFlight.delete(productId);
        });
    productColorMediaInFlight.set(productId, request);
    return request;
}

function applySelectedProductMedia() {
    const product = currentProduct;
    if (!product)
        return;
    const productId = String(product.id || '').trim();
    if (!productColorMediaCache.has(productId))
        return;
    const colorPhotos = getProductColorPhotos(product, selectedColor);
    if (colorPhotos.length) {
        renderProductMedia(product, colorPhotos, { photosFirst: true });
        return;
    }
    renderProductMedia(product, getGeneralProductPhotos(product), { photosFirst: false });
}

function openProductDetail(product) {
    var _a;
    if (!product)
        return;
    currentProduct = product;
    window._openProduct = product;
    selectedSize = null;
    selectedColor = null;
    renderProductMedia(product, getGeneralProductPhotos(product), { photosFirst: false });
    const colorMediaProductId = String(product.id || '').trim();
    void ensureProductColorMedia(product).then(() => {
        if (!currentProduct || String(currentProduct.id || '').trim() !== colorMediaProductId)
            return;
        applySelectedProductMedia();
    });
    const brandEl = document.getElementById('productBrand');
    if (brandEl) {
        if (product.brand) {
            brandEl.innerText = product.brand;
            brandEl.style.display = 'block';
        }
        else {
            brandEl.innerText = '';
            brandEl.style.display = 'none';
        }
    }
    const nameEl = document.getElementById('productName');
    if (nameEl) {
        nameEl.innerText = product.name || '';
        // Удалить старые бейджи (от прошлого товара)
        const oldMeta = document.getElementById('productMetaBadges');
        if (oldMeta)
            oldMeta.remove();
        const badges = [];
        if (product.subcategory)
            badges.push(`<span class="detail-meta-badge subcategory">${escHtml(product.subcategory)}</span>`);
        if (product.is_halal)
            badges.push(`<span class="detail-meta-badge halal">☪ Халяль</span>`);
        if (product.pickup_city)
            badges.push(`<span class="detail-meta-badge pickup"><i data-dz-icon="map-pin" style="width:11px;height:11px;vertical-align:-1px;margin-right:3px;"></i>Самовывоз ${escHtml(product.pickup_city)}</span>`);
        if (badges.length) {
            const meta = document.createElement('div');
            meta.id = 'productMetaBadges';
            meta.className = 'product-meta-badges';
            meta.innerHTML = badges.join('');
            nameEl.parentNode.insertBefore(meta, nameEl.nextSibling);
        }
    }
    const priceEl = document.getElementById('productPrice');
    if (priceEl) {
        renderSelectedProductPrice(product);
        // Звёзды рейтинга в карточке
        const starsEl = document.getElementById('productStarsRow');
        if (starsEl) {
            if (product._avgStars) {
                const stars = Array.from({ length: 5 }, (_, i) => `<i data-dz-icon="star" style="width:14px;height:14px;color:${i < Math.round(product._avgStars) ? '#F59E0B' : 'var(--border)'};${i < Math.round(product._avgStars) ? 'fill:#F59E0B;' : ''}"></i>`).join('');
                const cnt = product._reviewCount ? `<span style="font-size:12px;color:var(--text-secondary);margin-left:6px;">${product._reviewCount} ${pluralReviews(product._reviewCount)}</span>` : '';
                starsEl.innerHTML = `<div onclick="openReviewsPage()" style="display:inline-flex;align-items:center;gap:3px;margin-bottom:6px;cursor:pointer;-webkit-tap-highlight-color:transparent;">${stars}<span style="font-size:11px;color:var(--text-secondary);margin-left:4px;font-weight:600;">${product._avgStars}</span>${cnt}<i data-dz-icon="chevron-right" style="width:15px;height:15px;color:var(--text-secondary);margin-left:2px;"></i></div>`;
                starsEl.style.display = 'block';
            }
            else {
                // нет отзывов — показываем приглашение оставить (тоже ведёт на страницу)
                starsEl.innerHTML = `<div onclick="openReviewsPage()" style="display:inline-flex;align-items:center;gap:4px;margin-bottom:6px;cursor:pointer;-webkit-tap-highlight-color:transparent;"><i data-dz-icon="star" style="width:14px;height:14px;color:var(--border);"></i><span style="font-size:12px;color:var(--text-secondary);">Нет отзывов</span><i data-dz-icon="chevron-right" style="width:15px;height:15px;color:var(--text-secondary);"></i></div>`;
                starsEl.style.display = 'block';
            }
        }
    }
    const stockEl = document.getElementById('productStock');
    if (stockEl) {
        stockEl.textContent = '';
        stockEl.style.display = 'none';
        stockEl.setAttribute('aria-hidden', 'true');
    }
    const descriptionBlock = document.getElementById('productDescription');
    const descriptionText = document.getElementById('productDescriptionText');
    const descriptionToggle = document.getElementById('productDescriptionToggle');
    const productDescription = String(product.description || '').trim();
    if (descriptionBlock && descriptionText && descriptionToggle) {
        descriptionBlock.classList.remove('is-expanded');
        descriptionToggle.textContent = 'Показать полностью';
        if (productDescription) {
            descriptionText.textContent = productDescription;
            descriptionBlock.style.display = 'block';
            descriptionToggle.style.display = 'none';
            requestAnimationFrame(() => {
                const needsToggle = descriptionText.scrollHeight > descriptionText.clientHeight + 2;
                descriptionToggle.style.display = needsToggle ? 'inline-flex' : 'none';
            });
        }
        else {
            descriptionText.textContent = '';
            descriptionBlock.style.display = 'none';
            descriptionToggle.style.display = 'none';
        }
    }
    const sizesEl = document.getElementById('productSizes');
    const sizesTitle = document.getElementById('sizesTitle');
    const sizesTitleRow = document.getElementById('sizesTitleRow');
    const sizes = normalizeSizes(product.sizes);
    if (sizesEl && sizesTitle) {
        if (sizes.length > 0) {
            sizesEl.replaceChildren();
            sizes.forEach(rawSize => {
                const size = String(rawSize !== null && rawSize !== void 0 ? rawSize : '').trim().slice(0, 50);
                if (!size)
                    return;
                const stockForSize = variantOptionStock(product, size, undefined);
                const isOut = stockForSize <= 0;
                const button = document.createElement('button');
                button.type = 'button';
                button.className = `dz-product-size-option${isOut ? ' sold-out' : ''}`;
                button.dataset.variantSize = size;
                button.disabled = isOut;
                button.setAttribute('aria-disabled', isOut ? 'true' : 'false');
                button.setAttribute('aria-label', isOut ? `Размер ${size}, недоступен` : `Размер ${size}`);
                button.append(document.createTextNode(size));
                if (!isOut)
                    button.addEventListener('click', () => selectSize(button, size));
                sizesEl.appendChild(button);
            });
            sizesEl.style.display = 'flex';
            sizesTitle.style.display = 'block';
            if (sizesTitleRow)
                sizesTitleRow.style.display = 'flex';
        }
        else {
            sizesEl.replaceChildren();
            sizesEl.style.display = 'none';
            sizesTitle.style.display = 'none';
            if (sizesTitleRow)
                sizesTitleRow.style.display = 'none';
        }
    }
    const colorsEl = document.getElementById('productColors');
    const colorsTitle = document.getElementById('colorsTitle');
    const colors = normalizeProductColors(product);
    if (colorsEl && colorsTitle) {
        if (colors.length > 0) {
            colorsEl.replaceChildren();
            colors.forEach(rawColor => {
                const color = String(rawColor !== null && rawColor !== void 0 ? rawColor : '').trim().slice(0, 50);
                if (!color)
                    return;
                const stockForColor = variantOptionStock(product, undefined, color);
                const isOut = stockForColor <= 0;
                const button = document.createElement('button');
                button.type = 'button';
                button.className = `dz-product-color-option${isOut ? ' sold-out' : ''}`;
                button.dataset.variantColor = color;
                button.disabled = isOut;
                button.setAttribute('aria-disabled', isOut ? 'true' : 'false');
                button.setAttribute('aria-label', isOut ? `Цвет ${color}, недоступен` : `Цвет ${color}`);
                button.style.setProperty('--dz-product-color', COLOR_HEX[color] || '#bbb');
                const swatch = document.createElement('span');
                swatch.className = 'dz-product-color-swatch';
                swatch.setAttribute('aria-hidden', 'true');
                const label = document.createElement('span');
                label.className = 'dz-product-color-label';
                label.textContent = color;
                button.append(swatch, label);
                if (!isOut)
                    button.addEventListener('click', () => selectColor(button, color));
                colorsEl.appendChild(button);
            });
            colorsEl.style.display = 'flex';
            colorsTitle.style.display = 'block';
        }
        else {
            colorsEl.replaceChildren();
            colorsEl.style.display = 'none';
            colorsTitle.style.display = 'none';
        }
    }
    const optionsEl = document.getElementById('productOptions');
    if (optionsEl) {
        const hasVariantOptions = sizes.length > 0 || colors.length > 0;
        optionsEl.style.display = hasVariantOptions ? 'block' : 'none';
    }
    refreshProductVariantButtons();
    const specsRows = document.getElementById('productSpecsRows');
    const specsEmpty = document.getElementById('productSpecsEmpty');
    let hasProductDetails = false;
    if (specsRows && specsEmpty) {
        let specs = product.specs;
        if (typeof specs === 'string') {
            try {
                specs = JSON.parse(specs);
            }
            catch (_) {
                specs = null;
            }
        }
        const extras = product.extra_fields && typeof product.extra_fields === 'object'
            ? product.extra_fields
            : {};
        const rows = [];
        const seenDetailLabels = new Set();
        const addProductDetailRow = (rawLabel, rawValue) => {
            if (rawValue === null || rawValue === undefined || typeof rawValue === 'object')
                return;
            const label = String(rawLabel || '').trim();
            const value = String(rawValue).trim();
            if (!label || !value)
                return;
            const labelKey = label.toLocaleLowerCase('ru-RU');
            if (seenDetailLabels.has(labelKey))
                return;
            seenDetailLabels.add(labelKey);
            rows.push([label, value]);
        };
        if (specs && typeof specs === 'object') {
            Object.entries(specs).forEach(([key, value]) => {
                addProductDetailRow(key, value);
            });
        }
        Object.entries(extras).forEach(([key, value]) => {
            const detail = formatProductDetailExtraField(key, value);
            if (detail)
                addProductDetailRow(detail[0], detail[1]);
        });
        hasProductDetails = rows.length > 0;
        specsRows.innerHTML = hasProductDetails
            ? rows.map(([key, value]) => `
                <div class="product-specs-row">
                    <span class="product-specs-label">${escHtml(key)}</span>
                    <span class="product-specs-value">${escHtml(value)}</span>
                </div>
            `).join('')
            : '';
        specsEmpty.style.display = hasProductDetails ? 'none' : 'block';
    }
    const deliveryBody = document.getElementById('productDeliveryBody');
    if (deliveryBody) {
        const hasPickup = !!product.pickup_address;
        const pickupCity = product.pickup_city || '';
        const pickupAddr = product.pickup_address || '';
        deliveryBody.replaceChildren();
        const createDeliveryRow = (iconName, title, bodyText, extraClass = '') => {
            const row = document.createElement('div');
            row.className = `product-delivery-row ${extraClass}`.trim();
            const icon = document.createElement('span');
            icon.className = 'product-delivery-icon';
            const iconNode = document.createElement('i');
            iconNode.dataset.dzIcon = iconName;
            iconNode.className = 'lucide-action';
            icon.appendChild(iconNode);
            const content = document.createElement('div');
            const label = document.createElement('div');
            label.className = 'product-delivery-label';
            label.textContent = title;
            content.appendChild(label);
            content.append(document.createTextNode(bodyText));
            row.append(icon, content);
            return { row, content };
        };
        if (hasPickup) {
            const title = pickupCity ? `Самовывоз — ${pickupCity}` : 'Самовывоз';
            const pickup = createDeliveryRow('map-pin', title, pickupAddr);
            const copyButton = document.createElement('button');
            copyButton.type = 'button';
            copyButton.className = 'copy-address-btn';
            copyButton.textContent = 'копировать';
            copyButton.addEventListener('click', async (event) => {
                event.stopPropagation();
                try {
                    await navigator.clipboard.writeText(pickupAddr);
                    showToast('Адрес скопирован');
                }
                catch (_) {
                    showToast('Не удалось скопировать адрес');
                }
            });
            pickup.content.appendChild(copyButton);
            deliveryBody.appendChild(pickup.row);
        }
        const ozon = createDeliveryRow('package', 'Доставка Озон', 'Через сеть ПВЗ Озон по всей России — пункт выберете сами в приложении');
        deliveryBody.appendChild(ozon.row);
    }
    const returnText = document.getElementById('productReturnText');
    if (returnText) {
        returnText.textContent = 'Условия обмена и возврата уточняйте у продавца перед оформлением заказа.';
    }
    activateProductInfoTab(hasProductDetails ? 'details' : 'delivery');
    const addBtn = document.getElementById('productAddBtn');
    const buyNowBtn = document.getElementById('productBuyNowBtn');
    const stockForButtons = totalStock(product);
    const hasStockField = product._variantsLoaded || (product.stock !== null &&
        product.stock !== undefined) || (product.size_stock &&
        Object.keys(product.size_stock).length);
    const outOfStock = (product.stock_status === 'out_stock' ||
        (hasStockField && stockForButtons === 0));
    if (addBtn) {
        addBtn.disabled = outOfStock;
        addBtn.textContent = outOfStock ? 'Нет в наличии' : 'В корзину';
        addBtn.onclick = outOfStock
            ? null
            : () => addCurrentProductToCart(false);
    }
    if (buyNowBtn) {
        buyNowBtn.disabled = outOfStock;
        buyNowBtn.textContent = outOfStock ? 'Нет в наличии' : 'Купить';
        buyNowBtn.onclick = outOfStock
            ? null
            : () => addCurrentProductToCart(true);
    }
    const contactBtn = document.getElementById('productContactBtn');
    if (contactBtn) {
        if (product.seller_telegram_id) {
            contactBtn.style.display = 'flex';
            contactBtn.onclick = () => {
                tg.openTelegramLink(`https://t.me/nevo_app_bot?start=contact_${encodeURIComponent(String(product.seller_telegram_id || ''))}`);
            };
        }
        else {
            contactBtn.style.display = 'none';
            contactBtn.onclick = null;
        }
    }
    // Условия магазина уже пришли из безопасного public-catalog API.
    const publicSellerDetails = product.sellers || null;
    if (publicSellerDetails) {
        const returnText = document.getElementById('productReturnText');
        if (returnText) {
            returnText.textContent = publicSellerDetails.return_policy || 'Возврат и обмен осуществляются продавцом согласно законодательству РФ.';
        }
        const deliveryBody = document.getElementById('productDeliveryBody');
        if (deliveryBody && publicSellerDetails.delivery_info) {
            (_a = deliveryBody.querySelector('[data-seller-delivery-info]')) === null || _a === void 0 ? void 0 : _a.remove();
            const row = document.createElement('div');
            row.className = 'product-delivery-row';
            row.dataset.sellerDeliveryInfo = 'true';
            const icon = document.createElement('span');
            icon.className = 'product-delivery-icon';
            const iconNode = document.createElement('i');
            iconNode.dataset.dzIcon = 'info';
            iconNode.className = 'lucide-action';
            icon.appendChild(iconNode);
            const content = document.createElement('div');
            const label = document.createElement('div');
            label.className = 'product-delivery-label';
            label.textContent = 'Условия магазина';
            content.appendChild(label);
            content.append(document.createTextNode(String(publicSellerDetails.delivery_info).slice(0, 1000)));
            row.append(icon, content);
            deliveryBody.prepend(row);
            if (window.DZ_ICONS)
                window.DZ_ICONS.render(document);
        }
    }
    // Таблица размеров — наполняем модалку и показываем ссылку рядом с размерами
    const sizeGuideLink = document.getElementById('sizeGuideLink');
    const sizeGuideCategories = ['clothes', 'shoes'];
    const sizeRows = document.getElementById('sizeGuideModalRows');
    if (sizeGuideLink && sizeRows && sizes.length > 0 && sizeGuideCategories.includes(product.category)) {
        const tables = {
            clothes: [
                { size: 'XS', chest: '80-84', waist: '60-64', hips: '86-90' },
                { size: 'S', chest: '84-88', waist: '64-68', hips: '90-94' },
                { size: 'M', chest: '88-92', waist: '68-72', hips: '94-98' },
                { size: 'L', chest: '92-96', waist: '72-76', hips: '98-102' },
                { size: 'XL', chest: '96-100', waist: '76-80', hips: '102-106' },
                { size: 'XXL', chest: '100-104', waist: '80-84', hips: '106-110' },
            ],
            shoes: [
                { size: '36', val: '22.5' }, { size: '37', val: '23.5' },
                { size: '38', val: '24.5' }, { size: '39', val: '25.5' },
                { size: '40', val: '26' }, { size: '41', val: '26.5' },
                { size: '42', val: '27' }, { size: '43', val: '27.5' },
            ]
        };
        const head = document.getElementById('sizeGuideModalHead');
        if (product.category === 'shoes') {
            if (head)
                head.innerHTML = `
            <th style="padding:10px 12px;text-align:left;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--border);">RU/EU</th>
            <th style="padding:10px 12px;text-align:center;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--border);">Длина стопы (см)</th>`;
            sizeRows.innerHTML = tables.shoes.map(r => `
            <tr>
                <td style="padding:9px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--text);">${r.size}</td>
                <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:center;color:var(--text-secondary);">${r.val}</td>
            </tr>`).join('');
        }
        else {
            if (head)
                head.innerHTML = `
            <th style="padding:10px 12px;text-align:left;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--border);">Размер</th>
            <th style="padding:10px 12px;text-align:center;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--border);">Грудь</th>
            <th style="padding:10px 12px;text-align:center;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--border);">Талия</th>
            <th style="padding:10px 12px;text-align:center;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--border);">Бёдра</th>`;
            sizeRows.innerHTML = tables.clothes.map(r => `
            <tr>
                <td style="padding:9px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--text);">${r.size}</td>
                <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:center;color:var(--text-secondary);">${r.chest}</td>
                <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:center;color:var(--text-secondary);">${r.waist}</td>
                <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:center;color:var(--text-secondary);">${r.hips}</td>
            </tr>`).join('');
        }
        sizeGuideLink.style.display = 'inline-flex';
    }
    else if (sizeGuideLink) {
        sizeGuideLink.style.display = 'none';
    }
    updatePage('productPage');
    trackEvent(product.id, 'view');
    // Обновляем состояние кнопки избранного
    const favBtn = document.getElementById('productFavBtn');
    if (favBtn)
        favBtn.classList.toggle('active', isFavorite(product.id));
    requestAnimationFrame(() => {
        window.scrollTo({ top: 0, behavior: 'auto' });
        const pageContent = document.querySelector('.page-content');
        if (pageContent)
            pageContent.scrollTop = 0;
        const productPage = document.getElementById('productPage');
        if (productPage)
            productPage.scrollTop = 0;
    });
    // Загружаем отзывы по названию товара
    window.dispatchEvent(new CustomEvent('dz:buyer-product-opened', {
        detail: { product }
    }));
    loadProductReviews(product.id);
}
let _currentReviewProduct = null;
function openReviewsPage() {
    const p = window._openProduct;
    if (!p)
        return;
    _currentReviewProduct = p;
    document.getElementById('productPage').style.display = 'none';
    const rp = document.getElementById('reviewsPage');
    if (rp)
        rp.style.display = 'block';
    window.scrollTo({ top: 0, behavior: 'auto' });
    loadReviewsPage(p.id);
    // Нативная кнопка "назад" Telegram ведёт обратно к товару
    try {
        if (tg.BackButton) {
            tg.BackButton.offClick(goBack);
            tg.BackButton.onClick(closeReviewsPage);
            tg.BackButton.show();
        }
    }
    catch (e) { }
}
function closeReviewsPage() {
    const rp = document.getElementById('reviewsPage');
    if (rp)
        rp.style.display = 'none';
    document.getElementById('productPage').style.display = 'block';
    // Возвращаем кнопку "назад" к обычному поведению товара
    try {
        if (tg.BackButton) {
            tg.BackButton.offClick(closeReviewsPage);
            tg.BackButton.onClick(goBack);
        }
    }
    catch (e) { }
}
// Verified review summary for the product header.
async function loadProductReviews(productId) {
    try {
        const bundle = await fetchReviewBundle({ productIds: [productId], includeReviews: false });
        const summary = bundle.summaries[String(productId)] || null;
        if (window._openProduct && String(window._openProduct.id) === String(productId)) {
            const count = Number((summary === null || summary === void 0 ? void 0 : summary.reviews_count) || 0);
            window._openProduct._avgStars = count > 0 ? Number(summary.rating_avg || 0).toFixed(1) : null;
            window._openProduct._reviewCount = count;
        }
        _refreshStarsRow();
    }
    catch (error) {
        console.warn('[reviews] product summary unavailable', error);
    }
}
function _refreshStarsRow() {
    const product = window._openProduct;
    const starsEl = document.getElementById('productStarsRow');
    if (!starsEl || !product)
        return;
    if (product._avgStars) {
        const stars = Array.from({ length: 5 }, (_, i) => `<i data-dz-icon="star" style="width:14px;height:14px;color:${i < Math.round(product._avgStars) ? '#F59E0B' : 'var(--border)'};${i < Math.round(product._avgStars) ? 'fill:#F59E0B;' : ''}"></i>`).join('');
        const count = product._reviewCount ? `<span style="font-size:12px;color:var(--text-secondary);margin-left:6px;">${product._reviewCount} ${pluralReviews(product._reviewCount)}</span>` : '';
        starsEl.innerHTML = `<div onclick="openReviewsPage()" style="display:inline-flex;align-items:center;gap:3px;margin-bottom:6px;cursor:pointer;-webkit-tap-highlight-color:transparent;">${stars}<span style="font-size:11px;color:var(--text-secondary);margin-left:4px;font-weight:600;">${product._avgStars}</span>${count}<i data-dz-icon="chevron-right" style="width:15px;height:15px;color:var(--text-secondary);margin-left:2px;"></i></div>`;
    }
    else {
        starsEl.innerHTML = `<div onclick="openReviewsPage()" style="display:inline-flex;align-items:center;gap:4px;margin-bottom:6px;cursor:pointer;-webkit-tap-highlight-color:transparent;"><i data-dz-icon="star" style="width:14px;height:14px;color:var(--border);"></i><span style="font-size:12px;color:var(--text-secondary);">Нет отзывов</span><i data-dz-icon="chevron-right" style="width:15px;height:15px;color:var(--text-secondary);"></i></div>`;
    }
    starsEl.style.display = 'block';
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
async function loadReviewsPage(productId) {
    const listEl = document.getElementById('reviewsPageList');
    const summaryEl = document.getElementById('reviewsPageSummary');
    if (!listEl)
        return;
    listEl.innerHTML = `<div style="font-size:13px;color:var(--text-secondary);padding:8px 0;">Загрузка...</div>`;
    try {
        const bundle = await fetchReviewBundle({
            productIds: [productId],
            includeReviews: true,
            limit: 100,
            offset: 0
        });
        const summary = bundle.summaries[String(productId)] || { rating_avg: 0, reviews_count: 0 };
        const reviews = bundle.reviews || [];
        const totalCount = Number(summary.reviews_count || 0);
        const average = Number(summary.rating_avg || 0);
        const distribution = summary.distribution || { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0 };
        if (!totalCount) {
            if (summaryEl)
                summaryEl.innerHTML = '';
            listEl.innerHTML = `<div style="text-align:center;padding:40px 8px;"><div style="display:inline-flex;gap:3px;margin-bottom:12px;">${Array.from({ length: 5 }, () => `<i data-dz-icon="star" style="width:24px;height:24px;color:var(--border);"></i>`).join('')}</div><div style="font-size:15px;font-weight:600;color:var(--text);margin-bottom:6px;">Здесь пока тихо</div><div style="font-size:13px;color:var(--text-secondary);line-height:1.4;max-width:280px;margin:0 auto;">После выполненного заказа покупатель сможет оставить подтверждённый отзыв</div></div>`;
            if (window.DZ_ICONS)
                window.DZ_ICONS.render(document);
            return;
        }
        if (summaryEl) {
            const bigStars = Array.from({ length: 5 }, (_, index) => `<i data-dz-icon="star" style="width:18px;height:18px;color:${index < Math.round(average) ? '#F59E0B' : 'var(--border)'};${index < Math.round(average) ? 'fill:#F59E0B;' : ''}"></i>`).join('');
            const bars = [5, 4, 3, 2, 1].map(star => {
                var _a, _b;
                const count = Number((_b = (_a = distribution[String(star)]) !== null && _a !== void 0 ? _a : distribution[star]) !== null && _b !== void 0 ? _b : 0);
                const percent = totalCount ? Math.round(count / totalCount * 100) : 0;
                return `<div style="display:flex;align-items:center;gap:8px;margin-bottom:5px;"><span style="font-size:12px;color:var(--text-secondary);width:8px;">${star}</span><div style="flex:1;height:6px;background:var(--border);border-radius:999px;overflow:hidden;"><div style="width:${percent}%;height:100%;background:#F59E0B;border-radius:999px;"></div></div></div>`;
            }).join('');
            summaryEl.innerHTML = `<div style="display:flex;gap:20px;align-items:center;padding-bottom:18px;margin-bottom:18px;border-bottom:1px solid var(--border);"><div style="text-align:center;flex-shrink:0;"><div style="font-family:var(--font-display);font-size:40px;font-weight:800;color:var(--text);line-height:1;">${average.toFixed(1)}</div><div style="display:flex;gap:2px;margin:8px 0 5px;">${bigStars}</div><div style="font-size:12px;color:var(--text-secondary);">${totalCount} ${pluralReviews(totalCount)}</div></div><div style="flex:1;">${bars}</div></div>`;
        }
        listEl.innerHTML = reviews.map(review => {
            const stars = Array.from({ length: 5 }, (_, index) => `<i data-dz-icon="star" style="width:13px;height:13px;color:${index < review.stars ? '#F59E0B' : 'var(--border)'};${index < review.stars ? 'fill:#F59E0B;' : ''}"></i>`).join('');
            const date = new Date(review.created_at).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' });
            return `<div style="padding:14px 0;border-bottom:1px solid var(--border);"><div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;"><div style="width:34px;height:34px;border-radius:50%;background:color-mix(in srgb,var(--accent) 18%,transparent);display:flex;align-items:center;justify-content:center;flex-shrink:0;"><i data-dz-icon="circle-user-round" class="lucide-stat" style="color:var(--accent);"></i></div><div style="flex:1;min-width:0;"><div style="font-size:12px;font-weight:600;color:var(--text);margin-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escHtml(review.author_name || 'Покупатель DZ')}</div><div style="display:flex;align-items:center;gap:5px;"><div style="display:flex;gap:2px;">${stars}</div><span style="font-size:10px;color:#3B6D11;display:inline-flex;align-items:center;gap:3px;"><i data-dz-icon="badge-check" style="width:11px;height:11px;"></i>Покупка подтверждена</span></div></div><span style="font-size:11px;color:var(--text-secondary);">${date}</span></div>${review.comment ? `<div style="font-size:13.5px;color:var(--text);line-height:1.55;padding-left:44px;">${escHtml(review.comment)}</div>` : ''}</div>`;
        }).join('');
        if (reviews.length < totalCount) {
            listEl.insertAdjacentHTML('beforeend', `<div style="padding:14px 0;text-align:center;font-size:12px;color:var(--text-secondary);">Показаны последние ${reviews.length} из ${totalCount}</div>`);
        }
        if (window.DZ_ICONS)
            window.DZ_ICONS.render(document);
    }
    catch (error) {
        console.warn('[reviews page]', error);
        if (summaryEl)
            summaryEl.innerHTML = '';
        listEl.innerHTML = '<div style="padding:8px 0;color:var(--text-secondary);">Не удалось загрузить отзывы</div>';
    }
}
function pluralReviews(n) {
    const m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11)
        return 'отзыв';
    if (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20))
        return 'отзыва';
    return 'отзывов';
}
async function openReviewForCurrentProduct() {
    const product = window._openProduct;
    if (!product)
        return;
    const reviewInitData = await waitForTelegramSession({ timeoutMs: 5000 });
    if (!reviewInitData) {
        showToast('Не удалось получить сессию Telegram. Откройте приложение заново');
        return;
    }
    try {
        const { response, data, ok } = await apiJson('/reviews/eligibility', {
            method: 'POST',
            timeoutMs: 10000,
            json: {
                init_data: reviewInitData,
                product_id: product.id
            }
        });
        if (!ok)
            throw new Error((data === null || data === void 0 ? void 0 : data.error) || `Eligibility failed: ${response.status}`);
        if (!data.eligible || !data.order_id) {
            showToast('Отзыв можно оставить только после получения товара');
            return;
        }
        openSingleReviewModal({
            product,
            orderId: data.order_id,
            existingReview: data.review || null
        });
    }
    catch (error) {
        console.warn('[review eligibility]', error);
        showToast('Не удалось проверить заказ. Попробуйте позже');
    }
}
function setStarRating(index, stars) {
    const safeIndex = Number(index) || 0;
    const safeStars = Math.max(1, Math.min(5, Number(stars) || 0));
    window._ratingData = Object.assign(Object.assign({}, (window._ratingData || {})), { [safeIndex]: safeStars });
    document.querySelectorAll('.rate-stars').forEach(group => {
        if (Number(group.dataset.idx || 0) !== safeIndex)
            return;
        group.querySelectorAll('button[data-star]').forEach(button => {
            const active = Number(button.dataset.star || 0) <= safeStars;
            button.classList.toggle('is-active', active);
            button.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
    });
    hapticSelection();
}
function openSingleReviewModal({ product, orderId, existingReview = null }) {
    if (document.getElementById('rateModal'))
        closeReviewModal();
    const initialStars = Number((existingReview === null || existingReview === void 0 ? void 0 : existingReview.stars) || 0);
    window._ratingData = initialStars ? { 0: initialStars } : {};
    const photo = product.photo || (Array.isArray(product.photos) ? product.photos[0] : null);
    const photoUrl = safeHttpsUrl(photo);
    const editing = Boolean(existingReview === null || existingReview === void 0 ? void 0 : existingReview.review_id);
    const modal = document.createElement('div');
    modal.id = 'rateModal';
    modal.className = 'nv-review-overlay';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-labelledby', 'nvReviewTitle');
    modal.innerHTML = `
        <section class="nv-review-sheet">
            <div class="nv-review-handle" aria-hidden="true"></div>
            <header class="nv-review-head">
                <div>
                    <span><i data-dz-icon="badge-check"></i>Подтверждённая покупка</span>
                    <h2 id="nvReviewTitle">${editing ? 'Изменить отзыв' : 'Оценить товар'}</h2>
                </div>
                <button type="button" onclick="closeReviewModal()" aria-label="Закрыть"><i data-dz-icon="x"></i></button>
            </header>
            <div class="nv-review-product">
                ${photoUrl ? `<img src="${escHtml(photoUrl)}" alt="" onerror="this.hidden=true">` : '<span><i data-dz-icon="image"></i></span>'}
                <div>
                    <strong>${escHtml(product.name || 'Товар')}</strong>
                    <div class="rate-stars" data-idx="0" aria-label="Оценка товара">
                        ${[1, 2, 3, 4, 5].map(star => `<button type="button" onclick="setStarRating(0, ${star})" data-star="${star}" aria-label="${star} из 5" aria-pressed="false"><i data-dz-icon="star"></i></button>`).join('')}
                    </div>
                </div>
            </div>
            <label class="nv-review-comment" for="rateComment">
                <span>Комментарий <small>необязательно</small></span>
                <textarea id="rateComment" maxlength="2000" placeholder="Что понравилось, как подошёл товар, что стоит учесть">${escHtml((existingReview === null || existingReview === void 0 ? void 0 : existingReview.comment) || '')}</textarea>
            </label>
            <button class="nv-review-submit" id="submitReviewButton" type="button" onclick="submitSingleReview(${inlineJsArg(String(product.id))}, ${inlineJsArg(String(orderId))}, ${inlineJsArg(String(product.name || 'Товар'))})">${editing ? 'Сохранить изменения' : 'Опубликовать отзыв'}</button>
            ${editing ? `<button class="nv-review-delete" type="button" onclick="deleteSingleReview(${inlineJsArg(String(existingReview.review_id))}, ${inlineJsArg(String(product.id))})">Удалить отзыв</button>` : ''}
        </section>`;
    modal.addEventListener('click', event => {
        if (event.target === modal)
            closeReviewModal();
    });
    document.body.appendChild(modal);
    document.body.classList.add('nv-modal-open');
    hapticImpact('soft');
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
    if (initialStars)
        requestAnimationFrame(() => setStarRating(0, initialStars));
    requestAnimationFrame(() => modal.classList.add('is-open'));
}
async function submitSingleReview(productId, orderId, productName = '') {
    var _a, _b, _c, _d, _e;
    const stars = Number((window._ratingData || {})[0] || 0);
    if (!stars) {
        hapticNotification('warning');
        showToast('Поставьте оценку звёздами');
        return;
    }
    const comment = ((_b = (_a = document.getElementById('rateComment')) === null || _a === void 0 ? void 0 : _a.value) === null || _b === void 0 ? void 0 : _b.trim().slice(0, 2000)) || '';
    const reviewInitData = await waitForTelegramSession({ timeoutMs: 5000 });
    if (!reviewInitData) {
        showToast('Не удалось получить сессию Telegram. Откройте приложение заново');
        return;
    }
    const submitButton = document.getElementById('submitReviewButton');
    if (submitButton === null || submitButton === void 0 ? void 0 : submitButton.disabled)
        return;
    if (submitButton) {
        submitButton.disabled = true;
        submitButton.dataset.originalText = submitButton.textContent || '';
        submitButton.textContent = 'Сохраняем…';
    }
    try {
        const { response, data, ok } = await apiJson('/submit-review', {
            method: 'POST',
            json: {
                init_data: reviewInitData,
                product_id: productId,
                order_id: orderId,
                product_name: String(productName || '').trim().slice(0, 300),
                stars,
                comment: comment || null
            }
        });
        if (!ok) {
            showToast((data === null || data === void 0 ? void 0 : data.error) || `Ошибка: ${response.status}`);
            return;
        }
        if (document.getElementById('rateModal'))
            closeReviewModal();
        window._ratingData = {};
        hapticNotification('success');
        showToast(((_d = data === null || data === void 0 ? void 0 : data.review) === null || _d === void 0 ? void 0 : _d.created) ? 'Отзыв опубликован ⭐' : 'Отзыв обновлён ✓');
        const orderTarget = findOrderReviewItem(orderId, productId);
        if (orderTarget === null || orderTarget === void 0 ? void 0 : orderTarget.item) {
            orderTarget.item._reviewSaved = true;
            saveOrderHistory();
            renderOrderHistory();
        }
        await loadProductReviews(productId);
        if (((_e = document.getElementById('reviewsPage')) === null || _e === void 0 ? void 0 : _e.style.display) !== 'none') {
            await loadReviewsPage(productId);
        }
    }
    catch (error) {
        console.warn('[submitSingleReview]', error);
        hapticNotification('error');
        showToast('Ошибка при отправке отзыва');
    }
    finally {
        const currentButton = document.getElementById('submitReviewButton');
        if (currentButton) {
            currentButton.disabled = false;
            currentButton.textContent = currentButton.dataset.originalText || 'Опубликовать отзыв';
        }
    }
}
async function deleteSingleReview(reviewId, productId) {
    var _a, _b;
    if (!window.confirm('Удалить ваш отзыв?'))
        return;
    const reviewInitData = await waitForTelegramSession({ timeoutMs: 5000 });
    if (!reviewInitData) {
        showToast('Не удалось получить сессию Telegram. Откройте приложение заново');
        return;
    }
    try {
        const { response, data, ok } = await apiJson('/reviews/delete', {
            method: 'POST',
            json: {
                init_data: reviewInitData,
                review_id: reviewId
            }
        });
        if (!ok) {
            showToast((data === null || data === void 0 ? void 0 : data.error) || `Ошибка: ${response.status}`);
            return;
        }
        if (document.getElementById('rateModal'))
            closeReviewModal();
        window._ratingData = {};
        for (const group of (orderHistory || [])) {
            for (const sub of (group.subOrders || [])) {
                for (const item of (sub.items || [])) {
                    if (String(resolveReviewProductId(item) || '') === String(productId))
                        item._reviewSaved = false;
                }
            }
        }
        saveOrderHistory();
        renderOrderHistory();
        hapticNotification('success');
        showToast('Отзыв удалён');
        await loadProductReviews(productId);
        if (((_b = document.getElementById('reviewsPage')) === null || _b === void 0 ? void 0 : _b.style.display) !== 'none') {
            await loadReviewsPage(productId);
        }
    }
    catch (error) {
        console.warn('[deleteSingleReview]', error);
        showToast('Не удалось удалить отзыв');
    }
}
function updateProductVariantStockLabel() {
    const stockEl = document.getElementById('productStock');
    if (!stockEl)
        return;
    stockEl.textContent = '';
    stockEl.style.display = 'none';
    stockEl.setAttribute('aria-hidden', 'true');
}
function refreshProductVariantButtons() {
    if (!currentProduct)
        return;
    document.querySelectorAll('#productSizes [data-variant-size]').forEach(button => {
        const size = button.dataset.variantSize || '';
        const stock = variantOptionStock(currentProduct, size, selectedColor || undefined);
        const unavailable = stock <= 0;
        button.disabled = unavailable;
        button.classList.toggle('sold-out', unavailable);
        button.setAttribute('aria-disabled', unavailable ? 'true' : 'false');
        button.removeAttribute('title');
        button.setAttribute('aria-label', unavailable ? `Размер ${size}, недоступен` : `Размер ${size}`);
        if (unavailable && button.classList.contains('active')) {
            button.classList.remove('active');
            selectedSize = null;
        }
    });
    document.querySelectorAll('#productColors [data-variant-color]').forEach(button => {
        const color = button.dataset.variantColor || '';
        const stock = variantOptionStock(currentProduct, selectedSize || undefined, color);
        const unavailable = stock <= 0;
        button.disabled = unavailable;
        button.classList.toggle('sold-out', unavailable);
        button.setAttribute('aria-disabled', unavailable ? 'true' : 'false');
        button.removeAttribute('title');
        button.setAttribute('aria-label', unavailable ? `Цвет ${color}, недоступен` : `Цвет ${color}`);
        if (unavailable && button.classList.contains('active')) {
            button.classList.remove('active');
            selectedColor = null;
        }
    });
    updateProductVariantStockLabel();
    renderSelectedProductPrice(currentProduct);
}
function selectSize(btn, size) {
    if (btn.disabled)
        return;
    document.querySelectorAll('#productSizes [data-variant-size]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    selectedSize = size;
    const t = document.getElementById('sizesTitle');
    if (t)
        t.classList.remove('select-required');
    refreshProductVariantButtons();
}
function selectColor(btn, color) {
    if (btn.disabled)
        return;
    document.querySelectorAll('#productColors [data-variant-color]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    selectedColor = color;
    const t = document.getElementById('colorsTitle');
    if (t)
        t.classList.remove('select-required');
    refreshProductVariantButtons();
    applySelectedProductMedia();
}
function toggleProductDescription() {
    const block = document.getElementById('productDescription');
    const toggle = document.getElementById('productDescriptionToggle');
    if (!block || !toggle)
        return;
    const expanded = block.classList.toggle('is-expanded');
    toggle.textContent = expanded ? 'Свернуть' : 'Показать полностью';
}
function activateProductInfoTab(tabName) {
    const allowed = new Set(['details', 'delivery', 'returns']);
    const activeName = allowed.has(tabName) ? tabName : 'details';
    document.querySelectorAll('[data-product-info-tab]').forEach(button => {
        const active = button.dataset.productInfoTab === activeName;
        button.classList.toggle('is-active', active);
        button.setAttribute('aria-selected', active ? 'true' : 'false');
        button.tabIndex = active ? 0 : -1;
    });
    document.querySelectorAll('[data-product-info-panel]').forEach(panel => {
        const active = panel.dataset.productInfoPanel === activeName;
        panel.classList.toggle('is-active', active);
        panel.hidden = !active;
        panel.setAttribute('aria-hidden', active ? 'false' : 'true');
    });
}
// ===== FULLSCREEN VIEWER =====
let fullscreenPhotos = [];
let fullscreenIndex = 0;
let fullscreenScale = 1;
let fullscreenTranslateX = 0;
let fullscreenTranslateY = 0;
let fullscreenStartX = 0;
let fullscreenStartY = 0;
let fullscreenLastTouchDistance = 0;
let fullscreenIsDragging = false;
let fullscreenMouseDown = false;
let fsSwipeStartX = 0;
let fsSwipeCurrentX = 0;
let fsSwipeActive = false;
const fullscreenStage = document.getElementById('photoFullscreenStage');
const fullscreenImg = document.getElementById('photoFullscreenImg');
function clampFullscreenScale(s) { return Math.min(4, Math.max(1, s)); }
function applyFullscreenTransform() {
    if (!fullscreenImg || !fullscreenStage)
        return;
    const stageRect = fullscreenStage.getBoundingClientRect();
    const scaledW = fullscreenImg.offsetWidth * fullscreenScale;
    const scaledH = fullscreenImg.offsetHeight * fullscreenScale;
    const maxX = Math.max(0, (scaledW - stageRect.width) / 2);
    const maxY = Math.max(0, (scaledH - stageRect.height) / 2);
    fullscreenTranslateX = Math.max(-maxX, Math.min(maxX, fullscreenTranslateX));
    fullscreenTranslateY = Math.max(-maxY, Math.min(maxY, fullscreenTranslateY));
    fullscreenImg.style.transform = `translate(${fullscreenTranslateX}px, ${fullscreenTranslateY}px) scale(${fullscreenScale})`;
}
function resetFullscreenZoom() {
    fullscreenScale = 1;
    fullscreenTranslateX = 0;
    fullscreenTranslateY = 0;
    fullscreenStartX = 0;
    fullscreenStartY = 0;
    fullscreenLastTouchDistance = 0;
    fullscreenIsDragging = false;
    if (fullscreenImg) {
        fullscreenImg.style.transition = '';
        fullscreenImg.style.transform = '';
    }
}
function updateFullscreenUI() {
    const counter = document.getElementById('photoFullscreenCounter');
    const prev = document.getElementById('photoFullscreenPrev');
    const next = document.getElementById('photoFullscreenNext');
    if (!fullscreenImg)
        return;
    fullscreenImg.style.transition = 'opacity 0.22s ease';
    fullscreenImg.style.opacity = '0';
    setTimeout(() => {
        fullscreenImg.src = fullscreenPhotos[fullscreenIndex];
        fullscreenImg.style.opacity = '1';
    }, 200);
    if (fullscreenPhotos.length > 1) {
        counter.textContent = `${fullscreenIndex + 1} / ${fullscreenPhotos.length}`;
        counter.style.display = 'block';
        prev.style.display = fullscreenIndex > 0 ? 'block' : 'none';
        next.style.display = fullscreenIndex < fullscreenPhotos.length - 1 ? 'block' : 'none';
    }
    else {
        counter.style.display = 'none';
        prev.style.display = 'none';
        next.style.display = 'none';
    }
    resetFullscreenZoom();
}
function fullscreenPrev() {
    if (fullscreenIndex > 0) {
        fullscreenIndex--;
        updateFullscreenUI();
    }
}
function fullscreenNext() {
    if (fullscreenIndex < fullscreenPhotos.length - 1) {
        fullscreenIndex++;
        updateFullscreenUI();
    }
}
function openFullscreen(index) {
    const product = window._openProduct;
    if (!product)
        return;
    const allPhotos = activeProductPhotos.length
        ? [...activeProductPhotos]
        : getGeneralProductPhotos(product);
    if (!allPhotos.length)
        return;
    fullscreenPhotos = allPhotos;
    fullscreenIndex = index;
    const overlay = document.getElementById('photoFullscreen');
    overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
    fullscreenImg.style.transition = '';
    fullscreenImg.style.opacity = '1';
    fullscreenImg.src = fullscreenPhotos[fullscreenIndex];
    const counter = document.getElementById('photoFullscreenCounter');
    const prev = document.getElementById('photoFullscreenPrev');
    const next = document.getElementById('photoFullscreenNext');
    if (fullscreenPhotos.length > 1) {
        counter.textContent = `${fullscreenIndex + 1} / ${fullscreenPhotos.length}`;
        counter.style.display = 'block';
        prev.style.display = fullscreenIndex > 0 ? 'block' : 'none';
        next.style.display = fullscreenIndex < fullscreenPhotos.length - 1 ? 'block' : 'none';
    }
    else {
        counter.style.display = 'none';
        prev.style.display = 'none';
        next.style.display = 'none';
    }
    resetFullscreenZoom();
}
function closeFullscreen() {
    document.getElementById('photoFullscreen').classList.remove('active');
    document.body.style.overflow = '';
    resetFullscreenZoom();
}
function handleFullscreenBackdrop(event) {
    if (event.target.id === 'photoFullscreen')
        closeFullscreen();
}
function getTouchDistance(touches) {
    const dx = touches[0].clientX - touches[1].clientX;
    const dy = touches[0].clientY - touches[1].clientY;
    return Math.sqrt(dx * dx + dy * dy);
}
fullscreenStage.addEventListener('wheel', (e) => {
    e.preventDefault();
    fullscreenScale = clampFullscreenScale(fullscreenScale + (e.deltaY > 0 ? -0.2 : 0.2));
    if (fullscreenScale === 1) {
        fullscreenTranslateX = 0;
        fullscreenTranslateY = 0;
    }
    applyFullscreenTransform();
}, { passive: false });
fullscreenStage.addEventListener('dblclick', (e) => {
    e.preventDefault();
    if (fullscreenScale > 1) {
        resetFullscreenZoom();
    }
    else {
        fullscreenScale = 2;
        applyFullscreenTransform();
    }
});
fullscreenStage.addEventListener('touchstart', (e) => {
    if (e.touches.length === 2) {
        fullscreenLastTouchDistance = getTouchDistance(e.touches);
        fullscreenIsDragging = false;
        fsSwipeActive = false;
        return;
    }
    if (e.touches.length === 1) {
        fsSwipeStartX = e.touches[0].clientX;
        fsSwipeCurrentX = fsSwipeStartX;
        if (fullscreenScale > 1) {
            fullscreenIsDragging = true;
            fsSwipeActive = false;
            fullscreenStartX = e.touches[0].clientX - fullscreenTranslateX;
            fullscreenStartY = e.touches[0].clientY - fullscreenTranslateY;
        }
        else {
            fsSwipeActive = true;
            fullscreenIsDragging = false;
            fullscreenImg.style.transition = 'none';
        }
    }
}, { passive: true });
fullscreenStage.addEventListener('touchmove', (e) => {
    if (e.touches.length === 2) {
        e.preventDefault();
        const newDist = getTouchDistance(e.touches);
        if (fullscreenLastTouchDistance) {
            fullscreenScale = clampFullscreenScale(fullscreenScale * (newDist / fullscreenLastTouchDistance));
            if (fullscreenScale === 1) {
                fullscreenTranslateX = 0;
                fullscreenTranslateY = 0;
            }
            applyFullscreenTransform();
        }
        fullscreenLastTouchDistance = newDist;
        return;
    }
    if (e.touches.length === 1) {
        fsSwipeCurrentX = e.touches[0].clientX;
        if (fullscreenIsDragging && fullscreenScale > 1) {
            e.preventDefault();
            fullscreenTranslateX = e.touches[0].clientX - fullscreenStartX;
            fullscreenTranslateY = e.touches[0].clientY - fullscreenStartY;
            applyFullscreenTransform();
        }
        else if (fsSwipeActive) {
            e.preventDefault();
            const diff = fsSwipeCurrentX - fsSwipeStartX;
            fullscreenImg.style.transform = `translateX(${diff * 0.45}px)`;
        }
    }
}, { passive: false });
fullscreenStage.addEventListener('touchend', (e) => {
    if (e.touches.length < 2)
        fullscreenLastTouchDistance = 0;
    if (e.touches.length === 0) {
        fullscreenIsDragging = false;
        if (fsSwipeActive) {
            const diff = fsSwipeStartX - e.changedTouches[0].clientX;
            fullscreenImg.style.transition = 'transform 0.22s ease';
            fullscreenImg.style.transform = '';
            if (Math.abs(diff) > 60) {
                if (diff > 0)
                    fullscreenNext();
                else
                    fullscreenPrev();
            }
            fsSwipeActive = false;
        }
    }
});
fullscreenStage.addEventListener('touchcancel', () => {
    fullscreenLastTouchDistance = 0;
    fullscreenIsDragging = false;
    fsSwipeActive = false;
    if (fullscreenImg) {
        fullscreenImg.style.transition = '';
        fullscreenImg.style.transform = '';
    }
});
fullscreenStage.addEventListener('mousedown', (e) => {
    if (fullscreenScale <= 1)
        return;
    e.preventDefault();
    fullscreenMouseDown = true;
    fullscreenStartX = e.clientX - fullscreenTranslateX;
    fullscreenStartY = e.clientY - fullscreenTranslateY;
});
window.addEventListener('mousemove', (e) => {
    if (!fullscreenMouseDown || fullscreenScale <= 1)
        return;
    fullscreenTranslateX = e.clientX - fullscreenStartX;
    fullscreenTranslateY = e.clientY - fullscreenStartY;
    applyFullscreenTransform();
});
window.addEventListener('mouseup', () => { fullscreenMouseDown = false; });
document.addEventListener('mouseleave', () => { fullscreenMouseDown = false; });
// ===== КОРЗИНА =====
function saveCart() {
    try {
        localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
    }
    catch (error) {
        console.warn('[cart] local storage unavailable:', error);
    }
}
function loadCart() {
    try {
        const interruptedBackup = sessionStorage.getItem(BUY_NOW_BACKUP_KEY);
        if (interruptedBackup) {
            localStorage.setItem(CART_STORAGE_KEY, interruptedBackup);
            sessionStorage.removeItem(BUY_NOW_BACKUP_KEY);
        }
        const stored = localStorage.getItem(CART_STORAGE_KEY);
        cart = stored ? JSON.parse(stored) : [];
        if (!Array.isArray(cart))
            cart = [];
    }
    catch (e) {
        cart = [];
    }
    buyNowMode = false;
    buyNowCartBackup = null;
    buyNowReturnCategory = null;
    updateCartBadge();
}
function syncCartWithCatalog() {
    const catalog = window._catalog || [];
    if (!Array.isArray(cart) || !catalog.length)
        return;
    cart = cart.map(item => {
        const product = catalog.find(p => String(p.id) === String(item.product_id));
        if (!product)
            return item; // не трогаем если не нашли — НЕ удаляем
        return Object.assign(Object.assign({}, item), { product_id: product.id, seller_id: product.seller_id || item.seller_id || null, name: product.name, price: Number(product.price), photo: item.photo || product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || null });
    });
    // Фильтруем только полностью пустые записи, а не отсутствие product_id
    cart = cart.filter(item => item && (item.name || item.product_id));
    saveCart();
    updateCartBadge();
}
function normalizeProductColors(product) {
    return String((product === null || product === void 0 ? void 0 : product.colors) || '')
        .split(',')
        .map(value => value.trim())
        .filter(Boolean);
}
function findCanonicalOption(options, selected) {
    const key = String(selected || '').trim().toLocaleLowerCase('ru-RU');
    if (!key)
        return null;
    return options.find(value => value.toLocaleLowerCase('ru-RU') === key) || null;
}
function getCatalogProduct(productId) {
    return (window._catalog || []).find(product => String(product.id) === String(productId)) || null;
}
function getInventoryScopeKey(productId, canonicalSize, canonicalColor) {
    return [
        String(productId),
        String(canonicalSize || '__no_size__').toLocaleLowerCase('ru-RU'),
        String(canonicalColor || '__no_color__').toLocaleLowerCase('ru-RU')
    ].join('::');
}
function getVariantAvailability(product, selectedSize, selectedColor) {
    if (!product) {
        return { ok: false, error: 'Товар больше недоступен', maxQty: 0 };
    }
    const extraFields = product.extra_fields && typeof product.extra_fields === 'object'
        ? product.extra_fields
        : {};
    if (extraFields.is_published === false) {
        return { ok: false, error: `Товар «${product.name || 'Товар'}» временно скрыт`, maxQty: 0 };
    }
    const sizes = normalizeSizes(product.sizes);
    const colors = normalizeProductColors(product);
    let size = null;
    let color = null;
    if (sizes.length) {
        size = findCanonicalOption(sizes, selectedSize);
        if (!size) {
            return { ok: false, error: `Выберите доступный размер товара «${product.name || 'Товар'}»`, maxQty: 0 };
        }
    }
    else if (String(selectedSize || '').trim()) {
        return { ok: false, error: 'У этого товара нет размеров', maxQty: 0 };
    }
    if (colors.length) {
        color = findCanonicalOption(colors, selectedColor);
        if (!color) {
            return { ok: false, error: `Выберите доступный цвет товара «${product.name || 'Товар'}»`, maxQty: 0 };
        }
    }
    else if (String(selectedColor || '').trim()) {
        return { ok: false, error: 'У этого товара нет вариантов цвета', maxQty: 0 };
    }
    let maxQty = 0;
    if (product._variantsLoaded) {
        const variant = getExactProductVariant(product, size, color);
        if (!variant) {
            return {
                ok: false,
                error: `Вариант товара «${product.name || 'Товар'}» больше недоступен`,
                maxQty: 0,
                size,
                color
            };
        }
        maxQty = Math.max(0, Number(variant.stock) || 0);
    }
    else if (sizes.length) {
        const sizeStock = product.size_stock && typeof product.size_stock === 'object'
            ? product.size_stock
            : {};
        maxQty = Math.max(0, Number(sizeStock[size]) || 0);
    }
    else {
        maxQty = Math.max(0, Number(product.stock) || 0);
    }
    if (maxQty <= 0) {
        const variantLabel = [size, color].filter(Boolean).join(' / ');
        return {
            ok: false,
            error: `Товар «${product.name || 'Товар'}»${variantLabel ? ` (${variantLabel})` : ''} закончился`,
            maxQty: 0,
            size,
            color
        };
    }
    return {
        ok: true,
        maxQty,
        size,
        color,
        price: buyerProductEffectivePrice(product, size, color)
    };
}
function validateCartAvailability({ notify = true } = {}) {
    var _a;
    if (!Array.isArray(cart) || !cart.length) {
        if (notify)
            showToast('Корзина пуста');
        return false;
    }
    const quantityByScope = new Map();
    const maxByScope = new Map();
    const itemNameByScope = new Map();
    for (const item of cart) {
        const product = getCatalogProduct(item.product_id || item.id);
        const availability = getVariantAvailability(product, item.size, item.color);
        if (!availability.ok) {
            if (notify)
                showToast(availability.error);
            return false;
        }
        const quantity = Number(item.qty) || 0;
        if (!Number.isInteger(quantity) || quantity < 1) {
            if (notify)
                showToast(`Некорректное количество товара «${item.name || 'Товар'}»`);
            return false;
        }
        const scopeKey = getInventoryScopeKey(product.id, availability.size, availability.color);
        quantityByScope.set(scopeKey, (quantityByScope.get(scopeKey) || 0) + quantity);
        maxByScope.set(scopeKey, availability.maxQty);
        itemNameByScope.set(scopeKey, product.name || item.name || 'Товар');
        // Храним канонические значения из актуального каталога.
        item.size = availability.size;
        item.color = availability.color;
        item.price = Number(availability.price) || Number(item.price) || 0;
        item.name = product.name || item.name;
        item.brand = product.brand || null;
        item.photo = item.photo || product.photo || (Array.isArray(product.photos) ? product.photos[0] : null) || null;
        item.shop_name = ((_a = product.sellers) === null || _a === void 0 ? void 0 : _a.shop_name) || item.shop_name || product.seller_username || 'Магазин';
    }
    for (const [scopeKey, quantity] of quantityByScope.entries()) {
        const maxQty = maxByScope.get(scopeKey) || 0;
        if (quantity > maxQty) {
            if (notify) {
                showToast(`Товара «${itemNameByScope.get(scopeKey)}» осталось ${maxQty} шт.`);
            }
            return false;
        }
    }
    saveCart();
    return true;
}
function addToCart(product, options = {}) {
    var _a, _b;
    const availability = getVariantAvailability(product, options.size, options.color);
    if (!availability.ok) {
        showToast(availability.error);
        return;
    }
    const size = availability.size;
    const color = availability.color;
    const maxQty = availability.maxQty;
    const shopName = ((_a = product.sellers) === null || _a === void 0 ? void 0 : _a.shop_name) || product.seller_username || 'Магазин';
    const shopSlug = ((_b = product.sellers) === null || _b === void 0 ? void 0 : _b.slug) || null;
    // Остаток относится к одной точной комбинации размера и цвета.
    const existing = cart.find(item => String(item.product_id) === String(product.id) &&
        (item.size || null) === size &&
        (item.color || null) === color);
    const currentInScope = cart
        .filter(item => String(item.product_id) === String(product.id) &&
        (item.size || null) === size &&
        (item.color || null) === color)
        .reduce((sum, item) => sum + (Number(item.qty) || 0), 0);
    if (currentInScope >= maxQty) {
        showToast(maxQty === 0 ? 'Закончилось' : `Доступно только ${maxQty} шт.`);
        return;
    }
    if (existing) {
        existing.qty += 1;
        existing.product_id = product.id;
        existing.seller_id = product.seller_id || existing.seller_id || null;
        existing.seller_username = product.seller_username || existing.seller_username || null;
        existing.shop_name = shopName;
        existing.shop_slug = shopSlug;
        existing.name = product.name;
        existing.brand = product.brand || existing.brand || null;
        existing.price = Number(availability.price);
        existing.previous_price = buyerProductPriceSummary(product).varies
            ? null
            : (product.previous_price ? Number(product.previous_price) : null);
        existing.photo = resolveProductVariantDisplayImage(product, color);
    }
    else {
        cart.push({
            product_id: product.id,
            seller_id: product.seller_id || null,
            seller_username: product.seller_username || null,
            shop_name: shopName,
            shop_slug: shopSlug,
            name: product.name,
            brand: product.brand || null,
            price: Number(availability.price),
            previous_price: buyerProductPriceSummary(product).varies
                ? null
                : (product.previous_price ? Number(product.previous_price) : null),
            photo: resolveProductVariantDisplayImage(product, color),
            qty: 1,
            size,
            color
        });
    }
    trackEvent(product.id, 'cart');
    updateCartBadge();
    saveCart();
    if (!options.silent)
        showCartToast();
}
function syncContextCartBar() {
    const bar = document.getElementById('contextCartBar');
    if (!bar)
        return;
    const count = cart.reduce((sum, item) => sum + (Number(item.qty) || 0), 0);
    const amount = cart.reduce((sum, item) => sum + (Number(item.price) || 0) * (Number(item.qty) || 0), 0);
    const cartPage = document.getElementById('cartPage');
    const cartVisible = Boolean(cartPage && cartPage.style.display !== 'none');
    bar.hidden = count <= 0 || cartVisible;
    const countEl = document.getElementById('contextCartBarCount');
    const totalEl = document.getElementById('contextCartBarTotal');
    if (countEl)
        countEl.textContent = `${count} ${getRussianItemWord(count)}`;
    if (totalEl)
        totalEl.textContent = `${amount.toLocaleString('ru-RU')} ₽`;
}
function updateCartBadge() {
    const total = cart.reduce((sum, item) => sum + (Number(item.qty) || 0), 0);
    const badge = document.getElementById('cartBadge');
    if (!badge)
        return;
    animateBottomNavBadge(badge, total);
    badge.textContent = total > 99 ? '99+' : String(total);
    badge.hidden = total === 0;
    badge.setAttribute('aria-label', `В корзине: ${total}`);
    const button = badge.closest ? badge.closest('.nevo-ref-tabbar-item') : null;
    if (button)
        button.setAttribute('aria-label', total > 0 ? `Корзина, товаров: ${total}` : 'Корзина');
}
function updateFavBadge() {
    const badge = document.getElementById('favBadge');
    const count = Array.isArray(favorites) ? favorites.length : 0;
    if (badge) {
        animateBottomNavBadge(badge, count);
        badge.textContent = count > 99 ? '99+' : String(count);
        badge.hidden = count === 0;
        badge.setAttribute('aria-label', `В избранном: ${count}`);
        const button = badge.closest ? badge.closest('.nav-item') : null;
        if (button)
            button.setAttribute('aria-label', count > 0 ? `Избранное, товаров: ${count}` : 'Избранное');
    }
    updateProfileFavCount();
}
function updateProfileFavCount() {
    const el = document.getElementById('profileFavCount');
    if (!el)
        return;
    const count = favorites.length;
    const mod10 = count % 10, mod100 = count % 100;
    let word = 'товаров';
    if (mod100 < 11 || mod100 > 14) {
        if (mod10 === 1)
            word = 'товар';
        else if (mod10 >= 2 && mod10 <= 4)
            word = 'товара';
    }
    el.innerText = `${count} ${word}`;
}
function updateProfileOrderCount() {
    const count = Array.isArray(orderHistory) ? orderHistory.length : 0;
    const el = document.getElementById('profileOrderCount');
    if (el) {
        const mod10 = count % 10, mod100 = count % 100;
        let word = 'заказов';
        if (mod100 < 11 || mod100 > 14) {
            if (mod10 === 1)
                word = 'заказ';
            else if (mod10 >= 2 && mod10 <= 4)
                word = 'заказа';
        }
        el.innerText = `${count} ${word}`;
    }
    const counters = {
        processing: 0,
        delivery: 0,
        received: 0,
        returns: window.DZ_BUYER_RETURNS && typeof window.DZ_BUYER_RETURNS.currentActiveCount === 'function'
            ? window.DZ_BUYER_RETURNS.currentActiveCount()
            : 0
    };
    if (window.DZ_BUYER_RETURNS && typeof window.DZ_BUYER_RETURNS.refreshBadge === 'function')
        window.DZ_BUYER_RETURNS.refreshBadge().catch(() => {});
    (orderHistory || []).forEach(group => {
        const statuses = (group.subOrders || []).map(sub =>
            String(sub.status || sub.rawStatus || '').toLocaleLowerCase('ru-RU')).join(' ');
        if (statuses.includes('отправ') || statuses.includes('пути'))
            counters.delivery += 1;
        else if (group.allDone || statuses.includes('выполн') || statuses.includes('доставл') || statuses.includes('заверш'))
            counters.received += 1;
        else if (!statuses.includes('отмен'))
            counters.processing += 1;
    });
    const mapping = {
        profileOrderProcessingCount: counters.processing,
        profileOrderDeliveryCount: counters.delivery,
        profileOrderReceivedCount: counters.received,
        profileOrderReturnsCount: counters.returns
    };
    Object.entries(mapping).forEach(([id, value]) => {
        const target = document.getElementById(id);
        if (!target)
            return;
        target.textContent = String(value);
        target.hidden = value <= 0;
    });
}
async function openOrders() {
    updatePage('ordersPage');
    currentCategory = 'orders';
    const container = document.getElementById('orderTabContent');
    if (container)
        container.innerHTML = '<div class="nv-orders-loading"><span></span><span></span><span></span></div>';
    await loadOrdersFromSupabase();
    renderOrderHistory();
}
async function openReturns() {
    updatePage('returnsPage');
    currentCategory = 'returns';
    if (window.DZ_BUYER_RETURNS && typeof window.DZ_BUYER_RETURNS.open === 'function')
        await window.DZ_BUYER_RETURNS.open(orderHistory);
    if (window.DZ_ICONS)
        window.DZ_ICONS?.render(document);
}
function openReturnRequestForOrder(orderId, itemIndex) {
    const targetId = String(orderId || '');
    let subOrder = null;
    (orderHistory || []).some(group => {
        subOrder = (group.subOrders || []).find(item => String(item.id || '') === targetId) || null;
        return Boolean(subOrder);
    });
    if (!subOrder || !window.DZ_BUYER_RETURNS) {
        showToast('Заказ временно недоступен');
        return;
    }
    updatePage('returnsPage');
    currentCategory = 'returns';
    window.DZ_BUYER_RETURNS.openCreate({ order: subOrder, itemIndex: Number(itemIndex || 0) });
}
function getRussianItemWord(count) {
    const value = Math.abs(Number(count) || 0);
    const mod10 = value % 10;
    const mod100 = value % 100;
    if (mod100 >= 11 && mod100 <= 14)
        return 'товаров';
    if (mod10 === 1)
        return 'товар';
    if (mod10 >= 2 && mod10 <= 4)
        return 'товара';
    return 'товаров';
}
function renderCart() {
    const container = document.getElementById('cartItems');
    if (!container) {
        console.error('[CART] cartItems container not found');
        return;
    }

    const totalQuantity = Array.isArray(cart)
        ? cart.reduce((sum, item) => sum + (Number(item.qty) || 1), 0)
        : 0;
    const cartHeaderCount = document.getElementById('cartHeaderCount');
    const cartHeaderSubtitle = document.getElementById('cartHeaderSubtitle');

    if (cartHeaderCount) {
        cartHeaderCount.textContent = totalQuantity > 99 ? '99+' : String(totalQuantity);
        cartHeaderCount.hidden = totalQuantity === 0;
    }
    if (cartHeaderSubtitle) {
        cartHeaderSubtitle.textContent = totalQuantity > 0
            ? `${totalQuantity} ${getRussianItemWord(totalQuantity)} в корзине`
            : 'Проверьте товары перед оформлением.';
    }

    if (!Array.isArray(cart) || cart.length === 0) {
        container.innerHTML = `
            <section class="cart-empty nv-empty-state">
                <div class="cart-empty-icon"><i data-dz-icon="shopping-bag" aria-hidden="true"></i></div>
                <div class="cart-empty-title">Корзина пока пуста</div>
                <div class="cart-empty-text">Добавьте товары из каталога — выбранные размер и цвет сохранятся здесь.</div>
                <button class="cart-empty-btn nv-primary-action" type="button" onclick="goHome()">Перейти к покупкам</button>
            </section>
        `;
        const totalEl = document.getElementById('cartTotal');
        if (totalEl)
            totalEl.style.display = 'none';
        const openOrderBtn = document.getElementById('openOrderBtn');
        if (openOrderBtn)
            openOrderBtn.disabled = true;
        if (window.DZ_ICONS)
            window.DZ_ICONS.render(document);
        return;
    }

    cart.forEach(item => {
        if (item.shop_name)
            return;
        const fresh = (window._catalog || []).find(product => String(product.id) === String(item.product_id));
        if (!fresh) {
            item.shop_name = 'Магазин';
            return;
        }
        item.shop_name = (fresh.sellers && fresh.sellers.shop_name) || fresh.seller_username || 'Магазин';
        item.shop_slug = (fresh.sellers && fresh.sellers.slug) || null;
        item.seller_id = item.seller_id || fresh.seller_id;
        if (fresh.previous_price && !item.previous_price)
            item.previous_price = Number(fresh.previous_price);
    });

    const groups = {};
    cart.forEach((item, index) => {
        const key = item.seller_id || `noshop_${item.shop_name}`;
        if (!groups[key]) {
            groups[key] = {
                shop_name: item.shop_name || 'Магазин',
                shop_slug: item.shop_slug || null,
                seller_id: item.seller_id || null,
                items: [],
                indices: []
            };
        }
        groups[key].items.push(item);
        groups[key].indices.push(index);
    });

    const itemHtml = (item, index) => {
        const price = Number(item.price) || 0;
        const qty = Number(item.qty) || 1;
        const photo = item.photo || (Array.isArray(item.photos) ? item.photos[0] : null);
        const photoUrl = safeHttpsUrl(photo);
        const favoriteId = String(item.product_id || item.id || '');
        const favorite = isFavorite(favoriteId);
        const oldPrice = item.previous_price && Number(item.previous_price) > price
            ? `<span class="cart-item-old-price">${Number(item.previous_price).toLocaleString('ru-RU')} ₽</span>`
            : '';
        const variantParts = [];
        if (String(item.size || '').trim())
            variantParts.push(`<span class="cart-variant-static"><b>Размер</b>${escHtml(String(item.size).trim())}</span>`);
        if (String(item.color || '').trim())
            variantParts.push(`<span class="cart-variant-static"><b>Цвет</b>${escHtml(String(item.color).trim())}</span>`);

        const fresh = (window._catalog || []).find(product => String(product.id) === String(item.product_id));
        let maxQty = Infinity;
        let stockLabel = '';
        if (fresh) {
            const availability = getVariantAvailability(fresh, item.size, item.color);
            maxQty = availability.ok ? availability.maxQty : 0;
            if (maxQty > 0 && maxQty <= 5)
                stockLabel = `<div class="cart-stock-left">Осталось ${maxQty} шт.</div>`;
        }

        return `
            <article class="cart-item" data-cart-index="${index}">
                <div class="cart-body">
                    <button class="cart-photo" type="button" onclick="openCartProduct(${index})" aria-label="Открыть ${escHtml(item.name || 'товар')}">
                        ${renderCommercePhoto({
                            photo: photoUrl,
                            name: item.name,
                            icon: '🛍'
                        }, {
                            mode: 'cart',
                            alt: item.name || 'Товар',
                            placeholder: '🛍'
                        })}
                    </button>
                    <div class="cart-item-copy">
                        ${item.brand ? `<div class="cart-brand">${escHtml(item.brand)}</div>` : ''}
                        <button class="cart-item-name" type="button" onclick="openCartProduct(${index})">${escHtml(item.name || 'Товар')}</button>
                        <div class="cart-item-price-row">
                            <strong class="cart-item-price">${price.toLocaleString('ru-RU')} ₽</strong>${oldPrice}
                        </div>
                        ${variantParts.length ? `<div class="cart-variant-row">${variantParts.join('')}</div>` : ''}
                        ${stockLabel}
                    </div>
                </div>
                <div class="cart-bottom">
                    <div class="cart-item-qty" role="group" aria-label="Количество товара">
                        <button type="button" ${qty <= 1 ? 'disabled' : ''} onclick="event.stopPropagation();changeQty(${index}, -1)" aria-label="Уменьшить количество">−</button>
                        <span aria-live="polite">${qty}</span>
                        <button type="button" ${qty >= maxQty ? 'disabled' : ''} onclick="event.stopPropagation();changeQty(${index}, 1)" aria-label="Увеличить количество">+</button>
                    </div>
                    <div class="cart-item-actions">
                        <button class="cart-action-btn fav ${favorite ? 'active' : ''}" type="button" onclick="event.stopPropagation();toggleFavorite(${inlineJsArg(favoriteId)});renderCart();" aria-label="${favorite ? 'Убрать из избранного' : 'Добавить в избранное'}">
                            <i data-dz-icon="heart" aria-hidden="true"></i>
                        </button>
                        <button class="cart-action-btn remove" type="button" onclick="event.stopPropagation();changeQty(${index}, -999)" aria-label="Удалить товар">
                            <i data-dz-icon="trash-2" aria-hidden="true"></i>
                        </button>
                    </div>
                </div>
            </article>`;
    };

    try {
        container.innerHTML = Object.values(groups).map(group => {
            const groupTotal = group.items.reduce((sum, item) => sum + (Number(item.price) || 0) * (Number(item.qty) || 1), 0);
            const groupOldTotal = group.items.reduce((sum, item) => sum + (Number(item.previous_price) || Number(item.price) || 0) * (Number(item.qty) || 1), 0);
            const groupSaving = Math.max(0, groupOldTotal - groupTotal);
            const itemsHtml = group.items.map((item, itemIndex) => itemHtml(item, group.indices[itemIndex])).join('');
            let ratingHtml = '';
            if (group.seller_id) {
                const sellerProducts = (window._catalog || []).filter(product => String(product.seller_id) === String(group.seller_id) && product._avgStars);
                if (sellerProducts.length) {
                    const average = sellerProducts.reduce((sum, product) => sum + parseFloat(product._avgStars), 0) / sellerProducts.length;
                    ratingHtml = `<span class="cart-shop-rating"><i data-dz-icon="star" aria-hidden="true"></i>${average.toFixed(1)}</span>`;
                }
            }
            return `
                <section class="cart-shop-group" aria-label="Магазин ${escHtml(group.shop_name)}">
                    <header class="cart-shop-header">
                        <div class="cart-shop-copy">
                            <span class="cart-shop-avatar" aria-hidden="true">${escHtml(String(group.shop_name || 'М').trim().charAt(0).toUpperCase())}</span>
                            <div>
                                <div class="cart-shop-name">${escHtml(group.shop_name)}</div>
                                ${ratingHtml}
                            </div>
                        </div>
                        <div class="cart-shop-total">${groupTotal.toLocaleString('ru-RU')} ₽</div>
                    </header>
                    <div class="cart-shop-items">${itemsHtml}</div>
                    ${groupSaving > 0 ? `<div class="cart-shop-saving"><span>Экономия</span><strong>${groupSaving.toLocaleString('ru-RU')} ₽</strong></div>` : ''}
                </section>`;
        }).join('');
    }
    catch (error) {
        console.error('[CART] render error:', error);
        container.innerHTML = '<div class="nv-inline-error">Не удалось показать корзину. Обновите страницу.</div>';
    }

    const total = cart.reduce((sum, item) => sum + (Number(item.price) || 0) * (Number(item.qty) || 1), 0);
    const oldTotal = cart.reduce((sum, item) => sum + (Number(item.previous_price) || Number(item.price) || 0) * (Number(item.qty) || 1), 0);
    const saving = Math.max(0, oldTotal - total);
    const shopCount = Object.keys(groups).length;

    const totalElement = document.getElementById('cartTotal');
    if (totalElement)
        totalElement.style.display = 'block';
    const totalPriceElement = document.getElementById('cartTotalPrice');
    if (totalPriceElement)
        totalPriceElement.textContent = `${total.toLocaleString('ru-RU')} ₽`;
    const itemsElement = document.getElementById('cartSummaryItems');
    if (itemsElement)
        itemsElement.textContent = String(totalQuantity);
    const shopsElement = document.getElementById('cartSummaryShops');
    if (shopsElement)
        shopsElement.textContent = String(shopCount);
    const savingRow = document.getElementById('cartTotalSavingRow');
    const savingElement = document.getElementById('cartTotalSaving');
    if (savingRow)
        savingRow.hidden = saving <= 0;
    if (savingElement)
        savingElement.textContent = `${saving.toLocaleString('ru-RU')} ₽`;

    const overstockItems = cart.filter(item => {
        const freshProduct = (window._catalog || []).find(product => String(product.id) === String(item.product_id));
        if (!freshProduct)
            return false;
        const availability = getVariantAvailability(freshProduct, item.size, item.color);
        return (Number(item.qty) || 0) > (availability.ok ? availability.maxQty : 0);
    });
    const openOrderButton = document.getElementById('openOrderBtn');
    if (openOrderButton) {
        openOrderButton.disabled = overstockItems.length > 0;
        openOrderButton.textContent = overstockItems.length > 0
            ? 'Проверьте количество товаров'
            : shopCount > 1
                ? `Оформить заказы · ${shopCount} магазина`
                : 'Оформить заказ';
    }

    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
function openCartProduct(index) {
    const cartItem = cart[index];
    if (!cartItem)
        return;
    const product = (window._catalog || []).find(p => String(p.id) === String(cartItem.product_id));
    if (!product) {
        showToast('Товар больше недоступен');
        return;
    }
    currentCategory = product.category || null;
    window._cartReturnToCart = true;
    openProductDetail(product);
    if (cartItem.size) {
        requestAnimationFrame(() => {
            const sizeBtns = document.querySelectorAll('#productSizes [data-variant-size]');
            sizeBtns.forEach(btn => {
                if (btn.textContent.trim() === cartItem.size) {
                    btn.click();
                }
            });
        });
    }
    if (cartItem.color) {
        requestAnimationFrame(() => {
            const colorBtns = document.querySelectorAll('#productColors [data-variant-color]');
            colorBtns.forEach(btn => {
                if (btn.textContent.trim() === cartItem.color) {
                    btn.click();
                }
            });
        });
    }
}
function changeQty(index, delta) {
    const item = cart[index];
    if (!item) {
        updateCartBadge();
        saveCart();
        return;
    }

    if (delta === -999) {
        const removedName = item.name || 'Товар';
        cart.splice(index, 1);
        saveCart();
        updateCartBadge();
        renderCart();
        if (window.hapticImpact)
            window.hapticImpact('light');
        showToast(`${removedName} удалён из корзины`);
        return;
    }

    const currentQty = Number(item.qty) || 1;
    const nextQty = currentQty + delta;
    if (nextQty < 1)
        return;

    if (delta > 0) {
        const fresh = getCatalogProduct(item.product_id);
        const availability = getVariantAvailability(fresh, item.size, item.color);
        if (!availability.ok) {
            showToast(availability.error);
            return;
        }
        const otherQtyInScope = cart.reduce((sum, candidate, candidateIndex) => {
            if (candidateIndex === index)
                return sum;
            if (String(candidate.product_id) !== String(item.product_id))
                return sum;
            if ((candidate.size || null) !== availability.size)
                return sum;
            return sum + (Number(candidate.qty) || 0);
        }, 0);
        if (otherQtyInScope + nextQty > availability.maxQty) {
            showToast(`Доступно только ${availability.maxQty} шт.`);
            return;
        }
    }

    item.qty = nextQty;
    saveCart();
    updateCartBadge();
    renderCart();
    if (window.hapticSelection)
        window.hapticSelection();
}
// ===== ЗАКАЗ =====
// Текущий выбранный способ доставки
let selectedDeliveryMethod = 'pickup';
let pickupShopsCache = []; // [{seller_id, shop_name, pickup_city, pickup_address, available}]
function selectDeliveryMethod(method) {
    selectedDeliveryMethod = method === 'ozon' ? 'ozon' : 'pickup';
    document.body.classList.toggle('delivery-pickup-mode', selectedDeliveryMethod === 'pickup');
    document.body.classList.toggle('delivery-ozon-mode', selectedDeliveryMethod === 'ozon');
    document.querySelectorAll('.delivery-tab').forEach(tab => {
        const active = tab.dataset.method === selectedDeliveryMethod;
        tab.classList.toggle('active', active);
        tab.setAttribute('aria-selected', active ? 'true' : 'false');
        tab.tabIndex = active ? 0 : -1;
    });
    const pickupElement = document.getElementById('pickupContent');
    const ozonElement = document.getElementById('ozonContent');
    if (pickupElement) {
        pickupElement.style.display = selectedDeliveryMethod === 'pickup' ? 'block' : 'none';
        pickupElement.hidden = selectedDeliveryMethod !== 'pickup';
    }
    if (ozonElement) {
        ozonElement.style.display = selectedDeliveryMethod === 'ozon' ? 'block' : 'none';
        ozonElement.hidden = selectedDeliveryMethod !== 'ozon';
    }
    updateSubmitButtonState();
    if (window.hapticSelection)
        window.hapticSelection();
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
function populatePickupShops() {
    const container = document.getElementById('pickupShopsList');
    if (!container)
        return;
    container.innerHTML = '<div class="nv-inline-loading"><span></span>Загрузка точек самовывоза</div>';
    pickupShopsCache = [];
    try {
        const productIds = cart.map(item => item.product_id || item.id).filter(Boolean);
        if (!productIds.length) {
            container.innerHTML = '';
            return;
        }
        const catalogById = new Map((window._catalog || []).map(product => [String(product.id), product]));
        const seen = new Set();
        const shops = [];
        productIds
            .map(productId => catalogById.get(String(productId)))
            .filter(Boolean)
            .forEach(product => {
                const seller = product.sellers;
                if (!seller || seen.has(seller.id))
                    return;
                seen.add(seller.id);
                const address = String(seller.pickup_address || '').trim();
                shops.push({
                    seller_id: seller.id,
                    shop_name: seller.shop_name || 'Магазин',
                    pickup_city: seller.pickup_city || '',
                    pickup_address: address,
                    available: Boolean(address)
                });
            });
        pickupShopsCache = shops;
        if (!shops.length) {
            container.innerHTML = '<div class="nv-inline-error">Не удалось загрузить точки самовывоза.</div>';
            updateSubmitButtonState();
            return;
        }
        container.innerHTML = shops.map(shop => {
            const city = shop.pickup_city ? `${escHtml(shop.pickup_city)}, ` : '';
            return `
                <div class="pickup-shop-card ${shop.available ? '' : 'unavailable'}">
                    <span class="pickup-shop-icon"><i data-dz-icon="${shop.available ? 'map-pin' : 'circle-alert'}" aria-hidden="true"></i></span>
                    <div class="pickup-shop-copy">
                        <div class="pickup-shop-name">${escHtml(shop.shop_name)}</div>
                        ${shop.available
                            ? `<div class="pickup-shop-addr">${city}${escHtml(shop.pickup_address)}</div>`
                            : '<div class="pickup-shop-warn">У магазина не указан адрес самовывоза</div>'}
                    </div>
                    <span class="pickup-shop-state">${shop.available ? 'Доступно' : 'Недоступно'}</span>
                </div>`;
        }).join('');
        updateSubmitButtonState();
        if (window.DZ_ICONS)
            window.DZ_ICONS.render(document);
    }
    catch (error) {
        console.error('populatePickupShops error:', error);
        container.innerHTML = '<div class="nv-inline-error">Ошибка загрузки. Обновите страницу.</div>';
        updateSubmitButtonState();
    }
}
function updateSubmitButtonState() {
    const button = document.querySelector('.order-submit');
    if (!button)
        return;
    if (selectedDeliveryMethod === 'pickup') {
        const available = pickupShopsCache.length > 0 && pickupShopsCache.every(shop => shop.available);
        button.disabled = !available;
        button.textContent = available ? 'Подтвердить самовывоз' : 'Самовывоз недоступен';
        return;
    }
    button.disabled = false;
    button.textContent = 'Оформить доставку';
}
function renderCheckoutSummary() {
    const summary = document.getElementById('orderSummary');
    if (!summary)
        return;
    const total = cart.reduce((sum, item) => sum + (Number(item.price) || 0) * (Number(item.qty) || 1), 0);
    const shopCount = new Set(cart.map(item => String(item.seller_id || item.shop_name || 'shop'))).size;
    summary.innerHTML = `
        <div class="checkout-summary-list">
            ${cart.map(item => {
                const qty = Number(item.qty) || 1;
                const unitPrice = Number(item.price) || 0;
                const lineTotal = unitPrice * qty;
                const photoUrl = safeHttpsUrl(item.photo || (Array.isArray(item.photos) ? item.photos[0] : null));
                const variants = [
                    item.size ? `Размер ${escHtml(String(item.size))}` : '',
                    item.color ? `Цвет ${escHtml(String(item.color))}` : '',
                    `${qty} шт.`
                ].filter(Boolean);
                const title = [item.brand, item.name].filter(Boolean).join(' · ') || 'Товар';
                return `
                    <article class="checkout-summary-card">
                        <div class="checkout-summary-photo">
                            ${photoUrl
                                ? `<img src="${escHtml(photoUrl)}" alt="${escHtml(item.name || 'Товар')}">`
                                : '<i data-dz-icon="image" aria-hidden="true"></i>'}
                        </div>
                        <div class="checkout-summary-content">
                            <div class="checkout-summary-shop">${escHtml(item.shop_name || 'Магазин')}</div>
                            <div class="checkout-summary-name">${escHtml(title)}</div>
                            <div class="checkout-summary-variant">${variants.join(' · ')}</div>
                            <div class="checkout-summary-price-row">
                                <span>${unitPrice.toLocaleString('ru-RU')} ₽ × ${qty}</span>
                                <strong>${lineTotal.toLocaleString('ru-RU')} ₽</strong>
                            </div>
                        </div>
                    </article>`;
            }).join('')}
        </div>
        <div class="checkout-summary-meta">
            <span>${cart.reduce((sum, item) => sum + (Number(item.qty) || 1), 0)} ${getRussianItemWord(cart.reduce((sum, item) => sum + (Number(item.qty) || 1), 0))}</span>
            <span>${shopCount} ${shopCount === 1 ? 'магазин' : shopCount >= 2 && shopCount <= 4 ? 'магазина' : 'магазинов'}</span>
        </div>
        <div class="order-summary-total">
            <span>Итого</span>
            <strong>${total.toLocaleString('ru-RU')} ₽</strong>
        </div>`;
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
}
function openOrder() {
    if (cart.length === 0) {
        showToast('Корзина пуста');
        return;
    }
    syncCartWithCatalog();
    if (!validateCartAvailability()) {
        renderCart();
        return;
    }
    currentCategory = 'order';
    renderCart();
    renderCheckoutSummary();
    updatePage('orderPage');
    // Сброс на самовывоз + загрузка адресов магазинов
    selectDeliveryMethod('pickup');
    populatePickupShops();
}
function getOrderInputs() {
    return {
        name: document.getElementById('orderName'),
        phone: document.getElementById('orderPhone'),
        address: document.getElementById('orderAddress'),
        nameError: document.getElementById('orderNameError'),
        phoneError: document.getElementById('orderPhoneError'),
        addressError: document.getElementById('orderAddressError')
    };
}
function clearOrderError(input, errorEl) {
    if (input) {
        input.classList.remove('is-invalid');
        if (input.value.trim())
            input.classList.add('is-valid');
    }
    if (errorEl)
        errorEl.textContent = '';
}
function setOrderError(input, errorEl, message) {
    if (input) {
        input.classList.add('is-invalid');
        input.classList.remove('is-valid');
    }
    if (errorEl)
        errorEl.textContent = message;
}
function normalizeRussianPhone(raw) {
    const digits = String(raw || '').replace(/\D/g, '');
    if (digits.length !== 11)
        return null;
    if (digits.startsWith('7'))
        return `+${digits}`;
    if (digits.startsWith('8'))
        return `+7${digits.slice(1)}`;
    return null;
}
function validateRussianPhone(raw) {
    const normalized = normalizeRussianPhone(raw);
    if (!normalized)
        return null;
    return /^\+79\d{9}$/.test(normalized) ? normalized : null;
}
function formatPhoneMask(value) {
    const digits = String(value || '').replace(/\D/g, '').slice(0, 11);
    const normalizedDigits = digits.startsWith('8') ? `7${digits.slice(1)}` : digits;
    const rest = normalizedDigits.startsWith('7') ? normalizedDigits.slice(1) : normalizedDigits;
    let out = '+7';
    if (!normalizedDigits.length)
        return '+7';
    if (rest.length > 0)
        out += ` (${rest.slice(0, 3)}`;
    if (rest.length >= 4)
        out += `) ${rest.slice(3, 6)}`;
    if (rest.length >= 7)
        out += `-${rest.slice(6, 8)}`;
    if (rest.length >= 9)
        out += `-${rest.slice(8, 10)}`;
    return out;
}
function attachPhoneMask() {
    const phoneInput = document.getElementById('orderPhone');
    if (!phoneInput || phoneInput.dataset.maskBound === '1')
        return;
    phoneInput.dataset.maskBound = '1';
    phoneInput.addEventListener('input', () => {
        phoneInput.value = formatPhoneMask(phoneInput.value);
        clearOrderError(phoneInput, document.getElementById('orderPhoneError'));
    });
    phoneInput.addEventListener('blur', () => {
        const normalized = validateRussianPhone(phoneInput.value);
        if (!normalized) {
            setOrderError(phoneInput, document.getElementById('orderPhoneError'), 'Введите корректный российский номер');
            return;
        }
        phoneInput.value = normalized;
        clearOrderError(phoneInput, document.getElementById('orderPhoneError'));
    });
}
function showOrderSuccess(result, deliveryInfo) {
    if (window.hapticNotification)
        window.hapticNotification('success');
    const orders = result.orders || [];
    const multi = orders.length > 1;
    // Подзаголовок
    const subtitle = document.getElementById('osSubtitle');
    if (subtitle) {
        subtitle.innerText = multi
            ? `Товары из ${orders.length} магазинов отправлены продавцам. Каждый свяжется с вами для подтверждения и согласования оплаты.`
            : 'Заказ отправлен продавцу. Он свяжется с вами для подтверждения и согласования оплаты.';
    }
    // Доставка
    const osDelivery = document.getElementById('osDelivery');
    const osPickupRow = document.getElementById('osPickupRow');
    const osPickup = document.getElementById('osPickup');
    if (deliveryInfo.method === 'pickup') {
        if (osDelivery)
            osDelivery.innerText = 'Самовывоз';
        if (osPickupRow && deliveryInfo.pickupShops && deliveryInfo.pickupShops.length) {
            const s = deliveryInfo.pickupShops[0];
            const addr = (s.pickup_city ? s.pickup_city + ', ' : '') + (s.pickup_address || '');
            if (osPickup)
                osPickup.innerText = addr || '—';
            osPickupRow.style.display = 'flex';
        }
        else if (osPickupRow) {
            osPickupRow.style.display = 'none';
        }
    }
    else {
        if (osDelivery)
            osDelivery.innerText = 'Доставка Озон';
        if (osPickupRow) {
            if (deliveryInfo.deliveryAddress) {
                const lbl = osPickupRow.querySelector('.os-label');
                if (lbl)
                    lbl.innerText = 'Адрес';
                if (osPickup)
                    osPickup.innerText = deliveryInfo.deliveryAddress;
                osPickupRow.style.display = 'flex';
            }
            else {
                osPickupRow.style.display = 'none';
            }
        }
    }
    // Магазины
    const osShopsLabel = document.getElementById('osShopsLabel');
    if (osShopsLabel)
        osShopsLabel.innerText = multi ? `Магазинов: ${orders.length}` : 'Магазин';
    const osShopsList = document.getElementById('osShopsList');
    if (osShopsList) {
        osShopsList.innerHTML = orders.map(o => {
            const shortId = String(o.order_id).slice(-7);
            const contactBtn = o.telegram_id
                ? `<button class="os-contact-btn" onclick="contactSellerFromOrder(${inlineJsArg(o.telegram_id)})"><i data-dz-icon="message-circle" style="width:13px;height:13px;"></i>Написать</button>`
                : '';
            return `
                        <div class="os-shop">
                            <div style="min-width:0;">
                                <div class="os-shop-name">${escHtml(o.shop_name || 'Магазин')}</div>
                                <div class="os-shop-id">#${escHtml(shortId)}</div>
                                ${contactBtn}
                            </div>
                            <div class="os-shop-total">${Number(o.total).toLocaleString('ru-RU')} ₽</div>
                        </div>`;
        }).join('');
    }
    // Итого
    const osTotal = document.getElementById('osTotal');
    if (osTotal)
        osTotal.innerText = `${Number(result.total).toLocaleString('ru-RU')} ₽`;
    // Показ экрана (прячем все остальные)
    ['homePage', 'catalogHubPage', 'clothesPage', 'beautyPage', 'shoesPage', 'accessoriesPage', 'perfumePage', 'discountsPage', 'favoritesPage', 'profilePage', 'sellerWorkspacePage', 'ordersPage', 'returnsPage', 'searchPage', 'productPage', 'cartPage', 'orderPage'].forEach(id => {
        const el = document.getElementById(id);
        if (el)
            el.style.display = 'none';
    });
    const screen = document.getElementById('orderSuccessPage');
    if (screen) {
        screen.classList.remove('is-visible');
        screen.hidden = false;
        screen.setAttribute('aria-hidden', 'false');
        screen.style.display = 'block';
        void screen.offsetWidth;
        screen.classList.add('is-visible');
    }
    window.scrollTo({ top: 0, behavior: 'auto' });
    if (window.DZ_ICONS)
        window.DZ_ICONS.render(document);
    // Прячем нижний бар на этом экране
    const nav = document.getElementById('bottomNav');
    if (nav)
        nav.classList.add('hidden');
}
function contactSellerFromOrder(sellerTgId) {
    if (!sellerTgId)
        return;
    try {
        tg.openTelegramLink(`https://t.me/nevo_app_bot?start=contact_${sellerTgId}`);
    }
    catch (e) { }
}
function closeOrderSuccess() {
    const screen = document.getElementById('orderSuccessPage');
    if (screen) {
        screen.classList.remove('is-visible');
        screen.style.display = 'none';
        screen.hidden = true;
        screen.setAttribute('aria-hidden', 'true');
    }
    openProfile();
}
const PENDING_CHECKOUT_TTL_MS = 30 * 60 * 1000;
function createCheckoutUuid() {
    var _a;
    if ((_a = window.crypto) === null || _a === void 0 ? void 0 : _a.randomUUID)
        return window.crypto.randomUUID();
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, char => {
        const random = Math.random() * 16 | 0;
        const value = char === 'x' ? random : (random & 0x3 | 0x8);
        return value.toString(16);
    });
}
async function hashCheckoutSignature(signature) {
    const value = String(signature || '');
    try {
        if (window.crypto && window.crypto.subtle && window.TextEncoder) {
            const digest = await window.crypto.subtle.digest(
                'SHA-256',
                new TextEncoder().encode(value)
            );
            return Array.from(new Uint8Array(digest))
                .map(byte => byte.toString(16).padStart(2, '0'))
                .join('');
        }
    }
    catch (_) { }
    let hash = 2166136261;
    for (let index = 0; index < value.length; index += 1) {
        hash ^= value.charCodeAt(index);
        hash = Math.imul(hash, 16777619);
    }
    return `fnv1a-${(hash >>> 0).toString(16).padStart(8, '0')}`;
}
async function getStableCheckoutId(signature) {
    const signatureHash = await hashCheckoutSignature(signature);
    try {
        const saved = JSON.parse(localStorage.getItem(PENDING_CHECKOUT_KEY) || 'null');
        if ((saved === null || saved === void 0 ? void 0 : saved.id) && saved.signatureHash === signatureHash
            && Date.now() - Number(saved.createdAt || 0) < PENDING_CHECKOUT_TTL_MS) {
            return saved.id;
        }
    }
    catch (_) { }
    const id = createCheckoutUuid();
    try {
        localStorage.setItem(PENDING_CHECKOUT_KEY, JSON.stringify({
            id,
            signatureHash,
            createdAt: Date.now(),
        }));
    }
    catch (_) { }
    return id;
}

function clearStableCheckoutId(checkoutId) {
    try {
        const saved = JSON.parse(localStorage.getItem(PENDING_CHECKOUT_KEY) || 'null');
        if (!checkoutId || (saved === null || saved === void 0 ? void 0 : saved.id) === checkoutId) {
            localStorage.removeItem(PENDING_CHECKOUT_KEY);
        }
    }
    catch (_) {
        try {
            localStorage.removeItem(PENDING_CHECKOUT_KEY);
        }
        catch (_) { }
    }
}
async function confirmOrder() {
    const submitBtn = document.querySelector('.order-submit');
    const name = document.getElementById('orderName');
    const phone = document.getElementById('orderPhone');
    const deliveryAddr = document.getElementById('orderDeliveryAddress');
    const payment = document.getElementById('orderPayment');
    const nameError = document.getElementById('orderNameError');
    const phoneError = document.getElementById('orderPhoneError');
    const addrError = document.getElementById('orderDeliveryAddressError');
    const nameValue = name.value.trim();
    const phoneValue = phone.value.trim();
    const normalizedPhone = validateRussianPhone(phoneValue);
    const deliveryAddressValue = ((deliveryAddr === null || deliveryAddr === void 0 ? void 0 : deliveryAddr.value) || '').trim();
    const paymentValue = payment.value;
    const methodValue = selectedDeliveryMethod;
    clearOrderError(name, nameError);
    clearOrderError(phone, phoneError);
    clearOrderError(deliveryAddr, addrError);
    let hasError = false;
    if (!nameValue) {
        setOrderError(name, nameError, 'Укажите имя');
        hasError = true;
    }
    if (!normalizedPhone) {
        setOrderError(phone, phoneError, 'Введите корректный российский номер');
        hasError = true;
    }
    if (methodValue === 'ozon') {
        if (!deliveryAddressValue) {
            setOrderError(deliveryAddr, addrError, 'Укажите город получения');
            hasError = true;
        }
    }
    else {
        if (!pickupShopsCache.length || !pickupShopsCache.every(s => s.available)) {
            showToast('Самовывоз недоступен. Выберите «Доставка Озон»');
            return;
        }
    }
    if (hasError) {
        showToast('Проверьте обязательные поля');
        return;
    }
    phone.value = normalizedPhone;
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.classList.add('is-loading');
        submitBtn.textContent = 'Подтверждаем...';
    }
    let orderWasCreated = false;
    let createdOrderResult = null;
    try {
        syncCartWithCatalog();
        if (!validateCartAvailability()) {
            renderCart();
            updatePage('cartPage');
            return;
        }
        // Обновляем Telegram ID перед созданием заказа.
        tgUserId = getTelegramUserId();
        applyTheme();
        const checkoutInitData = await waitForTelegramSession({ timeoutMs: 5000 });
        if (!checkoutInitData) {
            showToast('Не удалось получить сессию Telegram. Откройте приложение заново');
            if (submitBtn) {
                submitBtn.classList.remove('is-loading');
                updateSubmitButtonState();
            }
            return;
        }
        const orderItems = cart.map(item => ({
            id: item.product_id || item.id,
            qty: item.qty,
            size: item.size || null,
            color: item.color || null,
        }));
        const checkoutSignature = JSON.stringify({
            buyer_name: nameValue,
            buyer_phone: normalizedPhone,
            delivery_method: methodValue,
            payment_method: paymentValue,
            delivery_address: methodValue === 'ozon' ? deliveryAddressValue : '',
            items: orderItems,
        });
        const checkoutId = await getStableCheckoutId(checkoutSignature);
        const body = {
            init_data: checkoutInitData,
            checkout_id: checkoutId,
            buyer_name: nameValue,
            buyer_phone: normalizedPhone,
            delivery_method: methodValue,
            payment_method: paymentValue,
            items: orderItems,
        };
        if (methodValue === 'ozon') {
            body.delivery_address = deliveryAddressValue;
        }
        const response = await apiFetch('/send-order', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        let result = null;
        try {
            result = await response.json();
        }
        catch (_) {
            result = null;
        }
        if (!response.ok || !(result === null || result === void 0 ? void 0 : result.ok)) {
            // Сервер вернул однозначный отказ: транзакция не была создана.
            // Сетевой обрыв сюда не попадает, поэтому при нём checkout_id
            // сохранится и следующий запрос вернёт тот же заказ.
            clearStableCheckoutId(checkoutId);
            throw new Error((result === null || result === void 0 ? void 0 : result.error) || `HTTP ${response.status}`);
        }
        clearStableCheckoutId(checkoutId);
        // С этого момента заказ уже создан на сервере. Любая локальная ошибка
        // не должна показывать покупателю ложное «не удалось оформить».
        orderWasCreated = true;
        createdOrderResult = result;
        // История: собираем человекочитаемый адрес для локального отображения
        const paymentLabels = {
            ask_seller: 'Уточнить у продавца',
            online: 'Онлайн',
            on_delivery: 'При получении',
        };
        const methodLabel = methodValue === 'pickup' ? 'Самовывоз' : 'Доставка Озон';
        let addressForHistory;
        if (methodValue === 'pickup') {
            const lines = pickupShopsCache.map(s => `${s.shop_name}: ${s.pickup_city ? s.pickup_city + ', ' : ''}${s.pickup_address}`).join('\n');
            addressForHistory = `${methodLabel}\n${lines}\n${paymentLabels[paymentValue]}`;
        }
        else {
            addressForHistory = `${methodLabel}\n${deliveryAddressValue}\n${paymentLabels[paymentValue]}`;
        }
        const orderId = result.order_id;
        const orderTotal = result.total;
        const order = syncOrderHistoryFromCart(nameValue, normalizedPhone, addressForHistory);
        order.id = orderId;
        order.total = orderTotal;
        if (!restoreBuyNowCart()) {
            cart = [];
            saveCart();
            updateCartBadge();
        }
        renderCart();
        renderOrderHistory();
        // Показываем премиальный экран подтверждения
        showOrderSuccess(result, {
            method: methodValue,
            deliveryAddress: deliveryAddressValue,
            pickupShops: pickupShopsCache
        });
    }
    catch (e) {
        console.error('order error:', e);
        if (orderWasCreated && (createdOrderResult === null || createdOrderResult === void 0 ? void 0 : createdOrderResult.ok)) {
            console.error('post-order UI error after successful server response:', e);
            try {
                showOrderSuccess(createdOrderResult, {
                    method: methodValue,
                    deliveryAddress: deliveryAddressValue,
                    pickupShops: pickupShopsCache
                });
            }
            catch (_) {
                showToast('Заказ оформлен ✅');
                openOrders();
            }
            return;
        }
        const msg = (e === null || e === void 0 ? void 0 : e.message) || String(e);
        let prettyMsg;
        if (/больше нет в наличии|уже закончился|осталось меньше/i.test(msg)) {
            prettyMsg = 'Пока вы оформляли — товара уже не осталось';
        }
        else if (/Недостаточно товара.*осталось\s+(\d+)/i.test(msg)) {
            const left = msg.match(/осталось\s+(\d+)/i)[1];
            prettyMsg = `Пока вы оформляли — осталось ${left} шт.`;
        }
        else if (/размер.*недоступ|цвет.*недоступ/i.test(msg)) {
            prettyMsg = 'Выбранный вариант товара уже недоступен';
        }
        else if (/магазин.*не принимает|магазин.*недоступ/i.test(msg)) {
            prettyMsg = 'Один из магазинов временно не принимает заказы';
        }
        else if (/Could not save orders|delivery insert|заказ доставки/i.test(msg)) {
            prettyMsg = 'Не удалось сохранить доставку. Повторите оформление';
        }
        else {
            prettyMsg = 'Не удалось оформить. Попробуйте ещё раз';
        }
        showToast(prettyMsg);
    }
    finally {
        if (submitBtn) {
            submitBtn.classList.remove('is-loading');
            updateSubmitButtonState();
        }
    }
}
attachPhoneMask();
let currentPhotoIndex = 0;
let productMediaBackdropSettleTimer = null;
let productMediaBackdropEpoch = 0;
function getProductMediaBackdropState() {
    const backdrop = document.getElementById('productMediaBackdrop');
    if (!backdrop)
        return null;
    const current = backdrop.querySelector('[data-dz-backdrop-current]');
    const target = backdrop.querySelector('[data-dz-backdrop-target]');
    if (!current || !target)
        return null;
    return { backdrop, current, target };
}
function getProductMediaBackdropSource(index) {
    const slider = document.getElementById('photoSlider');
    if (!slider)
        return '';
    const slide = slider.querySelector(`.photo-slide[data-index="${Number(index)}"]`);
    return String(slide && slide.dataset ? slide.dataset.dzMediaBackdropSource || '' : '').trim();
}
function setProductMediaBackdropLayer(layer, source, opacity) {
    if (!layer)
        return;
    const normalized = String(source || '').trim();
    if (String(layer.dataset.dzBackdropSource || '') !== normalized) {
        layer.dataset.dzBackdropSource = normalized;
        layer.style.backgroundImage = normalized ? 'url(' + JSON.stringify(normalized) + ')' : 'none';
    }
    layer.style.opacity = String(Math.max(0, Math.min(1, Number(opacity) || 0)));
}
function cancelProductMediaBackdropSettle() {
    productMediaBackdropEpoch += 1;
    if (productMediaBackdropSettleTimer) {
        window.clearTimeout(productMediaBackdropSettleTimer);
        productMediaBackdropSettleTimer = null;
    }
}
function normalizeProductMediaBackdrop(index) {
    cancelProductMediaBackdropSettle();
    const state = getProductMediaBackdropState();
    if (!state)
        return;
    state.backdrop.classList.remove('is-dragging');
    state.backdrop.removeAttribute('data-dz-backdrop-target-index');
    const source = getProductMediaBackdropSource(index);
    setProductMediaBackdropLayer(state.current, source, source ? 1 : 0);
    setProductMediaBackdropLayer(state.target, '', 0);
}
function beginProductMediaBackdropDrag(index) {
    cancelProductMediaBackdropSettle();
    const state = getProductMediaBackdropState();
    if (!state)
        return;
    state.backdrop.classList.add('is-dragging');
    state.backdrop.removeAttribute('data-dz-backdrop-target-index');
    const source = getProductMediaBackdropSource(index);
    setProductMediaBackdropLayer(state.current, source, source ? 1 : 0);
    setProductMediaBackdropLayer(state.target, '', 0);
}
function previewProductMediaBackdrop(index, offsetPx, sliderWidth, total) {
    const state = getProductMediaBackdropState();
    if (!state)
        return;
    const width = Math.max(1, Number(sliderWidth) || 1);
    const offset = Number(offsetPx) || 0;
    const direction = offset < 0 ? 1 : (offset > 0 ? -1 : 0);
    const targetIndex = Number(index) + direction;
    const currentSource = getProductMediaBackdropSource(index);
    if (!direction || targetIndex < 0 || targetIndex >= total) {
        state.backdrop.removeAttribute('data-dz-backdrop-target-index');
        setProductMediaBackdropLayer(state.current, currentSource, currentSource ? 1 : 0);
        setProductMediaBackdropLayer(state.target, '', 0);
        return;
    }
    const targetSource = getProductMediaBackdropSource(targetIndex);
    const progress = Math.max(0, Math.min(1, Math.abs(offset) / width));
    state.backdrop.dataset.dzBackdropTargetIndex = String(targetIndex);
    setProductMediaBackdropLayer(state.current, currentSource, currentSource ? 1 - progress : 0);
    setProductMediaBackdropLayer(state.target, targetSource, targetSource ? progress : 0);
}
function settleProductMediaBackdrop(fromIndex, toIndex) {
    const state = getProductMediaBackdropState();
    if (!state)
        return;
    cancelProductMediaBackdropSettle();
    const epoch = productMediaBackdropEpoch;
    const fromSource = getProductMediaBackdropSource(fromIndex);
    const toSource = getProductMediaBackdropSource(toIndex);
    const previewTarget = Number(state.backdrop.dataset.dzBackdropTargetIndex);
    const hasMatchingPreview = Number.isInteger(previewTarget) && previewTarget === Number(toIndex);
    state.backdrop.classList.remove('is-dragging');

    if (!hasMatchingPreview) {
        setProductMediaBackdropLayer(state.current, fromSource, fromSource ? 1 : 0);
        setProductMediaBackdropLayer(state.target, toSource, 0);
    }

    const finish = () => {
        if (epoch !== productMediaBackdropEpoch)
            return;
        if (Number(toIndex) === Number(fromIndex)) {
            setProductMediaBackdropLayer(state.current, fromSource, fromSource ? 1 : 0);
            state.target.style.opacity = '0';
        }
        else {
            state.current.style.opacity = '0';
            state.target.style.opacity = toSource ? '1' : '0';
        }
        productMediaBackdropSettleTimer = window.setTimeout(() => {
            if (epoch !== productMediaBackdropEpoch)
                return;
            normalizeProductMediaBackdrop(toIndex);
        }, 360);
    };

    if (!hasMatchingPreview && Number(toIndex) !== Number(fromIndex) && typeof window.requestAnimationFrame === 'function')
        window.requestAnimationFrame(finish);
    else
        finish();
}
function setPhotoSliderOffset(slider, index, offsetPx = 0) {
    if (!slider)
        return;
    const safeIndex = Math.max(0, Number(index) || 0);
    const safeOffset = Number.isFinite(offsetPx) ? offsetPx : 0;
    slider.style.transform = `translate3d(calc(-${safeIndex * 100}% + ${safeOffset}px),0,0)`;
}
function goToPhoto(index) {
    const slider = document.getElementById('photoSlider');
    if (!slider)
        return;
    const previousIndex = currentPhotoIndex;
    // Пауза всех видео при смене слайда
    slider.querySelectorAll('video').forEach(v => { try {
        v.pause();
    }
    catch (_a) { } });
    setPhotoSliderOffset(slider, index);
    document.querySelectorAll('.photo-dot').forEach((dot, i) => {
        dot.classList.toggle('active', i === index);
    });
    settleProductMediaBackdrop(previousIndex, index);
    currentPhotoIndex = index;
}
function initSwipe(el, total) {
    let startX = 0;
    let startY = 0;
    let currentX = 0;
    let isDragging = false;
    let isHorizontal = null;
    let sliderWidth = 0;
    el.addEventListener('touchstart', e => {
        startX = e.touches[0].clientX;
        startY = e.touches[0].clientY;
        currentX = startX;
        isDragging = true;
        isHorizontal = null;
        sliderWidth = el.clientWidth || 1;
        const slider = document.getElementById('photoSlider');
        if (slider)
            slider.classList.add('dragging');
        beginProductMediaBackdropDrag(currentPhotoIndex);
    }, { passive: true });
    el.addEventListener('touchmove', e => {
        if (!isDragging)
            return;
        currentX = e.touches[0].clientX;
        const diffX = startX - currentX;
        const diffY = startY - e.touches[0].clientY;
        if (isHorizontal === null) {
            isHorizontal = Math.abs(diffX) > Math.abs(diffY);
        }
        if (isHorizontal) {
            e.preventDefault();
            let offset = -diffX;
            // Сопротивление на краях
            if ((currentPhotoIndex === 0 && offset > 0) ||
                (currentPhotoIndex === total - 1 && offset < 0)) {
                offset = offset * 0.3;
            }
            const slider = document.getElementById('photoSlider');
            setPhotoSliderOffset(slider, currentPhotoIndex, offset);
            previewProductMediaBackdrop(currentPhotoIndex, offset, sliderWidth, total);
        }
    }, { passive: false });
    el.addEventListener('touchend', () => {
        if (!isDragging)
            return;
        isDragging = false;
        const slider = document.getElementById('photoSlider');
        if (slider)
            slider.classList.remove('dragging');
        if (isHorizontal) {
            const diff = startX - currentX;
            const threshold = sliderWidth * 0.18; // 18% ширины — порог свайпа
            if (Math.abs(diff) > threshold) {
                if (diff > 0 && currentPhotoIndex < total - 1) {
                    goToPhoto(currentPhotoIndex + 1);
                }
                else if (diff < 0 && currentPhotoIndex > 0) {
                    goToPhoto(currentPhotoIndex - 1);
                }
                else {
                    goToPhoto(currentPhotoIndex); // отскок назад с края
                }
            }
            else {
                goToPhoto(currentPhotoIndex); // не дотянул — snap back
            }
        }
        else {
            settleProductMediaBackdrop(currentPhotoIndex, currentPhotoIndex);
        }
        isHorizontal = null;
    });
    el.addEventListener('touchcancel', () => {
        if (!isDragging)
            return;
        isDragging = false;
        const slider = document.getElementById('photoSlider');
        if (slider) {
            slider.classList.remove('dragging');
            setPhotoSliderOffset(slider, currentPhotoIndex);
        }
        settleProductMediaBackdrop(currentPhotoIndex, currentPhotoIndex);
        isHorizontal = null;
    });
}
async function trackEvent(productId, eventType) {
    try {
        if (!productId || !hasTelegramSession())
            return;
        const response = await apiFetch('/track-event', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            timeoutMs: 5000,
            body: JSON.stringify({
                init_data: getTelegramInitData(),
                product_id: productId,
                event_type: eventType
            })
        });
        if (!response.ok) {
            console.warn('[analytics] event rejected', response.status);
        }
    }
    catch (error) {
        console.warn('[analytics] event failed', error);
    }
}
// ===== TOAST =====
let _toastTimer = null;
function showToast(msg) {
    const toast = document.getElementById('toast');
    toast.innerText = msg;
    toast.style.display = 'block';
    requestAnimationFrame(() => toast.classList.add('visible'));
    clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => {
        toast.classList.remove('visible');
        setTimeout(() => toast.style.display = 'none', 220);
    }, 2000);
}
let _cartToastTimer = null;
function showCartToast() {
    const toast = document.getElementById('cart-toast');
    toast.style.display = 'flex';
    requestAnimationFrame(() => toast.classList.add('visible'));
    clearTimeout(_cartToastTimer);
    _cartToastTimer = setTimeout(() => hideCartToast(), 3500);
}
function hideCartToast() {
    const toast = document.getElementById('cart-toast');
    toast.classList.remove('visible');
    setTimeout(() => toast.style.display = 'none', 220);
}
// Hero slider
// Hero slider
// Hero slider
(function () {
    const slider = document.getElementById('heroSlider');
    const slides = document.querySelectorAll('.hero-slide');
    const dots = document.querySelectorAll('.hero-dot');
    if (!slider || !slides.length || !dots.length)
        return;
    let current = 0;
    let timer = null;
    let startX = 0;
    let startY = 0;
    let isDragging = false;
    let isHorizontal = null;
    let didSwipe = false;
    function goTo(idx) {
        slides[current].classList.remove('active');
        dots[current].classList.remove('active');
        current = idx;
        slides[current].classList.add('active');
        dots[current].classList.add('active');
    }
    function next() {
        goTo((current + 1) % slides.length);
    }
    function restartTimer() {
        clearInterval(timer);
        timer = setInterval(next, 3800);
    }
    restartTimer();
    slider.addEventListener('touchstart', e => {
        startX = e.touches[0].clientX;
        startY = e.touches[0].clientY;
        isDragging = true;
        isHorizontal = null;
        didSwipe = false;
        clearInterval(timer);
    }, { passive: true });
    slider.addEventListener('touchmove', e => {
        if (!isDragging)
            return;
        const diffX = startX - e.touches[0].clientX;
        const diffY = startY - e.touches[0].clientY;
        if (isHorizontal === null) {
            isHorizontal = Math.abs(diffX) > Math.abs(diffY);
        }
        if (isHorizontal) {
            if (Math.abs(diffX) > 8)
                didSwipe = true;
            e.preventDefault();
        }
    }, { passive: false });
    slider.addEventListener('touchend', e => {
        if (!isDragging)
            return;
        isDragging = false;
        if (isHorizontal) {
            const diff = startX - e.changedTouches[0].clientX;
            if (Math.abs(diff) > 40) {
                if (diff > 0) {
                    goTo((current + 1) % slides.length);
                }
                else {
                    goTo((current - 1 + slides.length) % slides.length);
                }
            }
        }
        startX = 0;
        startY = 0;
        isHorizontal = null;
        restartTimer();
    });
    slider.addEventListener('click', e => {
        if (didSwipe) {
            e.preventDefault();
            e.stopPropagation();
            didSwipe = false;
        }
    }, true);
    dots.forEach((dot, idx) => {
        dot.addEventListener('click', () => {
            goTo(idx);
            restartTimer();
        });
    });
})();
// DZ icon rendering and mutation observation are owned by window.DZ_ICONS.
