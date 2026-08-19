/* Stage P2.11 — read-only entitlement origin visibility for DZ Control Plane. */
(function () {
    'use strict';

    const BUILD = 'P2.11.0';
    const TAB = 'seller-entitlements';
    let active = false;
    let loadPromise = null;

    const ORIGIN_LABELS = Object.freeze({
        FREE_START: 'Start / Free',
        MANUAL_ADMIN: 'Ручной доступ',
        PROVIDER_PAID: 'Оплачен',
        TRIAL: 'Trial',
        LEGACY_INDEFINITE: 'Legacy · бессрочно',
        LEGACY_FAR_FUTURE: 'Legacy · дальний срок',
        LEGACY_TIMED: 'Legacy · срок',
        LEGACY_EXPIRED: 'Legacy · истёк',
        LEGACY_UNKNOWN: 'Legacy · неизвестно'
    });

    const WARNING_LABELS = Object.freeze({
        EXPIRY_SOURCE_NOT_AUDITED: 'Дата окончания исторически не записывалась в audit trail.',
        MANUAL_PLAN_WITHOUT_EXPIRY: 'Ручной тариф без даты окончания сохраняется как есть.',
        MANUAL_HISTORY_NOT_CURRENT: 'Есть старая ручная история другого состояния; текущий доступ сохраняется без изменений.',
        PROVIDER_HISTORY_NOT_CURRENT: 'Есть история оплаты этого тарифа, но она не подтверждает текущий срок доступа.',
        PROVIDER_HISTORY_PLAN_MISMATCH: 'Есть история оплат другого тарифа; текущий тариф не изменяется.',
        TRIAL_HISTORY_NOT_CURRENT: 'Есть история trial этого тарифа, но она не подтверждает текущий срок доступа.',
        TRIAL_EVIDENCE_UNAVAILABLE: 'История trial пока недоступна; классификация частичная.',
        LEGACY_ACCESS_PRESERVE: 'Legacy-доступ защищён от автоматической нормализации.'
    });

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
        if (!value) return 'Без срока';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return 'Дата неизвестна';
        return date.toLocaleDateString('ru-RU', {
            day: '2-digit', month: 'short', year: 'numeric'
        });
    }

    async function readSnapshot() {
        if (typeof window.apiJson !== 'function') throw new Error('API клиент недоступен');
        const initData = typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
        if (!initData) throw new Error('Откройте Control Plane через Telegram');
        const result = await window.apiJson('/control/entitlements/inspect', {
            method: 'POST',
            timeoutMs: 15000,
            json: { init_data: initData }
        });
        const data = result && result.data ? result.data : {};
        if (!result || !result.ok || data.ok === false) {
            throw new Error(clean(data.error, 240) || 'Не удалось получить источники доступа');
        }
        return data;
    }

    function install() {
        if (!document.body || !document.body.classList.contains('superadmin-app')) return;
        if (window.DZ_ENTITLEMENT_ORIGIN) return;
        const dock = document.getElementById('superadminControlDock');
        const main = document.getElementById('mainContent');
        if (!dock || !main) return;
        const previousSwitch = typeof window.switchTab === 'function' ? window.switchTab : null;
        const previousRefresh = typeof window.refreshCurrentTab === 'function' ? window.refreshCurrentTab : null;
        if (!previousSwitch || !previousRefresh) return;

        const navButton = el('button', 'superadmin-tab-button');
        navButton.type = 'button';
        navButton.dataset.tab = TAB;
        navButton.appendChild(icon('badge-check'));
        navButton.appendChild(el('span', '', 'Доступ'));
        dock.appendChild(navButton);

        const panel = el('section', 'superadmin-tab-panel dz-entitlement-panel');
        panel.id = 'tab-' + TAB;

        const intro = el('div', 'dz-entitlement-intro');
        const introIcon = el('span', 'dz-entitlement-intro-icon');
        introIcon.appendChild(icon('shield-check'));
        const introCopy = el('div', 'dz-entitlement-intro-copy');
        introCopy.appendChild(el('strong', '', 'Entitlement Origin & Safety'));
        introCopy.appendChild(el(
            'span', '',
            'Только чтение: показывает, откуда взялся текущий тариф. Ничего не меняет и не нормализует.'
        ));
        intro.append(introIcon, introCopy);
        panel.appendChild(intro);

        const status = el('div', 'dz-entitlement-status');
        status.hidden = true;
        status.setAttribute('role', 'status');
        panel.appendChild(status);

        const summary = el('div', 'dz-entitlement-summary');
        panel.appendChild(summary);

        const list = el('div', 'dz-entitlement-list');
        panel.appendChild(list);
        main.appendChild(panel);

        function announce(message, kind) {
            status.textContent = String(message || '');
            status.dataset.kind = kind || '';
            status.hidden = !message;
        }

        function renderSummary(data) {
            summary.replaceChildren();
            const origins = data && data.summary && data.summary.origins ? data.summary.origins : {};
            const cards = [
                ['Всего', String(data && data.summary ? data.summary.seller_count || 0 : 0)],
                ['Ручные', String(origins.MANUAL_ADMIN || 0)],
                ['Legacy', String(
                    (origins.LEGACY_INDEFINITE || 0) +
                    (origins.LEGACY_FAR_FUTURE || 0) +
                    (origins.LEGACY_TIMED || 0) +
                    (origins.LEGACY_EXPIRED || 0) +
                    (origins.LEGACY_UNKNOWN || 0)
                )],
                ['Оплата / Trial', String((origins.PROVIDER_PAID || 0) + (origins.TRIAL || 0))]
            ];
            cards.forEach(function (entry) {
                const card = el('div', 'dz-entitlement-summary-card');
                card.appendChild(el('strong', '', entry[1]));
                card.appendChild(el('span', '', entry[0]));
                summary.appendChild(card);
            });
        }

        function evidenceText(seller) {
            const evidence = seller && seller.evidence ? seller.evidence : {};
            if (seller.origin === 'MANUAL_ADMIN') {
                return evidence.changed_at ? 'План выдан суперадмином · ' + formatDate(evidence.changed_at) : 'План выдан суперадмином';
            }
            if (seller.origin === 'PROVIDER_PAID') {
                const provider = clean(evidence.provider, 48) || 'provider';
                return 'Подтверждено оплатой · ' + provider;
            }
            if (seller.origin === 'TRIAL') {
                return 'Trial · ' + clean(evidence.trial_kind, 40);
            }
            if (seller.origin === 'FREE_START') return 'Бесплатный доступ';
            return 'Старый доступ: источник не доказан — сохраняем без изменений';
        }

        function renderSeller(seller) {
            const card = el('article', 'dz-entitlement-card');
            const top = el('div', 'dz-entitlement-card-top');
            const identity = el('div', 'dz-entitlement-identity');
            identity.appendChild(el('strong', '', clean(seller.shop_name, 100) || 'Магазин'));
            identity.appendChild(el('span', '', 'Seller #' + clean(seller.id, 24)));
            const badge = el('span', 'dz-entitlement-badge', ORIGIN_LABELS[seller.origin] || seller.origin || 'Unknown');
            badge.dataset.origin = clean(seller.origin, 40);
            top.append(identity, badge);
            card.appendChild(top);

            const plan = el('div', 'dz-entitlement-plan-row');
            plan.appendChild(el('strong', '', clean(seller.plan, 32) || 'start'));
            plan.appendChild(el('span', '', formatDate(seller.plan_expires_at)));
            card.appendChild(plan);
            card.appendChild(el('p', 'dz-entitlement-evidence', evidenceText(seller)));

            const warnings = Array.isArray(seller.warnings) ? seller.warnings : [];
            warnings.forEach(function (code) {
                const copy = WARNING_LABELS[code];
                if (copy) card.appendChild(el('div', 'dz-entitlement-warning', copy));
            });
            return card;
        }

        function render(data) {
            renderSummary(data);
            list.replaceChildren();
            const sellers = Array.isArray(data.sellers) ? data.sellers : [];
            sellers.forEach(function (seller) { list.appendChild(renderSeller(seller)); });
            if (!sellers.length) list.appendChild(el('div', 'dz-entitlement-empty', 'Продавцов пока нет'));

            const evidence = data.evidence_availability || {};
            if (evidence.trial_history === false) {
                announce('Trial migration пока не применена: текущие данные сохранены, trial-доказательство отмечено как недоступное.', 'warning');
            } else {
                announce('', '');
            }
            renderIcons();
        }

        async function load(force) {
            if (loadPromise && !force) return loadPromise;
            announce('Проверяем происхождение доступов…', '');
            loadPromise = readSnapshot()
                .then(render)
                .catch(function (error) {
                    announce(error.message || 'Не удалось загрузить данные', 'error');
                    throw error;
                })
                .finally(function () { loadPromise = null; });
            return loadPromise;
        }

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
            if (title) title.textContent = 'Доступ продавцов';
            if (subtitle) subtitle.textContent = 'Источник тарифа и защита legacy/manual доступов.';
            load(false).catch(function () {});
            renderIcons();
        }

        window.switchTab = function (tab) {
            if (tab === TAB) {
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
        navButton.addEventListener('click', function () { window.switchTab(TAB); });

        window.DZ_ENTITLEMENT_ORIGIN = Object.freeze({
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
        if (attempt < 100) window.setTimeout(function () { boot(attempt + 1); }, 50);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { boot(0); }, { once: true });
    } else {
        boot(0);
    }
})();
