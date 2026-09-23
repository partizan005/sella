/* Stage 16.2B — in-app Seller Workspace product management.
 * Trusted backend only: this module never creates a Supabase browser client.
 */
(function () {
    'use strict';

    const BUILD = 'PILOT4.2';
    const MAX_PHOTOS = 5;
    const IMAGE_MAX_BYTES = 3 * 1024 * 1024;
    const CATEGORY_EXTRAS = {
        clothes: [
            ['season', 'Сезон', ['Лето','Зима','Демисезон','Всесезон']],
            ['fit', 'Посадка', ['Slim','Regular','Oversize','Loose']]
        ],
        shoes: [
            ['insole_cm', 'Стелька (см)', null],
            ['season', 'Сезон', ['Лето','Зима','Демисезон','Всесезон']]
        ],
        accessories: [],
        beauty: [
            ['volume_ml', 'Объём (мл/г)', null],
            ['expiry_months', 'Срок годности (мес)', null]
        ],
        perfume: [
            ['volume_ml', 'Объём (мл)', null],
            ['concentration', 'Концентрация', ['Parfum','EDP','EDT','EDC']]
        ]
    };
    const AUDIENCE_OPTIONS = [
        ['', '— Не выбрано —'],
        ['men', 'Мужской'],
        ['women', 'Женский'],
        ['unisex', 'Унисекс'],
        ['kids', 'Детский']
    ];

    let installed = false;
    let panel = null;
    let previousOpenSellerLink = null;
    let products = [];
    let variantsByProduct = new Map();
    let query = '';
    let editor = null;
    let editorState = null;
    let editorFields = null;
    let editorStatus = null;
    let saveButton = null;
    let deleteButton = null;
    let discardOverlay = null;
    let deleteConfirmOverlay = null;
    let deleteConfirmResolve = null;
    let colorMediaPruneOverlay = null;
    let colorMediaPruneResolve = null;
    let photoGuideOverlay = null;
    let cropOverlay = null;
    let cropSession = null;
    let imagePreparationQueue = Promise.resolve();

    function seller() { return window._currentSellerProfile || null; }
    function sellerId() { return seller() && seller().id != null ? String(seller().id) : ''; }
    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }
    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 1000);
    }
    function safeImage(value) {
        if (typeof window.safeHttpsUrl === 'function') return window.safeHttpsUrl(value);
        try {
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }
    function money(value) {
        const parsed = Number(value || 0);
        return (Number.isFinite(parsed) ? parsed : 0).toLocaleString('ru-RU') + ' ₽';
    }
    function node(tag, className, text) {
        const el = document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }
    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
        else console.info('[seller-products]', message);
    }
    function haptic(type) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (type === 'success' || type === 'error') feedback.notificationOccurred(type);
            else feedback.selectionChanged();
        } catch (_) {}
    }
    function imagePipeline() {
        return window.DZ_SELLER_IMAGE_PIPELINE || null;
    }

    function taxonomyBridge() {
        return window.DZ_SELLER_TAXONOMY_BRIDGE || null;
    }

    function categoryProductType(category) {
        const bridge = taxonomyBridge();
        return bridge && typeof bridge.productType === 'function'
            ? bridge.productType(category)
            : 'generic';
    }
    function addStylesheet() {
        if (!document.querySelector('link[data-nevo-seller-products]')) {
            const link = document.createElement('link');
            link.rel = 'stylesheet';
            link.href = './css/seller-workspace-products.css?v=' + encodeURIComponent(BUILD);
            link.dataset.nevoSellerProducts = BUILD;
            document.head.appendChild(link);
        }
        if (!document.querySelector('link[data-dz-seller-image-pipeline]')) {
            const pipelineStyle = document.createElement('link');
            pipelineStyle.rel = 'stylesheet';
            pipelineStyle.href = './css/seller-image-pipeline.css?v=PIP.2';
            pipelineStyle.dataset.dzSellerImagePipeline = 'PIP.2';
            document.head.appendChild(pipelineStyle);
        }
    }

    async function post(path, payload, timeoutMs) {
        const session = initData();
        if (!session) throw new Error('Откройте DZ через Telegram');
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 15000,
            json: {
                init_data: session,
                seller_id: sellerId() || null,
                ...(payload || {})
            }
        });
        if (!result.ok) {
            const error = new Error(clean(result.data && result.data.error, 240) || 'Ошибка сервера');
            error.status = result.response.status;
            error.code = result.data && result.data.code;
            throw error;
        }
        return result.data || {};
    }

    async function fetchAllProducts() {
        const rows = [];
        let offset = 0;
        const limit = 200;
        while (offset <= 2000) {
            const data = await post('/seller-products', { limit, offset });
            const page = Array.isArray(data.products) ? data.products : [];
            rows.push(...page);
            if (!(data.pagination && data.pagination.has_more === true)) break;
            offset += limit;
        }
        return rows;
    }

    async function fetchVariants() {
        const data = await post('/seller-product-variants');
        const map = new Map();
        (Array.isArray(data.variants) ? data.variants : []).forEach(row => {
            const key = String(row.product_id || '');
            if (!key) return;
            if (!map.has(key)) map.set(key, []);
            map.get(key).push({
                size: row.size == null || row.size === '' ? null : String(row.size),
                color: row.color == null || row.color === '' ? null : String(row.color),
                stock: Math.max(0, Number(row.stock) || 0),
                price_override: row.price_override == null || row.price_override === ''
                    ? null
                    : Number(row.price_override)
            });
        });
        return map;
    }

    function stateBlock(title, text) {
        const state = node('div', 'seller-workspace-state');
        state.appendChild(node('strong', '', title));
        state.appendChild(node('span', '', text));
        return state;
    }

    function productPhoto(product) {
        const photos = Array.isArray(product.photos) ? product.photos : [];
        return safeImage(product.photo || photos[0]);
    }

    function productStockTotal(product) {
        const productId = product && product.id != null ? String(product.id) : '';
        const variants = productId ? (variantsByProduct.get(productId) || []) : [];
        if (variants.length) {
            return variants.reduce((sum, row) => sum + Math.max(0, Number(row.stock) || 0), 0);
        }
        if (product && product.size_stock && typeof product.size_stock === 'object') {
            return Object.values(product.size_stock)
                .reduce((sum, value) => sum + Math.max(0, Number(value) || 0), 0);
        }
        return Math.max(0, Number(product && product.stock) || 0);
    }

    function productStockLabel(total) {
        if (total <= 0) return ['Нет в наличии', 'is-empty'];
        if (total <= 3) return [`Осталось ${total}`, 'is-low'];
        return [`Остаток ${total}`, ''];
    }

    function renderList() {
        if (!panel) return;
        const list = panel.querySelector('[data-swp-products-list]');
        if (!list) return;
        const q = query.trim().toLowerCase();
        const filtered = q
            ? products.filter(product => [product.name, product.brand, product.category, product.subcategory]
                .some(value => clean(value, 180).toLowerCase().includes(q)))
            : products;
        list.replaceChildren();
        if (!filtered.length) {
            list.appendChild(stateBlock(
                products.length ? 'Ничего не найдено' : 'Товаров пока нет',
                products.length ? 'Измените запрос поиска.' : 'Добавьте первую позицию в каталог.'
            ));
            return;
        }
        filtered.forEach(product => {
            const card = node('article', 'seller-workspace-card swp-product-card');
            const open = node('button', 'swp-product-open');
            open.type = 'button';
            const row = node('div', 'seller-product-row');
            const media = node('div', 'seller-product-media');
            const url = productPhoto(product);
            if (url) {
                const image = node('img');
                image.src = url;
                image.alt = '';
                image.loading = 'lazy';
                media.appendChild(image);
            } else media.textContent = '🛍';
            const copy = node('div', 'seller-product-copy');
            copy.appendChild(node('strong', '', clean(product.name, 150) || 'Без названия'));
            const detail = [clean(product.brand, 70), clean(product.subcategory || product.category, 70)].filter(Boolean).join(' · ');
            copy.appendChild(node('span', '', detail || 'Товар магазина'));
            const totalStock = productStockTotal(product);
            const [stockText, stockTone] = productStockLabel(totalStock);
            copy.appendChild(node('small', 'swp-product-stock' + (stockTone ? ' ' + stockTone : ''), stockText));
            const published = !(product.extra_fields && product.extra_fields.is_published === false);
            const status = node('small', 'swp-product-status ' + (published ? 'is-live' : 'is-hidden'), published ? 'Опубликован' : 'Скрыт');
            copy.appendChild(status);
            const price = node('div', 'seller-product-price', money(product.price));
            row.appendChild(media);
            row.appendChild(copy);
            row.appendChild(price);
            open.appendChild(row);
            open.addEventListener('click', () => openEditor(product));
            card.appendChild(open);
            list.appendChild(card);
        });
    }

    async function refresh() {
        if (!panel) return;
        const list = panel.querySelector('[data-swp-products-list]');
        if (list) list.replaceChildren(stateBlock('Загрузка товаров…', 'Получаем товары и точные остатки.'));
        try {
            const [productRows, variantMap] = await Promise.all([
                fetchAllProducts(),
                fetchVariants()
            ]);
            products = productRows;
            variantsByProduct = variantMap;
            renderList();
        } catch (error) {
            if (list) list.replaceChildren(stateBlock('Не удалось загрузить товары', error.message));
        }
    }

    function renderPanel() {
        panel.replaceChildren();
        const head = node('header', 'seller-workspace-page-head');
        const copy = node('div');
        copy.appendChild(node('span', '', 'Каталог'));
        copy.appendChild(node('h2', '', 'Товары'));
        copy.appendChild(node('p', '', 'Ассортимент, карточки, медиа и точные остатки.'));
        const add = node('button', 'seller-workspace-primary-action', '+');
        add.type = 'button';
        add.setAttribute('aria-label', 'Добавить товар');
        add.addEventListener('click', () => openEditor(null));
        head.appendChild(copy);
        head.appendChild(add);
        panel.appendChild(head);

        const toolbar = node('div', 'swp-toolbar');
        const search = node('input', 'swp-search');
        search.type = 'search';
        search.placeholder = 'Поиск по товарам';
        search.autocomplete = 'off';
        search.addEventListener('input', () => {
            query = search.value;
            renderList();
        });
        toolbar.appendChild(search);
        panel.appendChild(toolbar);
        const list = node('div', 'seller-workspace-list');
        list.dataset.swpProductsList = '1';
        panel.appendChild(list);
        refresh();
    }

    function openProducts() {
        if (!panel) return;
        const root = document.getElementById('sellerWorkspacePage');
        const dashboard = document.getElementById('profileSellerBlock');
        if (dashboard) dashboard.style.display = 'none';
        root.querySelectorAll('.seller-workspace-panel').forEach(item => item.classList.toggle('is-active', item === panel));
        root.querySelectorAll('[data-seller-workspace-tab]').forEach(button => {
            const selected = button.dataset.sellerWorkspaceTab === 'products';
            button.classList.toggle('is-active', selected);
            button.setAttribute('aria-current', selected ? 'page' : 'false');
        });
        root.dataset.sellerWorkspaceView = 'products';
        renderPanel();
    }

    function optionList(value) {
        const seen = new Set();
        return String(value || '').split(',').map(item => item.trim()).filter(item => {
            const key = item.toLowerCase();
            if (!item || seen.has(key)) return false;
            seen.add(key);
            return true;
        }).slice(0, 40);
    }

    function variantKey(size, color) {
        return (size == null ? '' : String(size)) + '\u0000' + (color == null ? '' : String(color));
    }

    function canonicalVariants(sizes, colors, oldRows) {
        const old = new Map((oldRows || []).map(row => [variantKey(row.size, row.color), {
            stock: Math.max(0, Number(row.stock) || 0),
            price_override: row.price_override == null || row.price_override === ''
                ? null
                : row.price_override
        }]));
        const valueFor = (size, color) => old.get(variantKey(size, color)) || { stock: 0, price_override: null };
        const result = [];
        if (!sizes.length && !colors.length) {
            const saved = valueFor(null, null);
            result.push({ size: null, color: null, stock: saved.stock, price_override: saved.price_override });
        } else if (sizes.length && colors.length) {
            sizes.forEach(size => colors.forEach(color => {
                const saved = valueFor(size, color);
                result.push({ size, color, stock: saved.stock, price_override: saved.price_override });
            }));
        } else if (sizes.length) {
            sizes.forEach(size => {
                const saved = valueFor(size, null);
                result.push({ size, color: null, stock: saved.stock, price_override: saved.price_override });
            });
        } else {
            colors.forEach(color => {
                const saved = valueFor(null, color);
                result.push({ size: null, color, stock: saved.stock, price_override: saved.price_override });
            });
        }
        return result;
    }

    function legacyInventory(rows, sizes) {
        if (!sizes.length) {
            return {
                stock: rows.reduce((sum, row) => sum + Math.max(0, Number(row.stock) || 0), 0),
                size_stock: null
            };
        }
        const sizeStock = Object.fromEntries(sizes.map(size => [size, 0]));
        rows.forEach(row => {
            if (row.size && Object.prototype.hasOwnProperty.call(sizeStock, row.size)) {
                sizeStock[row.size] += Math.max(0, Number(row.stock) || 0);
            }
        });
        return { stock: 0, size_stock: sizeStock };
    }

    function createField(labelText, input) {
        const label = node('label', 'swp-field');
        label.appendChild(node('span', '', labelText));
        label.appendChild(input);
        return label;
    }

    function textInput(type, value, placeholder) {
        const input = node('input', 'swp-input');
        input.type = type || 'text';
        input.value = value == null ? '' : String(value);
        if (placeholder) input.placeholder = placeholder;
        return input;
    }

    function selectInput(options, value) {
        const select = node('select', 'swp-select');
        options.forEach(entry => {
            const option = node('option', '', Array.isArray(entry) ? entry[1] : entry);
            option.value = Array.isArray(entry) ? entry[0] : entry;
            select.appendChild(option);
        });
        select.value = value == null ? '' : String(value);
        return select;
    }

    function section(title) {
        const block = node('section', 'swp-section');
        block.appendChild(node('h3', 'swp-section-title', title));
        return block;
    }

    function editorTone(message, tone) {
        if (!editorStatus) return;
        editorStatus.textContent = message || '';
        editorStatus.dataset.tone = tone || '';
    }

    function clearSectionNotice(section) {
        section?.querySelector?.('.swp-section-notice')?.remove();
    }

    function sectionTone(section, message, tone) {
        if (!section) return;
        clearSectionNotice(section);
        if (!message) return;
        const notice = node('div', 'swp-section-notice', message);
        notice.dataset.tone = tone || '';
        const title = section.querySelector('.swp-section-title');
        if (title && title.nextSibling) section.insertBefore(notice, title.nextSibling);
        else if (title) title.after(notice);
        else section.prepend(notice);
    }

    function renderSubcategories() {
        const category = editorFields.category.value;
        const current = editorFields.subcategory.value;
        const bridge = taxonomyBridge();
        const values = bridge && typeof bridge.subcategories === 'function'
            ? bridge.subcategories(category)
            : [];
        editorFields.subcategory.replaceChildren();
        const empty = node('option', '', '— Не выбрано —');
        empty.value = '';
        editorFields.subcategory.appendChild(empty);
        values.forEach(value => {
            const option = node('option', '', value);
            option.value = value;
            editorFields.subcategory.appendChild(option);
        });
        if (Array.from(editorFields.subcategory.options).some(option => option.value === current)) {
            editorFields.subcategory.value = current;
        }
    }

    function renderExtraFields() {
        const host = editorFields.extraHost;
        host.replaceChildren();
        const productType = categoryProductType(editorFields.category.value);
        (CATEGORY_EXTRAS[productType] || []).forEach(entry => {
            const [key, label, options] = entry;
            let input;
            if (options) input = selectInput([['', '— Не выбрано —'], ...options.map(v => [v, v])], editorState.extra[key]);
            else input = textInput('number', editorState.extra[key] || '', '');
            input.dataset.extraKey = key;
            host.appendChild(createField(label, input));
        });
        editorFields.halalRow.hidden = !['beauty', 'perfume'].includes(productType);
    }

    function currentVariantRows() {
        return Array.from(editorFields.variantHost.querySelectorAll('[data-variant-key]')).map(row => {
            const stockInput = row.querySelector('.swe-stock-input');
            const priceInput = row.querySelector('.swe-price-input');
            const rawPrice = String(priceInput && priceInput.value || '').trim();
            const parsedPrice = rawPrice === '' ? null : Number(rawPrice);
            return {
                size: row.dataset.size || null,
                color: row.dataset.color || null,
                stock: Math.max(0, parseInt(stockInput && stockInput.value, 10) || 0),
                price_override: rawPrice === ''
                    ? null
                    : (Number.isInteger(parsedPrice) ? parsedPrice : rawPrice)
            };
        });
    }

    function renderVariants(forceCanonical) {
        const sizes = optionList(editorFields.sizes.value);
        const colors = optionList(editorFields.colors.value);
        const unchanged =
            sizes.join(',') === editorState.originalSizes.join(',') &&
            colors.join(',') === editorState.originalColors.join(',');
        let rows;
        if (!forceCanonical && unchanged && editorState.originalVariants.length) {
            rows = editorState.originalVariants.map(row => ({ ...row }));
        } else {
            const source = currentVariantRows().length ? currentVariantRows() : editorState.originalVariants;
            rows = canonicalVariants(sizes, colors, source);
        }
        if (rows.length > 200) {
            editorTone('Слишком много вариантов. Максимум 200 SKU.', 'error');
            return;
        }
        const host = editorFields.variantHost;
        host.replaceChildren();
        editorFields.variantSummary.textContent = rows.length === 1
            ? '1 вариант'
            : rows.length + ' вариантов';
        rows.forEach(rowData => {
            const row = node('label', 'swp-variant-row');
            row.dataset.variantKey = variantKey(rowData.size, rowData.color);
            row.dataset.size = rowData.size || '';
            row.dataset.color = rowData.color || '';
            const label = [rowData.size || 'Без размера', rowData.color || 'Без цвета'].join(' · ');
            row.appendChild(node('span', '', label));
            const stock = textInput('number', Math.max(0, Number(rowData.stock) || 0));
            stock.min = '0';
            stock.max = '1000000';
            stock.classList.add('swe-stock-input');
            const minus = node('button', 'swe-stock-step', '−');
            const plus = node('button', 'swe-stock-step', '+');
            minus.type = plus.type = 'button';
            minus.setAttribute('aria-label', 'Уменьшить остаток');
            plus.setAttribute('aria-label', 'Увеличить остаток');
            const stepStock = delta => {
                const current = Math.max(0, Number(stock.value) || 0);
                stock.value = String(Math.max(0, current + delta));
                stock.dispatchEvent(new Event('input', { bubbles: true }));
                haptic();
            };
            minus.addEventListener('click', event => { event.preventDefault(); stepStock(-1); });
            plus.addEventListener('click', event => { event.preventDefault(); stepStock(1); });

            const priceWrap = node('label', 'swp-variant-price-wrap');
            priceWrap.appendChild(node('small', '', 'Цена ₽'));
            const priceOverride = textInput(
                'number',
                rowData.price_override == null ? '' : rowData.price_override,
                'Базовая'
            );
            priceOverride.min = '1';
            priceOverride.max = '10000000';
            priceOverride.step = '1';
            priceOverride.inputMode = 'numeric';
            priceOverride.classList.add('swe-price-input');
            priceOverride.setAttribute('aria-label', `Цена варианта ${label}. Пусто — базовая цена товара`);
            priceWrap.appendChild(priceOverride);

            row.append(minus, stock, plus, priceWrap);
            host.appendChild(row);
        });
    }

    function currentEditorColors() {
    return editorFields ? optionList(editorFields.colors.value) : [];
}

function ensureColorPhotoScope(color) {
    if (!editorState) return [];
    if (!editorState.colorPhotos || typeof editorState.colorPhotos !== 'object') editorState.colorPhotos = {};
    if (Object.prototype.hasOwnProperty.call(editorState.colorPhotos, color)) return editorState.colorPhotos[color];
    const folded = String(color || '').toLowerCase();
    const previous = Object.keys(editorState.colorPhotos).find(key => key.toLowerCase() === folded);
    if (previous) {
        editorState.colorPhotos[color] = editorState.colorPhotos[previous];
        if (previous !== color) delete editorState.colorPhotos[previous];
    } else {
        editorState.colorPhotos[color] = [];
    }
    return editorState.colorPhotos[color];
}

function activeMediaPhotos() {
    if (!editorState) return [];
    const scope = String(editorState.activeMediaScope || '');
    return scope ? ensureColorPhotoScope(scope) : editorState.photos;
}

function allPhotoItems() {
    if (!editorState) return [];
    const items = [...editorState.photos];
    Object.values(editorState.colorPhotos || {}).forEach(list => {
        if (Array.isArray(list)) items.push(...list);
    });
    return Array.from(new Set(items));
}

function currentPhotoItems(colors) {
    if (!editorState) return [];
    const items = [...editorState.photos];
    (colors || currentEditorColors()).forEach(color => items.push(...ensureColorPhotoScope(color)));
    return Array.from(new Set(items));
}


function coverPhotoItem(colors) {
    if (!editorState || !editorState.coverKey) return null;
    return currentPhotoItems(colors).find(item => item && item.key === editorState.coverKey) || null;
}

function ensureCoverSelection(colors) {
    if (!editorState) return null;
    const items = currentPhotoItems(colors);
    let cover = items.find(item => item && item.key === editorState.coverKey) || null;
    if (cover) return cover;
    if (editorState.coverKey) {
        editorState.coverKey = '';
        editorState.coverNeedsExplicitSelection = true;
        return null;
    }
    if (editorState.coverNeedsExplicitSelection) return null;
    cover = items[0] || null;
    editorState.coverKey = cover ? cover.key : '';
    return cover;
}

function renderMediaScopes() {
    if (!editorFields || !editorState || !editorFields.mediaScopeHost) return;
    const colors = currentEditorColors();
    colors.forEach(ensureColorPhotoScope);
    if (editorState.activeMediaScope && !colors.includes(editorState.activeMediaScope)) {
        editorState.activeMediaScope = '';
    }
    const host = editorFields.mediaScopeHost;
    host.replaceChildren();
    const scopes = [{ key: '', label: 'Общие', photos: editorState.photos }]
        .concat(colors.map(color => ({ key: color, label: color, photos: ensureColorPhotoScope(color) })));
    scopes.forEach(scope => {
        const button = node('button', 'swp-media-scope');
        button.type = 'button';
        button.dataset.swpMediaScope = scope.key || 'general';
        const active = String(editorState.activeMediaScope || '') === scope.key;
        button.setAttribute('aria-pressed', String(active));
        button.append(node('span', '', scope.label), node('small', '', `${scope.photos.length}/${MAX_PHOTOS}`));
        button.addEventListener('click', () => {
            editorState.activeMediaScope = scope.key;
            renderMedia();
            haptic();
        });
        host.appendChild(button);
    });
}

function serializedColorMedia(colors) {
    const result = {};
    (colors || currentEditorColors()).forEach(color => {
        const urls = ensureColorPhotoScope(color).map(item => safeImage(item.url)).filter(Boolean).slice(0, MAX_PHOTOS);
        if (urls.length) result[color] = urls;
    });
    return result;
}

function removedMappedColors(colors) {
    if (!editorState) return [];
    const current = new Set((colors || currentEditorColors()).map(color => color.toLowerCase()));
    return Object.entries(editorState.colorPhotos || {})
        .filter(([color, items]) => !current.has(color.toLowerCase()) && Array.isArray(items) && items.some(item => item && (item.url || item.file)))
        .map(([color]) => color);
}

    function photoViewUrl(item) {
        return item && (item.preparedPreview || item.url || item.preview) || '';
    }

    function releasePreparedPreview(item) {
        if (!item || !item.preparedPreview) return;
        try { URL.revokeObjectURL(item.preparedPreview); } catch (_) {}
        item.preparedPreview = '';
    }

    function releaseLocalPhotoUrls(item) {
        if (!item) return;
        if (item.preview) {
            try { URL.revokeObjectURL(item.preview); } catch (_) {}
            item.preview = '';
        }
        releasePreparedPreview(item);
    }

    function photoWarnings(item) {
        const warnings = [];
        if (item && item.analysis && item.analysis.geometry && item.analysis.geometry.risky && !item.cropAdjusted) {
            warnings.push('Проверьте кадр');
        }
        if (item && item.analysis && item.analysis.quality && item.analysis.quality.lowResolution) {
            warnings.push('Фото низкого качества');
        }
        return warnings;
    }

    function renderCoverPreview() {
        const host = editorFields && editorFields.coverPreview;
        if (!host || !editorState) return;
        host.replaceChildren();
        const item = coverPhotoItem(currentEditorColors());
        const source = photoViewUrl(item);
        if (!item || !source) {
            host.hidden = true;
            return;
        }
        host.hidden = false;
        const media = node('div', 'swp-cover-preview-media');
        const image = node('img');
        image.src = source;
        image.alt = '';
        media.appendChild(image);
        const copy = node('div', 'swp-cover-preview-copy');
        copy.appendChild(node('span', 'swp-cover-preview-kicker', 'Так увидит покупатель'));
        copy.appendChild(node('strong', 'swp-cover-preview-title', clean(editorFields.name.value, 200) || 'Название товара'));
        copy.appendChild(node('span', 'swp-cover-preview-price', money(editorFields.price.value)));
        host.append(media, copy);
    }

    function makeCover(key) {
    if (!editorState) return;
    const item = currentPhotoItems(currentEditorColors()).find(photo => photo && photo.key === key);
    if (!item || editorState.coverKey === item.key) return;
    editorState.coverKey = item.key;
    editorState.coverNeedsExplicitSelection = false;
    renderMedia();
    haptic();
}

    async function preparePhotoItem(item, state, manual) {
        if (!item || !item.file) return null;
        const pipeline = imagePipeline();
        if (!pipeline || typeof pipeline.prepareFile !== 'function') {
            item.pipelineUnavailable = true;
            return null;
        }
        item.preparing = true;
        item.prepareError = '';
        if (editorState && allPhotoItems().includes(item)) renderMedia();
        try {
            const result = await pipeline.prepareFile(item.file, state || item.cropState || null, {
                maxBytes: IMAGE_MAX_BYTES,
                background: '#ffffff'
            });
            if (!editorState || !allPhotoItems().includes(item)) return result;
            releasePreparedPreview(item);
            item.preparedBlob = result.blob;
            item.preparedPreview = URL.createObjectURL(result.blob);
            item.analysis = {
                width: result.width,
                height: result.height,
                geometry: result.geometry,
                quality: result.quality
            };
            item.cropState = { ...result.cropState };
            if (!item.autoCropState) item.autoCropState = { ...result.cropState };
            if (manual) item.cropAdjusted = true;
            return result;
        } catch (error) {
            item.preparedBlob = null;
            item.prepareError = error && error.message ? error.message : 'Не удалось подготовить фото';
            return null;
        } finally {
            item.preparing = false;
            if (editorState && allPhotoItems().includes(item)) renderMedia();
        }
    }

    function queuePhotoPreparation(item, state, manual) {
        const task = imagePreparationQueue
            .catch(() => null)
            .then(() => preparePhotoItem(item, state, manual));
        imagePreparationQueue = task.catch(() => null);
        item.preparePromise = task;
        return task;
    }

    function mediaItemPreview(item, index) {
        const card = node('div', 'swp-media-item');
        card.dataset.cropMode = item && item.cropState && item.cropState.mode || '';
        card.dataset.preparing = item && item.preparing ? 'true' : 'false';
        const image = node('img');
        image.src = photoViewUrl(item);
        image.alt = '';
        card.appendChild(image);

        const isCover = Boolean(editorState && item && editorState.coverKey === item.key);
        if (isCover) card.appendChild(node('span', 'swp-cover-badge', 'Обложка'));
        const warnings = photoWarnings(item);
        if (warnings.length) card.appendChild(node('span', 'swp-media-warning', warnings.join(' · ')));

        if (index > 0) {
            const left = node('button', 'swp-media-shift is-left', '‹');
            left.type = 'button';
            left.setAttribute('aria-label', 'Сдвинуть фото влево');
            left.addEventListener('click', () => movePhoto(item.key, -1));
            card.appendChild(left);
        }
        if (index < activeMediaPhotos().length - 1) {
            const right = node('button', 'swp-media-shift is-right', '›');
            right.type = 'button';
            right.setAttribute('aria-label', 'Сдвинуть фото вправо');
            right.addEventListener('click', () => movePhoto(item.key, 1));
            card.appendChild(right);
        }

        const actions = node('div', 'swp-media-item-actions');
        if (item.file || item.url) {
            const edit = node('button', 'swp-media-edit-action', '⌗');
            edit.type = 'button';
            edit.disabled = Boolean(item.preparing || (item.file && !item.analysis && !item.url));
            edit.setAttribute('aria-label', 'Скорректировать фото');
            edit.addEventListener('click', () => openCropEditor(item));
            actions.appendChild(edit);
        }
        if (!isCover) {
            const cover = node('button', 'swp-media-cover-action', '★');
            cover.type = 'button';
            cover.setAttribute('aria-label', 'Сделать обложкой');
            cover.addEventListener('click', () => makeCover(item.key));
            actions.appendChild(cover);
        }
        const remove = node('button', '', '×');
        remove.type = 'button';
        remove.setAttribute('aria-label', 'Удалить фото');
        remove.addEventListener('click', () => removePhoto(item.key));
        actions.appendChild(remove);
        card.appendChild(actions);
        return card;
    }

    function renderMedia() {
    if (!editorFields || !editorState) return;
    renderMediaScopes();
    ensureCoverSelection(currentEditorColors());
    const photos = activeMediaPhotos();
    editorFields.mediaHost.replaceChildren();
    photos.forEach((item, index) => editorFields.mediaHost.appendChild(mediaItemPreview(item, index)));
    editorFields.photoButton.disabled = photos.length >= MAX_PHOTOS;
    renderCoverPreview();
}

function movePhoto(key, direction) {
    const photos = activeMediaPhotos();
    const index = photos.findIndex(item => item.key === key);
    const next = index + direction;
    if (index < 0 || next < 0 || next >= photos.length) return;
    const [item] = photos.splice(index, 1);
    photos.splice(next, 0, item);
    renderMedia();
    haptic();
}

function removePhoto(key) {
    const photos = activeMediaPhotos();
    const index = photos.findIndex(item => item.key === key);
    if (index < 0) return;
    const [item] = photos.splice(index, 1);
    if (editorState && editorState.coverKey === key) {
        editorState.coverKey = '';
        editorState.coverNeedsExplicitSelection = true;
    }
    releaseLocalPhotoUrls(item);
    ensureCoverSelection(currentEditorColors());
    renderMedia();
}

function addPhotoFiles(files) {
    const photos = activeMediaPhotos();
    const remaining = MAX_PHOTOS - photos.length;
    const added = [];
    Array.from(files || []).slice(0, remaining).forEach(file => {
        if (!String(file.type || '').startsWith('image/')) return;
        const item = {
            key: 'file-' + Date.now() + '-' + Math.random().toString(36).slice(2),
            file,
            preview: URL.createObjectURL(file),
            preparedPreview: '',
            preparedBlob: null,
            analysis: null,
            cropState: null,
            autoCropState: null,
            cropAdjusted: false,
            preparing: false,
            preparePromise: null,
            prepareError: '',
            existingEditSource: '',
            replaceOriginalUrl: '',
            url: '',
            uploadedThisSession: false
        };
        photos.push(item);
        added.push(item);
    });
    ensureCoverSelection(currentEditorColors());
    renderMedia();
    added.forEach(item => queuePhotoPreparation(item, null, false));
}

    function photoGuideItems(category) {
        if (category === 'shoes') return ['Обложка — обувь целиком', 'Вид сбоку', 'Вид сверху', 'Подошва', 'Деталь материала или фурнитуры'];
        if (category === 'accessories') return ['Обложка — товар целиком', 'Вид спереди', 'Вид сбоку', 'Внутри или обратная сторона', 'Деталь и масштаб на человеке'];
        if (category === 'beauty' || category === 'perfume') return ['Обложка — упаковка и товар целиком', 'Флакон или средство крупнее', 'Обратная сторона упаковки', 'Состав или маркировка', 'Деталь без бликов'];
        return ['Обложка — товар целиком', 'Вид спереди', 'Вид сзади', 'Посадка или дополнительный ракурс', 'Деталь ткани или фурнитуры'];
    }

    function ensurePhotoGuideOverlay() {
        if (photoGuideOverlay && photoGuideOverlay.isConnected) return photoGuideOverlay;
        const overlay = node('div', 'swp-photo-guide-overlay');
        overlay.hidden = true;
        const sheet = node('section', 'swp-photo-guide-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(node('div', 'swp-photo-guide-handle'));
        const head = node('div', 'swp-photo-guide-head');
        head.appendChild(node('h3', '', 'Как сфотографировать товар'));
        const close = node('button', 'swp-photo-guide-close', '×');
        close.type = 'button';
        close.setAttribute('aria-label', 'Закрыть');
        head.appendChild(close);
        sheet.appendChild(head);
        const lead = node('p', 'swp-photo-guide-lead');
        lead.dataset.swpPhotoGuideLead = '1';
        sheet.appendChild(lead);
        const list = node('ul', 'swp-photo-guide-list');
        list.dataset.swpPhotoGuideList = '1';
        sheet.appendChild(list);
        overlay.appendChild(sheet);
        const hide = () => {
            overlay.classList.remove('is-open');
            window.setTimeout(() => { if (!overlay.classList.contains('is-open')) overlay.hidden = true; }, 180);
        };
        close.addEventListener('click', hide);
        overlay.addEventListener('click', event => { if (event.target === overlay) hide(); });
        document.body.appendChild(overlay);
        photoGuideOverlay = overlay;
        photoGuideOverlay._hide = hide;
        return overlay;
    }

    function closePhotoGuide() {
        if (!photoGuideOverlay) return;
        if (typeof photoGuideOverlay._hide === 'function') {
            photoGuideOverlay._hide();
            return;
        }
        photoGuideOverlay.classList.remove('is-open');
        photoGuideOverlay.hidden = true;
    }

    function openPhotoGuide() {
        const overlay = ensurePhotoGuideOverlay();
        const lead = overlay.querySelector('[data-swp-photo-guide-lead]');
        const list = overlay.querySelector('[data-swp-photo-guide-list]');
        if (lead) lead.textContent = 'Снимайте товар целиком на спокойном фоне и при мягком свете. Оставляйте немного свободного места вокруг товара.';
        if (list) {
            list.replaceChildren();
            photoGuideItems(editorFields.category.value).forEach(text => list.appendChild(node('li', '', text)));
        }
        overlay.hidden = false;
        window.requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
    }

    function cropDisplayMetrics() {
        if (!cropSession || !cropSession.item || !cropSession.item.analysis) return null;
        const stage = cropSession.stage;
        const rect = stage.getBoundingClientRect();
        const sourceWidth = cropSession.item.analysis.width;
        const sourceHeight = cropSession.item.analysis.height;
        const state = cropSession.draft;
        const contain = state.mode === 'contain';
        const baseScale = contain
            ? Math.min(rect.width / sourceWidth, rect.height / sourceHeight)
            : Math.max(rect.width / sourceWidth, rect.height / sourceHeight);
        const scale = baseScale * (contain ? 1 : state.zoom);
        const width = sourceWidth * scale;
        const height = sourceHeight * scale;
        let left = rect.width / 2 - state.centerX * width;
        let top = rect.height / 2 - state.centerY * height;
        if (contain) {
            left = (rect.width - width) / 2;
            top = (rect.height - height) / 2;
        } else {
            left = Math.max(rect.width - width, Math.min(0, left));
            top = Math.max(rect.height - height, Math.min(0, top));
        }
        return { rect, width, height, left, top };
    }

    function updateCropVisual() {
        if (!cropSession) return;
        const metrics = cropDisplayMetrics();
        if (!metrics) return;
        const image = cropSession.image;
        image.style.width = metrics.width + 'px';
        image.style.height = metrics.height + 'px';
        image.style.left = metrics.left + 'px';
        image.style.top = metrics.top + 'px';
        cropSession.fillButton.setAttribute('aria-pressed', String(cropSession.draft.mode === 'fill'));
        cropSession.containButton.setAttribute('aria-pressed', String(cropSession.draft.mode === 'contain'));
    }

    function setCropMode(mode) {
        if (!cropSession) return;
        cropSession.draft.mode = mode === 'contain' ? 'contain' : 'fill';
        if (cropSession.draft.mode === 'contain') {
            cropSession.draft.centerX = 0.5;
            cropSession.draft.centerY = 0.5;
            cropSession.draft.zoom = 1;
        }
        updateCropVisual();
        haptic();
    }

    function closeCropEditor() {
        if (!cropOverlay) return;
        cropOverlay.classList.remove('is-open');
        cropSession = null;
        window.setTimeout(() => { if (cropOverlay && !cropOverlay.classList.contains('is-open')) cropOverlay.hidden = true; }, 180);
    }

    async function commitCropEditor() {
        if (!cropSession) return;
        const session = cropSession;
        session.doneButton.disabled = true;
        const result = await queuePhotoPreparation(session.item, { ...session.draft }, true);
        session.doneButton.disabled = false;
        if (!result) {
            toast('Не удалось скорректировать фото');
            haptic('error');
            return;
        }
        if (session.item.existingEditSource && session.item.url === session.item.existingEditSource) {
            session.item.replaceOriginalUrl = session.item.existingEditSource;
        }
        closeCropEditor();
        haptic('success');
    }

    function ensureCropOverlay() {
        if (cropOverlay && cropOverlay.isConnected) return cropOverlay;
        const overlay = node('div', 'swp-crop-overlay');
        overlay.hidden = true;
        const sheet = node('section', 'swp-crop-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(node('div', 'swp-crop-handle'));
        const head = node('div', 'swp-crop-head');
        head.appendChild(node('h3', '', 'Кадр фотографии'));
        sheet.appendChild(head);
        const stage = node('div', 'swp-crop-stage');
        const image = node('img');
        image.alt = '';
        stage.append(image, node('div', 'swp-crop-frame'));
        sheet.appendChild(stage);
        const modes = node('div', 'swp-crop-mode-row');
        const fill = node('button', '', 'Во весь кадр');
        const contain = node('button', '', 'Целиком');
        fill.type = contain.type = 'button';
        fill.addEventListener('click', () => setCropMode('fill'));
        contain.addEventListener('click', () => setCropMode('contain'));
        modes.append(fill, contain);
        sheet.appendChild(modes);
        sheet.appendChild(node('p', 'swp-crop-help', 'Во весь кадр: двигайте фото и увеличивайте двумя пальцами. Целиком: DZ сохраняет весь снимок.'));
        const actions = node('div', 'swp-crop-actions');
        const reset = node('button', 'swp-crop-reset', 'Вернуть');
        const cancel = node('button', 'swp-crop-cancel', 'Отмена');
        const done = node('button', 'swp-crop-done', 'Готово');
        reset.type = cancel.type = done.type = 'button';
        reset.addEventListener('click', () => {
            if (!cropSession) return;
            cropSession.draft = { ...(cropSession.item.autoCropState || { mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 1 }) };
            updateCropVisual();
            haptic();
        });
        cancel.addEventListener('click', closeCropEditor);
        done.addEventListener('click', commitCropEditor);
        actions.append(reset, cancel, done);
        sheet.appendChild(actions);
        overlay.appendChild(sheet);
        overlay.addEventListener('click', event => { if (event.target === overlay) closeCropEditor(); });

        const pointers = new Map();
        let lastSingle = null;
        let pinch = null;
        function distance(a, b) {
            return Math.hypot(a.x - b.x, a.y - b.y);
        }
        stage.addEventListener('pointerdown', event => {
            if (!cropSession || cropSession.draft.mode !== 'fill') return;
            pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
            try { stage.setPointerCapture(event.pointerId); } catch (_) {}
            if (pointers.size === 1) lastSingle = { x: event.clientX, y: event.clientY };
            if (pointers.size >= 2) {
                const [a, b] = Array.from(pointers.values());
                pinch = { distance: Math.max(1, distance(a, b)), zoom: cropSession.draft.zoom };
                lastSingle = null;
            }
        });
        stage.addEventListener('pointermove', event => {
            if (!cropSession || cropSession.draft.mode !== 'fill' || !pointers.has(event.pointerId)) return;
            pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
            if (pointers.size >= 2) {
                const [a, b] = Array.from(pointers.values());
                if (!pinch) pinch = { distance: Math.max(1, distance(a, b)), zoom: cropSession.draft.zoom };
                const nextZoom = Math.max(1, Math.min(6, pinch.zoom * distance(a, b) / pinch.distance));
                cropSession.draft.zoom = nextZoom;
                updateCropVisual();
                return;
            }
            const point = pointers.get(event.pointerId);
            if (!lastSingle) { lastSingle = { ...point }; return; }
            const metrics = cropDisplayMetrics();
            if (!metrics || !metrics.width || !metrics.height) return;
            const dx = point.x - lastSingle.x;
            const dy = point.y - lastSingle.y;
            cropSession.draft.centerX = Math.max(0, Math.min(1, cropSession.draft.centerX - dx / metrics.width));
            cropSession.draft.centerY = Math.max(0, Math.min(1, cropSession.draft.centerY - dy / metrics.height));
            lastSingle = { ...point };
            updateCropVisual();
        });
        function releasePointer(event) {
            pointers.delete(event.pointerId);
            if (pointers.size < 2) pinch = null;
            if (pointers.size === 1) {
                const point = Array.from(pointers.values())[0];
                lastSingle = { ...point };
            } else if (!pointers.size) lastSingle = null;
        }
        stage.addEventListener('pointerup', releasePointer);
        stage.addEventListener('pointercancel', releasePointer);

        document.body.appendChild(overlay);
        cropOverlay = overlay;
        cropOverlay._parts = { stage, image, fill, contain, done };
        return overlay;
    }

    async function hydrateExistingPhotoForEdit(item) {
        if (!item || item.file) return Boolean(item && item.file);
        const sourceUrl = safeImage(item.url);
        if (!sourceUrl || !['owned', 'legacy'].includes(productStorageUrlKind(sourceUrl))) {
            toast('Это фото нельзя безопасно скорректировать. Загрузите его заново.');
            return false;
        }
        const pipeline = imagePipeline();
        if (!pipeline || typeof pipeline.inspectFile !== 'function') {
            toast('Коррекция фото временно недоступна');
            return false;
        }
        try {
            const response = await fetch(sourceUrl, {
                method: 'GET',
                credentials: 'omit',
                cache: 'no-store',
                headers: { 'Accept': 'image/*' }
            });
            if (!response.ok) throw new Error('Не удалось загрузить исходное фото');
            const maxSourceBytes = 12 * 1024 * 1024;
            const declaredSize = Number(response.headers.get('Content-Length') || 0);
            if (declaredSize > maxSourceBytes) throw new Error('Исходное фото слишком большое');
            const source = await response.blob();
            if (!String(source.type || '').startsWith('image/') || !source.size || source.size > maxSourceBytes) {
                throw new Error('Исходное фото не удалось безопасно обработать');
            }
            const inspection = await pipeline.inspectFile(source);
            item.file = source;
            item.preview = URL.createObjectURL(source);
            item.analysis = {
                width: inspection.width,
                height: inspection.height,
                geometry: inspection.geometry,
                quality: inspection.quality
            };
            item.cropState = { ...inspection.cropState };
            item.autoCropState = { ...inspection.cropState };
            item.existingEditSource = sourceUrl;
            return true;
        } catch (error) {
            toast(error && error.message ? error.message : 'Не удалось открыть коррекцию фото');
            return false;
        }
    }

    async function openCropEditor(item) {
        if (!item) return;
        if (!item.file && !(await hydrateExistingPhotoForEdit(item))) return;
        if (item.preparePromise) await item.preparePromise.catch(() => null);
        if (!item.analysis || !item.cropState) {
            const result = await queuePhotoPreparation(item, null, false);
            if (!result) {
                toast('Не удалось открыть коррекцию фото');
                return;
            }
        }
        const overlay = ensureCropOverlay();
        const parts = overlay._parts;
        cropSession = {
            item,
            draft: { ...item.cropState },
            stage: parts.stage,
            image: parts.image,
            fillButton: parts.fill,
            containButton: parts.contain,
            doneButton: parts.done
        };
        parts.image.src = item.preview;
        overlay.hidden = false;
        window.requestAnimationFrame(() => {
            overlay.classList.add('is-open');
            updateCropVisual();
        });
        haptic();
    }

    function loadImage(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onerror = () => reject(new Error('Не удалось прочитать фото'));
            reader.onload = event => {
                const image = new Image();
                image.onerror = () => reject(new Error('Файл не распознан как изображение'));
                image.onload = () => resolve(image);
                image.src = event.target.result;
            };
            reader.readAsDataURL(file);
        });
    }

    function canvasBlob(canvas, quality) {
        return new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', quality));
    }

    async function prepareProductImage(file) {
        const image = await loadImage(file);
        const targetW = 900;
        const targetH = 1200;
        const srcW = image.naturalWidth;
        const srcH = image.naturalHeight;
        if (!srcW || !srcH) throw new Error('У фото некорректный размер');
        const srcRatio = srcW / srcH;
        const targetRatio = targetW / targetH;
        let cropX = 0, cropY = 0, cropW = srcW, cropH = srcH;
        if (srcRatio > targetRatio) {
            cropW = srcH * targetRatio;
            cropX = (srcW - cropW) / 2;
        } else {
            cropH = srcW / targetRatio;
            cropY = (srcH - cropH) / 2;
        }
        const canvas = document.createElement('canvas');
        canvas.width = targetW;
        canvas.height = targetH;
        const context = canvas.getContext('2d', { alpha: false });
        if (!context) throw new Error('Не удалось обработать фото');
        context.fillStyle = '#ffffff';
        context.fillRect(0, 0, targetW, targetH);
        context.drawImage(image, cropX, cropY, cropW, cropH, 0, 0, targetW, targetH);
        for (const quality of [0.9, 0.82, 0.74, 0.66, 0.58]) {
            const blob = await canvasBlob(canvas, quality);
            if (blob && blob.size <= IMAGE_MAX_BYTES) return blob;
        }
        throw new Error('Фото не удалось сжать до 3 МБ');
    }

    async function uploadMedia(blob, kind, filename) {
        const form = new FormData();
        form.append('file', blob, filename);
        const response = await window.apiFetch('/media/upload', {
            method: 'POST',
            timeoutMs: 45000,
            headers: {
                'X-Telegram-Init-Data': initData(),
                'X-Seller-Id': sellerId(),
                'X-Media-Kind': kind
            },
            body: form
        });
        const text = await response.text();
        let data = null;
        try { data = text ? JSON.parse(text) : null; } catch (_) {}
        if (!response.ok || !data || data.ok === false || !data.url) {
            throw new Error(clean(data && data.error, 220) || 'Не удалось загрузить файл');
        }
        return data.url;
    }

    async function deleteMedia(url) {
        const safe = safeImage(url) || (/^https:\/\//.test(String(url || '')) ? String(url) : '');
        if (!safe) return false;
        try {
            await post('/media/delete', { url: safe }, 30000);
            return true;
        } catch (_) { return false; }
    }

    async function ensurePhotoUploaded(item) {
        const replacingExisting = Boolean(item && item.replaceOriginalUrl && item.url === item.replaceOriginalUrl);
        if (item.url && !replacingExisting) return item.url;
        if (!item.file) throw new Error('Фото недоступно');
        if (item.preparePromise) await item.preparePromise.catch(() => null);
        if (!item.preparedBlob && imagePipeline() && typeof imagePipeline().prepareFile === 'function') {
            await preparePhotoItem(item, item.cropState || null, false);
        }
        const blob = item.preparedBlob || await prepareProductImage(item.file);
        item.url = await uploadMedia(blob, 'product_image', 'product-' + Date.now() + '.jpg');
        item.uploadedThisSession = true;
        return item.url;
    }

    function productStorageUrlKind(value) {
        const raw = safeImage(value);
        if (!raw) return '';
        try {
            const url = new URL(raw);
            const configured = String((window.NEVO_CONFIG && window.NEVO_CONFIG.SUPABASE_URL) || window.SUPABASE_URL || '');
            if (!configured || url.origin !== new URL(configured).origin) return '';
            const prefix = '/storage/v1/object/public/products/';
            if (!url.pathname.startsWith(prefix)) return '';
            const relative = decodeURIComponent(url.pathname.slice(prefix.length));
            const ownerPrefix = `sellers/${sellerId()}/product-images/`;
            if (relative.startsWith(ownerPrefix)) return 'owned';
            return relative && !relative.startsWith('sellers/') ? 'legacy' : '';
        } catch (_) {
            return '';
        }
    }

    async function ensureAiCover(item) {
        if (!item) throw new Error('Фото недоступно');
        if (item.replaceOriginalUrl) return ensurePhotoUploaded(item);
        if (!item.url) return ensurePhotoUploaded(item);
        const kind = productStorageUrlKind(item.url);
        if (kind === 'owned') return item.url;
        if (kind !== 'legacy') {
            throw new Error('Замените первое фото: AI работает только с обложкой, загруженной через DZ.');
        }

        sectionTone(editorFields.mediaSection, 'Подготавливаем старую обложку для AI…', 'info');
        const response = await fetch(item.url, {
            method: 'GET',
            credentials: 'omit',
            cache: 'no-store',
            headers: { 'Accept': 'image/*' }
        });
        if (!response.ok) throw new Error('Не удалось подготовить старую обложку. Загрузите фото заново.');
        const maxSourceBytes = 12 * 1024 * 1024;
        const declaredSize = Number(response.headers.get('Content-Length') || 0);
        if (declaredSize > maxSourceBytes) throw new Error('Старое фото слишком большое. Загрузите его заново.');
        const source = await response.blob();
        if (!String(source.type || '').startsWith('image/') || !source.size || source.size > maxSourceBytes) {
            throw new Error('Старое фото не удалось безопасно обработать. Загрузите его заново.');
        }
        const prepared = await prepareProductImage(source);
        const previousUrl = item.url;
        item.url = await uploadMedia(prepared, 'product_image', 'product-ai-' + Date.now() + '.jpg');
        item.uploadedThisSession = true;
        item.legacyAiSource = previousUrl;
        renderMedia();
        return item.url;
    }

    async function aiDescription() {
        clearSectionNotice(editorFields.mediaSection);
        const coverItem = coverPhotoItem(currentEditorColors());
        if (!coverItem) {
            sectionTone(editorFields.mediaSection, 'Выберите обложку товара.', 'error');
            return;
        }
        const button = editorFields.aiButton;
        button.disabled = true;
        const oldText = button.textContent;
        button.textContent = 'Генерируем…';
        try {
            const cover = await ensureAiCover(coverItem);
            sectionTone(editorFields.mediaSection, 'AI анализирует обложку…', 'info');
            const data = await post('/generate-description', {
                photo_url: cover,
                category: editorFields.category.value,
                name: editorFields.name.value,
                brand: editorFields.brand.value
            }, 50000);
            editorFields.description.value = clean(data.description, 2000);
            sectionTone(editorFields.mediaSection, 'Описание подготовлено. Проверьте текст перед сохранением.', 'success');
            haptic('success');
        } catch (error) {
            sectionTone(
                editorFields.mediaSection,
                error.message || 'Не удалось сгенерировать описание',
                error.code === 'AI_RATE_LIMITED' ? 'warning' : 'error'
            );
            haptic('error');
        } finally {
            button.disabled = false;
            button.textContent = oldText;
        }
    }

    function specsObject() {
        const result = {};
        String(editorFields.specs.value || '').split('\n').forEach(line => {
            const index = line.indexOf(':');
            if (index <= 0) return;
            const key = clean(line.slice(0, index), 80);
            const value = clean(line.slice(index + 1), 300);
            if (key && value) result[key] = value;
        });
        return Object.keys(result).length ? result : null;
    }

    function extraObject() {
        const result = {};
        const category = editorFields.category.value;
        const audience = editorFields.audience.value;
        if (audience) result.audience = audience;
        editorFields.extraHost.querySelectorAll('[data-extra-key]').forEach(input => {
            const value = clean(input.value, 120);
            if (value) result[input.dataset.extraKey] = value;
        });
        result.is_published = editorFields.published.checked;
        if (category === 'accessories' && !audience) delete result.audience;
        return result;
    }

    function validationError(message, target, focus) {
        const error = new Error(message);
        error.swpTarget = target || focus || null;
        error.swpFocus = focus || null;
        return error;
    }

    function clearValidation() {
        if (!editor) return;
        editor.querySelectorAll('.swp-invalid').forEach(element => element.classList.remove('swp-invalid'));
    }

    function showValidationError(error) {
        clearValidation();
        const target = error && error.swpTarget;
        const focus = error && error.swpFocus;
        if (target && target.classList) target.classList.add('swp-invalid');
        editorTone(error && error.message ? error.message : 'Проверьте данные товара', 'error');
        const scrollTarget = target || focus;
        if (scrollTarget && typeof scrollTarget.scrollIntoView === 'function') {
            scrollTarget.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        if (focus && typeof focus.focus === 'function') {
            window.setTimeout(() => {
                try { focus.focus({ preventScroll: true }); }
                catch (_) { focus.focus(); }
            }, 260);
        }
        haptic('error');
    }

    function editorFingerprint() {
    if (!editorState || !editor) return '';
    const sheet = editor.querySelector('.swp-editor-sheet');
    if (!sheet) return '';
    const fields = Array.from(sheet.querySelectorAll(
        '.swp-input, .swp-select, .swp-textarea, .swp-switch-row input[type="checkbox"]'
    )).map(field => ({
        tag: field.tagName,
        type: field.type || '',
        value: field.type === 'checkbox' ? Boolean(field.checked) : String(field.value || '')
    }));
    const fingerprintPhotos = items => (items || []).map(item => ({
        ref: String(item.url || item.preview || item.key || ''),
        crop: item.cropAdjusted && item.cropState ? {
            mode: item.cropState.mode,
            centerX: Number(item.cropState.centerX || 0),
            centerY: Number(item.cropState.centerY || 0),
            zoom: Number(item.cropState.zoom || 1)
        } : null
    }));
    const photos = fingerprintPhotos(editorState.photos);
    const colorPhotos = Object.fromEntries(
        Object.keys(editorState.colorPhotos || {}).sort((a, b) => a.localeCompare(b, 'ru'))
            .map(color => [color, fingerprintPhotos(editorState.colorPhotos[color])])
    );
    return JSON.stringify({
        fields,
        photos,
        colorPhotos,
        coverKey: String(editorState.coverKey || ''),
        video: String(editorState.videoUrl || '')
    });
}

    function isEditorDirty() {
        return Boolean(editorState && editorState.baseline && editorFingerprint() !== editorState.baseline);
    }

    function ensureDiscardOverlay() {
        if (discardOverlay && discardOverlay.isConnected) return discardOverlay;
        const overlay = node('div', 'swp-discard-overlay');
        overlay.hidden = true;
        const sheet = node('section', 'swp-discard-sheet');
        sheet.setAttribute('role', 'alertdialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(node('h3', '', 'Есть несохранённые изменения'));
        sheet.appendChild(node('p', '', 'Если закрыть редактор сейчас, изменения в товаре будут потеряны.'));
        const actions = node('div', 'swp-discard-actions');
        const keep = node('button', 'swp-discard-keep', 'Продолжить редактирование');
        const discard = node('button', 'swp-discard-close', 'Закрыть без сохранения');
        keep.type = discard.type = 'button';
        keep.addEventListener('click', hideDiscardOverlay);
        discard.addEventListener('click', async () => {
            hideDiscardOverlay();
            await closeEditor();
        });
        actions.append(keep, discard);
        sheet.appendChild(actions);
        overlay.appendChild(sheet);
        overlay.addEventListener('click', event => {
            if (event.target === overlay) hideDiscardOverlay();
        });
        document.body.appendChild(overlay);
        discardOverlay = overlay;
        return overlay;
    }

    function showDiscardOverlay() {
        const overlay = ensureDiscardOverlay();
        overlay.hidden = false;
        window.requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
    }

    function hideDiscardOverlay() {
        if (!discardOverlay) return;
        discardOverlay.classList.remove('is-open');
        window.setTimeout(() => {
            if (discardOverlay && !discardOverlay.classList.contains('is-open')) discardOverlay.hidden = true;
        }, 180);
    }

    async function requestCloseEditor() {
        if (isEditorDirty()) {
            showDiscardOverlay();
            return;
        }
        await closeEditor();
    }

    function validateForm() {
        const name = clean(editorFields.name.value, 200);
        const price = Number(editorFields.price.value);
        if (!name) throw validationError('Укажите название товара', editorFields.name.closest('.swp-field'), editorFields.name);
        if (!Number.isFinite(price) || price < 1 || price > 10000000) {
            throw validationError('Укажите корректную цену', editorFields.price.closest('.swp-field'), editorFields.price);
        }
        const category = editorFields.category.value;
        const bridge = taxonomyBridge();
        if (!bridge || typeof bridge.get !== 'function' || !bridge.get(category)) {
            throw validationError('Выберите доступную категорию', editorFields.category.closest('.swp-field'), editorFields.category);
        }
        const productType = categoryProductType(category);
        if (['clothes','shoes'].includes(productType) && !editorFields.audience.value) {
            throw validationError('Укажите, для кого товар', editorFields.audience.closest('.swp-field'), editorFields.audience);
        }
        const colors = currentEditorColors();
        const mediaItems = currentPhotoItems(colors);
        if (!mediaItems.length) {
            throw validationError('Добавьте хотя бы одно фото товара', editorFields.mediaSection, editorFields.photoButton);
        }
        const cover = coverPhotoItem(colors);
        if (!cover) {
            throw validationError('Выберите обложку товара', editorFields.mediaSection, editorFields.photoButton);
        }
        const rows = currentVariantRows();
        if (!rows.length || rows.length > 200) {
            throw validationError(
                'Проверьте варианты и остатки',
                editorFields.inventorySection,
                editorFields.variantHost.querySelector('input') || editorFields.rebuild
            );
        }
        for (const row of Array.from(editorFields.variantHost.querySelectorAll('[data-variant-key]'))) {
            const priceInput = row.querySelector('.swe-price-input');
            if (!priceInput) continue;
            const rawPrice = String(priceInput.value || '').trim();
            if (!rawPrice) continue;
            const parsedPrice = Number(rawPrice);
            if (!/^\d+$/.test(rawPrice) || !Number.isInteger(parsedPrice) || parsedPrice < 1 || parsedPrice > 10000000) {
                throw validationError(
                    'Цена варианта должна быть целым числом от 1 до 10 000 000 ₽',
                    row,
                    priceInput
                );
            }
        }
        const previouslySellable = new Set(
            (editorState.originalVariants || [])
                .filter(row => Math.max(0, Number(row.stock) || 0) > 0 && row.color)
                .map(row => String(row.color).trim().toLowerCase())
                .filter(Boolean)
        );
        const currentlySellable = new Set(
            rows
                .filter(row => Math.max(0, Number(row.stock) || 0) > 0 && row.color)
                .map(row => String(row.color).trim().toLowerCase())
                .filter(Boolean)
        );
        for (const color of colors) {
            const folded = color.toLowerCase();
            if (!currentlySellable.has(folded) || previouslySellable.has(folded)) continue;
            if (!ensureColorPhotoScope(color).length) {
                editorState.activeMediaScope = color;
                renderMedia();
                throw validationError(
                    `Добавьте фото для цвета «${color}»: он есть в наличии`,
                    editorFields.mediaSection,
                    editorFields.photoButton
                );
            }
        }
    }

    async function uploadPendingMedia(colors) {
    const newlyUploaded = [];
    for (const item of currentPhotoItems(colors)) {
        const needsReplacement = Boolean(item.replaceOriginalUrl && item.url === item.replaceOriginalUrl);
        if (!item.url || needsReplacement) {
            await ensurePhotoUploaded(item);
            newlyUploaded.push(item.url);
        }
    }
    return { newlyUploaded, videoUrl: editorState.videoUrl || null };
}

    async function saveProduct() {
    if (!editorState || saveButton.disabled) return;
    try { validateForm(); }
    catch (error) { showValidationError(error); return; }

    const sizes = optionList(editorFields.sizes.value);
    const colors = optionList(editorFields.colors.value);
    const prunedColors = removedMappedColors(colors);
    if (prunedColors.length && !(await requestColorMediaPruneConfirmation(prunedColors))) return;

    clearSectionNotice(editorFields.inventorySection);
    saveButton.disabled = true;
    if (deleteButton) deleteButton.disabled = true;
    const oldText = saveButton.textContent;
    saveButton.textContent = 'Сохраняем…';
    editorTone('Подготавливаем медиа и остатки…', '');
    let uploaded = [];
    try {
        const media = await uploadPendingMedia(colors);
        uploaded = media.newlyUploaded;
        const variants = currentVariantRows();
        const inventory = legacyInventory(variants, sizes);
        const photos = editorState.photos.map(item => item.url).filter(Boolean);
        const colorMedia = serializedColorMedia(colors);
        const coverItem = coverPhotoItem(colors);
        const coverUrl = safeImage(coverItem && coverItem.url);
        const previous = Number(editorFields.previousPrice.value);
        const payload = {
            name: clean(editorFields.name.value, 200),
            brand: clean(editorFields.brand.value, 120) || null,
            price: Math.round(Number(editorFields.price.value)),
            previous_price: Number.isFinite(previous) && previous > Number(editorFields.price.value) ? previous : null,
            category: editorFields.category.value,
            subcategory: clean(editorFields.subcategory.value, 50) || null,
            description: clean(editorFields.description.value, 2000) || null,
            sizes: sizes.length ? sizes.join(',') : null,
            colors: colors.length ? colors.join(',') : null,
            variants,
            stock: inventory.stock,
            size_stock: inventory.size_stock,
            specs: specsObject(),
            extra_fields: extraObject(),
            is_halal: editorFields.halal.checked,
            photo: coverUrl || null,
            photos,
            color_media: colorMedia,
            video_url: media.videoUrl
        };
        if (editorState.product) payload.id = editorState.product.id;
        const endpoint = editorState.product ? '/update-product' : '/add-product';
        await post(endpoint, payload, 30000);

        const retained = new Set(photos);
        Object.values(colorMedia).forEach(urls => urls.forEach(url => retained.add(url)));
        if (media.videoUrl) retained.add(media.videoUrl);
        const removed = editorState.originalMedia.filter(url => url && !retained.has(url));
        for (const url of removed) await deleteMedia(url);

        editorTone('Товар сохранён.', 'success');
        haptic('success');
        await closeEditor({ keepUploaded: true });
        await refresh();
    } catch (error) {
        for (const url of uploaded) await deleteMedia(url);
        allPhotoItems().forEach(item => {
            if (uploaded.includes(item.url)) {
                item.url = item.replaceOriginalUrl || '';
                item.uploadedThisSession = false;
            }
        });
        if (error.code === 'ACTIVE_VARIANT_RESERVATION') {
            editorTone('', '');
            sectionTone(
                editorFields.inventorySection,
                'Этот размер или цвет используется в активном заказе. Завершите или отмените заказ и повторите изменение.',
                'warning'
            );
            editorFields.inventorySection.scrollIntoView({ behavior: 'smooth', block: 'center' });
        } else {
            editorTone(error.message || 'Не удалось сохранить товар', 'error');
        }
        haptic('error');
    } finally {
        saveButton.disabled = false;
        if (deleteButton) deleteButton.disabled = false;
        saveButton.textContent = oldText;
    }
}

function closeColorMediaPruneConfirmation(result) {
    if (!colorMediaPruneOverlay) return;
    colorMediaPruneOverlay.classList.remove('is-open');
    const resolve = colorMediaPruneResolve;
    colorMediaPruneResolve = null;
    window.setTimeout(() => {
        if (colorMediaPruneOverlay && !colorMediaPruneOverlay.classList.contains('is-open')) colorMediaPruneOverlay.hidden = true;
    }, 180);
    if (resolve) resolve(Boolean(result));
}

function ensureColorMediaPruneConfirmation() {
    if (colorMediaPruneOverlay && colorMediaPruneOverlay.isConnected) return colorMediaPruneOverlay;
    const overlay = node('div', 'swp-color-media-prune-overlay');
    overlay.hidden = true;
    const sheet = node('section', 'swp-color-media-prune-sheet');
    sheet.setAttribute('role', 'alertdialog');
    sheet.setAttribute('aria-modal', 'true');
    sheet.appendChild(node('h3', '', 'Удалить фото цвета?'));
    const message = node('p', '');
    message.dataset.swpColorMediaPruneMessage = '1';
    sheet.appendChild(message);
    const actions = node('div', 'swp-color-media-prune-actions');
    const cancel = node('button', 'swp-color-media-prune-cancel', 'Отмена');
    const confirm = node('button', 'swp-color-media-prune-submit', 'Продолжить');
    cancel.type = confirm.type = 'button';
    cancel.addEventListener('click', () => closeColorMediaPruneConfirmation(false));
    confirm.addEventListener('click', () => closeColorMediaPruneConfirmation(true));
    actions.append(cancel, confirm);
    sheet.appendChild(actions);
    overlay.appendChild(sheet);
    overlay.addEventListener('click', event => {
        if (event.target === overlay) closeColorMediaPruneConfirmation(false);
    });
    document.body.appendChild(overlay);
    colorMediaPruneOverlay = overlay;
    return overlay;
}

function requestColorMediaPruneConfirmation(colors) {
    const overlay = ensureColorMediaPruneConfirmation();
    const message = overlay.querySelector('[data-swp-color-media-prune-message]');
    if (message) {
        const labels = colors.map(color => `«${color}»`).join(', ');
        message.textContent = `У ${labels} есть отдельные фото. После сохранения они будут удалены из карточки товара.`;
    }
    overlay.hidden = false;
    window.requestAnimationFrame(() => overlay.classList.add('is-open'));
    haptic();
    return new Promise(resolve => { colorMediaPruneResolve = resolve; });
}

    function closeDeleteConfirmation(result) {
        if (!deleteConfirmOverlay) return;
        deleteConfirmOverlay.classList.remove('is-open');
        const resolve = deleteConfirmResolve;
        deleteConfirmResolve = null;
        window.setTimeout(() => { if (deleteConfirmOverlay && !deleteConfirmOverlay.classList.contains('is-open')) deleteConfirmOverlay.hidden = true; }, 180);
        if (resolve) resolve(Boolean(result));
    }

    function ensureDeleteConfirmation() {
        if (deleteConfirmOverlay && deleteConfirmOverlay.isConnected) return deleteConfirmOverlay;
        const overlay = node('div', 'swp-delete-confirm-overlay'); overlay.hidden = true;
        const sheet = node('section', 'swp-delete-confirm-sheet'); sheet.setAttribute('role', 'alertdialog'); sheet.setAttribute('aria-modal', 'true');
        sheet.appendChild(node('h3', '', 'Удалить товар?'));
        const message = node('p', ''); message.dataset.swpDeleteConfirmMessage = '1'; sheet.appendChild(message);
        const actions = node('div', 'swp-delete-confirm-actions');
        const cancel = node('button', 'swp-delete-confirm-cancel', 'Отмена');
        const confirm = node('button', 'swp-delete-confirm-submit', 'Удалить товар');
        cancel.type = confirm.type = 'button';
        cancel.addEventListener('click', () => closeDeleteConfirmation(false));
        confirm.addEventListener('click', () => closeDeleteConfirmation(true));
        actions.append(cancel, confirm); sheet.appendChild(actions); overlay.appendChild(sheet);
        overlay.addEventListener('click', event => { if (event.target === overlay) closeDeleteConfirmation(false); });
        document.body.appendChild(overlay); deleteConfirmOverlay = overlay; return overlay;
    }

    function requestDeleteConfirmation(name) {
        const overlay = ensureDeleteConfirmation();
        const message = overlay.querySelector('[data-swp-delete-confirm-message]');
        if (message) message.textContent = `«${name}» исчезнет из магазина. Это действие нельзя отменить.`;
        overlay.hidden = false;
        window.requestAnimationFrame(() => overlay.classList.add('is-open'));
        haptic();
        return new Promise(resolve => { deleteConfirmResolve = resolve; });
    }

    async function deleteProduct() {
        if (!editorState || !editorState.product || deleteButton.disabled) return;
        const name = clean(editorState.product.name, 100) || 'этот товар';
        if (!(await requestDeleteConfirmation(name))) return;
        deleteButton.disabled = true;
        saveButton.disabled = true;
        editorTone('Удаляем товар…', '');
        try {
            await post('/delete-product', { id: editorState.product.id }, 30000);
            haptic('success');
            await closeEditor({ keepUploaded: true });
            await refresh();
            toast('Товар удалён');
        } catch (error) {
            editorTone(error.message || 'Не удалось удалить товар', 'error');
            haptic('error');
        } finally {
            deleteButton.disabled = false;
            saveButton.disabled = false;
        }
    }

    function buildEditor() {
        if (editor) return;
        editor = node('div', 'swp-editor-overlay');
        editor.hidden = true;
        editor.setAttribute('aria-hidden', 'true');
        const sheet = node('section', 'swp-editor-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.addEventListener('click', event => event.stopPropagation());
        const clearEditorFeedback = event => {
            clearValidation();
            const targetSection = event.target?.closest?.('.swp-section');
            if (targetSection) clearSectionNotice(targetSection);
        };
        sheet.addEventListener('input', clearEditorFeedback);
        sheet.addEventListener('change', clearEditorFeedback);
        sheet.appendChild(node('div', 'swp-editor-handle'));
        const header = node('header', 'swp-editor-header');
        const headerCopy = node('div');
        headerCopy.appendChild(node('span', '', 'Товар'));
        const title = node('h2', '', 'Добавить товар');
        title.dataset.swpEditorTitle = '1';
        headerCopy.appendChild(title);
        const close = node('button', 'swp-editor-close', '×');
        close.type = 'button';
        close.setAttribute('aria-label', 'Закрыть');
        close.addEventListener('click', requestCloseEditor);
        header.append(headerCopy, close);
        sheet.appendChild(header);

        const scroll = node('div', 'swp-editor-scroll');
        editorStatus = node('div', 'swp-editor-status');
        scroll.appendChild(editorStatus);

        const main = section('Основное');
        const mainGrid = node('div', 'swp-grid');
        const name = textInput('text', '', 'Название товара');
        name.maxLength = 200;
        const brand = textInput('text', '', 'Бренд');
        brand.maxLength = 120;
        const price = textInput('number', '', '2490');
        price.min = '1'; price.max = '10000000';
        const previousPrice = textInput('number', '', '3990');
        previousPrice.min = '1'; previousPrice.max = '10000000';
        const category = selectInput([['', 'Загрузка категорий…']], '');
        const subcategory = selectInput([['','— Не выбрано —']], '');
        const audience = selectInput(AUDIENCE_OPTIONS, '');
        mainGrid.append(
            createField('Название *', name),
            createField('Бренд', brand),
            createField('Цена, ₽ *', price),
            createField('Старая цена', previousPrice),
            createField('Категория *', category),
            createField('Подкатегория', subcategory),
            createField('Для кого', audience)
        );
        const extraHost = node('div', 'swp-grid');
        extraHost.style.marginTop = '11px';
        main.append(mainGrid, extraHost);
        scroll.appendChild(main);

        const media = section('Фото');
        media.appendChild(node('p', 'swp-image-quality-intro', 'Лучше всего смотрятся вертикальные фото, где товар виден целиком. Оставляйте немного свободного места вокруг товара.'));
        const guideButton = node('button', 'swp-photo-guide-link', 'Как сфотографировать товар');
        guideButton.type = 'button';
        guideButton.addEventListener('click', openPhotoGuide);
        media.appendChild(guideButton);
        const mediaScopeHost = node('div', 'swp-media-scopes');
        mediaScopeHost.setAttribute('role', 'group');
        mediaScopeHost.setAttribute('aria-label', 'Фото по цветам');
        media.appendChild(mediaScopeHost);
        const coverPreview = node('div', 'swp-cover-preview');
        coverPreview.hidden = true;
        media.appendChild(coverPreview);
        const mediaHost = node('div', 'swp-media-list');
        const photoInput = node('input');
        photoInput.type = 'file';
        photoInput.accept = 'image/*';
        photoInput.multiple = true;
        photoInput.hidden = true;
        photoInput.addEventListener('change', () => {
            addPhotoFiles(photoInput.files);
            photoInput.value = '';
        });
        const photoButton = node('button', 'swp-upload-button', 'Добавить фото');
        photoButton.type = 'button';
        photoButton.addEventListener('click', () => photoInput.click());
        const aiButton = node('button', 'swp-ai-button', 'Сгенерировать описание по фото · Pro');
        aiButton.type = 'button';
        aiButton.addEventListener('click', aiDescription);
        media.append(
            mediaHost,
            photoInput,
            photoButton,
            aiButton,
            node('small', 'swp-media-hint', 'DZ готовит новые фото в JPEG 900×1200. До 5 фото в каждой вкладке. «Общие» необязательны; обложку можно выбрать из любой вкладки.')
        );
        scroll.appendChild(media);

        const descriptionSection = section('Описание');
        const description = node('textarea', 'swp-textarea');
        description.rows = 5;
        description.maxLength = 2000;
        description.placeholder = 'Расскажите о товаре';
        descriptionSection.appendChild(description);
        scroll.appendChild(descriptionSection);

        const inventory = section('Размеры, цвета и остатки');
        const inventoryGrid = node('div', 'swp-grid');
        const sizes = textInput('text', '', 'S,M,L или 36,37,38');
        const colors = textInput('text', '', 'Белый,Чёрный');
        inventoryGrid.append(createField('Размеры через запятую', sizes), createField('Цвета через запятую', colors));
        const rebuild = node('button', 'swp-secondary-button', 'Перестроить варианты по размерам/цветам');
        rebuild.type = 'button';
        rebuild.addEventListener('click', () => renderVariants(true));
        const variantSummary = node('div', 'swp-variant-summary');
        const priceHint = node(
            'div',
            'swp-variant-price-hint',
            'Цена варианта необязательна. Оставьте пустой — будет использована базовая цена товара.'
        );
        const variantHost = node('div', 'swp-variant-grid');
        inventory.append(inventoryGrid, rebuild, variantSummary, priceHint, variantHost);
        scroll.appendChild(inventory);

        const details = section('Характеристики');
        const specs = node('textarea', 'swp-textarea');
        specs.rows = 5;
        specs.placeholder = 'Материал: Хлопок\nСтрана: Россия\nСезон: Лето';
        details.appendChild(specs);
        scroll.appendChild(details);

        const publication = section('Публикация');
        function switchRow(titleText, subText) {
            const row = node('label', 'swp-switch-row');
            const copy = node('div');
            copy.appendChild(node('strong', '', titleText));
            copy.appendChild(node('small', '', subText));
            const checkbox = node('input');
            checkbox.type = 'checkbox';
            row.append(copy, checkbox);
            publication.appendChild(row);
            return { row, checkbox };
        }
        const publishedSwitch = switchRow('Показывать в каталоге', 'Можно временно скрыть без удаления товара.');
        const halalSwitch = switchRow('Халяль', 'Для косметики и парфюмерии.');
        scroll.appendChild(publication);

        const dangerZone = section('Удаление товара');
        dangerZone.classList.add('swp-danger-zone');
        dangerZone.appendChild(node('p', 'swp-danger-copy', 'Товар исчезнет из магазина. Это действие нельзя отменить.'));
        deleteButton = node('button', 'swp-delete-button', 'Удалить товар');
        deleteButton.type = 'button';
        deleteButton.addEventListener('click', deleteProduct);
        dangerZone.appendChild(deleteButton);
        scroll.appendChild(dangerZone);

        sheet.appendChild(scroll);
        const footer = node('footer', 'swp-editor-footer');
        saveButton = node('button', 'swp-save-button', 'Сохранить');
        saveButton.type = 'button';
        saveButton.addEventListener('click', saveProduct);
        footer.appendChild(saveButton);
        sheet.appendChild(footer);
        editor.appendChild(sheet);
        editor.addEventListener('click', requestCloseEditor);
        document.body.appendChild(editor);

        editorFields = {
            title, name, brand, price, previousPrice, category, subcategory, audience,
            extraHost, mediaHost, mediaScopeHost, coverPreview, photoInput, photoButton, aiButton,
            mediaSection: media,
            description, sizes, colors, rebuild, variantSummary, variantHost, specs,
            inventorySection: inventory, dangerZone,
            published: publishedSwitch.checkbox, halal: halalSwitch.checkbox, halalRow: halalSwitch.row
        };
        name.addEventListener('input', renderCoverPreview);
        price.addEventListener('input', renderCoverPreview);
        category.addEventListener('change', () => {
            editorState.extra = {};
            editorFields.subcategory.value = '';
            renderSubcategories();
            renderExtraFields();
            renderVariants(true);
        });
        sizes.addEventListener('change', () => renderVariants(true));
        colors.addEventListener('change', () => { renderVariants(true); renderMedia(); });
    }

    function normalizeProductMedia(product) {
        const urls = [];
        const seen = new Set();
        const source = Array.isArray(product && product.photos) ? product.photos : [];
        source.forEach(value => {
            const url = safeImage(value);
            if (url && !seen.has(url) && urls.length < MAX_PHOTOS) {
                seen.add(url);
                urls.push(url);
            }
        });
        return urls;
    }


function existingPhotoItem(url, key) {
    return {
        key,
        url,
        file: null,
        preview: '',
        preparedPreview: '',
        preparedBlob: null,
        analysis: null,
        cropState: null,
        autoCropState: null,
        cropAdjusted: false,
        preparing: false,
        preparePromise: null,
        prepareError: '',
        existingEditSource: '',
        replaceOriginalUrl: '',
        uploadedThisSession: false
    };
}

function normalizeProductColorMedia(product, colors) {
    const source = product && product.color_media && typeof product.color_media === 'object' && !Array.isArray(product.color_media)
        ? product.color_media
        : {};
    const folded = new Map();
    Object.entries(source).forEach(([key, values]) => {
        const normalizedKey = String(key || '').trim().toLowerCase();
        if (normalizedKey && !folded.has(normalizedKey) && Array.isArray(values)) folded.set(normalizedKey, values);
    });
    const result = {};
    (colors || []).forEach(color => {
        const seen = new Set();
        const urls = [];
        (folded.get(color.toLowerCase()) || []).forEach(value => {
            const url = safeImage(value);
            if (url && !seen.has(url) && urls.length < MAX_PHOTOS) {
                seen.add(url);
                urls.push(url);
            }
        });
        result[color] = urls;
    });
    return result;
}

    function specsText(specs) {
        if (!specs || typeof specs !== 'object') return '';
        return Object.entries(specs).map(([key, value]) => clean(key, 80) + ': ' + clean(value, 300)).join('\n');
    }

    function openEditor(product) {
    buildEditor();
    const productId = product && product.id != null ? String(product.id) : '';
    const originalVariants = productId
        ? (variantsByProduct.get(productId) || []).map(row => ({ ...row }))
        : [];
    const originalSizes = optionList(product && product.sizes);
    const originalColors = optionList(product && product.colors);
    const mediaUrls = normalizeProductMedia(product || {});
    const originalColorMedia = normalizeProductColorMedia(product || {}, originalColors);
    const generalPhotos = mediaUrls.map((url, index) => existingPhotoItem(url, 'url-' + index));
    const colorPhotos = {};
    originalColors.forEach((color, colorIndex) => {
        colorPhotos[color] = (originalColorMedia[color] || []).map((url, index) => existingPhotoItem(url, `color-${colorIndex}-${index}`));
    });
    const colorItems = Object.values(colorPhotos).flat();
    const requestedCoverUrl = safeImage(product && product.photo);
    let coverItem = [...generalPhotos, ...colorItems].find(item => safeImage(item.url) === requestedCoverUrl) || null;
    if (!coverItem && requestedCoverUrl && generalPhotos.length < MAX_PHOTOS) {
        coverItem = existingPhotoItem(requestedCoverUrl, 'legacy-cover');
        generalPhotos.unshift(coverItem);
    }
    if (!coverItem) coverItem = generalPhotos[0] || colorItems[0] || null;
    const colorMediaUrls = Object.values(originalColorMedia).flat();
    const generalMediaUrls = generalPhotos.map(item => item.url).filter(Boolean);
    const videoUrl = product && product.video_url ? String(product.video_url) : null;
    const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
        ? { ...product.extra_fields }
        : {};
    editorState = {
        product: product || null,
        originalVariants,
        originalSizes,
        originalColors,
        originalColorMedia,
        extra,
        photos: generalPhotos,
        colorPhotos,
        coverKey: coverItem ? coverItem.key : '',
        coverNeedsExplicitSelection: false,
        activeMediaScope: '',
        originalMedia: Array.from(new Set([...generalMediaUrls, ...colorMediaUrls, ...(videoUrl ? [videoUrl] : [])])),
        videoUrl
    };
    editorFields.title.textContent = product ? 'Редактировать товар' : 'Добавить товар';
    editorFields.name.value = product ? clean(product.name, 200) : '';
    editorFields.brand.value = product ? clean(product.brand, 120) : '';
    editorFields.price.value = product && product.price != null ? product.price : '';
    editorFields.previousPrice.value = product && product.previous_price != null ? product.previous_price : '';
    const requestedCategory = product && product.category ? String(product.category) : '';
    const requestedSubcategory = product && product.subcategory ? String(product.subcategory) : '';
    editorFields.category.replaceChildren();
    const pendingCategoryOption = node(
        'option',
        '',
        requestedCategory || 'Загрузка категорий…'
    );
    pendingCategoryOption.value = requestedCategory;
    editorFields.category.appendChild(pendingCategoryOption);
    editorFields.category.value = requestedCategory;
    editorFields.category.dataset.dzPendingCategory = requestedCategory;
    editorFields.subcategory.dataset.dzPendingSubcategory = requestedSubcategory;
    renderSubcategories();
    editorFields.audience.value = clean(extra.audience, 30);
    renderExtraFields();
    editorFields.description.value = product ? clean(product.description, 2000) : '';
    editorFields.sizes.value = originalSizes.join(',');
    editorFields.colors.value = originalColors.join(',');
    editorFields.specs.value = specsText(product && product.specs);
    editorFields.published.checked = !(extra.is_published === false);
    editorFields.halal.checked = Boolean(product && product.is_halal);
    renderMedia();
    renderVariants(false);
    deleteButton.hidden = !product;
    editorFields.dangerZone.hidden = !product;
    editorTone('', '');
    editorState.baseline = '';
    editor.hidden = false;
    editor.setAttribute('aria-hidden', 'false');
    requestAnimationFrame(() => editor.classList.add('is-open'));
    document.dispatchEvent(new CustomEvent('nevo:seller-product-editor-open'));
    window.setTimeout(() => {
        const bridge = taxonomyBridge();
        if (bridge && typeof bridge.sync === 'function') bridge.sync();
        renderSubcategories();
        renderExtraFields();
        if (editorState) editorState.baseline = editorFingerprint();
    }, 0);
    haptic();
}

    async function cleanupUnsavedUploads() {
    if (!editorState) return;
    const urls = new Set();
    allPhotoItems().forEach(item => {
        if (item.uploadedThisSession && item.url && item.url !== item.replaceOriginalUrl) urls.add(item.url);
        releaseLocalPhotoUrls(item);
    });
    for (const url of urls) await deleteMedia(url);
}

async function closeEditor(options) {
    if (!editor || editor.hidden) return;
    const keepUploaded = Boolean(options && options.keepUploaded);
    hideDiscardOverlay();
    closePhotoGuide();
    closeCropEditor();
    clearValidation();
    editor.classList.remove('is-open');
    editor.setAttribute('aria-hidden', 'true');
    if (!keepUploaded) await cleanupUnsavedUploads();
    else if (editorState) allPhotoItems().forEach(releaseLocalPhotoUrls);
    setTimeout(() => { editor.hidden = true; }, 210);
    editorState = null;
}

    function install() {
        if (installed) return true;
        if (!window.NEVO_SELLER_WORKSPACE) return false;
        const root = document.getElementById('sellerWorkspacePage');
        panel = root && root.querySelector('[data-seller-workspace-panel="products"]');
        if (!root || !panel || typeof window.openSellerLink !== 'function') return false;
        installed = true;
        addStylesheet();

        root.addEventListener('click', event => {
            const tab = event.target.closest && event.target.closest('[data-seller-workspace-tab="products"]');
            if (!tab) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            openProducts();
        }, true);

        previousOpenSellerLink = window.openSellerLink;
        window.openSellerLink = function (type) {
            if (type === 'products') {
                openProducts();
                return;
            }
            if (type === 'add') {
                openProducts();
                openEditor(null);
                return;
            }
            return previousOpenSellerLink.apply(this, arguments);
        };

        window.NEVO_SELLER_PRODUCTS = Object.freeze({
            build: BUILD,
            open: openProducts,
            refresh,
            add: () => { openProducts(); openEditor(null); }
        });
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 160) setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[seller-products] Seller Workspace foundation was not ready');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    } else boot(0);
})();
