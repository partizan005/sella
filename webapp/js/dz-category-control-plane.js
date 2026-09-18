(function () {
    'use strict';

    const BUILD = 'LAUNCH3B.0';
    let active = false;
    let loaded = false;
    let loading = false;
    let categories = [];

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }

    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
        else console.info('[category-control]', message);
    }

    function haptic(kind) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (kind === 'success' || kind === 'error') feedback.notificationOccurred(kind);
            else feedback.selectionChanged();
        } catch (_) {}
    }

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

    async function post(path, payload, timeoutMs) {
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 15000,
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
            note.innerHTML = '<i data-dz-icon="badge-check"></i><div><strong>Категории DZ под вашим контролем</strong><span>Покупателям показываются только включённые категории, в которых есть доступные товары. Новые категории сейчас создавать нельзя.</span></div>';
            panel.appendChild(note);

            const warning = node('div', 'dz-category-control-warning');
            warning.innerHTML = '<i data-dz-icon="eye-off"></i><span>Если скрыть категорию, она и её товары исчезнут у покупателей. Товары продавцов не удаляются и остаются доступны им для редактирования.</span>';
            panel.appendChild(warning);

            const list = node('div', 'dz-category-control-list');
            list.dataset.dzCategoryControlList = '1';
            panel.appendChild(list);
            main.appendChild(panel);
        }

        try { if (typeof window.renderLucide === 'function') window.renderLucide(); } catch (_) {}
        return panel;
    }

    function field(labelText, input) {
        const label = node('label', 'dz-category-field');
        label.appendChild(node('span', '', labelText));
        label.appendChild(input);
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
        copy.appendChild(node('small', '', String(category.code || '')));
        const badge = node(
            'span',
            'dz-category-status ' + (category.is_visible ? 'is-visible' : 'is-hidden'),
            category.is_visible ? 'Показывается' : 'Скрыта'
        );
        head.append(media, copy, badge);
        card.appendChild(head);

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

        const fields = node('div', 'dz-category-fields');
        fields.append(field('Название', title), field('Короткое описание', summary), field('Порядок', position));
        card.appendChild(fields);

        const visible = switchRow('Показывать категорию', 'Товары этой категории доступны покупателям.', category.is_visible);
        const featured = switchRow(
            'Приоритет на главной',
            'Приоритетные категории показываются первыми на Главной, если в них есть доступные товары. Главная показывает до 4 категорий.',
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
        const mediaHint = node('small', 'dz-category-media-hint', 'JPEG/PNG · до 4 МБ · пропорции от 1:2 до 2:1');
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
            mediaHint.textContent = 'Новое изображение будет загружено при сохранении.';
        });
        mediaActions.append(choose, fileInput, mediaHint);
        card.appendChild(mediaActions);

        const status = node('div', 'dz-category-save-status');
        const save = node('button', 'dz-category-save', 'Сохранить');
        save.type = 'button';
        save.addEventListener('click', async function () {
            const hidingNow = category.is_visible === true && visible.input.checked === false;
            if (hidingNow && Date.now() > confirmingUntil) {
                confirmingUntil = Date.now() + 8000;
                status.textContent = 'Нажмите ещё раз: категория и её товары исчезнут у покупателей. Данные товаров сохранятся.';
                status.className = 'dz-category-save-status is-warning';
                save.textContent = 'Подтвердить скрытие';
                haptic();
                return;
            }

            save.disabled = true;
            choose.disabled = true;
            const oldText = save.textContent;
            save.textContent = 'Сохраняем…';
            status.textContent = '';
            status.className = 'dz-category-save-status';
            try {
                if (pendingFile) {
                    status.textContent = 'Загружаем изображение…';
                    const uploaded = await uploadCategoryImage(pendingFile);
                    pendingImageUrl = uploaded.url;
                    pendingAssetId = uploaded.assetId;
                    pendingFile = null;
                    image.src = pendingImageUrl;
                    mediaHint.textContent = 'Изображение загружено. Завершаем сохранение категории…';
                }
                const data = await post('/control/categories/save', {
                    code: String(category.code || ''),
                    expected_version: Number(category.version || 1),
                    title: clean(title.value, 80),
                    summary: clean(summary.value, 180),
                    position: Number(position.value),
                    is_visible: visible.input.checked === true,
                    is_featured: featured.input.checked === true,
                    image_url: pendingImageUrl,
                    media_asset_id: pendingAssetId
                }, 20000);
                const saved = data.category || null;
                if (saved) {
                    const index = categories.findIndex(function (row) { return String(row.code) === String(saved.code); });
                    if (index >= 0) categories[index] = saved;
                }
                status.textContent = data.unchanged ? 'Изменений нет.' : 'Сохранено.';
                status.className = 'dz-category-save-status is-success';
                haptic('success');
                if (previewUrl) {
                    URL.revokeObjectURL(previewUrl);
                    previewUrl = '';
                }
                await loadCategories(true);
                const owner = window.DZ_TAXONOMY_REGISTRY;
                if (owner && typeof owner.load === 'function') owner.load(true).catch(function () {});
            } catch (error) {
                status.textContent = error.message || 'Не удалось сохранить категорию';
                status.className = 'dz-category-save-status is-error';
                haptic('error');
                if (error.code === 'VERSION_CONFLICT') window.setTimeout(function () { loadCategories(true); }, 700);
            } finally {
                save.disabled = false;
                choose.disabled = false;
                save.textContent = oldText === 'Подтвердить скрытие' ? 'Сохранить' : oldText;
                confirmingUntil = 0;
            }
        });
        card.append(status, save);
        return card;
    }

    function render() {
        const panel = ensureShell();
        const list = panel && panel.querySelector('[data-dz-category-control-list]');
        if (!list) return;
        list.replaceChildren();
        if (!categories.length) {
            const empty = node('div', 'dz-category-control-empty');
            empty.appendChild(node('strong', '', 'Категории не найдены'));
            empty.appendChild(node('span', '', 'Новые категории автоматически не создаются.'));
            list.appendChild(empty);
            return;
        }
        categories.forEach(function (category) { list.appendChild(renderCard(category)); });
        try { if (typeof window.renderLucide === 'function') window.renderLucide(); } catch (_) {}
    }

    async function loadCategories(force) {
        if (loading) return;
        if (loaded && !force) return render();
        loading = true;
        const panel = ensureShell();
        const list = panel && panel.querySelector('[data-dz-category-control-list]');
        if (list) list.innerHTML = '<div class="dz-category-control-empty"><strong>Загрузка категорий…</strong></div>';
        try {
            const data = await post('/control/categories/list', {}, 15000);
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
        if (subtitle) subtitle.textContent = 'Порядок, оформление и видимость категорий без deploy.';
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

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
    else install();

    window.DZ_CATEGORY_CONTROL_PLANE = Object.freeze({
        build: BUILD,
        load: loadCategories,
        open: openCategoryControl
    });
})();