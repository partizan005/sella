const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const exists = relative => fs.existsSync(path.join(root, relative));
const assert = (condition, message) => {
    if (!condition) throw new Error(message);
};

const html = read('webapp/admin.html');
const css = read('webapp/css/nevo-native-admin.css');

assert(html.includes('data-admin-ui="3C.17.0-native-seller-workspace"'), 'admin build marker missing');
assert(html.includes('./css/nevo-native-admin.css?v=3C.17.0'), 'native admin stylesheet missing');
assert(!html.includes('./css/admin.css'), 'legacy admin.css is still linked');
assert(!html.includes('admin-shell.css'), 'legacy admin-shell.css is still linked');
assert(!html.includes('./css/no-liquid-glass.css'), 'seller admin still depends on no-liquid-glass override');
assert(!exists('webapp/css/admin.css'), 'legacy admin.css still exists');
assert(!exists('webapp/css/admin-shell.css'), 'legacy admin-shell.css still exists');
assert(html.indexOf('id="adminControlDock"') < html.indexOf('<main class="container admin-container">'), 'workspace tabs were not moved above main content');
assert(html.includes('role="tablist"'), 'admin workspace tablist semantics missing');
assert(html.includes("button.setAttribute('aria-selected'"), 'tab selected state is not synchronized');
assert(html.includes("window.NEVO_ADMIN_BUILD = '3C.17.0'"), 'admin JavaScript build version missing');
assert(css.includes('Stage 13.6 — Telegram-native seller workspace'), 'final native admin layer missing');
assert(css.includes('position: sticky;') && css.includes('.admin-control-dock'), 'sticky workspace navigation missing');
assert(css.includes('--admin-surface: #FFFFFF;'), 'light theme tokens missing');
assert(css.includes('--admin-surface: #151B24;'), 'dark theme tokens missing');
assert(css.includes('@media (prefers-reduced-motion: reduce)'), 'reduced motion support missing');
assert(!css.includes('!important'), 'native admin CSS contains !important');
assert(!/backdrop-filter\s*:/i.test(css), 'native admin CSS contains backdrop filter');
assert(!/filter\s*:\s*blur\(/i.test(css), 'native admin CSS contains blur filter');
assert(!css.endsWith('\n\n'), 'native admin CSS has an extra blank line at EOF');

console.log('Native seller admin regression: PASSED');
