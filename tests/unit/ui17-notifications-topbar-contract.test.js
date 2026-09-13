'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..', '..');
const notificationStylePath = path.join(ROOT, 'webapp', 'css', 'dz-buyer-notifications.css');
const legacyStylePath = path.join(ROOT, 'webapp', 'css', 'navigation-refinement.css');
const referenceStylePath = path.join(ROOT, 'webapp', 'css', 'nevo-reference-final.css');
const presentationPath = path.join(ROOT, 'webapp', 'js', 'dz-buyer-notifications.js');
const marketplacePath = path.join(ROOT, 'webapp', 'js', 'marketplace-app.js');
const homeStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const homeInteractionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');
const iconsPath = path.join(ROOT, 'webapp', 'js', 'nevo-icons.js');
const indexPath = path.join(ROOT, 'webapp', 'index.html');

function loadPresentation() {
    try {
        return require(presentationPath);
    } catch (_) {
        return null;
    }
}

function loadIconRegistry() {
    const source = fs.readFileSync(iconsPath, 'utf8');
    let currentNodes = [];
    const document = {
        readyState: 'loading',
        documentElement: {},
        addEventListener() {},
        querySelectorAll() { return currentNodes; }
    };
    const window = {
        document,
        setTimeout,
        requestAnimationFrame(callback) { callback(); }
    };
    class MutationObserver {
        observe() {}
    }
    vm.runInNewContext(source, { window, document, MutationObserver, setTimeout });

    function render(name) {
        const attributes = new Map([['data-lucide', name]]);
        const node = {
            nodeType: 1,
            tagName: 'svg',
            innerHTML: '',
            getAttribute(key) { return attributes.get(key) || null; },
            setAttribute(key, value) { attributes.set(key, String(value)); },
            removeAttribute(key) { attributes.delete(key); }
        };
        currentNodes = [node];
        window.lucide.createIcons();
        return node.innerHTML;
    }

    return { names: window.NEVO_ICONS.names, render };
}

test('local icon registry renders every current UI17 glyph without the plus fallback', () => {
    const registry = loadIconRegistry();
    const required = ['circle-x', 'badge-check', 'badge-percent', 'gift', 'truck', 'shield-check', 'message-circle', 'star'];
    const missing = required.filter(name => !registry.names.includes(name));
    assert.deepEqual(missing, [], 'all required UI17 glyph names must be locally owned');

    const fallback = '<circle cx="12" cy="12" r="8"/><path d="M8 12h8M12 8v8"/>';
    required.forEach(name => assert.notEqual(registry.render(name), fallback, `${name} must not render the plus fallback`));
    assert.match(registry.render('circle-x'), /<circle[\s\S]*m9 9 6 6M15 9l-6 6/, 'circle-x must contain a visible diagonal X');
    assert.match(registry.render('badge-check'), /m9 12 2 2 4-4/, 'badge-check must contain a verification check');
    assert.match(registry.render('badge-percent'), /m15 9-6 6[\s\S]*cx="9\.5"[\s\S]*cx="14\.5"/, 'badge-percent must contain a clear percent mark');
    assert.match(registry.render('gift'), /<rect[\s\S]*M5 12v9h14v-9/, 'gift must contain a box and lid');
});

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

test('top action icons stay tile-free while the interaction owner renders the approved bell', () => {
    const style = fs.readFileSync(homeStylePath, 'utf8');
    const interactionStyle = fs.readFileSync(homeInteractionStylePath, 'utf8');
    assert.match(style, /\.buyer-icon-btn\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*background:\s*transparent;[^}]*box-shadow:\s*none;/, 'tap targets stay 40px without visible tiles');
    assert.match(interactionStyle, /\.notification-trigger\s*>\s*svg,\s*[\s\S]*?\.notification-trigger\s*>\s*i\[data-lucide="bell"\]\s*\{[^}]*opacity:\s*0;/, 'the legacy Lucide bell must not remain visible beneath the replacement');
    assert.match(interactionStyle, /\.notification-trigger::before\s*\{[^}]*--dz-home-bell-mask:\s*url\("data:image\/svg\+xml,[^"]*viewBox='0 0 24 24'[^"]*stroke-width='1\.8'[^"]*"\);[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*background:\s*currentColor;[^}]*-webkit-mask:\s*var\(--dz-home-bell-mask\) center \/ 24px 24px no-repeat;[^}]*mask:\s*var\(--dz-home-bell-mask\) center \/ 24px 24px no-repeat;/, 'the current interaction owner must paint the 24px replacement bell from its local mask');
    assert.doesNotMatch(style + '\n' + interactionStyle, /stroke-width:\s*1\.55|scale\(1\.33,\s*1\.11\)/, 'retired SVG stretch and stroke compensation must not return');
    assert.match(style, /\.dz-home-top-favorite svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*stroke-width:\s*1\.8;/, 'heart and replacement bell must share the same nominal box and line weight');
});

test('notification CSS and presentation script are cache-busted before marketplace runtime', () => {
    const index = fs.readFileSync(indexPath, 'utf8');
    assert.match(index, /dz-buyer-notifications\.css\?v=UI17\.4/);
    assert.match(index, /dz-buyer-notifications\.js\?v=UI17\.4[\s\S]*marketplace-app\.js\?v=UI16C\.0-UI17\.4/);
});
