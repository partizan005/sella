/* Stage P2.12C — DZ merchandising collections Control Plane UI.
 * Superadmin-only presentation over trusted backend mutations.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12C.0';
    const TAB = 'merchandising-collections';
    const MAX_PRODUCTS = 24;
    let active = false;
    let collections = [];
    let catalog = [];
    let editing = null;
    let selectedIds = [];
    let loadInFlight = null;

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

    function haptic(kind) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (kind === 'success' || kind === 'error') feedback.notificationOccurred(kind);
            else feedback.selectionChanged();
        } catch (_) {}
    }

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '').trim()
            : '';
    }

    function money(value) {
        const number = Number(value || 0);
        if (!Number.isFinite(number)) return '';
        return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(number) + ' ₽';
    }

    function normalizeCatalogPayload(data) {
        const candidates = [
            data && data.products,
            data && data.catalog,
            data && data.items,
            data
        ];
        const rows = candidates.find(Array.isArray) || [];
        return rows
            .filter(function (row) { return row && row.id != null; })
            .map(function (row) {
                return {
                    id: String(row.id),
                    name: String(row.name || 'Товар').trim(),
                    brand: String(row.brand || '').trim(),
                    category: String(row.category || '').trim(),
                    price: Number(row.price || 0)
                };
            });
    }

    function toLocalInput(value) {
        const raw = String(value || '').trim();
        if (!raw) return '';
        const date = new Date(raw);
        if (Number.isNaN(date.getTime())) return '';
        const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
        return local.toISOString().slice(0, 16);
    }

    function fromLocalInput(value) {
        const raw = String(value || '').trim();
        if (!raw) return null;
        const date = new Date(raw);
        return Number.isNaN(date.getTime()) ? null : date.toISOString();
    }

    function defaultPosition() {
        if (!collections.length) return 10;
        return Math.min(10000, Math.max.apply(Math, collections.map(function (row) { return Number(row.position || 0); })) + 10);
    }

    function newKey() {
        return 'home-' + Date.now().toString(36);
    }

    function install() {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (window.DZ_MERCHANDISING_CONTROL_PLANE) return;
        const dock = document.getElementById('superadminControlDock');
        const main = document.getElementById('mainContent');
        if (!dock || !main || typeof window.switchTab !== 'function' || typeof window.refreshCurrentTab !== 'function') return;

        const originalSwitchTab = window.switchTab;
        const originalRefresh = window.refreshCurrentTab;

        const nav = element('button', 'superadmin-tab-button');
        nav.type = 'button';
        nav.dataset.tab = TAB;
        nav.append(icon('layout-grid'), element('span', '', 'Подборки'));
        dock.appendChild(nav);

        const panel = element('section', 'superadmin-tab-panel dz-merch-control-panel');
        panel.id = 'tab-' + TAB;
        panel.setAttribute('aria-labelledby', 'pageTitle');

        const intro = element('div', 'dz-merch-control-intro');
        const introIcon = element('span', 'dz-merch-control-intro-icon');
        introIcon.appendChild(icon('sparkles'));
        const introCopy = element('div', 'dz-merch-control-intro-copy');
        introCopy.appendChild(element('strong', '', 'Подборки главной'));
        introCopy.appendChild(element('span', '', 'До 4 активных коллекций. Состав и порядок меняются без deploy.'));
        const add = element('button', 'dz-merch-control-add', 'Новая');
        add.type = 'button';
        add.prepend(icon('plus'));
        intro.append(introIcon, introCopy, add);
        panel.appendChild(intro);

        const status = element('div', 'dz-merch-control-status');
        status.hidden = true;
        status.setAttribute('role', 'status');
        panel.appendChild(status);

        const list = element('div', 'dz-merch-control-list');
        panel.appendChild(list);
        main.appendChild(panel);

        const overlay = element('div', 'dz-merch-editor-overlay');
        overlay.hidden = true;
        overlay.setAttribute('aria-hidden', 'true');
        const sheet = element('section', 'dz-merch-editor-sheet');
        sheet.setAttribute('role', 'dialog');
        sheet.setAttribute('aria-modal', 'true');
        sheet.setAttribute('aria-labelledby', 'dzMerchEditorTitle');
        sheet.appendChild(element('div', 'dz-merch-editor-handle'));

        const header = element('header', 'dz-merch-editor-header');
        const headCopy = element('div');
        headCopy.appendChild(element('span', 'dz-merch-editor-eyebrow', 'Главная'));
        const editorTitle = element('h2', '', 'Подборка');
        editorTitle.id = 'dzMerchEditorTitle';
        headCopy.appendChild(editorTitle);
        const close = element('button', 'dz-merch-editor-close');
        close.type = 'button';
        close.setAttribute('aria-label', 'Закрыть');
        close.appendChild(icon('x'));
        header.append(headCopy, close);
        sheet.appendChild(header);

        const body = element('div', 'dz-merch-editor-body');
        const fields = element('div', 'dz-merch-editor-fields');

        function field(labelText, input) {
            const label = element('label', 'dz-merch-field');
            label.append(element('span', '', labelText), input);
            fields.appendChild(label);
            return input;
        }

        const titleInput = document.createElement('input');
        titleInput.maxLength = 80;
        titleInput.placeholder = 'Для подарка';
        field('Название', titleInput);

        const subtitleInput = document.createElement('textarea');
        subtitleInput.maxLength = 180;
        subtitleInput.rows = 2;
        subtitleInput.placeholder = 'Короткое объяснение подборки';
        field('Подзаголовок', subtitleInput);

        const positionInput = document.createElement('input');
        positionInput.type = 'number';
        positionInput.min = '0';
        positionInput.max = '10000';
        positionInput.inputMode = 'numeric';
        field('Порядок на главной', positionInput);

        const schedule = element('div', 'dz-merch-schedule');
        const startInput = document.createElement('input');
        startInput.type = 'datetime-local';
        field('Показывать с', startInput);
        const endInput = document.createElement('input');
        endInput.type = 'datetime-local';
        field('Скрыть после', endInput);
        fields.appendChild(schedule);

        const activeLabel = element('label', 'dz-merch-active-row');
        const activeCopy = element('span');
        activeCopy.append(element('strong', '', 'Показывать на главной'), element('small', '', 'Активной подборке нужно минимум 2 товара'));
        const activeInput = document.createElement('input');
        activeInput.type = 'checkbox';
        const activeSwitch = element('span', 'dz-merch-switch');
        activeLabel.append(activeCopy, activeInput, activeSwitch);
        fields.appendChild(activeLabel);
        body.appendChild(fields);

        const selectedBlock = element('section', 'dz-merch-selected-block');
        const selectedHead = element('div', 'dz-merch-block-head');
        selectedHead.appendChild(element('strong', '', 'Выбранные товары'));
        const selectedCount = element('span', '', '0 / ' + MAX_PRODUCTS);
        selectedHead.appendChild(selectedCount);
        const selectedList = element('div', 'dz-merch-selected-list');
        selectedBlock.append(selectedHead, selectedList);
        body.appendChild(selectedBlock);

        const catalogBlock = element('section', 'dz-merch-catalog-block');
        const catalogHead = element('div', 'dz-merch-block-head');
        catalogHead.appendChild(element('strong', '', 'Каталог DZ'));
        const search = document.createElement('input');
        search.className = 'dz-merch-product-search';
        search.type = 'search';
        search.placeholder = 'Найти товар или бренд';
        const catalogList = element('div', 'dz-merch-catalog-list');
        catalogBlock.append(catalogHead, search, catalogList);
        body.appendChild(catalogBlock);
        sheet.appendChild(body);

        const actions = element('footer', 'dz-merch-editor-actions');
        const archive = element('button', 'dz-merch-archive-button', 'Архивировать');
        archive.type = 'button';
        const cancel = element('button', 'dz-merch-secondary-button', 'Отмена');
        cancel.type = 'button';
        const save = element('button', 'dz-merch-primary-button', 'Сохранить');
        save.type = 'button';
        actions.append(archive, cancel, save);
        sheet.appendChild(actions);
        overlay.appendChild(sheet);
        document.body.appendChild(overlay);

        function announce(message, kind) {
            status.textContent = String(message || '');
            status.dataset.kind = kind || '';
            status.hidden = !message;
        }

        function productById(id) {
            return catalog.find(function (item) { return item.id === String(id); }) || null;
        }

        function selectedProductRow(product, index) {
            const row = element('div', 'dz-merch-selected-row');
            const copy = element('div');
            copy.appendChild(element('strong', '', product ? product.name : 'Товар #' + selectedIds[index]));
            copy.appendChild(element('small', '', product ? [product.brand, money(product.price)].filter(Boolean).join(' · ') : 'ID ' + selectedIds[index]));
            const controls = element('div', 'dz-merch-selected-controls');
            const up = element('button');
            up.type = 'button';
            up.setAttribute('aria-label', 'Поднять выше');
            up.appendChild(icon('chevron-up'));
            up.disabled = index === 0;
            up.addEventListener('click', function () {
                if (index <= 0) return;
                const temp = selectedIds[index - 1];
                selectedIds[index - 1] = selectedIds[index];
                selectedIds[index] = temp;
                haptic();
                renderSelected();
            });
            const down = element('button');
            down.type = 'button';
            down.setAttribute('aria-label', 'Опустить ниже');
            down.appendChild(icon('chevron-down'));
            down.disabled = index === selectedIds.length - 1;
            down.addEventListener('click', function () {
                if (index >= selectedIds.length - 1) return;
                const temp = selectedIds[index + 1];
                selectedIds[index + 1] = selectedIds[index];
                selectedIds[index] = temp;
                haptic();
                renderSelected();
            });
            const remove = element('button');
            remove.type = 'button';
            remove.setAttribute('aria-label', 'Убрать товар');
            remove.appendChild(icon('x'));
            remove.addEventListener('click', function () {
                selectedIds.splice(index, 1);
                haptic();
                renderSelected();
                renderCatalog(search.value);
            });
            controls.append(up, down, remove);
            row.append(copy, controls);
            return row;
        }

        function renderSelected() {
            selectedList.replaceChildren();
            selectedCount.textContent = selectedIds.length + ' / ' + MAX_PRODUCTS;
            if (!selectedIds.length) {
                selectedList.appendChild(element('div', 'dz-merch-empty', 'Добавьте товары из каталога ниже.'));
            } else {
                selectedIds.forEach(function (id, index) {
                    selectedList.appendChild(selectedProductRow(productById(id), index));
                });
            }
            renderIcons();
        }

        function renderCatalog(query) {
            const normalized = String(query || '').trim().toLowerCase();
            const rows = catalog.filter(function (product) {
                if (!normalized) return true;
                return [product.name, product.brand, product.category, product.id]
                    .join(' ')
                    .toLowerCase()
                    .includes(normalized);
            }).slice(0, 100);
            catalogList.replaceChildren();
            if (!rows.length) {
                catalogList.appendChild(element('div', 'dz-merch-empty', 'Ничего не найдено.'));
                return;
            }
            rows.forEach(function (product) {
                const chosen = selectedIds.includes(product.id);
                const row = element('button', 'dz-merch-product-row' + (chosen ? ' is-selected' : ''));
                row.type = 'button';
                const copy = element('span');
                copy.appendChild(element('strong', '', product.name));
                copy.appendChild(element('small', '', [product.brand, money(product.price), product.category].filter(Boolean).join(' · ')));
                const mark = element('span', 'dz-merch-product-mark');
                mark.appendChild(icon(chosen ? 'check' : 'plus'));
                row.append(copy, mark);
                row.addEventListener('click', function () {
                    const index = selectedIds.indexOf(product.id);
                    if (index >= 0) selectedIds.splice(index, 1);
                    else if (selectedIds.length < MAX_PRODUCTS) selectedIds.push(product.id);
                    else {
                        announce('В одной подборке максимум ' + MAX_PRODUCTS + ' товара.', 'error');
                        haptic('error');
                        return;
                    }
                    haptic();
                    renderSelected();
                    renderCatalog(search.value);
                });
                catalogList.appendChild(row);
            });
            renderIcons();
        }

        function renderList() {
            list.replaceChildren();
            if (!collections.length) {
                list.appendChild(element('div', 'dz-merch-empty dz-merch-empty-card', 'Подборок пока нет. Создайте первую — например «Для подарка».'));
                return;
            }
            collections.forEach(function (row) {
                const card = element('article', 'dz-merch-control-card');
                const state = element('span', 'dz-merch-control-state ' + (row.is_active ? 'is-active' : 'is-inactive'), row.is_active ? 'На главной' : 'Скрыта');
                const copy = element('div', 'dz-merch-control-card-copy');
                copy.appendChild(element('strong', '', row.title || 'Без названия'));
                if (row.subtitle) copy.appendChild(element('span', '', row.subtitle));
                copy.appendChild(element('small', '', (Array.isArray(row.product_ids) ? row.product_ids.length : 0) + ' товаров · позиция ' + Number(row.position || 0)));
                const edit = element('button', 'dz-merch-control-edit', 'Изменить');
                edit.type = 'button';
                edit.prepend(icon('pencil'));
                edit.addEventListener('click', function () { openEditor(row); });
                card.append(state, copy, edit);
                list.appendChild(card);
            });
            renderIcons();
        }

        async function loadData(force) {
            if (loadInFlight && !force) return loadInFlight;
            announce('Обновляем подборки…', 'loading');
            loadInFlight = (async function () {
                const controlResult = await window.apiJson('/control/merchandising/collections/list', {
                    method: 'POST',
                    timeoutMs: 10000,
                    json: { init_data: initData() }
                });
                if (!controlResult.ok) {
                    const error = new Error((controlResult.data && controlResult.data.error) || 'Не удалось загрузить подборки');
                    error.code = controlResult.data && controlResult.data.code;
                    throw error;
                }
                collections = (Array.isArray(controlResult.data && controlResult.data.collections) ? controlResult.data.collections : [])
                    .filter(function (row) { return row && row.id; })
                    .sort(function (a, b) { return Number(a.position || 0) - Number(b.position || 0); });

                const catalogResult = await window.apiJson('/public-catalog', { method: 'GET', timeoutMs: 10000 });
                if (!catalogResult.ok) throw new Error('Не удалось загрузить каталог для выбора товаров');
                catalog = normalizeCatalogPayload(catalogResult.data);
                renderList();
                announce('Подборки управляются без deploy. Активных — максимум 4.', 'success');
                return collections;
            })().catch(function (error) {
                console.error('[dz-merch-control] load failed', error);
                if (error.code === 'COLLECTION_SCHEMA_NOT_READY') {
                    announce('Схема P2.12C ещё не применена. Это ожидаемо до release после Platega hold.', 'error');
                } else {
                    announce(error.message || 'Не удалось загрузить подборки', 'error');
                }
                list.replaceChildren(element('div', 'dz-merch-empty dz-merch-empty-card', 'Подборки сейчас недоступны.'));
                return [];
            }).finally(function () { loadInFlight = null; });
            return loadInFlight;
        }

        function openEditor(row) {
            editing = row || null;
            selectedIds = (row && Array.isArray(row.product_ids) ? row.product_ids : []).map(String).slice(0, MAX_PRODUCTS);
            editorTitle.textContent = row ? 'Редактировать подборку' : 'Новая подборка';
            titleInput.value = row ? row.title || '' : '';
            subtitleInput.value = row ? row.subtitle || '' : '';
            positionInput.value = String(row ? Number(row.position || 0) : defaultPosition());
            activeInput.checked = row ? row.is_active === true : false;
            startInput.value = row ? toLocalInput(row.starts_at) : '';
            endInput.value = row ? toLocalInput(row.ends_at) : '';
            archive.hidden = !row;
            archive.dataset.confirm = '';
            archive.textContent = 'Архивировать';
            search.value = '';
            renderSelected();
            renderCatalog('');
            overlay.hidden = false;
            overlay.setAttribute('aria-hidden', 'false');
            document.body.classList.add('dz-merch-editor-open');
            requestAnimationFrame(function () { overlay.classList.add('is-visible'); });
            haptic();
            renderIcons();
        }

        function closeEditor() {
            overlay.classList.remove('is-visible');
            overlay.setAttribute('aria-hidden', 'true');
            document.body.classList.remove('dz-merch-editor-open');
            window.setTimeout(function () { overlay.hidden = true; }, 220);
            editing = null;
            selectedIds = [];
        }

        async function saveEditor() {
            const title = titleInput.value.trim();
            if (!title) {
                announce('Укажите название подборки.', 'error');
                titleInput.focus();
                return;
            }
            if (activeInput.checked && selectedIds.length < 2) {
                announce('Для активной подборки выберите минимум 2 товара.', 'error');
                return;
            }
            const start = fromLocalInput(startInput.value);
            const end = fromLocalInput(endInput.value);
            if (start && end && new Date(end) <= new Date(start)) {
                announce('Дата окончания должна быть позже даты начала.', 'error');
                return;
            }
            save.disabled = true;
            save.textContent = 'Сохраняем…';
            try {
                const result = await window.apiJson('/control/merchandising/collections/save', {
                    method: 'POST',
                    timeoutMs: 15000,
                    json: {
                        init_data: initData(),
                        id: editing ? editing.id : null,
                        expected_version: editing ? editing.version : 0,
                        key: editing ? editing.key : newKey(),
                        title: title,
                        subtitle: subtitleInput.value,
                        product_ids: selectedIds.slice(),
                        position: Number(positionInput.value || 0),
                        is_active: activeInput.checked,
                        starts_at: start,
                        ends_at: end
                    }
                });
                if (!result.ok) {
                    const error = new Error((result.data && result.data.error) || 'Не удалось сохранить подборку');
                    error.code = result.data && result.data.code;
                    throw error;
                }
                closeEditor();
                await loadData(true);
                announce('Подборка сохранена. Deploy не требуется.', 'success');
                haptic('success');
            } catch (error) {
                console.error('[dz-merch-control] save failed', error);
                if (error.code === 'VERSION_CONFLICT') await loadData(true);
                announce(error.message || 'Не удалось сохранить подборку', 'error');
                haptic('error');
            } finally {
                save.disabled = false;
                save.textContent = 'Сохранить';
            }
        }

        async function archiveEditor() {
            if (!editing) return;
            if (archive.dataset.confirm !== 'yes') {
                archive.dataset.confirm = 'yes';
                archive.textContent = 'Нажмите ещё раз';
                haptic();
                window.setTimeout(function () {
                    if (archive.dataset.confirm === 'yes') {
                        archive.dataset.confirm = '';
                        archive.textContent = 'Архивировать';
                    }
                }, 3000);
                return;
            }
            archive.disabled = true;
            archive.textContent = 'Архивируем…';
            try {
                const result = await window.apiJson('/control/merchandising/collections/archive', {
                    method: 'POST',
                    timeoutMs: 12000,
                    json: {
                        init_data: initData(),
                        id: editing.id,
                        expected_version: editing.version
                    }
                });
                if (!result.ok) {
                    const error = new Error((result.data && result.data.error) || 'Не удалось архивировать подборку');
                    error.code = result.data && result.data.code;
                    throw error;
                }
                closeEditor();
                await loadData(true);
                announce('Подборка перенесена в архив.', 'success');
                haptic('success');
            } catch (error) {
                if (error.code === 'VERSION_CONFLICT') await loadData(true);
                announce(error.message || 'Не удалось архивировать подборку', 'error');
                haptic('error');
            } finally {
                archive.disabled = false;
                archive.dataset.confirm = '';
                archive.textContent = 'Архивировать';
            }
        }

        function openTab() {
            active = true;
            document.querySelectorAll('.superadmin-tab-panel').forEach(function (node) {
                node.classList.toggle('active', node === panel);
                node.hidden = node !== panel;
            });
            document.querySelectorAll('.superadmin-tab-button').forEach(function (button) {
                const selected = button === nav;
                button.classList.toggle('active', selected);
                if (selected) button.setAttribute('aria-current', 'page');
                else button.removeAttribute('aria-current');
            });
            const eyebrow = document.getElementById('pageEyebrow');
            const title = document.getElementById('pageTitle');
            const subtitle = document.getElementById('pageSubtitle');
            if (eyebrow) eyebrow.textContent = 'Контент';
            if (title) title.textContent = 'Подборки';
            if (subtitle) subtitle.textContent = 'Управляемые коллекции товаров на главной DZ.';
            loadData(false);
            renderIcons();
        }

        search.addEventListener('input', function () { renderCatalog(search.value); });
        add.addEventListener('click', function () { openEditor(null); });
        close.addEventListener('click', closeEditor);
        cancel.addEventListener('click', closeEditor);
        save.addEventListener('click', saveEditor);
        archive.addEventListener('click', archiveEditor);
        overlay.addEventListener('click', function (event) { if (event.target === overlay) closeEditor(); });
        nav.addEventListener('click', function () { window.switchTab(TAB); });

        window.switchTab = function (tab) {
            if (tab === TAB) {
                openTab();
                return;
            }
            active = false;
            return originalSwitchTab.apply(this, arguments);
        };
        window.refreshCurrentTab = function () {
            if (active) return loadData(true);
            return originalRefresh.apply(this, arguments);
        };

        window.DZ_MERCHANDISING_CONTROL_PLANE = Object.freeze({
            build: BUILD,
            open: openTab,
            refresh: function () { return loadData(true); }
        });
        renderIcons();
    }

    function boot(attempt) {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (
            typeof window.switchTab === 'function'
            && typeof window.refreshCurrentTab === 'function'
            && typeof window.apiJson === 'function'
        ) {
            install();
            return;
        }
        if (attempt < 80) window.setTimeout(function () { boot(attempt + 1); }, 50);
    }

    function ready() { boot(0); }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready, { once: true });
    else ready();
})();