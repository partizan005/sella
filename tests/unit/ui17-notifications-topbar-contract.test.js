'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const ROOT = path.resolve(__dirname, '..', '..');
const notificationStylePath = path.join(ROOT, 'webapp', 'css', 'dz-buyer-notifications.css');
const legacyStylePath = path.join(ROOT, 'webapp', 'css', 'navigation-refinement.css');
const referenceStylePath = path.join(ROOT, 'webapp', 'css', 'nevo-reference-final.css');
const presentationPath = path.join(ROOT, 'webapp', 'js', 'dz-buyer-notifications.js');
const marketplacePath = path.join(ROOT, 'webapp', 'js', 'marketplace-app.js');
const homeStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const indexPath = path.join(ROOT, 'webapp', 'index.html');

function loadPresentation() {
    try {
        return require(presentationPath);
    } catch (_) {
        return null;
    }
}

test('UI17.4 provides one canonical notification presentation owner', () => {
    const presentation = loadPresentation();
    assert.ok(presentation, 'notification status presentation must have a dedicated local owner');
    assert.equal(typeof presentation.getOrderNotificationPresentation, 'function');
});

test('cancelled notifications use an explicit cancellation title and icon', () => {
    const presentation = loadPresentation();
    assert.ok(presentation, 'notification status presentation must have a dedicated local owner');
    assert.deepEqual(
        presentation.getOrderNotificationPresentation('order-status-cancelled', true),
        { title: 'Заказ отменён', icon: 'circle-x' }
    );
});

test('completed notifications use an explicit final title and icon', () => {
    const presentation = loadPresentation();
    assert.ok(presentation, 'notification status presentation must have a dedicated local owner');
    assert.deepEqual(
        presentation.getOrderNotificationPresentation('order-status-done', false),
        { title: 'Заказ выполнен', icon: 'package-check' }
    );
    assert.deepEqual(
        presentation.getOrderNotificationPresentation('order-status-pending', true),
        { title: 'Заказ выполнен', icon: 'package-check' }
    );
});

test('ordinary order updates retain the neutral status title and icon', () => {
    const presentation = loadPresentation();
    assert.ok(presentation, 'notification status presentation must have a dedicated local owner');
    assert.deepEqual(
        presentation.getOrderNotificationPresentation('order-status-shipped', false),
        { title: 'Статус заказа', icon: 'package' }
    );
});

test('notification sheet has a single canonical Telegram-native CSS owner', () => {
    assert.equal(fs.existsSync(notificationStylePath), true, 'canonical notification stylesheet must exist');
    const canonical = fs.readFileSync(notificationStylePath, 'utf8');
    const legacy = fs.readFileSync(legacyStylePath, 'utf8');
    const reference = fs.readFileSync(referenceStylePath, 'utf8');
    assert.match(canonical, /\.notification-badge\s*\{[\s\S]*?background:\s*var\(--nv-accent\)/, 'badge must use the canonical Telegram blue token');
    assert.match(canonical, /color:\s*var\(--nv-accent-text\)/, 'badge text must use the canonical white token');
    assert.doesNotMatch(canonical, /#5B5CE2/i, 'legacy purple may not return in the notification owner');
    assert.match(canonical, /var\(--nv-bg\)[\s\S]*?var\(--nv-surface\)[\s\S]*?var\(--nv-text\)[\s\S]*?var\(--nv-text-secondary\)/, 'light and dark notification hierarchy must be driven by canonical buyer tokens');
    assert.doesNotMatch(canonical, /backdrop-filter|radial-gradient|linear-gradient/i, 'notification UI must not reintroduce Liquid Glass or glowing gradients');
    assert.doesNotMatch(legacy, /notification-panel|notification-overlay|notification-badge|backdrop-filter/i, 'legacy Liquid Glass notifications must be removed from navigation-refinement');
    assert.doesNotMatch(reference, /notification-overlay|notification-panel|notification-handle/, 'reference CSS may not compete for notification sheet ownership');
});

test('marketplace uses the canonical presentation mapping without changing notification behavior', () => {
    const marketplace = fs.readFileSync(marketplacePath, 'utf8');
    assert.match(marketplace, /DZ_BUYER_NOTIFICATIONS\.getOrderNotificationPresentation/, 'rendering must consume the canonical status mapper');
    assert.match(marketplace, /function openNotifications\(\)/, 'open behavior remains owned by marketplace runtime');
    assert.match(marketplace, /function closeNotifications\(\)/, 'close behavior remains owned by marketplace runtime');
    assert.match(marketplace, /function markCurrentNotificationsSeen\(\)/, 'seen-state behavior remains owned by marketplace runtime');
});

test('top action icons stay tile-free while receiving the approved optical sizes', () => {
    const style = fs.readFileSync(homeStylePath, 'utf8');
    assert.match(style, /\.buyer-icon-btn\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'tap targets stay 40px without visible tiles');
    assert.match(style, /\.notification-trigger svg\s*\{[^}]*width:\s*26px;[^}]*height:\s*26px;[^}]*stroke-width:\s*2\.2;/);
    assert.match(style, /\.dz-home-top-favorite svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.7;/);
});

test('notification CSS and presentation script are cache-busted before marketplace runtime', () => {
    const index = fs.readFileSync(indexPath, 'utf8');
    assert.match(index, /dz-buyer-notifications\.css\?v=UI17\.4/);
    assert.match(index, /dz-buyer-notifications\.js\?v=UI17\.4[\s\S]*marketplace-app\.js\?v=UI16C\.0-UI17\.4/);
});
