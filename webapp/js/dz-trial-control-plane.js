/* Stage P2.7 — seller trial Control Plane.
 * Superadmin-only UI. All reads/writes go through trusted API routes.
 */
(function () {
    'use strict';

    const BUILD = 'P2.7.0';
    let active = false;
    let settings = null;
    let sellers = [];
    let loadPromise = null;

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }

    function icon(name) {
        const node = el('i');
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

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 300);
    }

    function formatDate(value) {
        if (!value) return '—';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return '—';
        return date.toLocaleString('ru-RU', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    }

    async function post(path, payload) {
        if (typeof window.apiJson !== 'function') {
            throw new Error('API клиент недоступен');
        }
        const initData = typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
        if (!initData) throw new Error('Откройте Control Plane через Telegram');

        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: 15000,
            json: {
                init_data: initData,
                ...(payload || {})
            }
        });
        const data = result && result.data ? result.data : {};
        if (!result || !result.ok || data.ok === false) {
            const error = new Error(clean(data.error, 240) || 'Ошибка сервера');
            error.code = clean(data.code, 80);
            throw error;
        }
        return data;
    }

    function install() {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (window.DZ_TRIAL_CONTROL) return;

        const dock = document.getElementById('superadminControlDock');
        const main = document.getElementById('mainContent');
        if (!dock || !main) return;

        const previousSwitch = typeof window.switchTab === 'function'
            ? window.switchTab
            : null;
        const previousRefresh = typeof window.refreshCurrentTab === 'function'
            ? window.refreshCurrentTab
            : null;
        if (!previousSwitch || !previousRefresh) return;

        const navButton = el('button', 'superadmin-tab-button');
        navButton.type = 'button';
        navButton.dataset.tab = 'seller-trials';
        navButton.appendChild(icon('timer-reset'));
        navButton.appendChild(el('span', '', 'Пробный доступ'));
        dock.appendChild(navButton);

        const panel = el('section', 'superadmin-tab-panel dz-trial-control-panel');
        panel.id = 'tab-seller-trials';

        const intro = el('div', 'dz-trial-intro');
        const introIcon = el('span', 'dz-trial-intro-icon');
        introIcon.appendChild(icon('shield-check'));
        const introCopy = el('div', 'dz-trial-intro-copy');
        introCopy.appendChild(el('strong', '', 'Seller Subscription Lifecycle'));
        introCopy.appendChild(el(
            'span',
            '',
            'Автоматический Business trial для новых продавцов и ручной Founding trial — без deploy.'
        ));
        intro.append(introIcon, introCopy);
        panel.appendChild(intro);

        const status = el('div', 'dz-trial-status');
        status.hidden = true;
        status.setAttribute('role', 'status');
        panel.appendChild(status);

        const settingsCard = el('section', 'dz-trial-card');
        settingsCard.appendChild(el('h3', '', 'Автоматический trial'));

        const enabledRow = el('label', 'dz-trial-switch-row');
        const enabledCopy = el('span', 'dz-trial-setting-copy');
        enabledCopy.appendChild(el('strong', '', 'Выдавать Business trial автоматически'));
        enabledCopy.appendChild(el('small', '', 'Стартует при первой успешной публикации товара.'));
        const enabledInput = el('input');
        enabledInput.type = 'checkbox';
        enabledInput.id = 'dzTrialAutoEnabled';
        enabledRow.append(enabledCopy, enabledInput);
        settingsCard.appendChild(enabledRow);

        const grid = el('div', 'dz-trial-grid');
        const standardField = el('label', 'dz-trial-field');
        standardField.appendChild(el('span', '', 'Обычный trial, дней'));
        const standardInput = el('input');
        standardInput.type = 'number';
        standardInput.min = '1';
        standardInput.max = '90';
        standardInput.inputMode = 'numeric';
        standardField.appendChild(standardInput);

        const foundingField = el('label', 'dz-trial-field');
        foundingField.appendChild(el('span', '', 'Founding trial, дней'));
        const foundingInput = el('input');
        foundingInput.type = 'number';
        foundingInput.min = '1';
        foundingInput.max = '180';
        foundingInput.inputMode = 'numeric';
        foundingField.appendChild(foundingInput);
        grid.append(standardField, foundingField);
        settingsCard.appendChild(grid);

        const boundary = el('div', 'dz-trial-boundary');
        settingsCard.appendChild(boundary);

        const saveButton = el('button', 'dz-trial-primary', 'Сохранить настройки');
        saveButton.type = 'button';
        settingsCard.appendChild(saveButton);
        panel.appendChild(settingsCard);

        const foundingCard = el('section', 'dz-trial-card');
        foundingCard.appendChild(el('h3', '', 'Founding Seller'));
        foundingCard.appendChild(el(
            'p',
            'dz-trial-help',
            'Выдаётся вручную один раз. Активный оплаченный или ручной будущий тариф не перезаписывается.'
        ));

        const sellerSelect = el('select', 'dz-trial-select');
        sellerSelect.setAttribute('aria-label', 'Продавец для Founding trial');
        foundingCard.appendChild(sellerSelect);

        const grantButton = el('button', 'dz-trial-secondary', 'Выдать Founding trial');
        grantButton.type = 'button';
        foundingCard.appendChild(grantButton);
        panel.appendChild(foundingCard);

        const statsCard = el('section', 'dz-trial-card dz-trial-summary-card');
        const statsTitle = el('h3', '', 'Состояние');
        const statsBody = el('div', 'dz-trial-summary');
        statsCard.append(statsTitle, statsBody);
        panel.appendChild(statsCard);

        main.appendChild(panel);

        function announce(message, kind) {
            status.textContent = String(message || '');
            status.dataset.kind = kind || '';
            status.hidden = !message;
        }

        function renderSellerOptions() {
            sellerSelect.replaceChildren();
            const placeholder = el('option', '', 'Выберите продавца');
            placeholder.value = '';
            sellerSelect.appendChild(placeholder);

            sellers.forEach(function (seller) {
                const option = el('option');
                option.value = String(seller.id || '');
                const trialLabel = seller.trial
                    ? ` · trial ${seller.trial.trial_kind}`
                    : '';
                const expiry = seller.plan_expires_at
                    ? ` · до ${formatDate(seller.plan_expires_at)}`
                    : '';
                option.textContent =
                    `${clean(seller.shop_name, 80)} · ${clean(seller.plan, 20)}${expiry}${trialLabel}`;
                sellerSelect.appendChild(option);
            });
        }

        function renderSettings() {
            if (!settings) return;
            enabledInput.checked = settings.auto_trial_enabled === true;
            standardInput.value = String(settings.standard_trial_days || 14);
            foundingInput.value = String(settings.founding_trial_days || 60);
            boundary.textContent =
                `План: Business · новые продавцы с ${formatDate(settings.standard_eligible_from)} · версия ${settings.version}`;
        }

        function renderSummary(grantCount) {
            const activeTrials = sellers.filter(function (seller) {
                if (!seller.trial || seller.trial.revoked_at) return false;
                const expires = new Date(seller.trial.expires_at || 0);
                return !Number.isNaN(expires.getTime()) && expires.getTime() > Date.now();
            }).length;
            statsBody.replaceChildren();
            [
                ['Всего выдано', String(grantCount || 0)],
                ['Активных сейчас', String(activeTrials)],
                ['Автовыдача', settings && settings.auto_trial_enabled ? 'Включена' : 'Выключена']
            ].forEach(function (entry) {
                const row = el('div', 'dz-trial-summary-row');
                row.appendChild(el('span', '', entry[0]));
                row.appendChild(el('strong', '', entry[1]));
                statsBody.appendChild(row);
            });
        }

        async function load(force) {
            if (loadPromise && !force) return loadPromise;
            announce('Загружаем настройки…', '');
            loadPromise = Promise.all([
                post('/control/trials/get'),
                post('/control/trials/sellers')
            ]).then(function (results) {
                settings = results[0].settings || null;
                sellers = Array.isArray(results[1].sellers) ? results[1].sellers : [];
                renderSettings();
                renderSellerOptions();
                renderSummary(results[0].grant_count || 0);
                announce('', '');
                renderIcons();
            }).catch(function (error) {
                announce(error.message || 'Не удалось загрузить trial Control Plane', 'error');
                throw error;
            }).finally(function () {
                loadPromise = null;
            });
            return loadPromise;
        }

        saveButton.addEventListener('click', async function () {
            if (!settings || saveButton.disabled) return;
            saveButton.disabled = true;
            const oldText = saveButton.textContent;
            saveButton.textContent = 'Сохраняем…';
            try {
                const data = await post('/control/trials/save', {
                    expected_version: settings.version,
                    auto_trial_enabled: enabledInput.checked,
                    standard_trial_days: Number(standardInput.value),
                    founding_trial_days: Number(foundingInput.value)
                });
                settings = data.settings || settings;
                renderSettings();
                await load(true);
                announce('Настройки trial сохранены', 'success');
            } catch (error) {
                announce(error.message || 'Не удалось сохранить настройки', 'error');
            } finally {
                saveButton.disabled = false;
                saveButton.textContent = oldText;
            }
        });

        grantButton.addEventListener('click', async function () {
            const sellerId = String(sellerSelect.value || '');
            if (!sellerId || grantButton.disabled) {
                if (!sellerId) announce('Сначала выберите продавца', 'error');
                return;
            }
            grantButton.disabled = true;
            const oldText = grantButton.textContent;
            grantButton.textContent = 'Выдаём…';
            try {
                const data = await post('/control/trials/grant-founding', {
                    seller_id: sellerId
                });
                const name = clean(data.seller && data.seller.shop_name, 80) || 'Продавец';
                announce(`Founding trial выдан: ${name}`, 'success');
                await load(true);
            } catch (error) {
                announce(error.message || 'Не удалось выдать Founding trial', 'error');
            } finally {
                grantButton.disabled = false;
                grantButton.textContent = oldText;
            }
        });

        function openTab() {
            active = true;
            document.querySelectorAll('.superadmin-tab-panel').forEach(function (item) {
                item.classList.toggle('active', item === panel);
            });
            document.querySelectorAll('.superadmin-tab-button').forEach(function (button) {
                button.classList.toggle('active', button === navButton);
            });
            const title = document.getElementById('pageTitle');
            const subtitle = document.getElementById('pageSubtitle');
            if (title) title.textContent = 'Пробный доступ';
            if (subtitle) subtitle.textContent = 'Seller lifecycle и Founding Seller без deploy.';
            load(false).catch(function () {});
            renderIcons();
        }

        window.switchTab = function (tab) {
            if (tab === 'seller-trials') {
                openTab();
                return;
            }
            active = false;
            return previousSwitch.apply(this, arguments);
        };

        window.refreshCurrentTab = function () {
            if (active) return load(true);
            return previousRefresh.apply(this, arguments);
        };

        navButton.addEventListener('click', function () {
            window.switchTab('seller-trials');
        });

        window.DZ_TRIAL_CONTROL = Object.freeze({
            build: BUILD,
            open: openTab,
            refresh: function () { return load(true); }
        });

        renderIcons();
    }

    function boot(attempt) {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (
            document.getElementById('superadminControlDock') &&
            document.getElementById('mainContent') &&
            typeof window.switchTab === 'function' &&
            typeof window.refreshCurrentTab === 'function'
        ) {
            install();
            return;
        }
        if (attempt < 100) {
            window.setTimeout(function () { boot(attempt + 1); }, 50);
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { boot(0); }, { once: true });
    } else {
        boot(0);
    }
})();
