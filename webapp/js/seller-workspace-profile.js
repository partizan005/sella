/* P3.6 — in-app Seller Workspace profile and canonical subscription entry.
 * Trusted backend only. No browser Supabase mutations and no legacy invoice
 * creation. Digital subscription checkout is owned by @dz_seller_bot and the
 * canonical DZ tariff sheet.
 */
(function () {
    'use strict';

    const BUILD = 'PILOT3.0';
    const SHOP_ORIGIN = window.__DZ_VISUAL_PREVIEW__ === true ? window.location.origin : 'https://sella-chi.vercel.app';

    let installed = false;
    let panel = null;
    let previousOpenSellerLink = null;
    let sellerState = null;

    function sellerId() {
        const seller = sellerState || window._currentSellerProfile || null;
        return seller && seller.id != null ? String(seller.id) : '';
    }

    function initData() {
        return typeof window.getTelegramInitData === 'function'
            ? String(window.getTelegramInitData() || '')
            : '';
    }

    function clean(value, max) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max || 1000);
    }

    function normalizeRussianPhone(value) {
        const digits = String(value || '').replace(/\D/g, '');
        if (digits.length !== 11) return '';
        const normalized = digits.startsWith('8') ? '7' + digits.slice(1) : digits;
        return /^79\d{9}$/.test(normalized) ? '+' + normalized : '';
    }

    function safeImage(value) {
        if (typeof window.safeHttpsUrl === 'function') return window.safeHttpsUrl(value);
        try {
            const url = new URL(String(value || ''));
            return url.protocol === 'https:' ? url.href : '';
        } catch (_) { return ''; }
    }

    function node(tag, className, text) {
        const el = document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = String(text);
        return el;
    }

    function toast(message) {
        if (typeof window.showToast === 'function') window.showToast(message);
        else console.info('[seller-profile]', message);
    }

    function haptic(type) {
        try {
            const feedback = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.HapticFeedback;
            if (!feedback) return;
            if (type === 'success' || type === 'error') feedback.notificationOccurred(type);
            else feedback.selectionChanged();
        } catch (_) {}
    }

    function addStylesheet() {
        if (document.querySelector('link[data-nevo-seller-profile]')) return;
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = './css/seller-workspace-profile.css?v=' + encodeURIComponent(BUILD);
        link.dataset.nevoSellerProfile = BUILD;
        document.head.appendChild(link);
    }

    async function post(path, payload, timeoutMs) {
        const session = initData();
        if (!session) throw new Error('Откройте DZ через Telegram');
        const result = await window.apiJson(path, {
            method: 'POST',
            timeoutMs: timeoutMs || 15000,
            json: {
                init_data: session,
                seller_id: sellerId() || null,
                ...(payload || {})
            }
        });
        if (!result.ok) {
            const error = new Error(clean(result.data && result.data.error, 240) || 'Ошибка сервера');
            error.status = result.response.status;
            throw error;
        }
        return result.data || {};
    }

    async function loadSeller() {
        const data = await post('/verify-seller');
        const seller = data.seller || window._currentSellerProfile || null;
        if (!seller) throw new Error('Профиль магазина не найден');
        sellerState = seller;
        window._currentSellerProfile = seller;
        window.DZ_SELLER_FREE_MODE = seller.free_mode === true;
        if (Array.isArray(seller.plan_catalog)) {
            window.DZ_SELLER_PLAN_CATALOG = seller.plan_catalog;
            document.dispatchEvent(new CustomEvent('dz:seller-plan-catalog', {
                detail: { catalog: seller.plan_catalog, freeMode: seller.free_mode === true }
            }));
        }
        return seller;
    }

    function planLabel(plan) {
        if (plan === 'basic') return 'Start';
        if (plan === 'pro') return 'Growth';
        if (plan === 'vip') return 'Legacy VIP';
        return 'Free';
    }

    function formatDate(value) {
        if (!value) return 'Без срока';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return '—';
        return date.toLocaleDateString('ru-RU', {
            day: '2-digit',
            month: 'long',
            year: 'numeric'
        });
    }

    function makeInput(labelText, value, options) {
        const field = node('label', 'swprofile-field');
        field.appendChild(node('span', '', labelText));
        const opts = options || {};
        const input = opts.multiline
            ? node('textarea', 'swprofile-input')
            : node('input', 'swprofile-input');
        if (!opts.multiline) input.type = opts.type || 'text';
        if (opts.multiline) input.rows = opts.rows || 3;
        input.value = value == null ? '' : String(value);
        if (opts.placeholder) input.placeholder = opts.placeholder;
        if (opts.maxLength) input.maxLength = opts.maxLength;
        if (opts.name) input.dataset.swprofileField = opts.name;
        field.appendChild(input);
        return field;
    }

    function publicShopUrl(seller) {
        const slug = clean(seller && seller.slug, 100);
        return slug
            ? `${SHOP_ORIGIN}/index.html?shop=${encodeURIComponent(slug)}`
            : SHOP_ORIGIN + '/index.html';
    }

    async function shareShop() {
        const seller = sellerState || window._currentSellerProfile;
        if (!seller) return;
        const url = publicShopUrl(seller);
        const title = clean(seller.shop_name, 100) || 'Магазин DZ';
        try {
            if (navigator.share) {
                await navigator.share({ title, text: title, url });
                return;
            }
        } catch (error) {
            if (error && error.name === 'AbortError') return;
        }
        try {
            await navigator.clipboard.writeText(url);
            toast('Ссылка на магазин скопирована');
        } catch (_) {
            const tg = window.Telegram && window.Telegram.WebApp;
            if (tg && typeof tg.openLink === 'function') tg.openLink(url);
        }
    }

    async function saveShop(button) {
        if (!panel || !sellerState) return;
        const read = name => {
            const field = panel.querySelector(`[data-swprofile-field="${name}"]`);
            return field ? field.value.trim() : '';
        };
        const shopName = read('shop_name');
        const rawPhone = read('phone');
        const phone = rawPhone ? normalizeRussianPhone(rawPhone) : '';
        if (shopName.length < 2) {
            toast('Введите название магазина');
            return;
        }
        if (rawPhone && !phone) {
            toast('Введите корректный российский номер');
            return;
        }
        button.disabled = true;
        try {
            await post('/update-shop', {
                shop_name: shopName,
                description: read('description'),
                instagram: read('instagram'),
                phone,
                delivery_info: read('delivery_info'),
                return_policy: read('return_policy'),
                pickup_city: read('pickup_city'),
                pickup_address: read('pickup_address')
            });
            sellerState = {
                ...sellerState,
                shop_name: shopName,
                description: read('description'),
                instagram: read('instagram'),
                phone,
                delivery_info: read('delivery_info'),
                return_policy: read('return_policy'),
                pickup_city: read('pickup_city'),
                pickup_address: read('pickup_address')
            };
            window._currentSellerProfile = sellerState;
            haptic('success');
            toast('Магазин обновлён');
            renderIdentity();
        } catch (error) {
            haptic('error');
            toast(error.message || 'Не удалось сохранить магазин');
        } finally {
            button.disabled = false;
        }
    }

    function imageBitmapFromFile(file) {
        return new Promise((resolve, reject) => {
            const url = URL.createObjectURL(file);
            const image = new Image();
            image.onload = () => {
                URL.revokeObjectURL(url);
                resolve(image);
            };
            image.onerror = () => {
                URL.revokeObjectURL(url);
                reject(new Error('Не удалось прочитать изображение'));
            };
            image.src = url;
        });
    }

    async function prepareLogo(file) {
        if (!file || !/^image\/(jpeg|png|webp)$/i.test(file.type || '')) {
            throw new Error('Выберите JPEG, PNG или WebP');
        }
        if (file.size > 12 * 1024 * 1024) throw new Error('Исходный файл слишком большой');
        const image = await imageBitmapFromFile(file);
        const size = 800;
        const canvas = document.createElement('canvas');
        canvas.width = size;
        canvas.height = size;
        const ctx = canvas.getContext('2d');
        if (!ctx) throw new Error('Обработка изображения недоступна');
        const scale = Math.max(size / image.naturalWidth, size / image.naturalHeight);
        const width = image.naturalWidth * scale;
        const height = image.naturalHeight * scale;
        ctx.drawImage(image, (size - width) / 2, (size - height) / 2, width, height);
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        if (!blob) throw new Error('Не удалось подготовить логотип');
        if (blob.size > 4 * 1024 * 1024) throw new Error('Логотип после обработки превышает 4 МБ');
        return blob;
    }

    async function uploadLogo(file, button) {
        if (!sellerState) return;
        button.disabled = true;
        try {
            const blob = await prepareLogo(file);
            const form = new FormData();
            form.append('file', blob, `shop-logo-${Date.now()}.png`);
            const response = await window.apiFetch('/media/upload', {
                method: 'POST',
                timeoutMs: 45000,
                headers: {
                    'X-Telegram-Init-Data': initData(),
                    'X-Seller-Id': sellerId(),
                    'X-Media-Kind': 'shop_logo'
                },
                body: form
            });
            const raw = await response.text();
            let data = null;
            try { data = raw ? JSON.parse(raw) : null; } catch (_) {}
            if (!response.ok || !data || data.ok === false || !data.url) {
                throw new Error(clean(data && data.error, 200) || 'Не удалось загрузить логотип');
            }
            const logoUrl = safeImage(data.url);
            if (!logoUrl) throw new Error('Сервер вернул некорректный URL логотипа');
            await post('/update-logo', { logo: logoUrl });
            sellerState = { ...sellerState, logo: logoUrl };
            window._currentSellerProfile = sellerState;
            haptic('success');
            toast('Логотип обновлён');
            renderIdentity();
        } catch (error) {
            haptic('error');
            toast(error.message || 'Не удалось обновить логотип');
        } finally {
            button.disabled = false;
        }
    }

    function identityCard() {
        const card = node('section', 'seller-workspace-card swprofile-identity');
        card.dataset.swprofileIdentity = '1';
        return card;
    }

    function renderIdentity() {
        if (!panel || !sellerState) return;
        const card = panel.querySelector('[data-swprofile-identity]');
        if (!card) return;
        card.replaceChildren();
        const avatar = node('div', 'swprofile-avatar');
        const identity = window.DZ_SELLER_IDENTITY;
        if (identity && typeof identity.render === 'function') identity.render(avatar, sellerState);
        const copy = node('div', 'swprofile-identity-copy');
        copy.appendChild(node('strong', '', clean(sellerState.shop_name, 100) || 'Мой магазин'));
        copy.appendChild(node('span', '', `${planLabel(sellerState.plan)} · ${clean(sellerState.status, 40) || 'active'}`));
        const share = node('button', 'seller-workspace-secondary-action', 'Поделиться');
        share.type = 'button';
        share.addEventListener('click', shareShop);
        card.appendChild(avatar);
        card.appendChild(copy);
        card.appendChild(share);
    }

    function settingsCard() {
        const card = node('section', 'seller-workspace-card swprofile-card');
        card.appendChild(node('h3', '', 'Магазин'));
        card.appendChild(node('p', 'swprofile-help', 'Данные витрины, которые видит покупатель.'));

        const logoRow = node('div', 'swprofile-logo-row');
        const label = node('span', '', 'Логотип');
        const file = node('input');
        file.type = 'file';
        file.accept = 'image/jpeg,image/png,image/webp';
        file.hidden = true;
        const upload = node('button', 'seller-workspace-secondary-action', 'Изменить логотип');
        upload.type = 'button';
        upload.addEventListener('click', () => file.click());
        file.addEventListener('change', async () => {
            const selected = file.files && file.files[0];
            if (selected) await uploadLogo(selected, upload);
            file.value = '';
        });
        logoRow.appendChild(label);
        logoRow.appendChild(upload);
        logoRow.appendChild(file);
        card.appendChild(logoRow);

        const grid = node('div', 'swprofile-grid');
        grid.appendChild(makeInput('Название магазина', sellerState.shop_name, {
            name: 'shop_name', maxLength: 100
        }));
        grid.appendChild(makeInput('Instagram', sellerState.instagram, {
            name: 'instagram', placeholder: '@username', maxLength: 100
        }));
        const desc = makeInput('Описание', sellerState.description, {
            name: 'description', multiline: true, rows: 3, maxLength: 500
        });
        desc.classList.add('is-full');
        grid.appendChild(desc);
        grid.appendChild(makeInput('Телефон', sellerState.phone, {
            name: 'phone', type: 'tel', maxLength: 20, placeholder: '+7 999 000-00-00'
        }));
        const delivery = makeInput('Доставка', sellerState.delivery_info, {
            name: 'delivery_info', multiline: true, rows: 3, maxLength: 1000
        });
        delivery.classList.add('is-full');
        grid.appendChild(delivery);
        const returns = makeInput('Возврат и обмен', sellerState.return_policy, {
            name: 'return_policy', multiline: true, rows: 3, maxLength: 1000
        });
        returns.classList.add('is-full');
        grid.appendChild(returns);
        grid.appendChild(makeInput('Город самовывоза', sellerState.pickup_city, {
            name: 'pickup_city', maxLength: 120
        }));
        grid.appendChild(makeInput('Адрес самовывоза', sellerState.pickup_address, {
            name: 'pickup_address', maxLength: 240
        }));
        card.appendChild(grid);

        const save = node('button', 'seller-workspace-primary-button', 'Сохранить изменения');
        save.type = 'button';
        save.addEventListener('click', () => saveShop(save));
        card.appendChild(save);
        return card;
    }

    function openCanonicalTariffs() {
        const tariffs = window.DZ_EARLY_LAUNCH_TARIFFS;
        if (tariffs && typeof tariffs.open === 'function') {
            tariffs.open();
            return;
        }
        document.dispatchEvent(new CustomEvent('dz:open-seller-tariffs'));
    }

    function subscriptionCard() {
        const card = node('section', 'seller-workspace-card swprofile-card');
        card.dataset.swprofileSubscription = '1';
        card.appendChild(node('h3', '', 'Подписка'));

        const summary = node('div', 'swprofile-plan-summary');
        const copy = node('div');
        const effectivePlan = clean(
            (sellerState && (sellerState.effective_plan || sellerState.plan)) || 'free',
            30
        ).toLowerCase();
        copy.appendChild(node('span', '', 'Текущий тариф'));
        copy.appendChild(node('strong', '', planLabel(effectivePlan)));
        const expiryText = effectivePlan === 'free'
            ? (sellerState && sellerState.effective_plan_expired
                ? 'Платный доступ завершён · действует Free'
                : 'Free без срока')
            : `Действует до ${formatDate(sellerState && sellerState.plan_expires_at)}`;
        copy.appendChild(node('small', '', expiryText));
        summary.appendChild(copy);
        card.appendChild(summary);

        card.appendChild(node(
            'p',
            'swprofile-help',
            'Актуальные тарифы и способы оплаты находятся в DZ Seller. Каждый платный период оформляется отдельно, без автопродления.'
        ));

        const tariffs = node('button', 'seller-workspace-primary-button', 'Тарифы и оплата');
        tariffs.type = 'button';
        tariffs.dataset.dzComplianceLink = 'seller-tariffs';
        tariffs.addEventListener('click', event => {
            event.preventDefault();
            openCanonicalTariffs();
            haptic();
        });
        card.appendChild(tariffs);
        return card;
    }

    async function renderProfile() {
        if (!panel) return;
        panel.replaceChildren();
        const head = node('header', 'seller-workspace-page-head');
        const copy = node('div');
        copy.appendChild(node('span', '', 'Магазин'));
        copy.appendChild(node('h2', '', 'Настройки'));
        copy.appendChild(node('p', '', 'Витрина, доставка, возвраты и подписка.'));
        head.appendChild(copy);
        panel.appendChild(head);
        panel.appendChild(node('div', 'seller-workspace-state', 'Загрузка магазина…'));
        try {
            await loadSeller();
            panel.replaceChildren(head);
            panel.appendChild(identityCard());
            renderIdentity();
            panel.appendChild(subscriptionCard());
            panel.appendChild(settingsCard());
        } catch (error) {
            panel.replaceChildren(head);
            const state = node('div', 'seller-workspace-state');
            state.appendChild(node('strong', '', 'Не удалось загрузить настройки'));
            state.appendChild(node('span', '', error.message || 'Попробуйте ещё раз.'));
            panel.appendChild(state);
        }
    }

    function openProfile() {
        if (!panel) return;
        const root = document.getElementById('sellerWorkspacePage');
        const dashboard = document.getElementById('profileSellerBlock');
        if (dashboard) dashboard.style.display = 'none';
        root.querySelectorAll('.seller-workspace-panel').forEach(item => {
            item.classList.toggle('is-active', item === panel);
        });
        root.querySelectorAll('[data-seller-workspace-tab]').forEach(button => {
            const selected = button.dataset.sellerWorkspaceTab === 'profile';
            button.classList.toggle('is-active', selected);
            button.setAttribute('aria-current', selected ? 'page' : 'false');
        });
        root.dataset.sellerWorkspaceView = 'profile';
        renderProfile();
    }

    function install() {
        if (installed) return true;
        if (!window.NEVO_SELLER_WORKSPACE) return false;
        const root = document.getElementById('sellerWorkspacePage');
        panel = root && root.querySelector('[data-seller-workspace-panel="profile"]');
        if (!root || !panel || typeof window.openSellerLink !== 'function') return false;
        installed = true;
        addStylesheet();

        root.addEventListener('click', event => {
            const tab = event.target.closest && event.target.closest('[data-seller-workspace-tab="profile"]');
            if (!tab) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            openProfile();
        }, true);

        previousOpenSellerLink = window.openSellerLink;
        window.openSellerLink = function (type) {
            if (type === 'profile') {
                openProfile();
                return;
            }
            return previousOpenSellerLink.apply(this, arguments);
        };

        window.NEVO_SELLER_PROFILE = Object.freeze({
            build: BUILD,
            open: openProfile,
            refresh: renderProfile
        });
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 180) window.setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[seller-profile] workspace owner was not ready');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    } else {
        boot(0);
    }
})();
