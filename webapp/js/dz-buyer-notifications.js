(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.DZ_BUYER_NOTIFICATIONS = api;
})(typeof window !== 'undefined' ? window : null, function () {
    'use strict';

    function getOrderNotificationPresentation(statusClass, allDone) {
        if (statusClass === 'order-status-cancelled') {
            return { title: 'Заказ отменён', icon: 'circle-x' };
        }
        if (allDone === true || statusClass === 'order-status-done') {
            return { title: 'Заказ выполнен', icon: 'package-check' };
        }
        return { title: 'Статус заказа', icon: 'package' };
    }

    return Object.freeze({ getOrderNotificationPresentation: getOrderNotificationPresentation });
});
