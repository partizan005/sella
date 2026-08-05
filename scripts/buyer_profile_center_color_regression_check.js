#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const assert = (condition, message) => {
    if (!condition) {
        console.error(`Buyer profile center/color regression: FAILED\n- ${message}`);
        process.exit(1);
    }
};

const index = read('webapp/index.html');
const css = read('webapp/css/nevo-native-profile-orders.css');
const bot = read('bot/bot.py');

assert(index.includes('data-build="3C.34.0-release-security-gate"'), 'profile correction build marker missing');
assert(index.includes('class="profile-v2-identity profile-v2-identity--centered"'), 'dedicated centered profile header class missing');
assert(index.includes('profile-v2-quick-icon-orders nv-semantic-icon nv-semantic-blue'), 'orders icon is not semantic blue');
assert(index.includes('profile-v2-quick-icon-favorites nv-semantic-icon nv-semantic-red'), 'favorites icon is not semantic red');
assert(index.includes('profile-icon-purple nv-semantic-icon nv-semantic-purple'), 'appearance icon is not semantic purple');
assert(index.includes('profile-icon-green nv-semantic-icon nv-semantic-green'), 'help icon is not semantic green');
assert(index.includes('profile-icon-cyan nv-semantic-icon nv-semantic-cyan'), 'support icon is not semantic cyan');

assert(css.includes('.nv-buyer-profile .profile-v2-quick-icon:not(.nv-semantic-icon) {'), 'quick icon fallback still overrides semantic colors');
assert(css.includes('.nv-buyer-profile .profile-v2-row-icon:not(.nv-semantic-icon) {'), 'row icon fallback still overrides semantic colors');
assert(!css.includes('.nv-buyer-profile .profile-v2-quick-icon {'), 'conflicting generic quick icon selector remains');
assert(!css.includes('.nv-buyer-profile .profile-v2-row-icon {'), 'conflicting generic row icon selector remains');

assert(css.includes('#profilePage.nv-buyer-profile > .profile-v2-identity.profile-v2-identity--centered {'), 'strong centered profile header selector missing');
assert(css.includes('#profilePage.nv-buyer-profile > .profile-v2-identity--centered > .profile-v2-identity-main {'), 'strong centered profile content selector missing');
assert(css.includes('flex-direction: column;'), 'profile identity is not forced into a vertical stack');
assert(css.includes('align-items: center;'), 'profile identity is not centered');
assert(css.includes('text-align: center;'), 'profile text is not centered');
assert(!css.includes('!important'), 'profile correction CSS contains !important');
assert(bot.includes('WEBAPP_RUNTIME_VERSION = "3C.34.0"'), 'bot runtime version missing');

console.log('Buyer profile center/color regression: PASSED');
