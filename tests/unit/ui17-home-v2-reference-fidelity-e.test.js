'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const interactionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');

assert.equal(fs.existsSync(interactionStylePath), true, 'UI17.5E must keep the bounded Home polish owner');
const style = fs.readFileSync(interactionStylePath, 'utf8');

assert.match(
    style,
    /\.notification-trigger::before\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;[^}]*mask:[^}]*bell/i,
    'notification bell must use a full visual-bound replacement glyph inside the shared 24px baseline'
);
assert.match(
    style,
    /\.notification-trigger\s*>\s*(?:svg|i)[^{]*\{[^}]*opacity:\s*0/,
    'the undersized legacy bell glyph must not remain visible behind the replacement'
);

assert.match(
    style,
    /\.dz-home-audience\s*\{[^}]*min-height:\s*44px;[^}]*padding:\s*4px;[^}]*border-radius:\s*999px;/,
    'audience rail must be search-height-adjacent and fully pill rounded'
);
assert.match(
    style,
    /\.dz-home-audience-option\s*\{[^}]*min-height:\s*36px;[^}]*border-radius:\s*999px;/,
    'audience active segment must use the same full pill geometry'
);

assert.match(
    style,
    /\.dz-home-trust-icon\s*\{[^}]*width:\s*38px;[^}]*height:\s*38px;[^}]*border-radius:\s*12px;/,
    'trust shortcuts must use the compact reference color-backed icon tile'
);
assert.match(
    style,
    /\.dz-home-trust-icon svg\s*\{[^}]*width:\s*24px;[^}]*height:\s*24px;/,
    'trust glyphs must share the 24px icon baseline'
);

const homeNavSelector = /body\.nevo-native-app:has\(#homePage\.dz-home-v2-ready:not\(\.dz-home-v2-shop-mode\):not\(\[hidden\]\)\) #bottomNav\.nevo-ref-tabbar/;
assert.match(style, homeNavSelector, 'bottom navigation correction must be scoped to the active marketplace Home only');
assert.match(
    style,
    /#bottomNav\.nevo-ref-tabbar\s+\.nevo-ref-tabbar-item\s*\{[^}]*min-height:\s*48px\s*!important;/,
    'Home bottom navigation item height must be slightly reduced'
);
assert.match(
    style,
    /#bottomNav\.nevo-ref-tabbar\s+\.nevo-ref-tabbar-icon\s*>\s*svg\s*\{[^}]*width:\s*24px\s*!important;[^}]*height:\s*24px\s*!important;/,
    'Home bottom navigation glyphs must share the same 24px baseline as Home actions'
);

console.log('UI17.5E Home reference fidelity contract: PASS');
