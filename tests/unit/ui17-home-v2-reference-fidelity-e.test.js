'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const interactionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');

assert.equal(fs.existsSync(interactionStylePath), true, 'UI17.5F must keep the bounded Home polish owner');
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
    /\.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*border-radius:\s*13px;[^}]*color:\s*#4B5563;[^}]*background:\s*#E9EDF1;/,
    'light trust shortcuts must use one neutral 40px icon tile'
);
assert.match(
    style,
    /\.dz-home-trust-icon svg\s*\{[^}]*width:\s*26px;[^}]*height:\s*26px;[^}]*stroke-width:\s*1\.8;/,
    'trust glyphs must share one 26px size and stroke weight'
);
assert.match(
    style,
    /body\.theme-dark-premium\.nevo-native-app \.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*color:\s*#D2D8E0;[^}]*background:\s*#252D36;/,
    'dark trust shortcuts must use one neutral graphite treatment'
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

console.log('UI17.5F neutral trust strip contract: PASS');
