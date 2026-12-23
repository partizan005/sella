/* DZ Home Control Plane browser runtime.
 *
 * Buyer hero ownership lives exclusively in dz-home-v2.js.
 * This runtime extends the Telegram-native Superadmin Control Center without
 * duplicating authentication or buyer presentation ownership.
 */
(function () {
    'use strict';

    const BUILD = 'LAUNCH4E5.0';
    const SLOT_COUNT = 4;
    const AUDIENCE_ORDER = Object.freeze(['men', 'women', 'kids', 'all']);
    const AUDIENCE_LABELS = Object.freeze({
        men: 'Мужчинам',
        women: 'Женщинам',
        kids: 'Детям',
        all: 'Все · fallback'
    });
    const SUPABASE_HOST = 'afuqlhopqxuxiyrmckwo.supabase.co';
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
        const raw = String(value || '');
        if (window.__DZ_VISUAL_PREVIEW__ === true) {
            try {
                const url = new URL(raw, window.location.href);
                if (url.origin !== window.location.origin) return '';
                return url.pathname + url.search;
            } catch (_) {
                return '';
            }
        }
        try {
            const url = new URL(raw);
            if (url.protocol !== 'https:' || url.hostname !== SUPABASE_HOST) return '';
            return url.href;
        } catch (_) {
            return '';
        }
    }

    function audienceLabel(value) {
        const key = String(value || '').trim().toLowerCase();
        return AUDIENCE_LABELS[key] || 'Все';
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
                slide.removeAttribute('onclick');
                slide.onclick = banner.target_type === 'none'
                    ? null
                    : function () { navigateBanner(banner); };
                slide.style.cursor = banner.target_type === 'none' ? 'default' : '';
            });

            slider.dataset.controlPlane = 'live';
            slider.dataset.controlPlaneBuild = BUILD;
        } catch (error) {
            // Availability contract: the canonical buyer Home keeps its local fail-open presentation.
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
        node.setAttribute('data-dz-icon', name);
        return node;
    }

    function renderIcons(target) {
        try {
            if (window.DZ_ICONS && typeof window.DZ_ICONS.render === 'function') {
                window.DZ_ICONS.render(target || document);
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
        let promos = [];
        let editorPromo = null;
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
        panel.hidden = true;
        panel.setAttribute('aria-labelledby', 'pageTitle');

        const intro = element('div', 'nevo-control-home-intro');
        const introIcon = element('span', 'nevo-control-home-intro-icon');
        introIcon.appendChild(icon('image'));
        const introCopy = element('div', 'nevo-control-home-intro-copy');
        introCopy.appendChild(element('strong', '', 'Главная по аудиториям'));
        introCopy.appendChild(element('span', '', 'Hero и скидки для Мужчинам / Женщинам / Все. Сохранение применяется без deploy.'));
        intro.appendChild(introIcon);
        intro.appendChild(introCopy);
        panel.appendChild(intro);

        const status = element('div', 'nevo-control-status');
        status.id = 'homeControlStatus';
        status.setAttribute('role', 'status');
        panel.appendChild(status);

        const bannerSectionTitle = element('div', 'nevo-control-section-title', 'Hero по аудиториям');
        panel.appendChild(bannerSectionTitle);

        const list = element('div', 'nevo-control-banner-list');
        list.id = 'homeControlBannerList';
        panel.appendChild(list);

        const promoSectionTitle = element('div', 'nevo-control-section-title', 'Скидочный блок по аудиториям');
        panel.appendChild(promoSectionTitle);

        const promoHost = element('div', 'nevo-control-promo-host');
        promoHost.id = 'homePromoControl';
        panel.appendChild(promoHost);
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

        const promoOverlay = element('div', 'nevo-control-editor-overlay nevo-control-promo-overlay');
        promoOverlay.hidden = true;
        promoOverlay.setAttribute('aria-hidden', 'true');
        const promoSheet = element('section', 'nevo-control-editor-sheet');
        promoSheet.setAttribute('role', 'dialog');
        promoSheet.setAttribute('aria-modal', 'true');
        promoSheet.setAttribute('aria-labelledby', 'homePromoEditorTitle');
        promoSheet.appendChild(element('div', 'nevo-control-editor-handle'));

        const promoHeader = element('header', 'nevo-control-editor-header');
        const promoHeaderCopy = element('div');
        promoHeaderCopy.appendChild(element('span', 'nevo-control-editor-eyebrow', 'Главная'));
        const promoEditorTitle = element('h2', '', 'Скидочный блок');
        promoEditorTitle.id = 'homePromoEditorTitle';
        promoHeaderCopy.appendChild(promoEditorTitle);
        const promoCloseButton = element('button', 'nevo-control-editor-close');
        promoCloseButton.type = 'button';
        promoCloseButton.setAttribute('aria-label', 'Закрыть');
        promoCloseButton.appendChild(icon('x'));
        promoHeader.appendChild(promoHeaderCopy);
        promoHeader.appendChild(promoCloseButton);
        promoSheet.appendChild(promoHeader);

        const promoTruth = element('div', 'nevo-control-promo-truth');
        promoTruth.appendChild(icon('shield-check'));
        const promoTruthCopy = element('div');
        promoTruthCopy.appendChild(element('strong', '', 'Процент считается автоматически'));
        promoTruthCopy.appendChild(element('span', '', 'DZ берёт максимальную реальную скидку из актуальных цен товаров. Вручную завысить процент нельзя.'));
        promoTruth.appendChild(promoTruthCopy);
        promoSheet.appendChild(promoTruth);

        const promoForm = element('div', 'nevo-control-editor-form');
        const promoToggle = element('label', 'nevo-control-toggle-row');
        const promoToggleCopy = element('span', 'nevo-control-toggle-copy');
        promoToggleCopy.appendChild(element('strong', '', 'Показывать блок'));
        promoToggleCopy.appendChild(element('small', '', 'Можно отключить без deploy.'));
        const promoEnabledInput = element('input');
        promoEnabledInput.type = 'checkbox';
        promoToggle.appendChild(promoToggleCopy);
        promoToggle.appendChild(promoEnabledInput);
        promoForm.appendChild(promoToggle);

        function makePromoField(labelText, id, maxLength, options) {
            const label = element('label', 'nevo-control-field');
            label.appendChild(element('span', '', labelText));
            const input = element(options && options.multiline ? 'textarea' : 'input');
            input.id = id;
            if (maxLength) input.maxLength = maxLength;
            if (options && options.multiline) input.rows = 3;
            if (options && options.type) input.type = options.type;
            if (options && options.min != null) input.min = String(options.min);
            if (options && options.max != null) input.max = String(options.max);
            if (options && options.step != null) input.step = String(options.step);
            label.appendChild(input);
            promoForm.appendChild(label);
            return input;
        }

        const promoEyebrowInput = makePromoField('Надпись сверху', 'homePromoEyebrow', 80);
        const promoHeadlineInput = makePromoField('Заголовок перед процентом', 'homePromoHeadline', 80);
        const promoSubtitleInput = makePromoField('Подзаголовок', 'homePromoSubtitle', 220, { multiline: true });
        const promoCtaInput = makePromoField('Кнопка', 'homePromoCta', 40);

        const promoRuleGrid = element('div', 'nevo-control-promo-grid');
        function makePromoNumberField(labelText, id, min, max) {
            const label = element('label', 'nevo-control-field');
            label.appendChild(element('span', '', labelText));
            const input = element('input');
            input.id = id;
            input.type = 'number';
            input.min = String(min);
            input.max = String(max);
            input.step = '1';
            label.appendChild(input);
            promoRuleGrid.appendChild(label);
            return input;
        }
        const promoMinDiscountInput = makePromoNumberField('Мин. скидка, %', 'homePromoMinDiscount', 1, 99);
        const promoMinProductsInput = makePromoNumberField('Мин. товаров', 'homePromoMinProducts', 1, 50);
        const promoLimitInput = makePromoNumberField('Показывать товаров', 'homePromoLimit', 1, 20);
        promoForm.appendChild(promoRuleGrid);

        const promoWindowGrid = element('div', 'nevo-control-promo-grid nevo-control-promo-window-grid');
        function makePromoDateField(labelText, id) {
            const label = element('label', 'nevo-control-field');
            label.appendChild(element('span', '', labelText));
            const input = element('input');
            input.id = id;
            input.type = 'datetime-local';
            label.appendChild(input);
            promoWindowGrid.appendChild(label);
            return input;
        }
        const promoStartsInput = makePromoDateField('Начало (необязательно)', 'homePromoStarts');
        const promoEndsInput = makePromoDateField('Конец (необязательно)', 'homePromoEnds');
        promoForm.appendChild(promoWindowGrid);
        promoSheet.appendChild(promoForm);

        const promoActions = element('div', 'nevo-control-editor-actions');
        const promoCancelButton = element('button', 'nevo-control-secondary-button', 'Отмена');
        promoCancelButton.type = 'button';
        const promoSaveButton = element('button', 'nevo-control-primary-button', 'Сохранить');
        promoSaveButton.type = 'button';
        promoActions.appendChild(promoCancelButton);
        promoActions.appendChild(promoSaveButton);
        promoSheet.appendChild(promoActions);
        promoOverlay.appendChild(promoSheet);
        document.body.appendChild(promoOverlay);

        function toLocalDateTimeInput(value) {
            if (!value) return '';
            const date = new Date(value);
            if (!Number.isFinite(date.getTime())) return '';
            function pad(number) { return String(number).padStart(2, '0'); }
            return [
                date.getFullYear(),
                '-',
                pad(date.getMonth() + 1),
                '-',
                pad(date.getDate()),
                'T',
                pad(date.getHours()),
                ':',
                pad(date.getMinutes())
            ].join('');
        }

        function fromLocalDateTimeInput(value) {
            const raw = String(value || '').trim();
            if (!raw) return null;
            const date = new Date(raw);
            return Number.isFinite(date.getTime()) ? date.toISOString() : null;
        }

        function renderPromoCards() {
            promoHost.replaceChildren();
            if (promos.length !== SLOT_COUNT) {
                promoHost.appendChild(
                    element('div', 'superadmin-empty', 'Audience-настройки скидок пока недоступны. После migration обновите экран.')
                );
                return;
            }
            promos.forEach(function (promo) {
                const card = element('article', 'nevo-control-promo-card');
                const head = element('div', 'nevo-control-promo-card-head');
                const mark = element('span', 'nevo-control-promo-mark');
                mark.appendChild(icon('gift'));
                const copy = element('div', 'nevo-control-promo-card-copy');
                copy.appendChild(element('span', 'nevo-control-banner-kicker', 'Скидки · ' + audienceLabel(promo.audience)));
                copy.appendChild(element('strong', 'nevo-control-banner-title', promo.headline_prefix + ' {авто}%'));
                copy.appendChild(element('span', 'nevo-control-banner-subtitle', promo.subtitle || 'Без подзаголовка'));
                const statusLine = [
                    promo.is_enabled ? (promo.active_now ? 'Включён' : 'Включён · вне расписания') : 'Выключен',
                    'от ' + Number(promo.min_discount_percent || 1) + '%',
                    'минимум ' + Number(promo.min_product_count || 2) + ' товара',
                    'до ' + Number(promo.product_limit || 8) + ' товаров'
                ].join(' · ');
                copy.appendChild(element('small', 'nevo-control-banner-target', statusLine));
                head.appendChild(mark);
                head.appendChild(copy);
                card.appendChild(head);

                const edit = element('button', 'nevo-control-banner-edit');
                edit.type = 'button';
                edit.appendChild(icon('pencil'));
                edit.appendChild(element('span', '', 'Изменить · ' + audienceLabel(promo.audience)));
                edit.addEventListener('click', function () { openPromoEditor(promo); });
                card.appendChild(edit);
                promoHost.appendChild(card);
            });
            renderIcons(promoHost);
        }

        function openPromoEditor(promo) {
            if (!promo || !promo.id) return;
            editorPromo = promo;
            promoEditorTitle.textContent = 'Скидочный блок · ' + audienceLabel(promo.audience);
            promoEnabledInput.checked = promo.is_enabled === true;
            promoEyebrowInput.value = promo.eyebrow || '';
            promoHeadlineInput.value = promo.headline_prefix || 'Скидки до';
            promoSubtitleInput.value = promo.subtitle || '';
            promoCtaInput.value = promo.cta_label || 'Смотреть';
            promoMinDiscountInput.value = String(Number(promo.min_discount_percent || 1));
            promoMinProductsInput.value = String(Number(promo.min_product_count || 2));
            promoLimitInput.value = String(Number(promo.product_limit || 8));
            promoStartsInput.value = toLocalDateTimeInput(promo.starts_at);
            promoEndsInput.value = toLocalDateTimeInput(promo.ends_at);
            promoOverlay.hidden = false;
            promoOverlay.setAttribute('aria-hidden', 'false');
            requestAnimationFrame(function () { promoOverlay.classList.add('is-visible'); });
            try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback.selectionChanged(); } catch (_) {}
            renderIcons(promoOverlay);
        }

        function closePromoEditor() {
            promoOverlay.classList.remove('is-visible');
            promoOverlay.setAttribute('aria-hidden', 'true');
            window.setTimeout(function () {
                promoOverlay.hidden = true;
                editorPromo = null;
            }, 220);
        }

        promoCloseButton.addEventListener('click', closePromoEditor);
        promoCancelButton.addEventListener('click', closePromoEditor);
        promoOverlay.addEventListener('click', function (event) {
            if (event.target === promoOverlay) closePromoEditor();
        });

        promoSaveButton.addEventListener('click', async function () {
            if (!editorPromo || !editorPromo.id || promoSaveButton.disabled) return;
            const promo = editorPromo;
            const startsAt = fromLocalDateTimeInput(promoStartsInput.value);
            const endsAt = fromLocalDateTimeInput(promoEndsInput.value);
            if (promoStartsInput.value && !startsAt) {
                announce('Проверьте дату начала.', 'error');
                promoStartsInput.focus();
                return;
            }
            if (promoEndsInput.value && !endsAt) {
                announce('Проверьте дату окончания.', 'error');
                promoEndsInput.focus();
                return;
            }
            if (startsAt && endsAt && new Date(endsAt) <= new Date(startsAt)) {
                announce('Окончание должно быть позже начала.', 'error');
                promoEndsInput.focus();
                return;
            }
            if (!promoHeadlineInput.value.trim()) {
                announce('Укажите заголовок перед процентом.', 'error');
                promoHeadlineInput.focus();
                return;
            }
            promoSaveButton.disabled = true;
            promoSaveButton.textContent = 'Сохраняем…';
            try {
                const result = await window.apiJson('/control/home/promo/save', {
                    method: 'POST',
                    timeoutMs: 15000,
                    json: {
                        init_data: window.getTelegramInitData(),
                        id: promo.id,
                        audience: promo.audience,
                        expected_version: promo.version,
                        is_enabled: promoEnabledInput.checked,
                        eyebrow: promoEyebrowInput.value,
                        headline_prefix: promoHeadlineInput.value,
                        subtitle: promoSubtitleInput.value,
                        cta_label: promoCtaInput.value || 'Смотреть',
                        min_discount_percent: Number(promoMinDiscountInput.value),
                        min_product_count: Number(promoMinProductsInput.value),
                        product_limit: Number(promoLimitInput.value),
                        starts_at: startsAt,
                        ends_at: endsAt
                    }
                });
                if (!result.ok) {
                    const error = new Error((result.data && result.data.error) || 'Не удалось сохранить скидочный блок');
                    error.code = result.data && result.data.code;
                    throw error;
                }
                closePromoEditor();
                await loadBanners(true);
                announce('Скидочный блок опубликован. Новый deploy не требуется.', 'success');
                try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback.notificationOccurred('success'); } catch (_) {}
            } catch (error) {
                console.error('[control-plane] promo save failed', error);
                if (error.code === 'VERSION_CONFLICT' || error.code === 'AUDIENCE_IMMUTABLE') await loadBanners(true);
                announce(error.message || 'Не удалось сохранить скидочный блок', 'error');
                try { window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback.notificationOccurred('error'); } catch (_) {}
            } finally {
                promoSaveButton.disabled = false;
                promoSaveButton.textContent = 'Сохранить';
            }
        });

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
                media.appendChild(element('span', 'nevo-control-banner-slot', audienceLabel(banner.audience)));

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
        }

        async function loadBanners(force) {
            if (loadInFlight && !force) return loadInFlight;
            announce('Обновляем главную…', 'loading');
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
                    .filter(function (row) { return row && row.id && AUDIENCE_ORDER.includes(String(row.audience || '')); })
                    .sort(function (a, b) {
                        return AUDIENCE_ORDER.indexOf(String(a.audience || ''))
                            - AUDIENCE_ORDER.indexOf(String(b.audience || ''));
                    })
                    .slice(0, SLOT_COUNT);
                const promoRows = Array.isArray(result.data && result.data.promos) ? result.data.promos : [];
                promos = promoRows
                    .filter(function (row) { return row && row.id && AUDIENCE_ORDER.includes(String(row.audience || '')); })
                    .sort(function (a, b) {
                        return AUDIENCE_ORDER.indexOf(String(a.audience || ''))
                            - AUDIENCE_ORDER.indexOf(String(b.audience || ''));
                    })
                    .slice(0, SLOT_COUNT);
                renderPromoCards();
                renderList();
                if (banners.length === SLOT_COUNT && promos.length === SLOT_COUNT) {
                    announce('Audience Home Authority активна. Изменения применяются без deploy.', 'success');
                } else {
                    announce('Ожидались четыре hero и четыре promo audience-слота. Сохранение отключено.', 'error');
                }
                return banners;
            })().catch(function (error) {
                console.error('[control-plane] superadmin load failed', error);
                announce(error.message || 'Не удалось загрузить баннеры', 'error');
                promos = [];
                renderPromoCards();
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
            editorTitle.textContent = 'Hero · ' + audienceLabel(banner.audience);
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
                        audience: editorBanner.audience,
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
            document.querySelectorAll('#mainContent > .superadmin-tab-panel').forEach(function (item) {
                const selected = item === panel;
                item.hidden = !selected;
                item.classList.toggle('active', selected);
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
            if (subtitle) subtitle.textContent = 'Hero и скидки по аудиториям без deploy.';
            loadBanners(false);
            renderIcons();
        }

        window.switchTab = function (tab) {
            if (tab === 'home-control') {
                openHomeTab();
                return;
            }
            active = false;
            panel.hidden = true;
            panel.classList.remove('active');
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
            document.documentElement.dataset.dzBuyerHeroOwner = 'dz-home-v2';
        }
    });
})();
