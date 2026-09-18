(function (root, factory) {
    const api = factory(root || null);
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root && root.document) api.install();
})(typeof window !== 'undefined' ? window : null, function (root) {
    'use strict';

    const BUILD = 'UI18C.0';

    function cleanText(value, maxLength) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, maxLength || 120);
    }

    function normalizeControlStore(raw) {
        const source = raw && typeof raw === 'object' ? raw : {};
        const merch = source.merchandising && typeof source.merchandising === 'object'
            ? source.merchandising : {};
        const position = Number(merch.position);
        const version = Number(merch.version);
        return {
            sellerId: cleanText(source.seller_id, 32),
            name: cleanText(source.shop_name, 90) || 'Магазин DZ',
            slug: cleanText(source.slug, 120),
            logo: cleanText(source.logo, 500),
            productCount: Math.max(0, Math.trunc(Number(source.product_count) || 0)),
            isVisible: merch.is_visible !== false,
            isFeatured: merch.is_featured === true,
            position: Number.isInteger(position) && position >= 0 && position <= 1000000 ? position : 1000,
            version: Number.isInteger(version) && version >= 0 ? version : 0
        };
    }

    function buildSavePayload(store, values) {
        const position = Number(values && values.position);
        return {
            seller_id: cleanText(store && store.sellerId, 32),
            is_visible: Boolean(values && values.isVisible),
            is_featured: Boolean(values && values.isFeatured),
            position: Number.isInteger(position) ? position : 1000,
            expected_version: Math.max(0, Math.trunc(Number(store && store.version) || 0))
        };
    }

    function element(tag, className, text) {
        const node = root.document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function icon(name) {
        const node = element('i');
        node.setAttribute('data-dz-icon', name);
        return node;
    }

    function safeImageUrl(value) {
        try {
            if (typeof root.safeHttpsUrl === 'function') return root.safeHttpsUrl(value) || '';
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function renderIcons() {
        try {
            if (root.DZ_ICONS && typeof root.DZ_ICONS.render === 'function') {
                root.DZ_ICONS.render(root.document || document);
            }
        } catch (_) {}
    }

    function install() {
        if (!root || !root.document || root.DZ_STORE_CONTROL_PLANE) return;
        if (!root.document.body) {
            root.document.addEventListener('DOMContentLoaded', install, { once: true });
            return;
        }
        if (!root.document.body.classList.contains('superadmin-app')) return;

        const attempt = function (count) {
            const dock = root.document.getElementById('superadminControlDock');
            const main = root.document.getElementById('mainContent');
            if (
                typeof root.switchTab !== 'function' ||
                typeof root.refreshCurrentTab !== 'function' ||
                !dock || !main
            ) {
                if (count < 100) root.setTimeout(function () { attempt(count + 1); }, 50);
                return;
            }
            mount(dock, main);
        };
        attempt(0);
    }

    function mount(dock, main) {
        if (root.DZ_STORE_CONTROL_PLANE) return;

        let active = false;
        let stores = [];
        let loadInFlight = null;
        const previousSwitchTab = root.switchTab;
        const previousRefresh = root.refreshCurrentTab;

        const nav = element('button', 'superadmin-tab-button');
        nav.type = 'button';
        nav.dataset.tab = 'stores-control';
        nav.appendChild(icon('store'));
        nav.appendChild(element('span', '', 'Магазины'));
        dock.appendChild(nav);

        const panel = element('section', 'superadmin-tab-panel dz-store-control-panel');
        panel.id = 'tab-stores-control';
        panel.hidden = true;
        panel.setAttribute('aria-labelledby', 'pageTitle');

        const intro = element('div', 'dz-store-control-intro');
        const introIcon = element('span', 'dz-store-control-intro-icon');
        introIcon.appendChild(icon('sparkles'));
        const introCopy = element('div', 'dz-store-control-intro-copy');
        introCopy.appendChild(element('strong', '', 'Витрина магазинов DZ'));
        introCopy.appendChild(element('span', '', 'Видимость, лучшие магазины и порядок применяются без frontend deploy.'));
        intro.append(introIcon, introCopy);
        panel.appendChild(intro);

        const status = element('div', 'nevo-control-status');
        status.hidden = true;
        status.setAttribute('role', 'status');
        panel.appendChild(status);

        const list = element('div', 'dz-store-control-list');
        panel.appendChild(list);
        main.appendChild(panel);

        function announce(message, kind) {
            status.textContent = String(message || '');
            status.dataset.kind = kind || '';
            status.hidden = !message;
        }

        async function request(path, payload) {
            if (typeof root.apiJson !== 'function') throw new Error('API unavailable');
            const result = await root.apiJson(path, {
                method: 'POST',
                json: payload
            });
            if (!result || !result.ok) {
                const error = new Error(result && result.data && result.data.error || 'Request failed');
                error.status = result && result.response ? result.response.status : 0;
                error.code = result && result.data ? result.data.code : '';
                throw error;
            }
            return result.data || {};
        }

        function renderList() {
            list.replaceChildren();
            if (!stores.length) {
                list.appendChild(element('div', 'superadmin-empty', 'Нет активных продавцов.'));
                return;
            }

            stores.forEach(function (store) {
                const card = element('article', 'dz-store-control-card');
                const head = element('div', 'dz-store-control-head');
                const avatar = element('span', 'dz-store-control-avatar');
                const initial = typeof window.DZ_STORE_INITIALS === 'function'
                    ? window.DZ_STORE_INITIALS(store.name)
                    : (cleanText(store.name, 1).toUpperCase() || 'D');
                avatar.textContent = initial;
                const logo = safeImageUrl(store.logo);
                if (logo) {
                    const image = element('img');
                    image.src = logo;
                    image.alt = '';
                    image.loading = 'lazy';
                    image.addEventListener('error', function () { image.remove(); }, { once: true });
                    avatar.appendChild(image);
                }
                const copy = element('div', 'dz-store-control-copy');
                copy.appendChild(element('strong', '', store.name));
                copy.appendChild(element(
                    'span',
                    '',
                    store.productCount + ' товаров' + (store.productCount === 0 ? ' · не показывается покупателям' : '')
                ));
                head.append(avatar, copy);
                card.appendChild(head);

                const visibleRow = element('label', 'dz-store-control-row');
                const visibleCopy = element('span');
                visibleCopy.appendChild(element('strong', '', 'Показывать в магазинах'));
                visibleCopy.appendChild(element('small', '', 'Управляет только витриной, не товарами продавца.'));
                const visibleInput = element('input');
                visibleInput.type = 'checkbox';
                visibleInput.checked = store.isVisible;
                visibleRow.append(visibleCopy, visibleInput);

                const featuredRow = element('label', 'dz-store-control-row');
                const featuredCopy = element('span');
                featuredCopy.appendChild(element('strong', '', 'Лучший магазин'));
                featuredCopy.appendChild(element('small', '', 'Поднимает магазин выше на Главной и в списке.'));
                const featuredInput = element('input');
                featuredInput.type = 'checkbox';
                featuredInput.checked = store.isFeatured;
                featuredInput.disabled = !store.isVisible;
                featuredRow.append(featuredCopy, featuredInput);

                visibleInput.addEventListener('change', function () {
                    if (!visibleInput.checked) featuredInput.checked = false;
                    featuredInput.disabled = !visibleInput.checked;
                });

                const positionRow = element('label', 'dz-store-control-position');
                positionRow.appendChild(element('span', '', 'Приоритет'));
                const positionInput = element('input');
                positionInput.type = 'number';
                positionInput.min = '0';
                positionInput.max = '1000000';
                positionInput.step = '1';
                positionInput.value = String(store.position);
                positionRow.appendChild(positionInput);

                const save = element('button', 'nevo-control-primary-button dz-store-control-save', 'Сохранить');
                save.type = 'button';
                save.addEventListener('click', async function () {
                    save.disabled = true;
                    announce('Сохраняю ' + store.name + '…');
                    const payload = buildSavePayload(store, {
                        isVisible: visibleInput.checked,
                        isFeatured: featuredInput.checked,
                        position: Number(positionInput.value)
                    });
                    payload.init_data = typeof root.getTelegramInitData === 'function'
                        ? root.getTelegramInitData()
                        : '';
                    try {
                        const data = await request('/control/stores/save', payload);
                        const saved = data.store && typeof data.store === 'object' ? data.store : {};
                        store.isVisible = saved.is_visible !== false;
                        store.isFeatured = saved.is_featured === true;
                        store.position = Number(saved.position);
                        store.version = Number(saved.version);
                        announce('Изменения применены без deploy.', 'success');
                    } catch (error) {
                        if (error.code === 'VERSION_CONFLICT' || error.status === 409) {
                            announce('Настройки уже изменились. Обновляю актуальное состояние…', 'error');
                            await loadStores(true);
                        } else {
                            announce(error.message || 'Не удалось сохранить магазин.', 'error');
                        }
                    } finally {
                        save.disabled = false;
                    }
                });

                card.append(visibleRow, featuredRow, positionRow, save);
                list.appendChild(card);
            });
            renderIcons();
        }

        async function loadStores(force) {
            if (loadInFlight && !force) return loadInFlight;
            announce('Загружаю магазины…');
            loadInFlight = request('/control/stores/list', {
                init_data: typeof root.getTelegramInitData === 'function'
                    ? root.getTelegramInitData()
                    : ''
            }).then(function (data) {
                stores = (Array.isArray(data.stores) ? data.stores : [])
                    .map(normalizeControlStore)
                    .filter(function (store) { return store.sellerId; });
                renderList();
                announce(stores.length ? '' : 'Нет активных продавцов.');
                return stores;
            }).catch(function (error) {
                announce(error.message || 'Не удалось загрузить магазины.', 'error');
                throw error;
            }).finally(function () {
                loadInFlight = null;
            });
            return loadInFlight;
        }

        function showTab() {
            active = true;
            root.document.querySelectorAll('.superadmin-tab-button').forEach(function (button) {
                const selected = button.dataset.tab === 'stores-control';
                button.classList.toggle('active', selected);
                if (selected) button.setAttribute('aria-current', 'page');
                else button.removeAttribute('aria-current');
            });
            root.document.querySelectorAll('.superadmin-tab-panel').forEach(function (item) {
                const selected = item === panel;
                item.classList.toggle('active', selected);
                item.hidden = !selected;
            });
            const eyebrow = root.document.getElementById('pageEyebrow');
            const title = root.document.getElementById('pageTitle');
            const subtitle = root.document.getElementById('pageSubtitle');
            if (eyebrow) eyebrow.textContent = 'Мерчандайзинг';
            if (title) title.textContent = 'Магазины';
            if (subtitle) subtitle.textContent = 'Видимость и порядок магазинов на покупательской витрине.';
            loadStores(false).catch(function () {});
            renderIcons();
        }

        root.switchTab = function (tab) {
            if (tab === 'stores-control') {
                showTab();
                return;
            }
            active = false;
            panel.classList.remove('active');
            panel.hidden = true;
            return previousSwitchTab.apply(this, arguments);
        };

        root.refreshCurrentTab = function () {
            if (active) return loadStores(true);
            return previousRefresh.apply(this, arguments);
        };

        nav.addEventListener('click', function () { root.switchTab('stores-control'); });
        root.DZ_STORE_CONTROL_PLANE = Object.freeze({
            build: BUILD,
            open: showTab,
            refresh: function () { return loadStores(true); }
        });
        renderIcons();
    }

    return Object.freeze({
        BUILD,
        cleanText,
        normalizeControlStore,
        buildSavePayload,
        install
    });
});
