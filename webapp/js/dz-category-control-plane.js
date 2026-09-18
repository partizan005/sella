(function () {
    'use strict';

    const BUILD = 'SUPERADMIN2B.0';
    const PRODUCT_TYPES = Object.freeze([
        ['generic', 'Универсальный'],
        ['clothes', 'Одежда'],
        ['shoes', 'Обувь'],
        ['accessories', 'Аксессуары'],
        ['beauty', 'Косметика'],
        ['perfume', 'Парфюм']
    ]);

    let categories = [];
    let loading = false;
    let loaded = false;
    let active = false;

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 500);
    }

    function node(tag, className, text) {
        const el = document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }

    function haptic(type) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (type === 'success' || type === 'error') feedback.notificationOccurred(type);
            else feedback.selectionChanged();
        } catch (_) {}
    }

    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
        else console.info('[taxonomy-control]', message);
    }

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }

    async function post(path, payload, timeoutMs) {
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 16000,
            json: { init_data: initData(), ...(payload || {}) }
        });
        if (!result.ok) {
            const error = new Error(clean(result.data && result.data.error, 240) || 'Ошибка сервера');
            error.code = result.data && result.data.code;
            error.status = result.response && result.response.status;
            throw error;
        }
        return result.data || {};
    }

    async function uploadCategoryImage(file) {
        if (!file || !['image/jpeg', 'image/png'].includes(String(file.type || ''))) {
            throw new Error('Используйте JPEG или PNG');
        }
        if (Number(file.size || 0) > 4 * 1024 * 1024) {
            throw new Error('Изображение должно быть не больше 4 МБ');
        }
        const form = new FormData();
        form.append('file', file, file.name || ('category-' + Date.now() + '.jpg'));
        const response = await window.apiFetch('/control/media/upload', {
            method: 'POST',
            timeoutMs: 45000,
            headers: {
                'X-Telegram-Init-Data': initData(),
                'X-Control-Media-Kind': 'category_image'
            },
            body: form
        });
        const raw = await response.text();
        let data = null;
        try { data = raw ? JSON.parse(raw) : null; } catch (_) {}
        if (!response.ok || !data || data.ok === false || !data.url || !data.asset_id) {
            throw new Error(clean(data && data.error, 240) || 'Не удалось загрузить изображение');
        }
        return { url: String(data.url), assetId: String(data.asset_id) };
    }

    function productTypeSelect(value, disabled) {
        const select = node('select', 'dz-category-input dz-category-select');
        PRODUCT_TYPES.forEach(function (entry) {
            const option = node('option', '', entry[1]);
            option.value = entry[0];
            select.appendChild(option);
        });
        select.value = String(value || 'generic');
        select.disabled = Boolean(disabled);
        return select;
    }

    function field(labelText, input, hint) {
        const label = node('label', 'dz-category-field');
        label.appendChild(node('span', '', labelText));
        label.appendChild(input);
        if (hint) label.appendChild(node('small', 'dz-category-field-hint', hint));
        return label;
    }

    function switchRow(titleText, subText, checked) {
        const label = node('label', 'dz-category-switch-row');
        const copy = node('span', 'dz-category-switch-copy');
        copy.appendChild(node('strong', '', titleText));
        copy.appendChild(node('small', '', subText));
        const input = node('input');
        input.type = 'checkbox';
        input.checked = Boolean(checked);
        label.append(copy, input);
        return { row: label, input: input };
    }

    function inventoryStatus(category) {
        if (!category.is_visible) return ['Скрыта', 'is-hidden'];
        const count = Math.max(0, Number(category.available_product_count) || 0);
        return count > 0 ? ['На витрине', 'is-visible'] : ['Нет доступных товаров', 'is-empty'];
    }

    function countLabel(value, singular, plural) {
        const count = Math.max(0, Number(value) || 0);
        return count + ' ' + (count === 1 ? singular : plural);
    }

    function renderStatus(status, message, tone) {
        status.textContent = message || '';
        status.className = 'dz-category-save-status' + (tone ? ' ' + tone : '');
    }

    async function refreshBuyerRegistry() {
        const owner = window.DZ_TAXONOMY_REGISTRY;
        if (owner && typeof owner.load === 'function') {
            try { await owner.load(true); } catch (_) {}
        }
    }

    function createSubcategoryRow(category, subcategory) {
        const row = node('div', 'dz-subcategory-row');
        row.dataset.subcategoryTitle = String(subcategory.title || '');

        const title = node('input', 'dz-category-input dz-subcategory-title');
        title.type = 'text';
        title.maxLength = 50;
        title.value = String(subcategory.title || '');

        const position = node('input', 'dz-category-input dz-subcategory-position');
        position.type = 'number';
        position.min = '0';
        position.max = '10000';
        position.value = String(Number(subcategory.position || 0));

        const visible = node('input');
        visible.type = 'checkbox';
        visible.checked = subcategory.is_visible === true;

        const copy = node('div', 'dz-subcategory-copy');
        const counts = node(
            'small',
            '',
            countLabel(subcategory.product_count, 'товар', 'товаров') + ' · '
                + countLabel(subcategory.available_product_count, 'доступен', 'доступно')
        );
        copy.append(title, counts);

        const visibility = node('label', 'dz-subcategory-visibility');
        visibility.append(visible, node('span', '', 'Продавцам'));

        const positionWrap = node('label', 'dz-subcategory-order');
        positionWrap.append(node('span', '', 'Порядок'), position);

        const actions = node('div', 'dz-subcategory-actions');
        const save = node('button', 'dz-category-secondary', 'Сохранить');
        save.type = 'button';
        const archive = node('button', 'dz-category-danger', 'Архив');
        archive.type = 'button';
        archive.disabled = Number(subcategory.product_count || 0) > 0;
        if (archive.disabled) archive.title = 'Сначала перенесите товары или скройте подкатегорию';
        actions.append(save, archive);

        const status = node('div', 'dz-category-save-status dz-subcategory-status');
        row.append(copy, visibility, positionWrap, actions, status);

        save.addEventListener('click', async function () {
            save.disabled = true;
            renderStatus(status, 'Сохраняем…', '');
            try {
                await post('/control/subcategories/save', {
                    category_code: String(category.code || ''),
                    current_title: String(subcategory.title || ''),
                    expected_version: Number(subcategory.version || 1),
                    title: clean(title.value, 50),
                    position: Number(position.value),
                    is_visible: visible.checked === true
                });
                haptic('success');
                await loadCategories(true);
                await refreshBuyerRegistry();
            } catch (error) {
                renderStatus(status, error.message || 'Не удалось сохранить', 'is-error');
                haptic('error');
            } finally {
                save.disabled = false;
            }
        });

        let archiveConfirmUntil = 0;
        archive.addEventListener('click', async function () {
            if (archive.disabled) return;
            if (Date.now() > archiveConfirmUntil) {
                archiveConfirmUntil = Date.now() + 7000;
                archive.textContent = 'Подтвердить';
                renderStatus(status, 'Подкатегория исчезнет из списка продавца.', 'is-warning');
                haptic();
                return;
            }
            archive.disabled = true;
            try {
                await post('/control/subcategories/archive', {
                    category_code: String(category.code || ''),
                    title: String(subcategory.title || ''),
                    expected_version: Number(subcategory.version || 1)
                });
                haptic('success');
                await loadCategories(true);
                await refreshBuyerRegistry();
            } catch (error) {
                renderStatus(status, error.message || 'Не удалось архивировать', 'is-error');
                archive.disabled = false;
                archive.textContent = 'Архив';
                haptic('error');
            }
        });

        return row;
    }

    function createSubcategoryComposer(category) {
        const composer = node('div', 'dz-subcategory-composer');
        const title = node('input', 'dz-category-input');
        title.type = 'text';
        title.maxLength = 50;
        title.placeholder = 'Новая подкатегория';

        const position = node('input', 'dz-category-input');
        position.type = 'number';
        position.min = '0';
        position.max = '10000';
        position.value = String(
            Math.max(0, ...(category.subcategories || []).map(function (row) { return Number(row.position) || 0; })) + 10
        );

        const add = node('button', 'dz-category-secondary', '+ Добавить');
        add.type = 'button';
        const status = node('div', 'dz-category-save-status');

        add.addEventListener('click', async function () {
            const name = clean(title.value, 50);
            if (!name) {
                renderStatus(status, 'Введите название подкатегории.', 'is-error');
                return;
            }
            add.disabled = true;
            renderStatus(status, 'Добавляем…', '');
            try {
                await post('/control/subcategories/create', {
                    category_code: String(category.code || ''),
                    title: name,
                    position: Number(position.value),
                    is_visible: true
                });
                haptic('success');
                await loadCategories(true);
                await refreshBuyerRegistry();
            } catch (error) {
                renderStatus(status, error.message || 'Не удалось добавить', 'is-error');
                haptic('error');
            } finally {
                add.disabled = false;
            }
        });

        const inputs = node('div', 'dz-subcategory-composer-fields');
        inputs.append(title, position, add);
        composer.append(inputs, status);
        return composer;
    }

    function renderCard(category) {
        const card = node('article', 'dz-category-control-card');
        card.dataset.categoryCode = String(category.code || '');
        let pendingFile = null;
        let previewUrl = '';
        let pendingAssetId = category.media_asset_id || null;
        let pendingImageUrl = String(category.image_url || '');
        let confirmingUntil = 0;

        const head = node('div', 'dz-category-card-head');
        const media = node('div', 'dz-category-card-media');
        const image = node('img');
        image.alt = '';
        image.src = pendingImageUrl;
        media.appendChild(image);

        const copy = node('div', 'dz-category-card-copy');
        copy.appendChild(node('strong', '', clean(category.title, 80) || String(category.code || '')));
        copy.appendChild(node(
            'small',
            '',
            String(category.code || '') + ' · ' + countLabel(category.product_count, 'товар', 'товаров')
        ));

        const statusInfo = inventoryStatus(category);
        const badge = node('span', 'dz-category-status ' + statusInfo[1], statusInfo[0]);
        head.append(media, copy, badge);
        card.appendChild(head);

        if (category.is_visible && Number(category.available_product_count || 0) <= 0) {
            const reason = node('div', 'dz-category-availability-note');
            reason.innerHTML = '<i data-dz-icon="info"></i><span>Категория доступна продавцам, но покупателям пока не показывается: нет товара с реальным остатком.</span>';
            card.appendChild(reason);
        }

        const title = node('input', 'dz-category-input');
        title.type = 'text';
        title.maxLength = 80;
        title.value = String(category.title || '');

        const summary = node('textarea', 'dz-category-textarea');
        summary.rows = 2;
        summary.maxLength = 180;
        summary.value = String(category.summary || '');

        const position = node('input', 'dz-category-input');
        position.type = 'number';
        position.min = '0';
        position.max = '10000';
        position.step = '1';
        position.value = String(Number(category.position || 0));

        const productType = productTypeSelect(
            category.product_type || 'generic',
            Number(category.product_count || 0) > 0
        );

        const fields = node('div', 'dz-category-fields dz-category-fields-v2');
        fields.append(
            field('Название', title),
            field('Короткое описание', summary),
            field('Порядок', position),
            field(
                'Тип товаров',
                productType,
                productType.disabled ? 'Зафиксирован, пока в категории есть товары.' : 'Определяет размеры и поля продавца.'
            )
        );
        card.appendChild(fields);

        const visible = switchRow(
            'Доступна продавцам',
            'Продавцы могут выбирать эту категорию. На витрине она появится автоматически, когда есть доступный товар.',
            category.is_visible
        );
        const featured = switchRow(
            'Приоритет на главной',
            'Поднимает категорию выше на Главной, если она реально доступна покупателям. Главная показывает до 4 категорий.',
            category.is_featured
        );
        visible.input.addEventListener('change', function () {
            if (!visible.input.checked) featured.input.checked = false;
            confirmingUntil = 0;
        });
        const switches = node('div', 'dz-category-switches');
        switches.append(visible.row, featured.row);
        card.appendChild(switches);

        const mediaActions = node('div', 'dz-category-media-actions');
        const fileInput = node('input');
        fileInput.type = 'file';
        fileInput.accept = 'image/jpeg,image/png';
        fileInput.hidden = true;
        const choose = node('button', 'dz-category-secondary', 'Заменить изображение');
        choose.type = 'button';
        choose.addEventListener('click', function () { fileInput.click(); });
        const mediaHint = node('small', 'dz-category-media-hint', 'JPEG/PNG · до 4 МБ · пропорции 1:2–2:1');
        fileInput.addEventListener('change', function () {
            const file = fileInput.files && fileInput.files[0];
            if (!file) return;
            if (!['image/jpeg', 'image/png'].includes(String(file.type || ''))) {
                toast('Используйте JPEG или PNG');
                fileInput.value = '';
                return;
            }
            if (previewUrl) URL.revokeObjectURL(previewUrl);
            previewUrl = URL.createObjectURL(file);
            image.src = previewUrl;
            pendingFile = file;
            mediaHint.textContent = 'Новое изображение загрузится при сохранении.';
        });
        mediaActions.append(choose, fileInput, mediaHint);
        card.appendChild(mediaActions);

        const saveStatus = node('div', 'dz-category-save-status');
        const save = node('button', 'dz-category-save', 'Сохранить категорию');
        save.type = 'button';
        save.addEventListener('click', async function () {
            const hidingNow = category.is_visible === true && visible.input.checked === false;
            if (hidingNow && Date.now() > confirmingUntil) {
                confirmingUntil = Date.now() + 8000;
                renderStatus(
                    saveStatus,
                    'Нажмите ещё раз: продавцы больше не смогут назначать категорию, а её товары исчезнут с витрины.',
                    'is-warning'
                );
                save.textContent = 'Подтвердить скрытие';
                haptic();
                return;
            }
            save.disabled = true;
            choose.disabled = true;
            save.textContent = 'Сохраняем…';
            renderStatus(saveStatus, '', '');
            try {
                if (pendingFile) {
                    renderStatus(saveStatus, 'Загружаем изображение…', '');
                    const uploaded = await uploadCategoryImage(pendingFile);
                    pendingImageUrl = uploaded.url;
                    pendingAssetId = uploaded.assetId;
                    pendingFile = null;
                    image.src = pendingImageUrl;
                }
                await post('/control/categories/save', {
                    code: String(category.code || ''),
                    expected_version: Number(category.version || 1),
                    title: clean(title.value, 80),
                    summary: clean(summary.value, 180),
                    position: Number(position.value),
                    is_visible: visible.input.checked === true,
                    is_featured: featured.input.checked === true,
                    product_type: productType.value,
                    image_url: pendingImageUrl,
                    media_asset_id: pendingAssetId
                }, 22000);
                haptic('success');
                if (previewUrl) URL.revokeObjectURL(previewUrl);
                await loadCategories(true);
                await refreshBuyerRegistry();
            } catch (error) {
                renderStatus(saveStatus, error.message || 'Не удалось сохранить', 'is-error');
                haptic('error');
            } finally {
                save.disabled = false;
                choose.disabled = false;
                save.textContent = 'Сохранить категорию';
            }
        });
        card.append(save, saveStatus);

        const subSection = node('section', 'dz-subcategory-section');
        const subHead = node('div', 'dz-subcategory-head');
        const subTitle = node('div');
        subTitle.append(
            node('strong', '', 'Подкатегории'),
            node('small', '', countLabel((category.subcategories || []).length, 'позиция', 'позиций'))
        );
        subHead.appendChild(subTitle);
        subSection.appendChild(subHead);
        const subList = node('div', 'dz-subcategory-list');
        (category.subcategories || []).forEach(function (subcategory) {
            subList.appendChild(createSubcategoryRow(category, subcategory));
        });
        if (!(category.subcategories || []).length) {
            subList.appendChild(node('div', 'dz-subcategory-empty', 'Подкатегорий пока нет.'));
        }
        subSection.append(subList, createSubcategoryComposer(category));
        card.appendChild(subSection);

        const archiveWrap = node('div', 'dz-category-archive-row');
        const archive = node('button', 'dz-category-danger', 'Архивировать категорию');
        archive.type = 'button';
        archive.disabled = Number(category.product_count || 0) > 0;
        const archiveHint = node(
            'small',
            '',
            archive.disabled
                ? 'В категории есть товары — сначала перенесите их или просто скройте категорию.'
                : 'Архивирование доступно только для пустой категории.'
        );
        archiveWrap.append(archive, archiveHint);
        card.appendChild(archiveWrap);

        let archiveConfirmUntil = 0;
        archive.addEventListener('click', async function () {
            if (archive.disabled) return;
            if (Date.now() > archiveConfirmUntil) {
                archiveConfirmUntil = Date.now() + 7000;
                archive.textContent = 'Подтвердить архив';
                haptic();
                return;
            }
            archive.disabled = true;
            try {
                await post('/control/categories/archive', {
                    code: String(category.code || ''),
                    expected_version: Number(category.version || 1)
                });
                haptic('success');
                await loadCategories(true);
                await refreshBuyerRegistry();
            } catch (error) {
                archive.disabled = false;
                archive.textContent = 'Архивировать категорию';
                renderStatus(saveStatus, error.message || 'Не удалось архивировать', 'is-error');
                haptic('error');
            }
        });

        return card;
    }

    function createCategoryComposer() {
        const shell = node('section', 'dz-category-create');
        const toggle = node('button', 'dz-category-create-toggle', '+ Добавить категорию');
        toggle.type = 'button';
        const form = node('div', 'dz-category-create-form');
        form.hidden = true;

        const title = node('input', 'dz-category-input');
        title.type = 'text';
        title.maxLength = 80;
        title.placeholder = 'Например: Детские товары';

        const summary = node('textarea', 'dz-category-textarea');
        summary.maxLength = 180;
        summary.rows = 2;
        summary.placeholder = 'Короткое описание для покупателя';

        const type = productTypeSelect('generic', false);

        const position = node('input', 'dz-category-input');
        position.type = 'number';
        position.min = '0';
        position.max = '10000';
        position.value = String(
            Math.max(0, ...categories.map(function (row) { return Number(row.position) || 0; })) + 10
        );

        const visible = switchRow(
            'Доступна продавцам сразу',
            'Покупателям появится только после первого доступного товара.',
            true
        );

        const fileInput = node('input');
        fileInput.type = 'file';
        fileInput.accept = 'image/jpeg,image/png';
        fileInput.hidden = true;
        let file = null;
        const choose = node('button', 'dz-category-secondary', 'Выбрать изображение');
        choose.type = 'button';
        const fileLabel = node('small', 'dz-category-media-hint', 'Изображение обязательно · JPEG/PNG · до 4 МБ');
        choose.addEventListener('click', function () { fileInput.click(); });
        fileInput.addEventListener('change', function () {
            file = fileInput.files && fileInput.files[0] || null;
            fileLabel.textContent = file ? clean(file.name, 100) : 'Изображение обязательно · JPEG/PNG · до 4 МБ';
        });

        const fields = node('div', 'dz-category-create-grid');
        fields.append(
            field('Название', title),
            field('Описание', summary),
            field('Тип товаров', type, 'Тип влияет на размеры и характеристики в кабинете продавца.'),
            field('Порядок', position)
        );

        const media = node('div', 'dz-category-media-actions');
        media.append(choose, fileInput, fileLabel);

        const create = node('button', 'dz-category-save', 'Создать категорию');
        create.type = 'button';
        const status = node('div', 'dz-category-save-status');

        toggle.addEventListener('click', function () {
            form.hidden = !form.hidden;
            toggle.setAttribute('aria-expanded', form.hidden ? 'false' : 'true');
            haptic();
        });

        create.addEventListener('click', async function () {
            if (!clean(title.value, 80)) {
                renderStatus(status, 'Введите название категории.', 'is-error');
                return;
            }
            if (!file) {
                renderStatus(status, 'Выберите изображение категории.', 'is-error');
                return;
            }
            create.disabled = true;
            choose.disabled = true;
            renderStatus(status, 'Загружаем изображение…', '');
            try {
                const uploaded = await uploadCategoryImage(file);
                renderStatus(status, 'Создаём категорию…', '');
                await post('/control/categories/create', {
                    title: clean(title.value, 80),
                    summary: clean(summary.value, 180),
                    product_type: type.value,
                    position: Number(position.value),
                    is_visible: visible.input.checked === true,
                    is_featured: false,
                    image_url: uploaded.url,
                    media_asset_id: uploaded.assetId
                }, 22000);
                haptic('success');
                form.hidden = true;
                toggle.setAttribute('aria-expanded', 'false');
                await loadCategories(true);
                await refreshBuyerRegistry();
            } catch (error) {
                renderStatus(status, error.message || 'Не удалось создать категорию', 'is-error');
                haptic('error');
            } finally {
                create.disabled = false;
                choose.disabled = false;
            }
        });

        form.append(fields, visible.row, media, create, status);
        shell.append(toggle, form);
        return shell;
    }

    function ensureShell() {
        const dock = document.getElementById('superadminControlDock');
        const main = document.getElementById('mainContent');
        if (!dock || !main) return null;

        let button = dock.querySelector('[data-tab="category-control"]');
        if (!button) {
            button = node('button', 'superadmin-tab-button');
            button.type = 'button';
            button.dataset.tab = 'category-control';
            button.innerHTML = '<i data-dz-icon="layout-grid"></i><span>Категории</span>';
            button.addEventListener('click', function () { window.switchTab('category-control'); });
            dock.appendChild(button);
        }

        let panel = document.getElementById('tab-category-control');
        if (!panel) {
            panel = node('section', 'superadmin-tab-panel dz-category-control-panel');
            panel.id = 'tab-category-control';
            panel.hidden = true;

            const note = node('div', 'dz-category-control-note');
            note.innerHTML = '<i data-dz-icon="badge-check"></i><div><strong>Таксономия DZ без deploy</strong><span>Категории и подкатегории доступны продавцам по вашему решению. Покупателю они показываются автоматически только при наличии реального товара.</span></div>';
            panel.appendChild(note);

            const warning = node('div', 'dz-category-control-warning');
            warning.innerHTML = '<i data-dz-icon="eye-off"></i><span>Скрытие не удаляет товары. Архивировать можно только пустую категорию или подкатегорию.</span>';
            panel.appendChild(warning);

            const createHost = node('div');
            createHost.dataset.dzCategoryCreateHost = '1';
            panel.appendChild(createHost);

            const list = node('div', 'dz-category-control-list');
            list.dataset.dzCategoryControlList = '1';
            panel.appendChild(list);
            main.appendChild(panel);
        }

        try { if (window.DZ_ICONS) window.DZ_ICONS.render(document); } catch (_) {}
        return panel;
    }

    function render() {
        const panel = ensureShell();
        if (!panel) return;
        const createHost = panel.querySelector('[data-dz-category-create-host]');
        const list = panel.querySelector('[data-dz-category-control-list]');
        if (!createHost || !list) return;

        createHost.replaceChildren(createCategoryComposer());
        list.replaceChildren();

        if (!categories.length) {
            const empty = node('div', 'dz-category-control-empty');
            empty.appendChild(node('strong', '', 'Категорий пока нет'));
            empty.appendChild(node('span', '', 'Создайте первую категорию для продавцов.'));
            list.appendChild(empty);
        } else {
            categories.forEach(function (category) {
                list.appendChild(renderCard(category));
            });
        }
        try { if (window.DZ_ICONS) window.DZ_ICONS.render(panel); } catch (_) {}
    }

    async function loadCategories(force) {
        if (loading) return;
        if (loaded && !force) {
            render();
            return;
        }
        const panel = ensureShell();
        const list = panel && panel.querySelector('[data-dz-category-control-list]');
        loading = true;
        try {
            const data = await post('/control/categories/list', {}, 18000);
            categories = Array.isArray(data.categories) ? data.categories : [];
            loaded = true;
            render();
        } catch (error) {
            if (list) {
                list.replaceChildren();
                const empty = node('div', 'dz-category-control-empty');
                empty.appendChild(node('strong', '', 'Не удалось загрузить категории'));
                empty.appendChild(node('span', '', error.message || 'Повторите попытку.'));
                list.appendChild(empty);
            }
        } finally {
            loading = false;
        }
    }

    function openCategoryControl() {
        const panel = ensureShell();
        if (!panel) return;
        active = true;
        document.querySelectorAll('#mainContent > .superadmin-tab-panel').forEach(function (item) {
            const selected = item === panel;
            item.hidden = !selected;
            item.classList.toggle('active', selected);
        });
        document.querySelectorAll('.superadmin-tab-button').forEach(function (button) {
            const selected = button.dataset.tab === 'category-control';
            button.classList.toggle('active', selected);
            if (selected) button.setAttribute('aria-current', 'page');
            else button.removeAttribute('aria-current');
        });
        const eyebrow = document.getElementById('pageEyebrow');
        const title = document.getElementById('pageTitle');
        const subtitle = document.getElementById('pageSubtitle');
        if (eyebrow) eyebrow.textContent = 'Витрина';
        if (title) title.textContent = 'Категории';
        if (subtitle) subtitle.textContent = 'Категории, подкатегории и доступность витрины без deploy.';
        window.scrollTo({ top: 0, behavior: 'smooth' });
        loadCategories(false);
        haptic();
    }

    function installNavigation() {
        ensureShell();
        if (window.__dzCategoryControlNavigationInstalled) return;
        window.__dzCategoryControlNavigationInstalled = true;
        const originalSwitchTab = typeof window.switchTab === 'function' ? window.switchTab : null;
        const originalRefresh = typeof window.refreshCurrentTab === 'function' ? window.refreshCurrentTab : null;

        window.switchTab = function (tab) {
            if (tab === 'category-control') {
                openCategoryControl();
                return;
            }
            active = false;
            const panel = document.getElementById('tab-category-control');
            if (panel) {
                panel.hidden = true;
                panel.classList.remove('active');
            }
            return originalSwitchTab ? originalSwitchTab.apply(this, arguments) : undefined;
        };

        window.refreshCurrentTab = async function () {
            if (active) {
                await loadCategories(true);
                haptic('success');
                return;
            }
            return originalRefresh ? originalRefresh.apply(this, arguments) : undefined;
        };
    }

    function install() {
        if (!document.body) return;
        ensureShell();
        installNavigation();
        document.documentElement.dataset.dzCategoryControl = BUILD;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', install, { once: true });
    } else {
        install();
    }

    window.DZ_CATEGORY_CONTROL_PLANE = Object.freeze({
        build: BUILD,
        load: loadCategories,
        open: openCategoryControl
    });
})();
