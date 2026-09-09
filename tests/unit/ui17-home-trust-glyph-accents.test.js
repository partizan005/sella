'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');
const style = fs.readFileSync(stylePath, 'utf8');

assert.match(style, /background:\s*#E9EDF1;/, 'light neutral trust background stays unchanged');
assert.match(style, /background:\s*#252D36;/, 'dark neutral trust background stays unchanged');
assert.match(
    style,
    /data-trust="delivery"[^}]*\.dz-home-trust-icon[^}]*\{[^}]*color:\s*var\(--dz-home-blue\)/s,
    'delivery glyph uses the Home blue accent'
);
assert.match(
    style,
    /data-trust="verified"[^}]*\.dz-home-trust-icon[^}]*\{[^}]*color:\s*var\(--dz-home-trust-green\)/s,
    'verified glyph uses the trust green accent'
);
assert.match(
    style,
    /data-trust="offers"[^}]*\.dz-home-trust-icon[^}]*\{[^}]*color:\s*var\(--dz-home-audience-women\)/s,
    'offers glyph uses the calm coral accent'
);
assert.match(
    style,
    /data-trust="support"[^}]*\.dz-home-trust-icon[^}]*\{[^}]*color:\s*var\(--dz-home-blue\)/s,
    'support glyph uses the Home blue accent'
);

assert.doesNotMatch(
    style,
    /data-trust="(?:delivery|verified|offers|support)"[^}]*\.dz-home-trust-icon[^}]*\{[^}]*background:/s,
    'semantic accents must color glyphs only and must not reintroduce per-item backgrounds'
);

console.log('UI17.5G trust glyph accents contract: PASS');
