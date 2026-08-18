/* Stage P2.8A / P2.8B — first seller launch + approval handoff.
 *
 * UI-only onboarding layer for the existing seller admin. It introduces no
 * data authority and performs no direct Supabase access. Seller/product state
 * continues to come from the already authenticated admin runtime.
 *
 * P2.8B accepts only `action=first-product` as navigation intent. The query
 * parameter never carries seller identity or write authority.
 */
(function () {
    'use strict';

    const BUILD = 'P2.8B.0';
    const FIRST_PRODUCT_ACTION = 'first-product';
    const pathname = String(window.location && window.location.pathname || '').toLowerCase();
    if (!pathname.endsWith('/admin.html')) return;

    let launchIntentConsumed = false;

    function currentProducts() {
        try {
            return Array.isArray(allProducts) ? allProducts : [];
        } catch (_) {
            return [];
        }
    }

    function sellerIsActive() {
        try {
            if (!currentSeller) return false;
            return currentSeller.active !== false
                && String(currentSeller.status || 'active').toLowerCase() === 'active';
        } catch (_) {
            return false;
        }
    }

    function isEditingProduct() {
        try {
            return Boolean(editingProductId);
        } catch (_) {
            return false;
        }
    }

    function icon(name) {
        const node = document.createElement('i');
        node.setAttribute('data-lucide', name);
        return node;
    }

    function renderIcons() {
        try {
            if (typeof window.renderLucide === 'function') window.renderLucide();
        } catch (_) {}
    }

    function openFirstProduct() {
        try {
            if (typeof window.switchTab === 'function') {
                window.switchTab('products');
            }
            if (typeof window.openProductForm === 'function') {
                window.openProductForm();
            }
        } catch (error) {
            console.warn('[dz-first-launch] open first product failed', error);
        }
    }

    function openStoreProfile() {
        try {
            if (typeof window.switchTab === 'function') {
                window.switchTab('profile');
            }
        } catch (error) {
            console.warn('[dz-first-launch] open profile failed', error);
        }
    }

    function hasFirstProductIntent() {
        try {
            const url = new URL(window.location.href);
            return url.searchParams.get('action') === FIRST_PRODUCT_ACTION;
        } catch (_) {
            return false;
        }
    }

    function clearFirstProductIntent() {
        try {
            const url = new URL(window.location.href);
            if (url.searchParams.get('action') !== FIRST_PRODUCT_ACTION) return;
            url.searchParams.delete('action');
            window.history.replaceState(window.history.state, '', url.href);
        } catch (_) {}
    }

    function consumeFirstProductIntent() {
        if (launchIntentConsumed || !hasFirstProductIntent() || !sellerIsActive()) {
            return false;
        }

        launchIntentConsumed = true;
        clearFirstProductIntent();

        if (currentProducts().length === 0) {
            openFirstProduct();
        } else {
            try {
                if (typeof window.switchTab === 'function') {
                    window.switchTab('products');
                }
            } catch (_) {}
        }
        return true;
    }

    function launchStep(iconName, title, subtitle, state) {
        const row = document.createElement('div');
        row.className = 'dz-first-launch-step is-' + state;

        const marker = document.createElement('span');
        marker.className = 'dz-first-launch-step-icon';
        marker.appendChild(icon(iconName));

        const copy = document.createElement('span');
        copy.className = 'dz-first-launch-step-copy';
        const strong = document.createElement('strong');
        strong.textContent = title;
        const small = document.createElement('small');
        small.textContent = subtitle;
        copy.append(strong, small);

        row.append(marker, copy);
        return row;
    }

    function buildLaunchCard() {
        const card = document.createElement('article');
        card.className = 'dz-first-launch-card';
        card.dataset.dzFirstLaunch = BUILD;

        const top = document.createElement('div');
        top.className = 'dz-first-launch-top';
        const badge = document.createElement('span');
        badge.className = 'dz-first-launch-badge';
        badge.appendChild(icon('rocket'));
        const heading = document.createElement('div');
        const eyebrow = document.createElement('span');
        eyebrow.className = 'dz-first-launch-eyebrow';
        eyebrow.textContent = 'Первый запуск';
        const title = document.createElement('strong');
        title.className = 'dz-first-launch-title';
        title.textContent = 'Запустите витрину магазина';
        const subtitle = document.createElement('p');
        subtitle.className = 'dz-first-launch-subtitle';
        subtitle.textContent = 'Магазин уже одобрен. Осталось опубликовать первый товар.';
        heading.append(eyebrow, title, subtitle);
        top.append(badge, heading);

        const steps = document.createElement('div');
        steps.className = 'dz-first-launch-steps';
        steps.append(
            launchStep('circle-check', 'Магазин создан', 'Доступ продавца активен', 'done'),
            launchStep('package-plus', 'Добавьте первый товар', 'Фото, цена, описание и остаток', 'current'),
            launchStep('send', 'Поделитесь витриной', 'После публикации магазин готов к покупателям', 'next')
        );

        const actions = document.createElement('div');
        actions.className = 'dz-first-launch-actions';
        const primary = document.createElement('button');
        primary.type = 'button';
        primary.className = 'dz-first-launch-primary';
        primary.append(icon('plus'), document.createTextNode('Добавить первый товар'));
        primary.addEventListener('click', openFirstProduct);

        const secondary = document.createElement('button');
        secondary.type = 'button';
        secondary.className = 'dz-first-launch-secondary';
        secondary.append(icon('store'), document.createTextNode('Профиль магазина'));
        secondary.addEventListener('click', openStoreProfile);
        actions.append(primary, secondary);

        card.append(top, steps, actions);
        return card;
    }

    function enhanceAttention() {
        if (!sellerIsActive() || currentProducts().length !== 0) return;
        const list = document.getElementById('adminAttentionList');
        if (!list) return;
        list.replaceChildren(buildLaunchCard());
        renderIcons();
    }

    function buildProductsEmptyState() {
        const wrap = document.createElement('div');
        wrap.className = 'dz-first-products-empty';
        const symbol = document.createElement('span');
        symbol.className = 'dz-first-products-empty-icon';
        symbol.appendChild(icon('shopping-bag'));
        const title = document.createElement('strong');
        title.textContent = 'Добавьте первый товар';
        const text = document.createElement('span');
        text.textContent = 'Создайте карточку — после сохранения товар появится в вашей витрине.';
        const button = document.createElement('button');
        button.type = 'button';
        button.append(icon('plus'), document.createTextNode('Создать товар'));
        button.addEventListener('click', openFirstProduct);
        wrap.append(symbol, title, text, button);
        return wrap;
    }

    function enhanceProductsEmpty() {
        if (!sellerIsActive() || currentProducts().length !== 0) return;
        const list = document.getElementById('productsList');
        if (!list) return;
        list.replaceChildren(buildProductsEmptyState());
        renderIcons();
    }

    function setPublishActionLabel() {
        if (isEditingProduct()) return;
        const button = document.querySelector('.btn-add.admin-form-submit');
        if (button) button.textContent = 'Опубликовать товар';
        const title = document.getElementById('productFormTitle');
        if (title && title.textContent.trim() === 'Добавить товар') {
            title.textContent = 'Новый товар';
        }
    }

    function refreshLaunchState() {
        setPublishActionLabel();
        enhanceAttention();
        enhanceProductsEmpty();
        consumeFirstProductIntent();
    }

    function wrapFunction(name, after) {
        const original = window[name];
        if (typeof original !== 'function' || original.__dzFirstLaunchWrapped) return;
        const wrapped = function () {
            const result = original.apply(this, arguments);
            try { after(); } catch (_) {}
            return result;
        };
        wrapped.__dzFirstLaunchWrapped = true;
        window[name] = wrapped;
    }

    function install() {
        if (!document.body || !document.body.classList.contains('admin-app')) return;
        if (window.DZ_FIRST_SELLER_LAUNCH) return;

        wrapFunction('renderAdminAttention', refreshLaunchState);
        wrapFunction('renderProducts', refreshLaunchState);
        wrapFunction('openProductForm', setPublishActionLabel);
        wrapFunction('cancelEdit', setPublishActionLabel);

        refreshLaunchState();

        window.DZ_FIRST_SELLER_LAUNCH = Object.freeze({
            build: BUILD,
            action: FIRST_PRODUCT_ACTION,
            refresh: refreshLaunchState
        });

        document.documentElement.dataset.dzFirstSellerLaunch = BUILD;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', install, { once: true });
    } else {
        install();
    }
})();
