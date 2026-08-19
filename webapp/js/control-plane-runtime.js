/* Stage 16.1 — NEVO Home Control Plane browser runtime.
 *
 * Buyer: overlays trusted /public/home data onto the three existing static
 * hero slots. The static markup remains the availability fallback.
 *
 * Superadmin: extends the existing Telegram-native Control Center at runtime
 * without duplicating its authentication or navigation shell.
 */
(function () {
    'use strict';

    const BUILD = '16.1.1';
    const SLOT_COUNT = 3;
    const SUPABASE_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';
    const LAUNCH_FALLBACK_SHOES_IMAGE = 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2';
    const KNOWN_CATEGORIES = new Set([
        'clothes', 'shoes', 'beauty', 'accessories', 'perfume'
    ]);

    function domReady(callback) {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', callback, { once: true });
        } else {
            callback();
        }
    }

    function safeImageUrl(value) {
        try {
            const url = new URL(String(value || ''));
            if (url.protocol !== 'https:' || url.hostname !== SUPABASE_HOST) return '';
            return url.href;
        } catch (_) {
            return '';
        }
    }

    function safeText(value, maxLength) {
        const text = String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim();
        return text.slice(0, maxLength);
    }

    function validPublicBanner(raw) {
        if (!raw || typeof raw !== 'object') return null;
        const title = safeText(raw.title, 160);
        const imageUrl = safeImageUrl(raw.image_url);
        const targetType = String(raw.target_type || 'none').trim().toLowerCase();
        let targetValue = raw.target_value == null ? null : safeText(raw.target_value, 160);
        if (!title || !imageUrl || !['none', 'category', 'product', 'shop'].includes(targetType)) {
            return null;
        }
        if (targetType === 'category') {
            targetValue = String(targetValue || '').toLowerCase();
            if (!KNOWN_CATEGORIES.has(targetValue)) return null;
        }
        if (targetType !== 'none' && !targetValue) return null;
        if (targetType === 'none') targetValue = null;
        return {
            id: String(raw.id || ''),
            kicker: safeText(raw.kicker, 80),
            title,
            subtitle: safeText(raw.subtitle, 220),
            image_url: imageUrl,
            cta_label: safeText(raw.cta_label || 'Смотреть', 40) || 'Смотреть',
            target_type: targetType,
            target_value: targetValue,
            position: Number(raw.position) || 0
        };
    }

    function refreshDzBrand() {
        try {
            if (window.DZ_BRAND && typeof window.DZ_BRAND.refresh === 'function') {
                window.DZ_BRAND.refresh();
            }
        } catch (_) {}
    }

    function applyLaunchSafeFallback(slides) {
        if (!Array.isArray(slides) || slides.length !== SLOT_COUNT) return;
        const slide = slides[1];
        if (!slide || slide.dataset.controlBannerId) return;
        const background = slide.querySelector('.hero-slide-bg');
        const kicker = slide.querySelector('.hero-slide-kicker');
        const title = slide.querySelector('.hero-slide-title');
        const subtitle = slide.querySelector('.hero-slide-sub');
        const cta = slide.querySelector('.hero-slide-chip');
        if (!background || !kicker || !title || !subtitle || !cta) return;

        background.style.backgroundImage = 'url(' + JSON.stringify(LAUNCH_FALLBACK_SHOES_IMAGE) + ')';
        kicker.textContent = 'DZ · Обувь';
        title.textContent = 'Пара, которая собирает образ';
        subtitle.textContent = 'Кроссовки, туфли и пары на каждый день';
        cta.textContent = 'Смотреть';
        slide.dataset.launchFallback = 'shoes';
        slide.dataset.controlTarget = 'category';
        slide.dataset.controlTargetValue = 'shoes';
        slide.removeAttribute('onclick');
        slide.onclick = function () {
            if (typeof window.openCategory === 'function') window.openCategory('shoes');
        };
        refreshDzBrand();
    }

    function navigateBanner(banner) {
        try {
            if (banner.target_type === 'category' && typeof window.openCategory === 'function') {
                window.openCategory(banner.target_value);
                return;
            }
            if (banner.target_type === 'product' && typeof window.openProductDirect === 'function') {
                window.openProductDirect(banner.target_value);
                return;
            }
            if (banner.target_type === 'shop') {
                window._shopSlug = banner.target_value;
                const hero = document.getElementById('heroSlider');
                if (hero) hero.style.display = 'none';
                if (typeof window.loadCatalog === 'function') {
                    Promise.resolve(window.loadCatalog())
                        .then(function () {
                            if (typeof window.updatePage === 'function') window.updatePage('homePage');
                        })
                        .catch(function (error) {
                            console.warn('[control-plane] shop navigation failed', error);
                            window._shopSlug = '';
                            if (hero) hero.style.display = '';
                        });
                }
            }
        } catch (error) {
            console.warn('[control-plane] banner action failed', error);
        }
    }

    async function hydrateBuyerHome() {
        const slider = document.getElementById('heroSlider');
        if (!slider || !window.apiJson || window._shopSlug) return;

        const slides = Array.from(slider.querySelectorAll('.hero-slide'));
        const dots = Array.from(slider.querySelectorAll('.hero-dot'));
        if (slides.length !== SLOT_COUNT || dots.length !== SLOT_COUNT) return;
        applyLaunchSafeFallback(slides);

        try {
            const result = await window.apiJson('/public/home', {
                method: 'GET',
                timeoutMs: 5000
            });
            const payload = result && result.data;
            const rawBanners = Array.isArray(payload && payload.banners) ? payload.banners : [];
            if (!result.ok || payload.complete !== true || rawBanners.length !== SLOT_COUNT) return;

            const banners = rawBanners.map(validPublicBanner);
            if (banners.some(function (item) { return !item; })) return;

            slides.forEach(function (slide, index) {
                const banner = banners[index];
                const background = slide.querySelector('.hero-slide-bg');
                const kicker = slide.querySelector('.hero-slide-kicker');
                const title = slide.querySelector('.hero-slide-title');
                const subtitle = slide.querySelector('.hero-slide-sub');
                const cta = slide.querySelector('.hero-slide-chip');

                if (!background || !kicker || !title || !subtitle || !cta) return;
                background.style.backgroundImage = 'url(' + JSON.stringify(banner.image_url) + ')';
                kicker.textContent = banner.kicker;
                title.textContent = banner.title;
                subtitle.textContent = banner.subtitle;
                cta.textContent = banner.cta_label;
                slide.dataset.controlBannerId = banner.id;
                slide.dataset.controlTarget = banner.target_type;
                slide.dataset.controlTargetValue = banner.target_value || '';
                slide.removeAttribute('onclick');
                slide.onclick = banner.target_type === 'none'
                    ? null
                    : function () { navigateBanner(banner); };
                slide.style.cursor = banner.target_type === 'none' ? 'default' : '';
            });

            slider.dataset.controlPlane = 'live';
            slider.dataset.controlPlaneBuild = BUILD;
            refreshDzBrand();
        } catch (error) {
            // Availability contract: the built-in three static banners stay visible.
            console.warn('[control-plane] public Home fallback active', error);
        }
    }

    function addStylesheetOnce() {
        if (document.querySelector('link[data-nevo-control-plane]')) return;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = './css/nevo-control-plane.css?v=' + encodeURIComponent(BUILD);
        link.dataset.nevoControlPlane = BUILD;
        document.head.appendChild(link);
    }

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function icon(name) {
        const node = element('i');
        node.setAttribute('data-lucide', name);
        return node;
    }

    function renderIcons() {
        try {
            if (typeof window.renderLucide === 'function') window.renderLucide();
            else if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
            }
        } catch (_) {}
    }

    function installSuperadminControlPlane() {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (window.NEVO_HOME_CONTROL) return;

        addStylesheetOnce();

        const dock = document.getElementById('superadminControlDock');
        const main = document.getElementById('mainContent');
        if (!dock || !main) return;

        let active = false;
        let banners = [];
        let editorBanner = null;
        let editorFile = null;
        let loadInFlight = null;

        const originalSwitchTab = typeof window.switchTab === 'function' ? window.switchTab : null;
        const originalRefresh = typeof window.refreshCurrentTab === 'function' ? window.refreshCurrentTab : null;
        if (!originalSwitchTab || !originalRefresh) return;

        const navButton = element('button', 'superadmin-tab-button');
        navButton.type = 'button';
        navButton.dataset.tab = 'home-control';
        navButton.appendChild(icon('panel-top'));
        navButton.appendChild(element('span', '', 'Главная'));
        const firstButton = dock.querySelector('.superadmin-tab-button');
        if (firstButton && firstButton.nextSibling) dock.insertBefore(navButton, firstButton.nextSibling);
        else dock.appendChild(navButton);

        const panel = element('section', 'superadmin-tab-panel nevo-control-home-panel');
        panel.id = 'tab-home-control';
        panel.setAttribute('aria-labelledby', 'pageTitle');

        const intro = element('div', 'nevo-control-home-intro');
        const introIcon = element('span', 'nevo-control-home-intro-icon');
        introIcon.appendChild(icon('image'));
        const introCopy = element('div', 'nevo-control-home-intro-copy');
        introCopy.appendChild(element('strong', '', 'Hero-баннеры маркетплейса'));
        introCopy.appendChild(element('span', '', 'Три слота главной. Сохранение применяется без нового deploy.'));
        intro.appendChild(introIcon);
        intro.appendChild(introCopy);
        panel.appendChild(intro);

        const status = element('div', 'nevo-control-status');
        status.id = 'homeControlStatus';
        status.setAttribute('role', 'status');
        panel.appendChild(status);

        const list = element('div', 'nevo-control-banner-list');
        list.id = 'homeControlBannerList';
        panel.appendChild(list);
        main.appendChild(panel);

        const overlay = element('div', 'nevo-control-editor-overlay');
        overlay.hidden = true;
        overlay.setAttribute('aria-hidden', 'true');
        const sheet = element('section', 'nevo-control-editor-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.setAttribute('aria-labelledby', 'homeControlEditorTitle');
        sheet.appendChild(element('div', 'nevo-control-editor-handle'));

        const header = element('header', 'nevo-control-editor-header');
        const headerCopy = element('div');
        headerCopy.appendChild(element('span', 'nevo-control-editor-eyebrow', 'Главная'));
        const editorTitle = element('h2', '', 'Редактировать баннер');
        editorTitle.id = 'homeControlEditorTitle';
        headerCopy.appendChild(editorTitle);
        const closeButton = element('button', 'nevo-control-editor-close');
        closeButton.type = 'button';
        closeButton.setAttribute('aria-label', 'Закрыть');
        closeButton.appendChild(icon('x'));
        header.appendChild(headerCopy);
        header.appendChild(closeButton);
        sheet.appendChild(header);

        const preview = element('div', 'nevo-control-editor-preview');
        const previewImage = element('img');
        previewImage.alt = '';
        preview.appendChild(previewImage);
        sheet.appendChild(preview);

        const uploadLabel = element('label', 'nevo-control-upload-button');
        uploadLabel.appendChild(icon('image-up'));
        uploadLabel.appendChild(element('span', '', 'Выбрать новое изображение'));
        const fileInput = element('input');
        fileInput.type = 'file';
        fileInput.accept = 'image/jpeg,image/png';
        fileInput.hidden = true;
        uploadLabel.appendChild(fileInput);
        sheet.appendChild(uploadLabel);
        sheet.appendChild(element('p', 'nevo-control-editor-hint', 'JPEG/PNG до 4 МБ · горизонтальное · минимум 1200×500 px'));

        const form = element('div', 'nevo-control-editor-form');
        function makeField(labelText, id, maxLength, multiline) {
            const label = element('label', 'nevo-control-field');
            const caption = element('span', '', labelText);
            const input = element(multiline ? 'textarea' : 'input');
            input.id = id;
            input.maxLength = maxLength;
            if (multiline) input.rows = 3;
            label.appendChild(caption);
            label.appendChild(input);
            form.appendChild(label);
            return input;
        }
        const kickerInput = makeField('Надпись сверху', 'homeBannerKicker', 80, false);
        const titleInput = makeField('Заголовок', 'homeBannerTitle', 160, false);
        const subtitleInput = makeField('Подзаголовок', 'homeBannerSubtitle', 220, true);
        const ctaInput = makeField('Кнопка', 'homeBannerCta', 40, false);

        const targetRow = element('div', 'nevo-control-target-row');
        const targetTypeLabel = element('label', 'nevo-control-field');
        targetTypeLabel.appendChild(element('span', '', 'Куда ведёт'));
        const targetType = element('select');
        [
            ['category', 'Категория'],
            ['product', 'Товар'],
            ['shop', 'Магазин'],
            ['none', 'Без перехода']
        ].forEach(function (entry) {
            const option = element('option', '', entry[1]);
            option.value = entry[0];
            targetType.appendChild(option);
        });
        targetTypeLabel.appendChild(targetType);
        const targetValueLabel = element('label', 'nevo-control-field');
        targetValueLabel.appendChild(element('span', '', 'Значение'));
        const targetValue = element('input');
        targetValue.maxLength = 160;
        targetValueLabel.appendChild(targetValue);
        targetRow.appendChild(targetTypeLabel);
        targetRow.appendChild(targetValueLabel);
        form.appendChild(targetRow);
        sheet.appendChild(form);

        const actions = element('div', 'nevo-control-editor-actions');
        const cancelButton = element('button', 'nevo-control-secondary-button', 'Отмена');
        cancelButton.type = 'button';
        const saveButton = element('button', 'nevo-control-primary-button', 'Сохранить');
        saveButton.type = 'button';
        actions.appendChild(cancelButton);
        actions.appendChild(saveButton);
        sheet.appendChild(actions);
        overlay.appendChild(sheet);
        document.body.appendChild(overlay);

        function announce(message, kind) {
            status.textContent = String(message || '');
            status.dataset.kind = kind || '';
            status.hidden = !message;
        }

        function targetLabel(banner) {
            const typeLabels = {
                category: 'Категория',
                product: 'Товар',
                shop: 'Магазин',
                none: 'Без перехода'
            };
            const base = typeLabels[banner.target_type] || 'Переход';
            return banner.target_value ? base + ' · ' + banner.target_value : base;
        }

        function renderList() {
            list.replaceChildren();
            if (banners.length !== SLOT_COUNT) {
                const empty = element('div', 'superadmin-empty', 'Конфигурация слотов неполная. Изменения заблокированы.');
                list.appendChild(empty);
                return;
            }
            banners.forEach(function (banner, index) {
                const card = element('article', 'nevo-control-banner-card');
                const media = element('div', 'nevo-control-banner-media');
                const image = element('img');
                image.alt = '';
                image.src = safeImageUrl(banner.image_url);
                media.appendChild(image);
                media.appendChild(element('span', 'nevo-control-banner-slot', 'Слот ' + (index + 1)));

                const copy = element('div', 'nevo-control-banner-copy');
                copy.appendChild(element('span', 'nevo-control-banner-kicker', banner.kicker || 'DZ'));
                copy.appendChild(element('strong', 'nevo-control-banner-title', banner.title));
                copy.appendChild(element('span', 'nevo-control-banner-subtitle', banner.subtitle || 'Без подзаголовка'));
                copy.appendChild(element('small', 'nevo-control-banner-target', targetLabel(banner)));

                const edit = element('button', 'nevo-control-banner-edit');
                edit.type = 'button';
                edit.appendChild(icon('pencil'));
                edit.appendChild(element('span', '', 'Изменить'));
                edit.addEventListener('click', function () { openEditor(banner); });

                card.appendChild(media);
                card.appendChild(copy);
                card.appendChild(edit);
                list.appendChild(card);
            });
            renderIcons();
            refreshDzBrand();
        }

        async function loadBanners(force) {
            if (loadInFlight && !force) return loadInFlight;
            announce('Обновляем баннеры…', 'loading');
            loadInFlight = (async function () {
                const result = await window.apiJson('/control/home/banners/list', {
                    method: 'POST',
                    timeoutMs: 10000,
                    json: { init_data: window.getTelegramInitData() }
                });
                if (!result.ok) {
                    throw new Error((result.data && result.data.error) || 'Не удалось загрузить баннеры');
                }
                const rows = Array.isArray(result.data && result.data.banners) ? result.data.banners : [];
                banners = rows
                    .filter(function (row) { return row && row.id; })
                    .sort(function (a, b) { return Number(a.position || 0) - Number(b.position || 0); })
                    .slice(0, SLOT_COUNT);
                renderList();
                if (banners.length === SLOT_COUNT) announce('Изменения применяются без deploy.', 'success');
                else announce('Ожидалось три hero-слота. Сохранение отключено.', 'error');
                return banners;
            })().catch(function (error) {
                console.error('[control-plane] superadmin load failed', error);
                announce(error.message || 'Не удалось загрузить баннеры', 'error');
                list.replaceChildren(element('div', 'superadmin-empty', 'Повторите загрузку кнопкой обновления.'));
                return [];
            }).finally(function () {
                loadInFlight = null;
            });
            return loadInFlight;
        }

        function syncTargetHint() {
            const type = targetType.value;
            targetValue.disabled = type === 'none';
            if (type === 'category') targetValue.placeholder = 'clothes / shoes / beauty…';
            else if (type === 'product') targetValue.placeholder = 'ID товара';
            else if (type === 'shop') targetValue.placeholder = 'slug магазина';
            else targetValue.placeholder = 'Не требуется';
            if (type === 'none') targetValue.value = '';
        }

        function openEditor(banner) {
            editorBanner = banner;
            editorFile = null;
            fileInput.value = '';
            previewImage.src = safeImageUrl(banner.image_url);
            kickerInput.value = banner.kicker || '';
            titleInput.value = banner.title || '';
            subtitleInput.value = banner.subtitle || '';
            ctaInput.value = banner.cta_label || 'Смотреть';
            targetType.value = banner.target_type || 'category';
            targetValue.value = banner.target_value || '';
            syncTargetHint();
            editorTitle.textContent = 'Редактировать слот ' + (banners.indexOf(banner) + 1);
            overlay.hidden = false;
            overlay.setAttribute('aria-hidden', 'false');
            requestAnimationFrame(function () { overlay.classList.add('is-visible'); });
            try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback.selectionChanged(); } catch (_) {}
            renderIcons();
        }

        function closeEditor() {
            overlay.classList.remove('is-visible');
            overlay.setAttribute('aria-hidden', 'true');
            window.setTimeout(function () { overlay.hidden = true; }, 220);
            editorBanner = null;
            editorFile = null;
            fileInput.value = '';
        }

        fileInput.addEventListener('change', function () {
            const file = fileInput.files && fileInput.files[0];
            editorFile = file || null;
            if (!file) return;
            if (!['image/jpeg', 'image/png'].includes(file.type) || file.size > 4 * 1024 * 1024) {
                announce('Используйте JPEG/PNG до 4 МБ.', 'error');
                editorFile = null;
                fileInput.value = '';
                return;
            }
            const objectUrl = URL.createObjectURL(file);
            previewImage.src = objectUrl;
            previewImage.addEventListener('load', function revoke() {
                URL.revokeObjectURL(objectUrl);
                previewImage.removeEventListener('load', revoke);
            }, { once: true });
        });

        targetType.addEventListener('change', syncTargetHint);
        closeButton.addEventListener('click', closeEditor);
        cancelButton.addEventListener('click', closeEditor);
        overlay.addEventListener('click', function (event) {
            if (event.target === overlay) closeEditor();
        });

        async function uploadSelectedImage() {
            if (!editorFile) {
                return {
                    url: editorBanner.image_url,
                    asset_id: editorBanner.media_asset_id || null
                };
            }
            const formData = new FormData();
            formData.append('file', editorFile, editorFile.name || 'banner');
            const response = await window.apiFetch('/control/media/upload', {
                method: 'POST',
                timeoutMs: 30000,
                headers: { 'X-Telegram-Init-Data': window.getTelegramInitData() },
                body: formData
            });
            const rawText = await response.text();
            const data = rawText ? JSON.parse(rawText) : null;
            if (!response.ok || !data || data.ok === false || !data.url || !data.asset_id) {
                throw new Error((data && data.error) || 'Не удалось загрузить изображение');
            }
            return { url: data.url, asset_id: data.asset_id };
        }

        saveButton.addEventListener('click', async function () {
            if (!editorBanner || banners.length !== SLOT_COUNT || saveButton.disabled) return;
            const title = titleInput.value.trim();
            if (!title) {
                announce('Укажите заголовок баннера.', 'error');
                titleInput.focus();
                return;
            }
            saveButton.disabled = true;
            saveButton.textContent = editorFile ? 'Загружаем…' : 'Сохраняем…';
            try {
                const image = await uploadSelectedImage();
                saveButton.textContent = 'Сохраняем…';
                const result = await window.apiJson('/control/home/banners/save', {
                    method: 'POST',
                    timeoutMs: 15000,
                    json: {
                        init_data: window.getTelegramInitData(),
                        id: editorBanner.id,
                        expected_version: editorBanner.version,
                        kicker: kickerInput.value,
                        title: titleInput.value,
                        subtitle: subtitleInput.value,
                        cta_label: ctaInput.value || 'Смотреть',
                        target_type: targetType.value,
                        target_value: targetType.value === 'none' ? null : targetValue.value,
                        image_url: image.url,
                        media_asset_id: image.asset_id
                    }
                });
                if (!result.ok) {
                    const error = new Error((result.data && result.data.error) || 'Не удалось сохранить баннер');
                    error.code = result.data && result.data.code;
                    throw error;
                }
                closeEditor();
                await loadBanners(true);
                announce('Баннер опубликован. Новый deploy не требуется.', 'success');
                try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback.notificationOccurred('success'); } catch (_) {}
            } catch (error) {
                console.error('[control-plane] save failed', error);
                if (error.code === 'VERSION_CONFLICT') await loadBanners(true);
                announce(error.message || 'Не удалось сохранить баннер', 'error');
                try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback.notificationOccurred('error'); } catch (_) {}
            } finally {
                saveButton.disabled = false;
                saveButton.textContent = 'Сохранить';
            }
        });

        function openHomeTab() {
            active = true;
            document.querySelectorAll('.superadmin-tab-panel').forEach(function (item) {
                item.classList.toggle('active', item === panel);
            });
            document.querySelectorAll('.superadmin-tab-button').forEach(function (button) {
                const selected = button === navButton;
                button.classList.toggle('active', selected);
                if (selected) button.setAttribute('aria-current', 'page');
                else button.removeAttribute('aria-current');
            });
            const eyebrow = document.getElementById('pageEyebrow');
            const title = document.getElementById('pageTitle');
            const subtitle = document.getElementById('pageSubtitle');
            if (eyebrow) eyebrow.textContent = 'Контент';
            if (title) title.textContent = 'Главная';
            if (subtitle) subtitle.textContent = 'Hero-баннеры маркетплейса без deploy.';
            loadBanners(false);
            renderIcons();
        }

        window.switchTab = function (tab) {
            if (tab === 'home-control') {
                openHomeTab();
                return;
            }
            active = false;
            return originalSwitchTab.apply(this, arguments);
        };
        window.refreshCurrentTab = function () {
            if (active) return loadBanners(true);
            return originalRefresh.apply(this, arguments);
        };
        navButton.addEventListener('click', function () { window.switchTab('home-control'); });

        window.NEVO_HOME_CONTROL = Object.freeze({
            build: BUILD,
            open: openHomeTab,
            refresh: function () { return loadBanners(true); }
        });
        renderIcons();
    }

    function bootSuperadminWhenReady(attempt) {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (typeof window.switchTab === 'function' && typeof window.refreshCurrentTab === 'function') {
            installSuperadminControlPlane();
            return;
        }
        if (attempt < 80) {
            window.setTimeout(function () { bootSuperadminWhenReady(attempt + 1); }, 50);
        }
    }

    domReady(function () {
        if (document.body && document.body.classList.contains('superadmin-app')) {
            bootSuperadminWhenReady(0);
        } else {
            hydrateBuyerHome();
        }
    });
})();