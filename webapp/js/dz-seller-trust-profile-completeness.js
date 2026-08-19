/* Stage P2.12E — Seller Trust Profile Completeness.
 * Presentation only. Existing Seller Workspace endpoints remain the sole write authority.
 */
(function () {
    'use strict';

    const BUILD = 'P2.12E.0';
    const MIN_MEANINGFUL_LENGTH = 20;
    const FIELD_LIMITS = Object.freeze({
        shop_name: 100,
        instagram: 200,
        description: 500,
        delivery_info: 300,
        return_policy: 300,
        pickup_city: 50,
        pickup_address: 200
    });
    const CORE_FIELDS = Object.freeze([
        { key: 'logo', label: 'Логотип', icon: 'image', min: 1 },
        { key: 'description', label: 'Описание', icon: 'align-left', min: MIN_MEANINGFUL_LENGTH },
        { key: 'delivery_info', label: 'Доставка', icon: 'truck', min: MIN_MEANINGFUL_LENGTH },
        { key: 'return_policy', label: 'Возврат и обмен', icon: 'rotate-ccw', min: MIN_MEANINGFUL_LENGTH }
    ]);

    let installed = false;
    let openSellerLinkWrapped = false;

    function isMarketplacePage() {
        const path = String(window.location && window.location.pathname || '').toLowerCase();
        return path === '/' || path.endsWith('/index.html');
    }

    function profilePanel() {
        const root = document.getElementById('sellerWorkspacePage');
        return root && root.querySelector('[data-seller-workspace-panel="profile"]');
    }

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 1000);
    }

    function node(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text != null) element.textContent = String(text);
        return element;
    }

    function icon(name) {
        const element = document.createElement('i');
        element.setAttribute('data-lucide', name);
        element.setAttribute('aria-hidden', 'true');
        return element;
    }

    function renderIcons() {
        try {
            if (window.lucide && typeof window.lucide.createIcons === 'function') {
                window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
            } else if (typeof window.renderLucide === 'function') {
                window.renderLucide();
            }
        } catch (_) {}
    }

    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
        else console.info('[seller-trust-profile]', message);
    }

    function haptic(type) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (type === 'error') feedback.notificationOccurred('error');
            else feedback.selectionChanged();
        } catch (_) {}
    }

    function currentSeller() {
        const seller = window._currentSellerProfile;
        return seller && typeof seller === 'object' ? seller : {};
    }

    function fieldElement(name) {
        const panel = profilePanel();
        return panel ? panel.querySelector(`[data-swprofile-field="${name}"]`) : null;
    }

    function fieldValue(name) {
        const field = fieldElement(name);
        if (field) return clean(field.value, FIELD_LIMITS[name] || 1000);
        return clean(currentSeller()[name], FIELD_LIMITS[name] || 1000);
    }

    function logoValue() {
        const value = clean(currentSeller().logo, 1000);
        return /^https:\/\//i.test(value) ? value : '';
    }

    function fieldStatus(item) {
        const value = item.key === 'logo' ? logoValue() : fieldValue(item.key);
        const length = value.length;
        const complete = length >= item.min;
        let detail = 'Готово';
        if (!complete) {
            if (item.key === 'logo') detail = 'Добавьте логотип магазина';
            else if (!length) detail = `Добавьте минимум ${item.min} символов`;
            else detail = `Ещё ${item.min - length} символов для готовности`;
        }
        return { ...item, value, length, complete, detail };
    }

    function pickupStatus() {
        const city = fieldValue('pickup_city');
        const address = fieldValue('pickup_address');
        if (city && address) {
            return { state: 'done', title: 'Самовывоз настроен', detail: city };
        }
        if (!city && !address) {
            return { state: 'optional', title: 'Самовывоз не настроен', detail: 'Необязательно — добавьте, если он доступен' };
        }
        return { state: 'warning', title: 'Самовывоз заполнен не полностью', detail: 'Город и адрес нужно указать вместе' };
    }

    function prefersReducedMotion() {
        try {
            return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
        } catch (_) {
            return false;
        }
    }

    function revealField(key) {
        const panel = profilePanel();
        if (!panel) return;
        if (key === 'logo') {
            const upload = Array.from(panel.querySelectorAll('.swprofile-logo-row .seller-workspace-secondary-action'))
                .find(button => clean(button.textContent, 80).includes('логотип'));
            if (upload) {
                haptic();
                upload.click();
            }
            return;
        }
        const field = fieldElement(key);
        if (!field) return;
        try {
            field.scrollIntoView({ block: 'center', behavior: prefersReducedMotion() ? 'auto' : 'smooth' });
        } catch (_) {}
        field.focus({ preventScroll: true });
        haptic();
    }

    function makeChecklistRow(status) {
        const row = node('button', 'dz-seller-trust-check' + (status.complete ? ' is-complete' : ' is-missing'));
        row.type = 'button';
        row.dataset.dzTrustField = status.key;
        row.setAttribute('aria-label', status.complete ? `${status.label}: готово` : `Заполнить: ${status.label}`);

        const marker = node('span', 'dz-seller-trust-check-icon');
        marker.appendChild(icon(status.complete ? 'circle-check' : status.icon));

        const copy = node('span', 'dz-seller-trust-check-copy');
        copy.appendChild(node('strong', '', status.label));
        copy.appendChild(node('small', '', status.detail));
        row.append(marker, copy);

        if (!status.complete) row.appendChild(icon('chevron-right'));
        row.addEventListener('click', () => revealField(status.key));
        return row;
    }

    function completenessLabel(percent) {
        if (percent === 100) return 'Витрина заполнена';
        if (percent >= 75) return 'Почти готово';
        if (percent >= 50) return 'Есть что дополнить';
        return 'Дополните профиль';
    }

    function renderCompleteness() {
        const panel = profilePanel();
        if (!panel) return;
        const identity = panel.querySelector('[data-swprofile-identity]');
        if (!identity) return;

        const statuses = CORE_FIELDS.map(fieldStatus);
        const completeCount = statuses.filter(item => item.complete).length;
        const percent = Math.round((completeCount / CORE_FIELDS.length) * 100);
        const pickup = pickupStatus();

        let card = panel.querySelector('[data-dz-seller-trust-completeness]');
        if (!card) {
            card = node('section', 'seller-workspace-card dz-seller-trust-card');
            card.dataset.dzSellerTrustCompleteness = BUILD;
            identity.insertAdjacentElement('afterend', card);
        } else if (card.previousElementSibling !== identity) {
            identity.insertAdjacentElement('afterend', card);
        }
        card.dataset.dzCompletenessScore = String(percent);
        card.replaceChildren();

        const top = node('div', 'dz-seller-trust-top');
        const heading = node('div', 'dz-seller-trust-heading');
        heading.appendChild(node('span', 'dz-seller-trust-eyebrow', 'Готовность витрины'));
        heading.appendChild(node('strong', '', completenessLabel(percent)));
        heading.appendChild(node('small', '', 'Проверяем только информацию, которую видит покупатель.'));
        const score = node('strong', 'dz-seller-trust-score', `${percent}%`);
        top.append(heading, score);
        card.appendChild(top);

        const progress = node('div', 'dz-seller-trust-progress');
        progress.setAttribute('role', 'progressbar');
        progress.setAttribute('aria-label', 'Готовность витрины');
        progress.setAttribute('aria-valuemin', '0');
        progress.setAttribute('aria-valuemax', '100');
        progress.setAttribute('aria-valuenow', String(percent));
        const progressValue = node('span', 'dz-seller-trust-progress-value');
        progressValue.style.width = `${percent}%`;
        progress.appendChild(progressValue);
        card.appendChild(progress);

        const checklist = node('div', 'dz-seller-trust-checklist');
        statuses.forEach(status => checklist.appendChild(makeChecklistRow(status)));
        card.appendChild(checklist);

        const optional = node('div', `dz-seller-trust-optional is-${pickup.state}`);
        const optionalIcon = node('span', 'dz-seller-trust-optional-icon');
        optionalIcon.appendChild(icon(pickup.state === 'done' ? 'map-pin-check' : pickup.state === 'warning' ? 'triangle-alert' : 'map-pin'));
        const optionalCopy = node('span');
        optionalCopy.appendChild(node('strong', '', pickup.title));
        optionalCopy.appendChild(node('small', '', pickup.detail));
        optional.append(optionalIcon, optionalCopy);
        if (pickup.state === 'warning') {
            optional.setAttribute('role', 'button');
            optional.tabIndex = 0;
            const openPickup = () => revealField(fieldValue('pickup_city') ? 'pickup_address' : 'pickup_city');
            optional.addEventListener('click', openPickup);
            optional.addEventListener('keydown', event => {
                if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    openPickup();
                }
            });
        }
        card.appendChild(optional);

        if (percent < 100) {
            const firstMissing = statuses.find(item => !item.complete);
            const action = node('button', 'dz-seller-trust-action', 'Заполнить недостающее');
            action.type = 'button';
            action.addEventListener('click', () => firstMissing && revealField(firstMissing.key));
            card.appendChild(action);
        } else {
            card.appendChild(node('p', 'dz-seller-trust-ready-note', 'Основные сведения для покупателя заполнены. Самовывоз остаётся дополнительной настройкой.'));
        }

        renderIcons();
    }

    function applyFieldContracts() {
        const panel = profilePanel();
        if (!panel) return;
        Object.entries(FIELD_LIMITS).forEach(([name, limit]) => {
            const field = fieldElement(name);
            if (field) field.maxLength = limit;
        });

        const description = fieldElement('description');
        const delivery = fieldElement('delivery_info');
        const returns = fieldElement('return_policy');
        const city = fieldElement('pickup_city');
        const address = fieldElement('pickup_address');
        if (description && !description.placeholder) description.placeholder = 'Расскажите, что важно знать о магазине и ассортименте';
        if (delivery && !delivery.placeholder) delivery.placeholder = 'Например: сроки отправки, регионы и способ получения';
        if (returns && !returns.placeholder) returns.placeholder = 'Например: срок, состояние товара и порядок обмена или возврата';
        if (city && !city.placeholder) city.placeholder = 'Город';
        if (address && !address.placeholder) address.placeholder = 'Адрес магазина или точки самовывоза';

        const save = Array.from(panel.querySelectorAll('.seller-workspace-primary-button'))
            .find(button => clean(button.textContent, 100) === 'Сохранить изменения');
        if (save) save.dataset.dzTrustProfileSave = '1';
    }

    function validatePickupBeforeSave() {
        const city = fieldValue('pickup_city');
        const address = fieldValue('pickup_address');
        if ((!city && !address) || (city && address)) return true;
        const missingKey = city ? 'pickup_address' : 'pickup_city';
        toast('Для самовывоза укажите и город, и адрес — либо оставьте оба поля пустыми');
        revealField(missingKey);
        haptic('error');
        return false;
    }

    function enhanceProfile() {
        const panel = profilePanel();
        if (!panel) return;
        applyFieldContracts();
        renderCompleteness();
        document.documentElement.dataset.dzSellerTrustProfileCompleteness = BUILD;
    }

    function scheduleEnhance() {
        window.queueMicrotask(enhanceProfile);
        [120, 400, 900, 1800].forEach(delay => window.setTimeout(enhanceProfile, delay));
    }

    function wrapOpenSellerLink() {
        if (openSellerLinkWrapped || typeof window.openSellerLink !== 'function' || !window.NEVO_SELLER_PROFILE) return false;
        const original = window.openSellerLink;
        if (original.__dzP212eWrapped) {
            openSellerLinkWrapped = true;
            return true;
        }
        const wrapped = function (type) {
            const result = original.apply(this, arguments);
            if (type === 'profile') scheduleEnhance();
            return result;
        };
        wrapped.__dzP212eWrapped = true;
        wrapped.__dzP212eOriginal = original;
        window.openSellerLink = wrapped;
        openSellerLinkWrapped = true;
        return true;
    }

    function onDocumentClick(event) {
        const target = event.target && event.target.closest ? event.target.closest('[data-seller-workspace-tab="profile"], [data-dz-trust-profile-save]') : null;
        if (!target) return;
        if (target.matches('[data-seller-workspace-tab="profile"]')) {
            scheduleEnhance();
            return;
        }
        if (target.matches('[data-dz-trust-profile-save]') && !validatePickupBeforeSave()) {
            event.preventDefault();
            event.stopImmediatePropagation();
        }
    }

    function install() {
        if (installed) return true;
        if (!isMarketplacePage()) return true;
        const root = document.getElementById('sellerWorkspacePage');
        if (!root || !window.NEVO_SELLER_PROFILE) return false;

        installed = true;
        root.addEventListener('input', event => {
            if (event.target && event.target.matches && event.target.matches('[data-swprofile-field]')) {
                applyFieldContracts();
                renderCompleteness();
            }
        });
        root.addEventListener('change', event => {
            if (event.target && event.target.matches && event.target.matches('.swprofile-logo-row input[type="file"]')) {
                [400, 1200, 3000].forEach(delay => window.setTimeout(enhanceProfile, delay));
            } else if (event.target && event.target.matches && event.target.matches('[data-swprofile-field]')) {
                renderCompleteness();
            }
        });
        document.addEventListener('click', onDocumentClick, true);
        wrapOpenSellerLink();
        scheduleEnhance();

        window.DZ_SELLER_TRUST_PROFILE_COMPLETENESS = Object.freeze({
            build: BUILD,
            refresh: enhanceProfile,
            score: () => {
                const statuses = CORE_FIELDS.map(fieldStatus);
                return Math.round((statuses.filter(item => item.complete).length / CORE_FIELDS.length) * 100);
            }
        });
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 120) window.setTimeout(() => boot(attempt + 1), 100);
        else console.warn('[seller-trust-profile] Seller Workspace profile owner was not ready');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    } else {
        boot(0);
    }
})();
