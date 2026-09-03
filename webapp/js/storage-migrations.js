(function (root, factory) {
    'use strict';
    const api = factory();
    if (typeof module === 'object' && module.exports) {
        module.exports = api;
    }
    if (root) {
        root.NEVO_STORAGE = Object.freeze(api);
    }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const STORAGE_SCHEMA_KEY = 'nevo_storage_schema_version';
    const STORAGE_SCHEMA_VERSION = 3;
    const STORAGE_BACKUP_PREFIX = 'nevo_storage_backup_v3_';
    const MAX_BACKUP_CHARS = 200000;

    const KEYS = Object.freeze({
        orderHistory: 'nevo_order_history_v1',
        cart: 'nevo_cart_v1',
        favorites: 'nevo_favorites_v1',
        seenNotifications: 'nevo_seen_order_notifications_v1',
        filters: 'nevo_catalog_filters_v1',
        pendingCheckout: 'nevo_pending_checkout_v1'
    });

    function cloneFallback(value) {
        if (Array.isArray(value)) return value.slice();
        if (value && typeof value === 'object') return Object.assign({}, value);
        return value;
    }

    function normalizeOrderHistoryStatus(status) {
        const value = String(status || '').trim();
        const map = {
            pending: 'В сборке',
            'Принят': 'В сборке',
            '✅ Принят': 'В сборке',
            accepted: 'В сборке',
            assembly: 'В сборке',
            'В сборке': 'В сборке',
            '📦 В сборке': 'В сборке',
            shipped: 'Отправлен',
            'Отправлен': 'Отправлен',
            '🚚 Отправлен': 'Отправлен',
            done: 'Выполнен',
            'Выполнен': 'Выполнен',
            '✔️ Выполнен': 'Выполнен',
            cancelled: 'Отменён',
            'Отменён': 'Отменён',
            '❌ Отменён': 'Отменён'
        };
        return map[value] || value || 'В сборке';
    }

    function isOrderHistoryDoneStatus(status) {
        const normalized = normalizeOrderHistoryStatus(status);
        return normalized === 'Выполнен' || normalized === 'Отменён';
    }

    function normalizeOrderHistoryItems(items) {
        if (!Array.isArray(items)) return [];
        return items
            .filter(function (item) {
                return item && typeof item === 'object';
            })
            .map(function (item) {
                return Object.assign({}, item, {
                    name: item.name || 'Товар',
                    qty: Math.max(1, Number(item.qty) || 1),
                    price: Number(item.price) || 0
                });
            });
    }

    function getOrderHistorySummary(items) {
        return (items || []).map(function (item) {
            return String(item.name || 'Товар') + ' × ' + String(Number(item.qty) || 1);
        }).join(', ');
    }

    function normalizeOrderHistoryGroup(entry, index) {
        index = Number(index || 0);
        if (!entry || typeof entry !== 'object') return null;

        let subOrders = [];
        if (Array.isArray(entry.subOrders)) {
            subOrders = entry.subOrders
                .filter(function (sub) {
                    return sub && typeof sub === 'object';
                })
                .map(function (sub, subIndex) {
                    const items = normalizeOrderHistoryItems(sub.items);
                    const status = normalizeOrderHistoryStatus(sub.status || sub.rawStatus);
                    return Object.assign({}, sub, {
                        id: String(sub.id || entry.id || ('legacy_' + index + '_' + subIndex)),
                        shopName: sub.shopName || sub.shop_name || 'Магазин',
                        items: items,
                        total: Number(sub.total) || items.reduce(function (sum, item) {
                            return sum + item.price * item.qty;
                        }, 0),
                        status: status,
                        rawStatus: sub.rawStatus || sub.status || '',
                        inventoryReleaseReason: sub.inventoryReleaseReason || sub.inventory_release_reason || null
                    });
                });
        }

        if (!subOrders.length) {
            const items = normalizeOrderHistoryItems(entry.items);
            const status = normalizeOrderHistoryStatus(entry.status || entry.rawStatus);
            const firstItem = items[0] || {};
            subOrders = [{
                id: String(entry.id || entry.order_id || ('legacy_' + index)),
                sellerId: entry.sellerId || entry.seller_id || null,
                shopName: entry.shopName || entry.shop_name || firstItem.shopName || firstItem.shop_name || 'Магазин',
                items: items,
                total: Number(entry.total) || items.reduce(function (sum, item) {
                    return sum + item.price * item.qty;
                }, 0),
                status: status,
                rawStatus: entry.rawStatus || entry.status || '',
                inventoryReleaseReason: entry.inventoryReleaseReason || entry.inventory_release_reason || null
            }];
        }

        if (!subOrders.length) return null;

        const totalAmount = Number(entry.totalAmount) || subOrders.reduce(function (sum, sub) {
            return sum + (Number(sub.total) || 0);
        }, 0);
        const flattenedItems = subOrders.reduce(function (result, sub) {
            return result.concat(sub.items || []);
        }, []);
        const allDone = subOrders.every(function (sub) {
            return isOrderHistoryDoneStatus(sub.status);
        });
        const id = String(entry.id || entry.order_id || subOrders[0].id || ('legacy_' + index));
        const status = subOrders.length === 1 ? subOrders[0].status : 'mixed';

        return Object.assign({}, entry, {
            checkoutId: entry.checkoutId || entry.checkout_id || null,
            createdAt: entry.createdAt || entry.created_at || '',
            name: entry.name || entry.buyer_name || '',
            phone: entry.phone || entry.buyer_phone || '',
            address: entry.address || entry.buyer_address || '',
            deliveryMethod: entry.deliveryMethod || entry.delivery_method || null,
            paymentMethod: entry.paymentMethod || entry.payment_method || null,
            subOrders: subOrders,
            totalAmount: totalAmount,
            shopCount: subOrders.length,
            allDone: allDone,
            id: id,
            items: flattenedItems,
            total: totalAmount,
            status: status,
            summary: entry.summary || getOrderHistorySummary(flattenedItems)
        });
    }

    function normalizeOrderHistoryCollection(value) {
        if (!Array.isArray(value)) return [];
        return value
            .map(function (entry, index) {
                return normalizeOrderHistoryGroup(entry, index);
            })
            .filter(Boolean);
    }


    function sanitizeOrderHistoryForStorage(value) {
        return normalizeOrderHistoryCollection(value).map(function (entry) {
            const sanitized = Object.assign({}, entry);
            delete sanitized.name;
            delete sanitized.phone;
            delete sanitized.address;
            delete sanitized.buyer_name;
            delete sanitized.buyer_phone;
            delete sanitized.buyer_address;
            return sanitized;
        });
    }

    function normalizeCart(value) {
        if (!Array.isArray(value)) return [];
        return value
            .filter(function (item) {
                return item && typeof item === 'object' && (item.name || item.product_id || item.id);
            })
            .map(function (item) {
                return Object.assign({}, item, {
                    qty: Math.max(1, Number(item.qty) || 1),
                    price: Number(item.price) || 0
                });
            });
    }

    function normalizeStringArray(value) {
        if (!Array.isArray(value)) return [];
        return Array.from(new Set(value.map(String).map(function (item) {
            return item.trim();
        }).filter(Boolean)));
    }

    function normalizeFilters(value) {
        if (!value || typeof value !== 'object' || Array.isArray(value)) {
            return { sortBy: 'newest' };
        }
        const sortBy = typeof value.sortBy === 'string' && value.sortBy.trim()
            ? value.sortBy.trim()
            : 'newest';
        return Object.assign({}, value, { sortBy: sortBy });
    }

    function normalizePendingCheckout(value) {
        if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
        if (!String(value.id || '').trim() || !String(value.signatureHash || '').trim()) return null;
        const createdAt = Number(value.createdAt || 0);
        if (!Number.isFinite(createdAt) || createdAt <= 0) return null;
        return {
            id: String(value.id),
            signatureHash: String(value.signatureHash),
            createdAt: createdAt
        };
    }

    function backupRawValue(storage, key, rawValue, reason) {
        if (!storage || rawValue === null || rawValue === undefined) return null;
        const backupKey = STORAGE_BACKUP_PREFIX + key;
        const payload = {
            capturedAt: new Date().toISOString(),
            reason: String(reason || 'invalid-storage-value'),
            raw: String(rawValue).slice(0, MAX_BACKUP_CHARS)
        };
        try {
            storage.setItem(backupKey, JSON.stringify(payload));
            return backupKey;
        }
        catch (_) {
            return null;
        }
    }

    function migrateJsonValue(storage, key, fallback, normalizer, result, options) {
        options = options || {};
        const sensitive = options.sensitive === true;
        const rawValue = storage.getItem(key);
        if (rawValue === null) return;

        let parsed;
        try {
            parsed = JSON.parse(rawValue);
        }
        catch (error) {
            const backupKey = sensitive ? null : backupRawValue(storage, key, rawValue, 'json-parse-failed');
            if (backupKey) result.backups.push(backupKey);
            parsed = cloneFallback(fallback);
        }

        let normalized;
        try {
            normalized = normalizer(parsed);
        }
        catch (error) {
            const backupKey = sensitive ? null : backupRawValue(storage, key, rawValue, 'normalization-failed');
            if (backupKey) result.backups.push(backupKey);
            normalized = cloneFallback(fallback);
        }

        if (normalized === null || normalized === undefined) {
            const backupKey = sensitive ? null : backupRawValue(storage, key, rawValue, 'schema-migration-v3');
            if (backupKey && !result.backups.includes(backupKey)) result.backups.push(backupKey);
            storage.removeItem(key);
            result.repaired.push(key);
            return;
        }

        const serialized = JSON.stringify(normalized);
        if (serialized !== rawValue) {
            const backupKey = sensitive ? null : backupRawValue(storage, key, rawValue, 'schema-migration-v3');
            if (backupKey && !result.backups.includes(backupKey)) result.backups.push(backupKey);
            storage.setItem(key, serialized);
            result.repaired.push(key);
        }
    }

    function runMigrations(storage) {
        const result = {
            ok: true,
            fromVersion: 0,
            toVersion: STORAGE_SCHEMA_VERSION,
            repaired: [],
            backups: []
        };

        if (!storage || typeof storage.getItem !== 'function') {
            return Object.assign(result, {
                ok: false,
                error: 'storage-unavailable'
            });
        }

        try {
            const parsedVersion = Number(storage.getItem(STORAGE_SCHEMA_KEY) || 0);
            result.fromVersion = Number.isFinite(parsedVersion) && parsedVersion >= 0
                ? parsedVersion
                : 0;

            storage.removeItem('nevo_storage_backup_v2_' + KEYS.orderHistory);
            storage.removeItem('nevo_storage_backup_v2_' + KEYS.pendingCheckout);
            storage.removeItem('nevo_storage_backup_v3_' + KEYS.orderHistory);
            storage.removeItem('nevo_storage_backup_v3_' + KEYS.pendingCheckout);
            migrateJsonValue(storage, KEYS.orderHistory, [], sanitizeOrderHistoryForStorage, result, { sensitive: true });
            migrateJsonValue(storage, KEYS.cart, [], normalizeCart, result);
            migrateJsonValue(storage, KEYS.favorites, [], normalizeStringArray, result);
            migrateJsonValue(storage, KEYS.seenNotifications, [], normalizeStringArray, result);
            migrateJsonValue(storage, KEYS.filters, { sortBy: 'newest' }, normalizeFilters, result);
            migrateJsonValue(storage, KEYS.pendingCheckout, null, normalizePendingCheckout, result, { sensitive: true });

            storage.setItem(STORAGE_SCHEMA_KEY, String(STORAGE_SCHEMA_VERSION));
            return result;
        }
        catch (error) {
            return Object.assign(result, {
                ok: false,
                error: String(error && error.message ? error.message : error)
            });
        }
    }

    function readJson(storage, key, fallback, options) {
        options = options || {};
        const sensitive = options.sensitive === true;
        if (!storage || typeof storage.getItem !== 'function') return cloneFallback(fallback);
        const rawValue = storage.getItem(key);
        if (rawValue === null) return cloneFallback(fallback);
        try {
            return JSON.parse(rawValue);
        }
        catch (_) {
            if (!sensitive) backupRawValue(storage, key, rawValue, 'runtime-json-parse-failed');
            return cloneFallback(fallback);
        }
    }

    return {
        STORAGE_SCHEMA_KEY: STORAGE_SCHEMA_KEY,
        STORAGE_SCHEMA_VERSION: STORAGE_SCHEMA_VERSION,
        STORAGE_BACKUP_PREFIX: STORAGE_BACKUP_PREFIX,
        KEYS: KEYS,
        normalizeOrderHistoryStatus: normalizeOrderHistoryStatus,
        isOrderHistoryDoneStatus: isOrderHistoryDoneStatus,
        normalizeOrderHistoryItems: normalizeOrderHistoryItems,
        normalizeOrderHistoryGroup: normalizeOrderHistoryGroup,
        normalizeOrderHistoryCollection: normalizeOrderHistoryCollection,
        sanitizeOrderHistoryForStorage: sanitizeOrderHistoryForStorage,
        getOrderHistorySummary: getOrderHistorySummary,
        normalizeCart: normalizeCart,
        normalizeStringArray: normalizeStringArray,
        normalizeFilters: normalizeFilters,
        normalizePendingCheckout: normalizePendingCheckout,
        backupRawValue: backupRawValue,
        runMigrations: runMigrations,
        readJson: readJson
    };
});
