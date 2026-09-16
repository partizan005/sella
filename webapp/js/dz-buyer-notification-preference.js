/* DZ UI-8 / UI-16B — Buyer profile notification presentation layer.
 *
 * State, Telegram write-access checks, persistence and rollback remain owned by
 * marketplace-app.js + the authenticated FastAPI buyer preference authority.
 * This module only exposes existing notification controls and composes the
 * canonical profile navigation groups.
 */
(function () {
    'use strict';

    const BUILD = 'UI16B.6';
    const SELLER_HUB_BUILD = 'UI16B.6';
    const SELLER_HUB_STYLE = './css/dz-profile-seller-hub.css?v=UI16B.6';
    const SELLER_HUB_SCRIPT = './js/dz-profile-seller-hub.js?v=UI16B.6';
    const DEFAULT_COPY = 'Статусы и изменения заказов';
    const LOADING_COPY = 'Проверяем настройку…';
    const UNSUPPORTED_COPY = 'Обновите Telegram, чтобы управлять уведомлениями';

    function ensureSellerHubAssets() {
        let style = document.querySelector('link[data-dz-profile-seller-hub]');
        const styleHref = SELLER_HUB_STYLE;
        if (!style) {
            style = document.createElement('link');
            style.rel = 'stylesheet';
            style.dataset.dzProfileSellerHub = SELLER_HUB_BUILD;
            document.head.appendChild(style);
        }
        if (!String(style.getAttribute('href') || '').includes(SELLER_HUB_BUILD)) {
            style.href = styleHref;
            style.dataset.dzProfileSellerHub = SELLER_HUB_BUILD;
        }

        let script = document.querySelector('script[data-dz-profile-seller-hub-runtime]');
        if (!script) {
            script = document.createElement('script');
            script.src = SELLER_HUB_SCRIPT;
            script.async = false;
            script.dataset.dzProfileSellerHubRuntime = SELLER_HUB_BUILD;
            script.addEventListener('load', () => {
                if (window.DZ_PROFILE_SELLER_HUB) window.DZ_PROFILE_SELLER_HUB.mount();
            }, { once: true });
            document.head.appendChild(script);
        } else if (window.DZ_PROFILE_SELLER_HUB) {
            window.DZ_PROFILE_SELLER_HUB.mount();
        }
    }

    function syncMeta(row, meta) {
        if (!row || !meta) return;
        if (row.classList.contains('is-unsupported')) {
            meta.textContent = UNSUPPORTED_COPY;
            return;
        }
        if (row.classList.contains('is-loading')) {
            meta.textContent = LOADING_COPY;
            return;
        }
        meta.textContent = DEFAULT_COPY;
    }

    function ensureSwitchTrack(label) {
        let track = label.querySelector('.nevo-ref-notification-switch-track');
        if (track) return track;
        track = document.createElement('span');
        track.className = 'nevo-ref-notification-switch-track';
        track.setAttribute('aria-hidden', 'true');
        label.appendChild(track);
        return track;
    }

    function makeNotificationRow() {
        const notificationRow = document.createElement('button');
        notificationRow.type = 'button';
        notificationRow.className = 'nevo-ref-list-row dz-profile-notification-entry';
        notificationRow.setAttribute('aria-label', 'Открыть уведомления');
        notificationRow.innerHTML = [
            '<span class="nevo-ref-line-icon is-blue" aria-hidden="true">',
            '<svg viewBox="0 0 24 24"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></svg>',
            '</span>',
            '<span>Уведомления</span>',
            '<span class="nevo-ref-chevron" aria-hidden="true">›</span>'
        ].join('');
        notificationRow.addEventListener('click', () => window.openNotifications());
        return notificationRow;
    }

    function ensureProfilePriorityLinks() {
        const profilePage = document.getElementById('profilePage');
        if (!profilePage) return null;

        const sellerTitle = profilePage.querySelector('#profileSellerEntry .nevo-ref-seller-entry-copy strong');
        if (sellerTitle) sellerTitle.textContent = 'Центр продавца';

        let priority = profilePage.querySelector('.dz-profile-priority-links');
        if (priority) return priority;

        const favoriteButton = profilePage.querySelector('button[onclick*="openFavorites"]');
        const favoriteSection = favoriteButton && favoriteButton.closest('section');
        if (!favoriteButton || !favoriteSection || !favoriteSection.parentNode) return null;

        priority = document.createElement('section');
        priority.className = 'nevo-ref-card nevo-ref-list-card dz-profile-priority-links';
        priority.setAttribute('aria-label', 'Личные разделы');

        const notificationRow = makeNotificationRow();
        favoriteSection.parentNode.insertBefore(priority, favoriteSection);
        priority.appendChild(notificationRow);
        priority.appendChild(favoriteButton);
        favoriteSection.remove();
        return priority;
    }

    function mount() {
        ensureProfilePriorityLinks();
        ensureSellerHubAssets();

        const row = document.getElementById('profileWriteAccessCard');
        const title = document.getElementById('profileNotificationTitle');
        const label = document.getElementById('profileNotificationSwitch');
        const toggle = document.getElementById('profileNotificationToggle');
        if (!row || !title || !label || !toggle) return false;

        if (row.dataset.dzNotificationMounted === BUILD) {
            document.documentElement.dataset.dzBuyerNotificationPreference = BUILD;
            return true;
        }

        row.classList.remove('nevo-ref-runtime-only');
        row.classList.add('nevo-ref-card', 'nevo-ref-notification-card');

        let copy = row.querySelector('.nevo-ref-notification-copy');
        if (!copy) {
            copy = document.createElement('div');
            copy.className = 'nevo-ref-notification-copy';
            row.insertBefore(copy, label);
        }
        if (title.parentElement !== copy) copy.appendChild(title);
        title.textContent = 'Уведомления о заказах';

        let meta = document.getElementById('profileNotificationMeta');
        if (!meta) {
            meta = document.createElement('span');
            meta.id = 'profileNotificationMeta';
            meta.className = 'nevo-ref-notification-meta';
            copy.appendChild(meta);
        } else if (meta.parentElement !== copy) {
            copy.appendChild(meta);
        }

        label.classList.add('nevo-ref-notification-switch');
        toggle.classList.add('nevo-ref-notification-toggle');
        toggle.setAttribute('role', 'switch');
        toggle.setAttribute('aria-labelledby', 'profileNotificationTitle');
        toggle.setAttribute('aria-describedby', 'profileNotificationMeta');
        ensureSwitchTrack(label);

        syncMeta(row, meta);
        const observer = new MutationObserver(() => syncMeta(row, meta));
        observer.observe(row, { attributes: true, attributeFilter: ['class'] });

        row.dataset.dzNotificationMounted = BUILD;
        document.documentElement.dataset.dzBuyerNotificationPreference = BUILD;
        return true;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', mount, { once: true });
    } else {
        mount();
    }

    window.DZ_BUYER_NOTIFICATION_PREFERENCE = Object.freeze({
        build: BUILD,
        mount,
        ensureProfilePriorityLinks,
        ensureSellerHubAssets,
    });
})();
