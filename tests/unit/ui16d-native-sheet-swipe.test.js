const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const modulePath = path.join(ROOT, 'webapp/js/dz-plp-sheet-swipe.js');
const compositionPath = path.join(ROOT, 'webapp/js/frontend-composition.js');
const indexPath = path.join(ROOT, 'webapp/index.html');
const cssPath = path.join(ROOT, 'webapp/css/dz-plp-sheet-swipe.css');
let swipe = null;
try { swipe = require(modulePath); } catch (_) { swipe = null; }
const source = fs.existsSync(modulePath) ? fs.readFileSync(modulePath, 'utf8') : '';
const compositionSource = fs.readFileSync(compositionPath, 'utf8');
const indexSource = fs.readFileSync(indexPath, 'utf8');
const cssSource = fs.existsSync(cssPath) ? fs.readFileSync(cssPath, 'utf8') : '';

test('UI16D exposes reusable native sheet gesture policy', () => {
    assert.ok(swipe, 'dz-plp-sheet-swipe.js must exist');
    assert.equal(swipe.BUILD, 'UI16D.0');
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

test('UI16D reuses canonical close functions and does not re-enable Telegram vertical swipes', () => {
    assert.match(source, /closePlpFilterSheet/);
    assert.match(source, /closePlpSortSheet/);
    assert.doesNotMatch(source, /enableVerticalSwipes/);
});

test('UI16D is wired by frontend composition and owns isolated drag animation CSS', () => {
    assert.match(compositionSource, /DZ_PLP_SHEET_SWIPE_BUILD/);
    assert.match(compositionSource, /dz-plp-sheet-swipe\.css/);
    assert.match(compositionSource, /dz-plp-sheet-swipe\.js/);
    assert.match(cssSource, /\.dz-plp-sheet\.is-dragging/);
    assert.match(cssSource, /\.dz-plp-sheet\.is-swipe-closing/);
    assert.match(cssSource, /\.dz-plp-sheet\.is-swipe-returning/);
});

test('UI16D cache-busts the composition owner that loads swipe assets', () => {
    assert.match(compositionSource, /const BUILD = '17\.7\.12'/);
    assert.match(indexSource, /frontend-composition\.js\?v=17\.7\.12/);
});
