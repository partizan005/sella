from pathlib import Path


def read(path):
    return Path(path).read_text(encoding='utf-8')


def write(path, text):
    Path(path).write_text(text, encoding='utf-8')


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f'{label}: expected exactly one match, got {count}')
    return text.replace(old, new, 1)


# 1) One status-normalization authority: storage runtime.
path = 'webapp/js/storage-migrations.js'
text = read(path)
old = """        const map = {
            pending: '📦 В сборке',
            'Принят': '📦 В сборке',
            '✅ Принят': '📦 В сборке',
            accepted: '📦 В сборке',
            assembly: '📦 В сборке',
            '📦 В сборке': '📦 В сборке',
            shipped: '🚚 Отправлен',
            'Отправлен': '🚚 Отправлен',
            '🚚 Отправлен': '🚚 Отправлен',
            done: '✔️ Выполнен',
            'Выполнен': '✔️ Выполнен',
            '✔️ Выполнен': '✔️ Выполнен',
            cancelled: '❌ Отменён',
            'Отменён': '❌ Отменён',
            '❌ Отменён': '❌ Отменён'
        };
        return map[value] || value || '📦 В сборке';
"""
new = """        const map = {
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
"""
text = replace_once(text, old, new, 'storage status map')
text = replace_once(
    text,
    "        return normalized === '✔️ Выполнен' || normalized === '❌ Отменён';",
    "        return normalized === 'Выполнен' || normalized === 'Отменён';",
    'storage terminal status'
)
text = replace_once(
    text,
    """                        status: status,
                        rawStatus: sub.rawStatus || sub.status || ''
""",
    """                        status: status,
                        rawStatus: sub.rawStatus || sub.status || '',
                        inventoryReleaseReason: sub.inventoryReleaseReason || sub.inventory_release_reason || null
""",
    'storage suborder release reason'
)
text = replace_once(
    text,
    """                status: status,
                rawStatus: entry.rawStatus || entry.status || ''
""",
    """                status: status,
                rawStatus: entry.rawStatus || entry.status || '',
                inventoryReleaseReason: entry.inventoryReleaseReason || entry.inventory_release_reason || null
""",
    'storage legacy release reason'
)
write(path, text)

# 2) Buyer order mapping/rendering.
path = 'webapp/js/marketplace-app.js'
text = read(path)
map_start = text.find("        // Все «исторические» статусы старых заказов мапим в новый чистый flow.")
grouping = text.find("        // === ГРУППИРОВКА ПО checkout_id ===", map_start)
if map_start < 0 or grouping < 0:
    raise SystemExit('marketplace legacy status map block not found')
text = text[:map_start] + "        // Visible order status normalization is owned by NEVO_STORAGE.\n" + text[grouping:]
text = replace_once(
    text,
    """                status: statusMap[order.status] || order.status || '📦 В сборке',
                rawStatus: order.status
""",
    """                status: normalizeOrderHistoryStatus(order.status),
                rawStatus: order.status,
                inventoryReleaseReason: String(order.inventory_release_reason || '').trim()
""",
    'marketplace backend order status'
)
text = replace_once(
    text,
    "            const allDone = g.subOrders.every(s => s.status === '✔️ Выполнен' || s.status === '❌ Отменён');",
    "            const allDone = g.subOrders.every(s => isOrderHistoryDoneStatus(s.status));",
    'marketplace allDone'
)
text = replace_once(
    text,
    "    const status = '📦 В сборке';",
    "    const status = normalizeOrderHistoryStatus('pending');",
    'marketplace local order status'
)

helper_anchor = """    return 'order-status-pending';
}
let currentOrderTab = 'all';
"""
helper_block = """    return 'order-status-pending';
}
function formatBuyerOrderNumber(value) {
    const raw = String(value || '').trim();
    if (!raw)
        return '';
    const display = raw.replace(/^NV-/i, '');
    return `#${display}`;
}
function getBuyerOrderStatusMeta(status) {
    const normalized = normalizeOrderHistoryStatus(status);
    const statusClass = getStatusClass(normalized);
    if (statusClass === 'order-status-cancelled')
        return { text: 'Отменён', icon: 'circle-x', className: statusClass };
    if (statusClass === 'order-status-done')
        return { text: 'Выполнен', icon: 'badge-check', className: statusClass };
    if (statusClass === 'order-status-shipped')
        return { text: 'Отправлен', icon: 'truck', className: statusClass };
    return { text: 'В сборке', icon: 'package-check', className: statusClass };
}
function getOrderCancellationContext(subOrder) {
    const statusClass = getStatusClass(String((subOrder && subOrder.status) || ''));
    if (statusClass !== 'order-status-cancelled')
        return '';
    const reason = String((subOrder && (subOrder.inventoryReleaseReason || subOrder.inventory_release_reason)) || '').trim();
    return reason === 'seller_cancelled' ? 'Отменён продавцом' : '';
}
function isCancelledOnlyOrderGroup(group) {
    const subOrders = Array.isArray(group && group.subOrders) ? group.subOrders : [];
    return Boolean(subOrders.length) && subOrders.every(sub =>
        getStatusClass(String((sub && sub.status) || '')) === 'order-status-cancelled');
}
let currentOrderTab = 'all';
"""
text = replace_once(text, helper_anchor, helper_block, 'marketplace order helpers')

text = replace_once(
    text,
    """        const groupKey = String(group.checkoutId || group.id || '');
        const itemsCount = subOrders.reduce((sum, sub) => sum + (sub.items || []).reduce((itemSum, item) => itemSum + (Number(item.qty) || 1), 0), 0);
        const shopCount = Math.max(1, Number(group.shopCount) || subOrders.length || 1);

        const subOrdersHtml = subOrders.map(sub => {
            const statusClass = getStatusClass(sub.status);
            const statusStep = getOrderStatusStep(sub.status);
""",
    """        const groupKey = String(group.checkoutId || group.id || '');
        const itemsCount = subOrders.reduce((sum, sub) => sum + (sub.items || []).reduce((itemSum, item) => itemSum + (Number(item.qty) || 1), 0), 0);
        const shopCount = Math.max(1, Number(group.shopCount) || subOrders.length || 1);
        const cancelledOnly = isCancelledOnlyOrderGroup(group);

        const subOrdersHtml = subOrders.map(sub => {
            const statusMeta = getBuyerOrderStatusMeta(sub.status);
            const statusClass = statusMeta.className;
            const statusStep = getOrderStatusStep(sub.status);
            const cancelled = statusClass === 'order-status-cancelled';
            const cancellationContext = getOrderCancellationContext(sub);
""",
    'marketplace render status context'
)
text = replace_once(
    text,
    """                        <span class="order-history-status ${statusClass}">${escHtml(sub.status)}</span>
                    </header>
                    <div class="nv-order-progress" data-step="${statusStep}" aria-label="Этап заказа: ${statusStep} из 3">
                        <span><i data-lucide="package-check"></i><small>В сборке</small></span>
                        <span><i data-lucide="truck"></i><small>Отправлен</small></span>
                        <span><i data-lucide="badge-check"></i><small>Завершён</small></span>
                    </div>
                    <div class="nv-order-items">${itemsHtml}</div>
""",
    """                        <span class="order-history-status ${statusClass}"><i data-lucide="${statusMeta.icon}" aria-hidden="true"></i><span>${escHtml(statusMeta.text)}</span></span>
                    </header>
                    ${cancelled ? '' : `<div class="nv-order-progress" data-step="${statusStep}" aria-label="Этап заказа: ${statusStep} из 3">
                        <span><i data-lucide="package-check"></i><small>В сборке</small></span>
                        <span><i data-lucide="truck"></i><small>Отправлен</small></span>
                        <span><i data-lucide="badge-check"></i><small>Завершён</small></span>
                    </div>`}
                    ${cancellationContext ? `<div class="nv-order-cancel-context"><i data-lucide="info" aria-hidden="true"></i><span>${escHtml(cancellationContext)}</span></div>` : ''}
                    <div class="nv-order-items">${itemsHtml}</div>
""",
    'marketplace semantic status render'
)
text = replace_once(
    text,
    "                        <span>Заказ #${escHtml(String(sub.id || ''))}</span>",
    "                        <span>Заказ ${escHtml(formatBuyerOrderNumber(sub.id))}</span>",
    'marketplace buyer order number'
)
text = replace_once(
    text,
    "                ${getOrderGroupState(group) === 'done' ? `<button class=\"nv-order-repeat\" type=\"button\" onclick=\"repeatOrderGroup(${inlineJsArg(groupKey)})\"><i data-lucide=\"rotate-ccw\"></i>Повторить заказ</button>` : ''}",
    "                ${getOrderGroupState(group) === 'done' ? `<button class=\"nv-order-repeat\" type=\"button\" onclick=\"repeatOrderGroup(${inlineJsArg(groupKey)})\"><i data-lucide=\"${cancelledOnly ? 'shopping-bag' : 'rotate-ccw'}\"></i>${cancelledOnly ? 'Добавить товары снова' : 'Повторить заказ'}</button>` : ''}",
    'marketplace recovery CTA'
)
text = replace_once(
    text,
    """    const status = String(order.status || (order.allDone ? 'Доставлен' : 'В обработке'));
    const statusLower = status.toLowerCase();
    const completed = Boolean(order.allDone) || statusLower.includes('достав') || statusLower.includes('заверш');
""",
    """    const singleSubStatus = Array.isArray(order.subOrders) && order.subOrders.length === 1
        ? order.subOrders[0].status
        : '';
    const rawStatus = String(singleSubStatus || order.status || (order.allDone ? 'done' : 'pending'));
    const status = rawStatus === 'mixed' ? 'Статусы обновлены' : normalizeOrderHistoryStatus(rawStatus);
    const statusLower = status.toLowerCase();
    const completed = Boolean(order.allDone) || statusLower.includes('выполн') || statusLower.includes('достав') || statusLower.includes('заверш');
""",
    'notification normalized status'
)
text = replace_once(
    text,
    """    const orderId = String(order.id || order.order_id || '').trim();
    text.textContent = `${orderId ? `Заказ ${orderId}: ` : ''}${status}`;
""",
    """    const orderId = formatBuyerOrderNumber(order.id || order.order_id || '');
    text.textContent = `${orderId ? `Заказ ${orderId}: ` : ''}${status}`;
""",
    'notification buyer order number'
)
write(path, text)

# 3) Compact, semantic order-card presentation.
path = 'webapp/css/buyer-order-review-runtime.css'
text = read(path)
text = replace_once(text, 'padding: 14px 15px;', 'padding: 12px 15px;', 'order card header padding')
text = replace_once(text, 'padding: 13px 15px 10px;', 'padding: 11px 15px 8px;', 'suborder header padding')
text = replace_once(
    text,
    """.nv-suborder-head .order-history-status {
    padding: 6px 9px;
""",
    """.nv-suborder-head .order-history-status {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 6px 9px;
""",
    'semantic status layout'
)
status_rule = """
.nv-suborder-head .order-history-status svg {
    width: 13px;
    height: 13px;
    flex: 0 0 auto;
}

.nv-order-cancel-context {
    display: flex;
    align-items: center;
    gap: 7px;
    margin: 0 15px 8px;
    padding: 9px 11px;
    border-radius: 12px;
    background: rgba(171, 64, 64, 0.07);
    color: #a33f3f;
    font-size: 12px;
    font-weight: 600;
    line-height: 1.3;
}

.nv-order-cancel-context svg {
    width: 15px;
    height: 15px;
    flex: 0 0 auto;
}
"""
text = replace_once(text, "\n.order-status-pending,\n", status_rule + "\n.order-status-pending,\n", 'cancel context css')
text = replace_once(text, 'padding: 8px 15px 13px;', 'padding: 6px 15px 10px;', 'order progress padding')
text = replace_once(text, 'grid-template-columns: 58px minmax(0, 1fr);', 'grid-template-columns: 54px minmax(0, 1fr);', 'order item columns')
text = replace_once(text, 'gap: 11px;\n    padding: 11px 0;', 'gap: 10px;\n    padding: 9px 0;', 'order item spacing')
text = replace_once(text, '    width: 58px;\n    height: 68px;', '    width: 54px;\n    height: 62px;', 'order item media')
text = replace_once(text, '    padding: 11px 15px;\n    border-top: 1px solid var(--border);', '    padding: 9px 15px;\n    border-top: 1px solid var(--border);', 'order footer padding')
text = replace_once(text, '    min-height: 40px;', '    min-height: 42px;', 'order action touch target')
text = replace_once(text, '    min-height: 51px;', '    min-height: 47px;', 'order meta density')
text = replace_once(
    text,
    """body.theme-dark-premium .order-status-cancelled,
body.theme-dark-premium .nv-review-delete {
    color: #e28b8b;
}
""",
    """body.theme-dark-premium .order-status-cancelled,
body.theme-dark-premium .nv-order-cancel-context,
body.theme-dark-premium .nv-review-delete {
    color: #e28b8b;
}
""",
    'dark cancellation context'
)
write(path, text)

# 4) Telegram WebView cache keys, including prior composition cleanup.
path = 'webapp/index.html'
text = read(path)
text = replace_once(text, './css/buyer-order-review-runtime.css?v=17.6B.2', './css/buyer-order-review-runtime.css?v=17.6B.3', 'order css cache')
text = replace_once(text, './js/frontend-composition.js?v=17.7.4', './js/frontend-composition.js?v=17.7.7', 'composition cache cleanup')
text = replace_once(text, './js/storage-migrations.js?v=3C.34.0', './js/storage-migrations.js?v=3C.34.1-orders', 'storage cache')
text = replace_once(text, './js/marketplace-app.js?v=3C.34.0-pdp-owner-1.2.0', './js/marketplace-app.js?v=3C.34.1-orders-pdp-owner-1.2.0', 'marketplace cache')
write(path, text)

# Temp patcher must not survive implementation.
Path('.github/workflows/stage-orders-recovery-apply.yml').unlink(missing_ok=True)
Path('.github/scripts/apply_orders_recovery.py').unlink(missing_ok=True)
