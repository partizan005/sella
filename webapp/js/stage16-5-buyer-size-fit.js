/* Stage 16.5 — Buyer product-specific size guide + shared-pool cart compatibility. */
(function () {
    'use strict';

    const BUILD = '16.5.5';
    const FIT = Object.freeze({
        small: ['Маломерит', 'Рекомендуем рассмотреть размер больше привычного.'],
        true_to_size: ['Размер в размер', 'Соответствует размерной сетке.'],
        large: ['Большемерит', 'Рекомендуем рассмотреть размер меньше привычного.']
    });
    const FIT_SCALES = Object.freeze({
        clothes_intl: Object.freeze(['XXS','XS','S','M','L','XL','XXL','3XL']),
        clothes_ru: Object.freeze(['38','40','42','44','46','48','50','52','54','56','58','60']),
        shoes_eu: Object.freeze(Array.from({ length: 23 }, (_, index) => String(index + 24)))
    });
    let installed = false;

    function clean(value, max = 500) {
        return String(value == null ? '' : value).replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
    }
    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text != null) node.textContent = String(text);
        return node;
    }
    function measurement(value) { return clean(value, 24).replace(/[^0-9.,\-–—/ ]+/g, '').slice(0, 24); }
    function extras(product) {
        return product?.extra_fields && typeof product.extra_fields === 'object' && !Array.isArray(product.extra_fields) ? product.extra_fields : {};
    }
    function sizes(product) {
        const seen = new Set();
        return String(product?.sizes || '').split(',').map(value => clean(value, 50)).filter(value => {
            const key = value.toLocaleLowerCase('ru-RU');
            if (!value || seen.has(key)) return false;
            seen.add(key); return true;
        }).slice(0, 40);
    }
    function fit(product) {
        const value = clean(extras(product).size_behavior, 40);
        return FIT[value] ? { value, title: FIT[value][0], text: FIT[value][1] } : null;
    }
    function chart(product) {
        const category = clean(product?.category, 50);
        const source = extras(product).size_chart;
        if (!['clothes', 'shoes'].includes(category) || !source || typeof source !== 'object' || !Array.isArray(source.rows) || (source.type && source.type !== category)) return null;
        const allowed = new Set(sizes(product).map(value => value.toLocaleLowerCase('ru-RU')));
        const rows = source.rows.slice(0, 40).map(row => {
            const size = clean(row?.size, 50);
            if (!size || (allowed.size && !allowed.has(size.toLocaleLowerCase('ru-RU')))) return null;
            if (category === 'shoes') {
                const foot_cm = measurement(row?.foot_cm);
                return foot_cm ? { size, foot_cm } : null;
            }
            const chest = measurement(row?.chest), waist = measurement(row?.waist), hips = measurement(row?.hips);
            return (chest || waist || hips) ? { size, chest, waist, hips } : null;
        }).filter(Boolean);
        return rows.length ? { type: category, source: clean(source.source, 30) || 'seller', scheme: clean(extras(product).size_scheme, 40), rows } : null;
    }

    function recommendationScheme(data) {
        const known = new Set(['clothes_intl', 'clothes_ru', 'shoes_eu']);
        if (!data || data.source !== 'dz_standard') return '';
        if (known.has(data.scheme)) return data.scheme;
        const values = data.rows.map(row => clean(row.size, 50));
        if (data.type === 'shoes' && values.every(value => /^\d{2}$/.test(value))) return 'shoes_eu';
        if (data.type === 'clothes') {
            const intl = new Set(['XXS','XS','S','M','L','XL','XXL','3XL']);
            if (values.every(value => intl.has(value.toUpperCase()))) return 'clothes_intl';
            if (values.every(value => /^\d{2}$/.test(value) && Number(value) >= 38 && Number(value) <= 60 && Number(value) % 2 === 0)) return 'clothes_ru';
        }
        return '';
    }

    function fitRecommendationRows(product, data) {
        const config = fit(product);
        const scheme = recommendationScheme(data);
        const scale = FIT_SCALES[scheme];
        if (!config || !scale) return [];
        const usualOffset = config.value === 'small' ? -1 : config.value === 'large' ? 1 : 0;
        const scaleIndex = new Map(scale.map((value, index) => [value.toLocaleLowerCase('ru-RU'), index]));
        return data.rows.map(row => {
            const recommended = clean(row.size, 50);
            const index = scaleIndex.get(recommended.toLocaleLowerCase('ru-RU'));
            if (index == null) return null;
            const usual = scale[index + usualOffset];
            return usual ? { usual, recommended } : null;
        }).filter(Boolean);
    }

    function fitRecommendationHost(body) {
        let host = document.getElementById('dzSizeFitRecommendations');
        if (host) return host;
        const table = body?.closest?.('table');
        if (!table || !table.parentNode) return null;
        host = el('section', 'dz-size-fit-recommendations');
        host.id = 'dzSizeFitRecommendations';
        table.parentNode.insertBefore(host, table);
        return host;
    }

    function renderFitRecommendations(product, data, body) {
        const host = fitRecommendationHost(body);
        if (!host) return;
        const rows = fitRecommendationRows(product, data);
        host.replaceChildren();
        if (!rows.length) { host.hidden = true; return; }
        host.hidden = false;
        host.append(el('strong', 'dz-size-fit-recommendations-title', 'Подбор по посадке'),
            el('small', 'dz-size-fit-recommendations-help', 'Ваш обычный размер → размер этой модели'));
        const list = el('div', 'dz-size-fit-map');
        rows.forEach(item => {
            const chip = el('div', 'dz-size-fit-map-item');
            chip.dataset.usualSize = item.usual;
            chip.dataset.recommendedSize = item.recommended;
            chip.append(el('span', '', item.usual), el('b', '', '→'), el('strong', '', item.recommended));
            list.appendChild(chip);
        });
        host.appendChild(list);
    }

    function renderFit(product) {
        document.getElementById('dzProductSizeBehavior')?.remove();
        const link = document.getElementById('sizeGuideLink');
        const config = fit(product);
        if (!link) return;
        if (config) link.dataset.dzFitTitle = config.title;
        else delete link.dataset.dzFitTitle;
    }

    function highlightGuide() {
        const active = document.querySelector('#productSizes .size-btn.active[data-variant-size]');
        const key = clean(active?.dataset.variantSize, 50).toLocaleLowerCase('ru-RU');
        document.querySelectorAll('#sizeGuideModalRows tr[data-size-guide-size]').forEach(row =>
            row.classList.toggle('is-selected', Boolean(key) && row.dataset.sizeGuideSize.toLocaleLowerCase('ru-RU') === key));
        document.querySelectorAll('#dzSizeFitRecommendations [data-recommended-size]').forEach(item =>
            item.classList.toggle('is-selected', Boolean(key) && clean(item.dataset.recommendedSize, 50).toLocaleLowerCase('ru-RU') === key));
    }

    function renderGuide(product) {
        const link = document.getElementById('sizeGuideLink');
        const head = document.getElementById('sizeGuideModalHead');
        const body = document.getElementById('sizeGuideModalRows');
        if (!link || !head || !body) return;
        const data = chart(product);
        head.replaceChildren(); body.replaceChildren();
        if (!data) {
            link.style.display = 'none';
            const recommendations = document.getElementById('dzSizeFitRecommendations');
            if (recommendations) recommendations.hidden = true;
            return;
        }
        const config = fit(product);
        renderFitRecommendations(product, data, body);
        link.replaceChildren();
        const ruler = el('i'); ruler.dataset.lucide = 'ruler';
        const chevron = el('i'); chevron.dataset.lucide = 'chevron-right';
        link.append(ruler, document.createTextNode(config ? config.title : 'Таблица размеров'), chevron);
        link.style.display = 'inline-flex';
        const title = document.querySelector('#sizeGuideModal .size-guide-title');
        if (title) title.textContent = 'Как выбрать размер';
        const note = document.querySelector('#sizeGuideModal .nv-size-guide-note');
        const automatic = data.source === 'dz_standard';
        if (note) {
            const prefix = config ? `${config.title}. ${config.text} ` : '';
            note.textContent = automatic
                ? `${prefix}Ориентировочная стандартная сетка DZ. Для точной посадки учитывайте особенности бренда.`
                : `${prefix}Таблица указана продавцом для этой модели.`;
        }
        const th = text => el('th', '', text);
        if (data.type === 'shoes') head.append(th('Размер'), th('Длина стопы, см'));
        else head.append(th('Размер'), th('Грудь'), th('Талия'), th('Бёдра'));
        data.rows.forEach(item => {
            const row = el('tr'); row.dataset.sizeGuideSize = item.size;
            row.appendChild(el('td', 'is-size', item.size));
            if (data.type === 'shoes') row.appendChild(el('td', '', item.foot_cm));
            else row.append(el('td', '', item.chest || '—'), el('td', '', item.waist || '—'), el('td', '', item.hips || '—'));
            body.appendChild(row);
        });
        highlightGuide(); window.renderLucide?.();
    }

    function scope(product, size, color) {
        if (!product || typeof window.getExactProductVariant !== 'function') return null;
        const variant = window.getExactProductVariant(product, size, color);
        if (!variant) return null;
        const productKey = String(product.id || '');
        return {
            key: variant.stock_pool_id
                ? `product:${productKey}:pool:${String(variant.stock_pool_id)}`
                : `product:${productKey}:variant:${String(variant.id || `${clean(size, 50)}:${clean(color, 50)}`)}`,
            shared: Boolean(variant.stock_pool_id),
            maxQty: Math.max(0, Number(variant.stock) || 0)
        };
    }

    function quantity(scopeKey, excludeIndex) {
        if (typeof cart === 'undefined' || !Array.isArray(cart)) return 0;
        return cart.reduce((sum, item, index) => {
            if (index === excludeIndex) return sum;
            const product = window.getCatalogProduct?.(item.product_id || item.id);
            const candidate = scope(product, item.size, item.color);
            return candidate?.key === scopeKey ? sum + (Number(item.qty) || 0) : sum;
        }, 0);
    }

    function validatePools(notify) {
        if (typeof cart === 'undefined' || !Array.isArray(cart)) return true;
        const totals = new Map(), limits = new Map(), names = new Map();
        cart.forEach(item => {
            const product = window.getCatalogProduct?.(item.product_id || item.id);
            const availability = product ? window.getVariantAvailability(product, item.size, item.color) : null;
            if (!availability?.ok) return;
            const physical = scope(product, availability.size, availability.color);
            if (!physical?.shared) return;
            totals.set(physical.key, (totals.get(physical.key) || 0) + (Number(item.qty) || 0));
            limits.set(physical.key, physical.maxQty); names.set(physical.key, product.name || item.name || 'Товар');
        });
        for (const [key, count] of totals) {
            const max = limits.get(key) || 0;
            if (count > max) {
                if (notify) window.showToast?.(`Товара «${names.get(key)}» в общем остатке только ${max} шт.`);
                return false;
            }
        }
        return true;
    }

    function syncCartControls() {
        if (typeof cart === 'undefined' || !Array.isArray(cart)) return;
        document.querySelectorAll('.cart-item[data-cart-index]').forEach(card => {
            const index = Number(card.dataset.cartIndex), item = cart[index];
            if (!item) return;
            const product = window.getCatalogProduct?.(item.product_id || item.id);
            const physical = scope(product, item.size, item.color);
            if (!physical?.shared) return;
            const usedElsewhere = quantity(physical.key, index), own = Number(item.qty) || 1;
            const plus = card.querySelector('.cart-item-qty button:last-child');
            if (plus) plus.disabled = usedElsewhere + own >= physical.maxQty;
            card.dataset.sharedStockPool = '1';
        });
        const order = document.getElementById('openOrderBtn');
        if (order && !validatePools(false)) { order.disabled = true; order.textContent = 'Проверьте общий остаток'; }
    }

    function install() {
        if (installed) return true;
        if (typeof window.openProductDetail !== 'function' || typeof window.addToCart !== 'function' ||
            typeof window.changeQty !== 'function' || typeof window.validateCartAvailability !== 'function' ||
            typeof window.renderCart !== 'function' || typeof window.getVariantAvailability !== 'function') return false;
        installed = true;

        const originalOpen = window.openProductDetail;
        window.openProductDetail = function (product) {
            const result = originalOpen.apply(this, arguments); renderFit(product); renderGuide(product); return result;
        };
        if (typeof window.selectSize === 'function') {
            const originalSelect = window.selectSize;
            window.selectSize = function () { const result = originalSelect.apply(this, arguments); highlightGuide(); return result; };
        }
        const originalAdd = window.addToCart;
        window.addToCart = function (product, options) {
            const availability = window.getVariantAvailability(product, options?.size, options?.color);
            if (availability.ok) {
                const physical = scope(product, availability.size, availability.color);
                if (physical?.shared && quantity(physical.key, -1) >= physical.maxQty) {
                    window.showToast?.(`Доступно только ${physical.maxQty} шт. в общем остатке.`); return;
                }
            }
            return originalAdd.apply(this, arguments);
        };
        const originalValidate = window.validateCartAvailability;
        window.validateCartAvailability = function (options) {
            if (!validatePools(!options || options.notify !== false)) return false;
            return originalValidate.apply(this, arguments);
        };
        window.changeQty = function (index, delta) {
            if (typeof cart === 'undefined' || !Array.isArray(cart)) return;
            const item = cart[index];
            if (!item) { window.updateCartBadge?.(); window.saveCart?.(); return; }
            if (delta === -999) {
                const name = item.name || 'Товар'; cart.splice(index, 1); window.saveCart(); window.updateCartBadge(); window.renderCart();
                try { window.hapticImpact?.('light'); } catch (_) {} window.showToast?.(`${name} удалён из корзины`); return;
            }
            const next = (Number(item.qty) || 1) + Number(delta || 0); if (next < 1) return;
            if (delta > 0) {
                const product = window.getCatalogProduct(item.product_id);
                const availability = window.getVariantAvailability(product, item.size, item.color);
                if (!availability.ok) { window.showToast?.(availability.error); return; }
                const physical = scope(product, availability.size, availability.color);
                const usedElsewhere = physical ? quantity(physical.key, index) : cart.reduce((sum, candidate, candidateIndex) => {
                    if (candidateIndex === index || String(candidate.product_id) !== String(item.product_id) ||
                        (candidate.size || null) !== availability.size || (candidate.color || null) !== availability.color) return sum;
                    return sum + (Number(candidate.qty) || 0);
                }, 0);
                const max = physical ? physical.maxQty : availability.maxQty;
                if (usedElsewhere + next > max) { window.showToast?.(`Доступно только ${max} шт.`); return; }
            }
            item.qty = next; window.saveCart(); window.updateCartBadge(); window.renderCart();
            try { window.hapticSelection?.(); } catch (_) {}
        };
        const originalRender = window.renderCart;
        window.renderCart = function () { const result = originalRender.apply(this, arguments); syncCartControls(); return result; };
        document.documentElement.dataset.dzStage16_5Buyer = BUILD;
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 180) window.setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[stage16.5/buyer] marketplace runtime was not ready');
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    else boot(0);
})();
