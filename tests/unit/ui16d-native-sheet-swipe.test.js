const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const modulePath = path.join(ROOT, 'webapp/js/dz-plp-sheet-swipe.js');
const compositionPath = path.join(ROOT, 'webapp/js/frontend-composition.js');
const cssPath = path.join(ROOT, 'webapp/css/dz-plp-sheet-swipe.css');
const shareCssPath = path.join(ROOT, 'webapp/css/dz-pdp-share-accessibility.css');
const shareRuntimePath = path.join(ROOT, 'webapp/js/dz-pdp-share-accessibility.js');
let swipe = null;
try { swipe = require(modulePath); } catch (_) { swipe = null; }
const source = fs.existsSync(modulePath) ? fs.readFileSync(modulePath, 'utf8') : '';
const compositionSource = fs.readFileSync(compositionPath, 'utf8');
const cssSource = fs.existsSync(cssPath) ? fs.readFileSync(cssPath, 'utf8') : '';
const shareCssSource = fs.existsSync(shareCssPath) ? fs.readFileSync(shareCssPath, 'utf8') : '';
const shareRuntimeSource = fs.existsSync(shareRuntimePath) ? fs.readFileSync(shareRuntimePath, 'utf8') : '';

test('UI16D exposes reusable native sheet gesture policy', () => {
    assert.ok(swipe, 'dz-plp-sheet-swipe.js must exist');
    assert.equal(swipe.BUILD, 'UI16D.1');
    assert.equal(typeof swipe.shouldStartDrag, 'function');
    assert.equal(typeof swipe.shouldDismiss, 'function');
});

test('UI16D starts downward drag only from a safe grab context', () => {
    assert.equal(swipe.shouldStartDrag({ deltaY: 18, scrollTop: 0, fromGrabber: true, interactive: false, keyboardActive: false }), true);
    assert.equal(swipe.shouldStartDrag({ deltaY: 18, scrollTop: 0, fromGrabber: false, interactive: false, keyboardActive: false }), true);
    assert.equal(swipe.shouldStartDrag({ deltaY: 18, scrollTop: 24, fromGrabber: false, interactive: false, keyboardActive: false }), false);
    assert.equal(swipe.shouldStartDrag({ deltaY: -18, scrollTop: 0, fromGrabber: true, interactive: false, keyboardActive: false }), false);
    assert.equal(swipe.shouldStartDrag({ deltaY: 18, scrollTop: 0, fromGrabber: false, interactive: true, keyboardActive: false }), false);
    assert.equal(swipe.shouldStartDrag({ deltaY: 18, scrollTop: 0, fromGrabber: true, interactive: false, keyboardActive: true }), false);
});

test('UI16D dismisses by distance or deliberate downward velocity', () => {
    assert.equal(swipe.shouldDismiss({ distance: 170, elapsedMs: 500, sheetHeight: 700 }), true);
    assert.equal(swipe.shouldDismiss({ distance: 65, elapsedMs: 90, sheetHeight: 700 }), true);
    assert.equal(swipe.shouldDismiss({ distance: 45, elapsedMs: 300, sheetHeight: 700 }), false);
    assert.equal(swipe.shouldDismiss({ distance: -20, elapsedMs: 80, sheetHeight: 700 }), false);
});

test('UI16D registry covers every DZ bottom sheet with canonical close owners', () => {
    assert.ok(Array.isArray(swipe.SHEET_CONFIGS), 'SHEET_CONFIGS must be exported');
    const byKey = Object.fromEntries(swipe.SHEET_CONFIGS.map(config => [config.key, config]));
    const expected = {
        plpFilter: 'closePlpFilterSheet',
        plpSort: 'closePlpSortSheet',
        notifications: 'closeNotifications',
        appearance: 'closeThemeAppearanceSheet',
        categories: 'closeAllCategoriesSheet',
        actionMenu: 'closeNevoActionMenu',
        orderFilter: 'closeOrderFilterSheet',
        share: 'closeShareSheet',
        sizeGuide: 'closeSizeGuide'
    };
    for (const [key, closeName] of Object.entries(expected)) {
        assert.ok(byKey[key], `${key} sheet must be registered`);
        assert.equal(byKey[key].closeName, closeName, `${key} must use its canonical close owner`);
        assert.ok(byKey[key].overlaySelector, `${key} must declare an overlay selector`);
        assert.ok(byKey[key].sheetSelector, `${key} must declare a sheet selector`);
    }
});

test('UI16D reuses canonical close functions and does not re-enable Telegram vertical swipes', () => {
    assert.match(source, /closePlpFilterSheet/);
    assert.match(source, /closePlpSortSheet/);
    assert.match(source, /closeNotifications/);
    assert.match(source, /closeThemeAppearanceSheet/);
    assert.match(source, /closeAllCategoriesSheet/);
    assert.match(source, /closeNevoActionMenu/);
    assert.match(source, /closeOrderFilterSheet/);
    assert.match(source, /closeShareSheet/);
    assert.match(source, /closeSizeGuide/);
    assert.doesNotMatch(source, /enableVerticalSwipes/);
});

test('UI16D is wired by frontend composition and owns isolated drag animation CSS', () => {
    const buildMatch = compositionSource.match(/const BUILD = '(\d+)\.(\d+)\.(\d+)'/);
    assert.ok(buildMatch, 'frontend composition must expose a numeric build revision');
    const build = buildMatch.slice(1).map(Number);
    assert.ok(
        build[0] > 17 || (build[0] === 17 && (build[1] > 7 || (build[1] === 7 && build[2] >= 15))),
        'frontend composition must retain the UI16D wiring revision or a newer build'
    );
    assert.match(compositionSource, /DZ_PLP_SHEET_SWIPE_BUILD = 'UI16D\.1'/);
    assert.match(compositionSource, /dz-plp-sheet-swipe\.css/);
    assert.match(compositionSource, /dz-plp-sheet-swipe\.js/);
    assert.match(cssSource, /\.is-dz-sheet-dragging/);
    assert.match(cssSource, /\.is-dz-sheet-swipe-closing/);
    assert.match(cssSource, /\.is-dz-sheet-swipe-returning/);
});

test('UI16D restores the PDP share trigger after product decoration', () => {
    assert.ok(shareCssSource, 'dz-pdp-share-accessibility.css must exist');
    assert.ok(shareRuntimeSource, 'dz-pdp-share-accessibility.js must exist');
    assert.match(compositionSource, /DZ_PDP_SHARE_BUILD = 'UI16D\.2'/);
    assert.match(compositionSource, /dz-pdp-share-accessibility\.css/);
    assert.match(compositionSource, /dz-pdp-share-accessibility\.js/);
    assert.match(compositionSource, /load: loadDzPdpShareAccessibility/);
    assert.match(shareRuntimeSource, /dz:buyer-product-opened/);
    assert.match(shareRuntimeSource, /ensureShareTrigger/);
    assert.match(shareRuntimeSource, /productShareBtn/);
    assert.doesNotMatch(shareRuntimeSource, /MutationObserver/);
    assert.match(shareCssSource, /#productPage\s+#productShareBtn\s*\{[\s\S]*?display:grid\s*!important;/);
    assert.match(shareCssSource, /#productPage\s+#productShareBtn\s*\{[\s\S]*?width:44px;/);
    assert.match(shareCssSource, /#productPage\s+#productShareBtn\s*\{[\s\S]*?height:44px;/);
});
