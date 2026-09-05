/* DZ UI-8 — Buyer notification preference presentation layer.
 *
 * State, Telegram write-access checks, persistence and rollback remain owned by
 * marketplace-app.js + the authenticated FastAPI /notification-preferences route.
 * This module only exposes the existing control inside the canonical profile UI.
 */
(function () {
    'use strict';

    const BUILD = 'UI8.0';
    const DEFAULT_COPY = 'Статусы и изменения заказов';
    const LOADING_COPY = 'Проверяем настройку…';
    const UNSUPPORTED_COPY = 'Обновите Telegram, чтобы управлять уведомлениями';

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

    function mount() {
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
    });
})();
