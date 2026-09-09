'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const ROOT = path.resolve(__dirname, '..', '..');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const style = fs.readFileSync(stylePath, 'utf8');

function rule(selector) {
    const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const match = style.match(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`));
    assert.ok(match, `missing CSS owner for ${selector}`);
    return match[1];
}

test('top bell and heart use the approved optical balance without tiles', () => {
    const bell = rule('body.nevo-native-app .home-page.dz-home-v2-ready .notification-trigger svg');
    const heart = rule('body.nevo-native-app .home-page.dz-home-v2-ready .dz-home-top-favorite svg');
    const button = rule('body.nevo-native-app .home-page.dz-home-v2-ready .buyer-icon-btn');

    assert.match(bell, /width:\s*28px/);
    assert.match(bell, /height:\s*28px/);
    assert.match(bell, /stroke-width:\s*1\.6/);
    assert.match(bell, /transform:\s*none/);
    assert.match(heart, /width:\s*24px/);
    assert.match(heart, /height:\s*24px/);
    assert.match(heart, /stroke-width:\s*1\.8/);
    assert.match(button, /width:\s*40px/);
    assert.match(button, /height:\s*40px/);
    assert.match(button, /background:\s*transparent/);
});

test('trust shortcuts keep text outside the icon tile like reference 4', () => {
    const item = rule('body.nevo-native-app .dz-home-trust-item');
    const icon = rule('body.nevo-native-app .dz-home-trust-icon');
    const iconSvg = rule('body.nevo-native-app .dz-home-trust-icon svg');

    assert.match(item, /background:\s*transparent/);
    assert.match(item, /border:\s*0/);
    assert.match(item, /border-radius:\s*0/);
    assert.match(item, /padding:\s*0\s+2px/);
    assert.match(icon, /width:\s*40px/);
    assert.match(icon, /height:\s*40px/);
    assert.match(icon, /border-radius:\s*13px/);
    assert.match(iconSvg, /width:\s*26px/);
    assert.match(iconSvg, /height:\s*26px/);

    assert.match(style, /data-trust="delivery"[^}]*\.dz-home-trust-icon[\s\S]*?background:\s*var\(--dz-home-blue-soft\)/);
    assert.match(style, /data-trust="verified"[^}]*\.dz-home-trust-icon[\s\S]*?background:\s*var\(--dz-home-trust-green-soft\)/);
    assert.match(style, /data-trust="offers"[^}]*\.dz-home-trust-icon[\s\S]*?background:\s*var\(--dz-home-trust-coral-soft\)/);
    assert.match(style, /data-trust="support"[^}]*\.dz-home-trust-icon[\s\S]*?background:\s*var\(--dz-home-blue-soft\)/);
});

test('audience rail uses the rounder reference geometry and keeps All dark', () => {
    const rail = rule('body.nevo-native-app .dz-home-audience');
    const option = rule('body.nevo-native-app .dz-home-audience-option');
    const all = rule('body.nevo-native-app .dz-home-audience-option[data-audience="all"].is-active');

    assert.match(rail, /min-height:\s*48px/);
    assert.match(rail, /border-radius:\s*22px/);
    assert.match(option, /min-height:\s*40px/);
    assert.match(option, /border-radius:\s*18px/);
    assert.match(all, /background:\s*var\(--dz-home-audience-all\)/);
    assert.match(style, /--dz-home-audience-all:\s*#17191e/);
});

test('product cards use the lighter reference surface and compact rail density', () => {
    const card = rule('body.nevo-native-app .dz-home-product-card');
    const media = rule('body.nevo-native-app .dz-home-product-media');
    const favorite = rule('body.nevo-native-app .dz-home-product-favorite svg');

    assert.match(style, /--dz-home-card-width:\s*clamp\(104px,\s*29vw,\s*120px\)/);
    assert.match(card, /border:\s*0/);
    assert.match(card, /box-shadow:\s*none/);
    assert.match(media, /aspect-ratio:\s*1\s*\/\s*1/);
    assert.match(favorite, /width:\s*18px/);
    assert.match(favorite, /height:\s*18px/);
    assert.match(style, /body\.theme-dark-premium \.dz-home-product-card\s*\{[^}]*box-shadow:\s*none/);
});
