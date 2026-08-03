const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const exists = relative => fs.existsSync(path.join(root, relative));
const assert = (condition, message) => {
    if (!condition) throw new Error(message);
};

const html = read('webapp/superadmin.html');
const css = read('webapp/css/nevo-native-superadmin.css');

assert(html.includes('data-build="3C.21.0-native-control-center"'), 'superadmin build marker missing');
assert(html.includes('./css/nevo-native-superadmin.css?v=3C.21.0'), 'native superadmin stylesheet missing');
assert(!html.includes('./css/superadmin.css'), 'legacy superadmin.css is still linked');
assert(!exists('webapp/css/superadmin.css'), 'legacy superadmin.css still exists');
assert(html.indexOf('id="superadminControlDock"') < html.indexOf('<main class="superadmin-container"'), 'control dock must be above main content');
assert(!html.includes('class="bottom-tabs"'), 'legacy floating bottom navigation is still present');
assert(html.includes('class="superadmin-topbar"'), 'native topbar missing');
assert(html.includes('class="superadmin-filter-toolbar"'), 'order filter toolbar missing');
assert(html.includes('id="auditSearch"'), 'audit search missing');
assert(html.includes('function filterOrders()'), 'client-side order filtering missing');
assert(html.includes('function filterAuditEvents()'), 'audit filtering missing');
assert(html.includes('function refreshCurrentTab()'), 'current-section refresh missing');
assert(html.includes('function requestSuperadminConfirmation({'), 'native confirmation sheet missing');
assert(!/\bconfirm\s*\(/.test(html), 'browser confirm is still used');
assert(!/\bprompt\s*\(/.test(html), 'browser prompt is still used');
assert(html.includes("btn.setAttribute('aria-current', 'page')"), 'active navigation semantics missing');
assert(html.includes("tg?.HapticFeedback?.selectionChanged?.()"), 'navigation haptic missing');
assert(css.includes('Stage 13.7 — Native Superadmin Control Center'), 'native control center layer missing');
assert(css.includes('.superadmin-control-dock'), 'sticky control dock styles missing');
assert(css.includes('.superadmin-confirm-overlay'), 'confirmation sheet styles missing');
assert(css.includes('body.superadmin-theme-dark'), 'dark theme tokens missing');
assert(css.includes('@media (prefers-reduced-motion: reduce)'), 'reduced motion support missing');
assert(!css.includes('!important'), 'native superadmin CSS contains !important');
assert(!/backdrop-filter\s*:/i.test(css), 'native superadmin CSS contains backdrop filter');
assert(!/filter\s*:\s*blur\(/i.test(css), 'native superadmin CSS contains blur filter');
assert(!css.endsWith('\n\n'), 'native superadmin CSS has an extra blank line at EOF');

console.log('Native superadmin control center regression: PASSED');
