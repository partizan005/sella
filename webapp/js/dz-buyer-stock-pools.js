/* DZ Buyer Stock Pools — shared physical-stock compatibility only. */
(function () {
    'use strict';

    const BUILD = '1.0.0';
    let installed = false;

    function clean(value, max = 500) {
        return String(value == null ? '' : value)
            .replace(/[\u0000-\u001f\u007f]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, max);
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
        const totals = new Map();
        const limits = new Map();
        const names = new Map();
        cart.forEach(item => {
            const product = window.getCatalogProduct?.(item.product_id || item.id);
            const availability = product ? window.getVariantAvailability(product, item.size, item.color) : null;
            if (!availability?.ok) return;
            const physical = scope(product, availability.size, availability.color);
            if (!physical?.shared) return;
            totals.set(physical.key, (totals.get(physical.key) || 0) + (Number(item.qty) || 0));
            limits.set(physical.key, physical.maxQty);
            names.set(physical.key, product.name || item.name || 'Товар');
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
            const index = Number(card.dataset.cartIndex);
            const item = cart[index];
            if (!item) return;
            const product = window.getCatalogProduct?.(item.product_id || item.id);
            const physical = scope(product, item.size, item.color);
            if (!physical?.shared) return;
            const usedElsewhere = quantity(physical.key, index);
            const own = Number(item.qty) || 1;
            const plus = card.querySelector('.cart-item-qty button:last-child');
            if (plus) plus.disabled = usedElsewhere + own >= physical.maxQty;
            card.dataset.sharedStockPool = '1';
        });
        const order = document.getElementById('openOrderBtn');
        if (order && !validatePools(false)) {
            order.disabled = true;
            order.textContent = 'Проверьте общий остаток';
        }
    }

    function install() {
        if (installed) return true;
        if (typeof window.addToCart !== 'function'
            || typeof window.changeQty !== 'function'
            || typeof window.validateCartAvailability !== 'function'
            || typeof window.renderCart !== 'function'
            || typeof window.getVariantAvailability !== 'function') return false;

        installed = true;

        const originalAdd = window.addToCart;
        window.addToCart = function (product, options) {
            const availability = window.getVariantAvailability(product, options?.size, options?.color);
            if (availability.ok) {
                const physical = scope(product, availability.size, availability.color);
                if (physical?.shared && quantity(physical.key, -1) >= physical.maxQty) {
                    window.showToast?.(`Доступно только ${physical.maxQty} шт. в общем остатке.`);
                    return;
                }
            }
            return originalAdd.apply(this, arguments);
        };

        const originalValidate = window.validateCartAvailability;
        window.validateCartAvailability = function (options) {
            if (!validatePools(!options || options.notify !== false)) return false;
            return originalValidate.apply(this, arguments);
        };

        const originalChangeQty = window.changeQty;
        window.changeQty = function (index, delta) {
            if (typeof cart !== 'undefined' && Array.isArray(cart) && delta > 0) {
                const item = cart[index];
                if (item) {
                    const product = window.getCatalogProduct?.(item.product_id || item.id);
                    const availability = product ? window.getVariantAvailability(product, item.size, item.color) : null;
                    if (availability?.ok) {
                        const physical = scope(product, availability.size, availability.color);
                        if (physical?.shared) {
                            const next = (Number(item.qty) || 1) + Number(delta || 0);
                            const usedElsewhere = quantity(physical.key, index);
                            if (usedElsewhere + next > physical.maxQty) {
                                window.showToast?.(`Доступно только ${physical.maxQty} шт.`);
                                return;
                            }
                        }
                    }
                }
            }
            return originalChangeQty.apply(this, arguments);
        };

        const originalRender = window.renderCart;
        window.renderCart = function () {
            const result = originalRender.apply(this, arguments);
            syncCartControls();
            return result;
        };

        document.documentElement.dataset.dzBuyerStockPools = BUILD;
        return true;
    }

    function boot(attempt) {
        if (install()) return;
        if (attempt < 180) window.setTimeout(() => boot(attempt + 1), 75);
        else console.warn('[dz/buyer-stock-pools] marketplace runtime was not ready');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => boot(0), { once: true });
    } else {
        boot(0);
    }

    window.DZ_BUYER_STOCK_POOLS = Object.freeze({ BUILD, validatePools, syncCartControls });
})();
