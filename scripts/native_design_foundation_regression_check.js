'use strict';

const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');
const index = read('webapp', 'index.html');
const admin = read('webapp', 'admin.html');
const superadmin = read('webapp', 'superadmin.html');
const app = read('webapp', 'js', 'marketplace-app.js');
const core = read('webapp', 'css', 'nevo-native-core.css');
const profile = read('webapp', 'css', 'profile-v2.css');
const bot = read('bot', 'bot.py');

const failures = [];
const requireIn = (source, token, message) => {
    if (!source.includes(token)) failures.push(message);
};

requireIn(index, 'data-build="3C.25.0-native-foundation"', 'buyer build marker missing');
requireIn(index, 'class="theme-neutral nevo-native-app"', 'buyer native body class missing');
requireIn(admin, 'nevo-native-admin', 'admin native foundation class missing');
requireIn(superadmin, 'nevo-native-superadmin', 'superadmin native foundation class missing');

for (const source of [index, admin, superadmin]) {
    requireIn(source, './css/nevo-native-core.css?v=3C.25.0', 'shared native core is not linked everywhere');
}

for (const token of [
    'id="profileRoleTabs"',
    'id="profilePersonalTab"',
    'id="profileShopTab"',
    'id="profilePersonalPane"',
    'id="profileShopPane"',
    'role="tablist"',
    'role="tabpanel"'
]) {
    requireIn(index, token, `profile role structure missing: ${token}`);
}

for (const token of [
    "const PROFILE_ROLE_STORAGE_KEY = 'nevo_profile_role'",
    'function setProfileRoleTab(tab, options = {})',
    'function syncProfileRoleTabs(options = {})',
    'profileSellerVerified = options.hasSeller === true',
    "syncProfileRoleTabs({ hasSeller: true, restore: true })",
    "syncProfileRoleTabs({ hasSeller: false, restore: false })"
]) {
    requireIn(app, token, `profile role runtime missing: ${token}`);
}

for (const token of [
    '.nv-segmented',
    '.nv-list',
    '.profile-role-tabs',
    '.profile-role-pane[hidden]',
    '.seller-profile-primary-card + .seller-profile-primary-card::before'
]) {
    const source = token.startsWith('.nv-') ? core : profile;
    requireIn(source, token, `native style missing: ${token}`);
}

if (core.includes('!important')) failures.push('native core must not introduce !important');
requireIn(bot, 'WEBAPP_RUNTIME_VERSION = "3C.25.0"', 'bot runtime version not updated');

if (failures.length) {
    console.error('Native design foundation regression: FAILED');
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log('Native design foundation regression: PASSED');
