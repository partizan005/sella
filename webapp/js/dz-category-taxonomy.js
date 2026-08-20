/* DZ P2.17A — category taxonomy runtime.
 * Buyer consumes trusted presentation metadata with a frozen five-code fallback.
 * Superadmin edits only route-compatible metadata through trusted backend APIs.
 */
(function () {
    'use strict';

    const BUILD = 'P2.17A.0';
    const PUBLIC_ENDPOINT = '/public/categories';
    const SUPABASE_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';
    const FROZEN = Object.freeze([
        { code: 'clothes', title: 'Одежда', summary: 'Мужская · Женская · Верхняя', image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2', position: 10, is_featured: false },
        { code: 'shoes', title: 'Обувь', summary: 'Кроссовки · Ботинки · Сандалии', image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2', position: 20, is_featured: false },
        { code: 'beauty', title: 'Косметика', summary: 'Уход · Макияж · Для волос', image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2', position: 30, is_featured: false },
        { code: 'accessories', title: 'Аксессуары', summary: 'Сумки · Часы · Украшения', image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2', position: 40, is_featured: false },
        { code: 'perfume', title: 'Парфюм', summary: 'Женские · Мужские · Унисекс', image_url: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2', position: 50, is_featured: false }
    ]);
    const ROUTE_CODES = new Set(FROZEN.map(function (item) { return item.code; }));
    const pathname = String(window.location && window.location.pathname || '').toLowerCase();
    const isMarketplace = pathname === '/' || pathname.endsWith('/index.html');
    const isSuperadmin = pathname.endsWith('/superadmin.html');
    let buyerCategories = FROZEN.slice();
    let schemaReady = false;

    function clean(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 200);
    }

    function safeImage(value) {
        try {
            const url = new URL(String(value || ''));
            if (url.protocol !== 'https:' || url.hostname !== SUPABASE_HOST) return '';
            return url.href;
        } catch (_) {
            return '';
        }
    }

    function normalizePublic(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const code = clean(raw.code, 40).toLowerCase();
        const title = clean(raw.title, 80);
        const image = safeImage(raw.image_url);
        const position = Number(raw.position);
        if (!ROUTE_CODES.has(code) || !title || !image || !Number.isFinite(position)) return null;
        return {
            code,
            title,
            summary: clean(raw.summary, 180),
            image_url: image,
            position: Math.max(0, Math.min(10000, Math.round(position))),
            is_featured: raw.is_featured === true
        };
    }

    function byPosition(rows) {
        return rows.slice().sort(function (a, b) {
            return Number(a.position || 0) - Number(b.position || 0) || a.code.localeCompare(b.code);
        });
    }

    function productCounts() {
        const counts = Object.create(null);
        FROZEN.forEach(function (item) { counts[item.code] = 0; });
        const catalog = Array.isArray(window._catalog) ? window._catalog : [];
        catalog.forEach(function (product) {
            const code = clean(product && product.category, 40).toLowerCase();
            if (Object.prototype.hasOwnProperty.call(counts, code)) counts[code] += 1;
        });
        return counts;
    }

    function mutateLegacyConfig(rows) {
        try {
            if (typeof HOME_CATEGORY_CONFIG === 'undefined' || !HOME_CATEGORY_CONFIG) return;
            rows.forEach(function (row) {
                const config = HOME_CATEGORY_CONFIG[row.code];
                if (!config) return;
                config.label = row.title;
                config.summary = row.summary;
                config.image = row.image_url;
            });
        } catch (_) {}
    }

    function categoryFromNode(node) {
        if (!node) return '';
        const direct = clean(node.dataset && node.dataset.category, 40).toLowerCase();
        if (ROUTE_CODES.has(direct)) return direct;
        const source = String(node.getAttribute && node.getAttribute('onclick') || '');
        const match = source.match(/(?:openCategory|navigateToCategory)\(['\"]([a-z0-9_-]+)['\"]\)/i);
        return match && ROUTE_CODES.has(String(match[1]).toLowerCase()) ? String(match[1]).toLowerCase() : '';
    }

    function refreshCatalogRows(rows, counts) {
        const list = document.querySelector('#catalogHubPage .dz-catalog-category-list');
        if (!list) return;
        const wanted = new Map(rows.map(function (item) { return [item.code, item]; }));
        const existing = new Map();
        list.querySelectorAll('.dz-catalog-category-row[data-category]').forEach(function (row) {
            existing.set(clean(row.dataset.category, 40).toLowerCase(), row);
        });
        rows.forEach(function (meta) {
            const row = existing.get(meta.code);
            if (!row) return;
            const title = row.querySelector('.dz-catalog-category-copy strong');
            const summary = row.querySelector('.dz-catalog-category-copy small');
            const image = row.querySelector('.dz-catalog-category-media img');
            if (title) title.textContent = meta.title;
            if (summary) summary.textContent = meta.summary;
            if (image) image.src = meta.image_url;
            const visible = Number(counts[meta.code] || 0) > 0;
            row.hidden = !visible;
            row.style.display = visible ? '' : 'none';
            list.appendChild(row);
        });
        existing.forEach(function (row, code) {
            if (!wanted.has(code)) {
                row.hidden = true;
                row.style.display = 'none';
            }
        });
    }

    function refreshCategoryPages(rows) {
        const pageIds = {
            clothes: 'clothesPage',
            shoes: 'shoesPage',
            beauty: 'beautyPage',
            accessories: 'accessoriesPage',
            perfume: 'perfumePage'
        };
        const byCode = new Map(rows.map(function (item) { return [item.code, item]; }));
        FROZEN.forEach(function (fallback) {
            const page = document.getElementById(pageIds[fallback.code]);
            if (!page) return;
            const meta = byCode.get(fallback.code);
            page.dataset.dzTaxonomyVisible = meta ? 'true' : 'false';
            if (!meta) return;
            const title = page.querySelector('.dz-category-head h1, .native-catalog-header h1');
            const summary = page.querySelector('.dz-category-head p, .native-catalog-header p');
            const image = page.querySelector('.dz-category-head-media img, .native-catalog-header img');
            if (title) title.textContent = meta.title;
            if (summary) summary.textContent = meta.summary;
            if (image) image.src = meta.image_url;
        });
    }

    function refreshHomeRows(rows, counts) {
        const active = new Map(rows.map(function (item) { return [item.code, item]; }));
        const candidates = Array.from(document.querySelectorAll('.home-category-item[data-category]'));
        candidates.forEach(function (node) {
            const code = categoryFromNode(node);
            if (!code) return;
            const meta = active.get(code);
            const visible = Boolean(meta) && Number(counts[code] || 0) > 0;
            node.dataset.dzTaxonomyVisible = meta ? 'true' : 'false';
            node.hidden = !visible;
            node.style.display = visible ? '' : 'none';
            if (!meta) return;
            const title = node.querySelector('.home-category-title, .home-category-name, strong');
            const summary = node.querySelector('.home-category-summary');
            const image = node.querySelector('img');
            if (title) title.textContent = meta.title;
            if (summary) summary.textContent = meta.summary;
            if (image) image.src = meta.image_url;
        });
        if (candidates.length) {
            const parent = candidates[0].parentElement;
            if (parent && candidates.every(function (node) { return node.parentElement === parent; })) {
                rows.forEach(function (meta) {
                    const node = candidates.find(function (candidate) { return categoryFromNode(candidate) === meta.code; });
                    if (node) parent.appendChild(node);
                });
            }
        }
    }

    function refreshAllCategoriesSheet(rows, counts) {
        const root = document.getElementById('allCategoriesList');
        if (!root) return;
        const meta = new Map(rows.map(function (item) { return [item.code, item]; }));
        const nodes = Array.from(root.querySelectorAll('button'));
        nodes.forEach(function (node) {
            const code = categoryFromNode(node);
            if (!code) return;
            const item = meta.get(code);
            const visible = Boolean(item) && Number(counts[code] || 0) > 0;
            node.hidden = !visible;
            node.style.display = visible ? '' : 'none';
            if (!item) return;
            const title = node.querySelector('strong, .all-category-title, .all-category-name');
            const image = node.querySelector('img');
            if (title) title.textContent = item.title;
            if (image) image.src = item.image_url;
        });
        rows.forEach(function (item) {
            const node = nodes.find(function (candidate) { return categoryFromNode(candidate) === item.code; });
            if (node) root.appendChild(node);
        });
    }

    function refreshBuyer() {
        if (!isMarketplace) return;
        const rows = byPosition(buyerCategories);
        const counts = productCounts();
        mutateLegacyConfig(rows);
        refreshHomeRows(rows, counts);
        refreshCatalogRows(rows, counts);
        refreshCategoryPages(rows);
        refreshAllCategoriesSheet(rows, counts);
        document.documentElement.dataset.dzCategoryTaxonomy = schemaReady ? BUILD : 'fallback';
    }

    function wrapBuyerEntries() {
        ['openCatalog', 'openAllCategoriesSheet'].forEach(function (name) {
            const original = window[name];
            if (typeof original !== 'function' || original.__dzP217aWrapped) return;
            const wrapped = function () {
                const result = original.apply(this, arguments);
                Promise.resolve().then(refreshBuyer);
                return result;
            };
            wrapped.__dzP217aWrapped = true;
            wrapped.__dzP217aOriginal = original;
            window[name] = wrapped;
        });
    }

    async function loadBuyerTaxonomy() {
        if (!isMarketplace) return;
        try {
            if (window.NEVO_MARKETPLACE_BOOT && typeof window.NEVO_MARKETPLACE_BOOT.then === 'function') {
                await window.NEVO_MARKETPLACE_BOOT;
            }
        } catch (_) {}
        if (typeof window.apiJson === 'function') {
            try {
                const result = await window.apiJson(PUBLIC_ENDPOINT, { method: 'GET', timeoutMs: 5000 });
                const data = result && result.data ? result.data : {};
                if (result && result.ok && data.ok !== false && data.schema_ready === true) {
                    const normalized = (Array.isArray(data.categories) ? data.categories : [])
                        .map(normalizePublic)
                        .filter(Boolean);
                    const seen = new Set();
                    buyerCategories = byPosition(normalized.filter(function (item) {
                        if (seen.has(item.code)) return false;
                        seen.add(item.code);
                        return true;
                    }));
                    schemaReady = true;
                }
            } catch (error) {
                console.warn('[dz-category-taxonomy] frozen fallback active', error);
            }
        }
        wrapBuyerEntries();
        refreshBuyer();
        window.DZ_CATEGORY_TAXONOMY = Object.freeze({
            build: BUILD,
            schemaReady: schemaReady,
            categories: Object.freeze(buyerCategories.map(function (item) { return Object.freeze({ ...item }); })),
            refresh: refreshBuyer
        });
    }

    function controlRequest(path, payload) {
        if (typeof window.apiFetch !== 'function') return Promise.reject(new Error('API unavailable'));
        return window.apiFetch(path, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ...(payload || {}), init_data: window.getTelegramInitData ? window.getTelegramInitData() : '' })
        }).then(async function (response) {
            let data = {};
            try { data = await response.json(); } catch (_) {}
            if (!response.ok || data.ok === false) {
                const error = new Error(data.error || ('HTTP ' + response.status));
                error.status = response.status;
                error.code = data.code || '';
                throw error;
            }
            return data;
        });
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function icon(name) {
        const node = document.createElement('i');
        node.setAttribute('data-lucide', name);
        return node;
    }

    function renderIcons() {
        try {
            if (typeof window.renderLucide === 'function') window.renderLucide();
            else if (window.lucide && typeof window.lucide.createIcons === 'function') window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
        } catch (_) {}
    }

    function haptic(kind) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (kind === 'success' || kind === 'error') feedback.notificationOccurred(kind);
            else feedback.selectionChanged();
        } catch (_) {}
    }

    function ensureControlStyle() {
        if (document.querySelector('link[data-dz-category-control-plane-style]')) return;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = './css/dz-category-control-plane.css?v=' + encodeURIComponent(BUILD);
        link.dataset.dzCategoryControlPlaneStyle = BUILD;
        document.head.appendChild(link);
    }

    function installControlPlane() {
        if (!isSuperadmin || window.DZ_CATEGORY_CONTROL_PLANE) return;
        const dock = document.getElementById('superadminControlDock');
        const main = document.getElementById('mainContent');
        if (!dock || !main || typeof window.switchTab !== 'function' || typeof window.refreshCurrentTab !== 'function') return;
        ensureControlStyle();

        const TAB = 'categories-control';
        const originalSwitchTab = window.switchTab;
        const originalRefresh = window.refreshCurrentTab;
        let rows = [];
        let editing = null;
        let pendingFile = null;
        let inFlight = null;

        const nav = el('button', 'superadmin-tab-button');
        nav.type = 'button';
        nav.dataset.tab = TAB;
        nav.append(icon('shapes'), el('span', '', 'Категории'));
        dock.appendChild(nav);

        const panel = el('section', 'superadmin-tab-panel dz-category-control-panel');
        panel.id = 'tab-' + TAB;
        const intro = el('div', 'dz-category-control-intro');
        const introIcon = el('span', 'dz-category-control-intro-icon');
        introIcon.appendChild(icon('layout-grid'));
        const introCopy = el('div', 'dz-category-control-intro-copy');
        introCopy.append(el('strong', '', 'Категории каталога'), el('span', '', 'Название, изображение, порядок и видимость — без deploy. Коды пока защищены маршрутизацией.'));
        intro.append(introIcon, introCopy);
        panel.appendChild(intro);
        const status = el('div', 'dz-category-control-status');
        status.hidden = true;
        status.setAttribute('role', 'status');
        panel.appendChild(status);
        const list = el('div', 'dz-category-control-list');
        panel.appendChild(list);
        main.appendChild(panel);

        const overlay = el('div', 'dz-category-editor-overlay');
        overlay.hidden = true;
        overlay.setAttribute('aria-hidden', 'true');
        const sheet = el('section', 'dz-category-editor-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        const head = el('header', 'dz-category-editor-head');
        const headCopy = el('div');
        headCopy.append(el('span', 'dz-category-editor-eyebrow', 'Категория'), el('h2', '', 'Редактировать'));
        const close = el('button', 'dz-category-editor-close');
        close.type = 'button';
        close.setAttribute('aria-label', 'Закрыть');
        close.appendChild(icon('x'));
        head.append(headCopy, close);
        sheet.appendChild(head);
        const preview = el('div', 'dz-category-editor-preview');
        const previewImage = document.createElement('img');
        previewImage.alt = '';
        preview.appendChild(previewImage);
        sheet.appendChild(preview);
        const uploadLabel = el('label', 'dz-category-upload-button');
        uploadLabel.append(icon('image-up'), el('span', '', 'Заменить изображение'));
        const file = document.createElement('input');
        file.type = 'file';
        file.accept = 'image/jpeg,image/png';
        file.hidden = true;
        uploadLabel.appendChild(file);
        sheet.append(uploadLabel, el('p', 'dz-category-editor-hint', 'JPEG/PNG до 4 МБ · минимум 256×256 · соотношение от 1:2 до 2:1'));
        const fields = el('div', 'dz-category-editor-fields');
        function field(label, input) {
            const wrap = el('label', 'dz-category-field');
            wrap.append(el('span', '', label), input);
            fields.appendChild(wrap);
            return input;
        }
        const codeInput = document.createElement('input');
        codeInput.readOnly = true;
        field('Код', codeInput);
        const titleInput = document.createElement('input');
        titleInput.maxLength = 80;
        field('Название', titleInput);
        const summaryInput = document.createElement('textarea');
        summaryInput.maxLength = 180;
        summaryInput.rows = 2;
        field('Краткое описание', summaryInput);
        const positionInput = document.createElement('input');
        positionInput.type = 'number';
        positionInput.min = '0';
        positionInput.max = '10000';
        positionInput.inputMode = 'numeric';
        field('Порядок', positionInput);
        function switchRow(title, subtitle) {
            const label = el('label', 'dz-category-switch-row');
            const copy = el('span');
            copy.append(el('strong', '', title), el('small', '', subtitle));
            const input = document.createElement('input');
            input.type = 'checkbox';
            label.append(copy, input, el('span', 'dz-category-switch'));
            fields.appendChild(label);
            return input;
        }
        const visibleInput = switchRow('Показывать покупателям', 'Скрытие не меняет товары и заказы');
        const featuredInput = switchRow('Featured', 'Метаданные для будущих акцентных поверхностей');
        sheet.appendChild(fields);
        const actions = el('footer', 'dz-category-editor-actions');
        const cancel = el('button', 'dz-category-secondary-button', 'Отмена');
        cancel.type = 'button';
        const save = el('button', 'dz-category-primary-button', 'Сохранить');
        save.type = 'button';
        actions.append(cancel, save);
        sheet.appendChild(actions);
        overlay.appendChild(sheet);
        document.body.appendChild(overlay);

        function announce(message, kind) {
            status.textContent = String(message || '');
            status.dataset.kind = kind || '';
            status.hidden = !message;
        }

        function renderList() {
            list.replaceChildren();
            if (!rows.length) {
                list.appendChild(el('div', 'dz-category-control-empty', 'Категории пока недоступны. Candidate SQL не применяется в production до снятия Platega hold.'));
                return;
            }
            rows.slice().sort(function (a, b) { return Number(a.position || 0) - Number(b.position || 0); }).forEach(function (row) {
                const card = el('button', 'dz-category-control-card');
                card.type = 'button';
                const imageWrap = el('span', 'dz-category-control-image');
                const image = document.createElement('img');
                image.src = safeImage(row.image_url);
                image.alt = '';
                imageWrap.appendChild(image);
                const copy = el('span', 'dz-category-control-card-copy');
                copy.append(el('strong', '', row.title || row.code), el('span', '', row.summary || 'Без описания'));
                copy.appendChild(el('small', '', row.code + ' · ' + Number(row.product_count || 0) + ' товаров · позиция ' + Number(row.position || 0)));
                const state = el('span', 'dz-category-control-state ' + (row.is_visible ? 'is-visible' : 'is-hidden'), row.is_visible ? 'В каталоге' : 'Скрыта');
                card.append(imageWrap, copy, state, icon('chevron-right'));
                card.addEventListener('click', function () { openEditor(row); });
                list.appendChild(card);
            });
            renderIcons();
        }

        async function load() {
            if (inFlight) return inFlight;
            announce('Загрузка категорий…');
            inFlight = controlRequest('/control/categories/list', {})
                .then(function (data) {
                    rows = Array.isArray(data.categories) ? data.categories : [];
                    renderList();
                    announce('');
                })
                .catch(function (error) {
                    rows = [];
                    renderList();
                    announce(error.code === 'CATEGORY_SCHEMA_NOT_READY' ? 'Схема категорий ещё не применена — production остаётся без изменений.' : error.message, 'error');
                })
                .finally(function () { inFlight = null; });
            return inFlight;
        }

        function openEditor(row) {
            editing = { ...row };
            pendingFile = null;
            codeInput.value = row.code || '';
            titleInput.value = row.title || '';
            summaryInput.value = row.summary || '';
            positionInput.value = Number(row.position || 0);
            visibleInput.checked = row.is_visible === true;
            featuredInput.checked = row.is_featured === true;
            previewImage.src = safeImage(row.image_url);
            overlay.hidden = false;
            overlay.setAttribute('aria-hidden', 'false');
            document.body.classList.add('dz-category-editor-open');
            renderIcons();
            haptic();
        }

        function closeEditor() {
            overlay.hidden = true;
            overlay.setAttribute('aria-hidden', 'true');
            document.body.classList.remove('dz-category-editor-open');
            editing = null;
            pendingFile = null;
            file.value = '';
        }

        async function uploadImage(selected) {
            const form = new FormData();
            form.append('file', selected, selected.name || 'category-image');
            const response = await window.apiFetch('/control/categories/media/upload', {
                method: 'POST',
                headers: { 'X-Telegram-Init-Data': window.getTelegramInitData ? window.getTelegramInitData() : '' },
                body: form
            });
            let data = {};
            try { data = await response.json(); } catch (_) {}
            if (!response.ok || data.ok === false || !data.asset) throw new Error(data.error || 'Не удалось загрузить изображение');
            return data.asset;
        }

        async function saveEditor() {
            if (!editing || save.disabled) return;
            save.disabled = true;
            save.textContent = 'Сохраняем…';
            try {
                let imageUrl = editing.image_url;
                let mediaAssetId = editing.media_asset_id || null;
                if (pendingFile) {
                    const asset = await uploadImage(pendingFile);
                    imageUrl = asset.public_url;
                    mediaAssetId = asset.id;
                }
                const data = await controlRequest('/control/categories/save', {
                    code: editing.code,
                    expected_version: Number(editing.version || 1),
                    title: titleInput.value,
                    summary: summaryInput.value,
                    image_url: imageUrl,
                    media_asset_id: mediaAssetId,
                    position: Number(positionInput.value || 0),
                    is_visible: visibleInput.checked,
                    is_featured: featuredInput.checked
                });
                const updated = data.category;
                const index = rows.findIndex(function (row) { return row.code === editing.code; });
                if (index >= 0 && updated) rows[index] = updated;
                closeEditor();
                renderList();
                announce('Категория сохранена. Изменение не требует deploy.', 'success');
                haptic('success');
            } catch (error) {
                announce(error.code === 'VERSION_CONFLICT' ? 'Категория уже изменена на другом устройстве. Обновите список.' : error.message, 'error');
                haptic('error');
            } finally {
                save.disabled = false;
                save.textContent = 'Сохранить';
            }
        }

        file.addEventListener('change', function () {
            pendingFile = file.files && file.files[0] ? file.files[0] : null;
            if (!pendingFile) return;
            const url = URL.createObjectURL(pendingFile);
            previewImage.src = url;
            previewImage.addEventListener('load', function () { URL.revokeObjectURL(url); }, { once: true });
        });
        close.addEventListener('click', closeEditor);
        cancel.addEventListener('click', closeEditor);
        save.addEventListener('click', saveEditor);
        overlay.addEventListener('click', function (event) { if (event.target === overlay) closeEditor(); });
        nav.addEventListener('click', function () { window.switchTab(TAB); });

        window.switchTab = function (tab) {
            const result = originalSwitchTab.apply(this, arguments);
            const selected = String(tab || '');
            const own = selected === TAB;
            panel.hidden = !own;
            panel.classList.toggle('active', own);
            nav.classList.toggle('active', own);
            nav.setAttribute('aria-current', own ? 'page' : 'false');
            if (own) {
                document.querySelectorAll('.superadmin-tab-panel').forEach(function (item) {
                    if (item !== panel) item.classList.remove('active');
                });
                document.querySelectorAll('.superadmin-tab-button').forEach(function (button) {
                    if (button !== nav) button.classList.remove('active');
                });
                const eyebrow = document.getElementById('pageEyebrow');
                const title = document.getElementById('pageTitle');
                const subtitle = document.getElementById('pageSubtitle');
                if (eyebrow) eyebrow.textContent = 'Контент без deploy';
                if (title) title.textContent = 'Категории';
                if (subtitle) subtitle.textContent = 'Управление разделами каталога DZ.';
                load();
            }
            return result;
        };
        window.refreshCurrentTab = function () {
            if (!panel.hidden && panel.classList.contains('active')) return load();
            return originalRefresh.apply(this, arguments);
        };

        window.DZ_CATEGORY_CONTROL_PLANE = Object.freeze({ build: BUILD, reload: load });
        renderIcons();
    }

    function boot() {
        if (isMarketplace) loadBuyerTaxonomy();
        if (isSuperadmin) installControlPlane();
        document.documentElement.dataset.dzCategoryTaxonomyBuild = BUILD;
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true });
    else boot();
})();
