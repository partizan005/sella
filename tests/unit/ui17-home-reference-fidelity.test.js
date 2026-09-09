'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const ROOT = path.resolve(__dirname, '..', '..');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css');
const interactionStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');
const style = fs.readFileSync(stylePath, 'utf8');
const interactionStyle = fs.readFileSync(interactionStylePath, 'utf8');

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

test('trust shortcuts keep text outside one unified neutral icon system', () => {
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

    assert.match(
        interactionStyle,
        /body\.nevo-native-app \.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*width:\s*40px;[^}]*height:\s*40px;[^}]*color:\s*#4B5563;[^}]*background:\s*#E9EDF1;/,
        'light trust icons must use one neutral treatment'
    );
    assert.match(
        interactionStyle,
        /body\.theme-dark-premium\.nevo-native-app \.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*color:\s*#D2D8E0;[^}]*background:\s*#252D36;/,
        'dark trust icons must use one neutral treatment'
    );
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
