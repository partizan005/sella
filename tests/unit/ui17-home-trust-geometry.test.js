'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');
const style = fs.readFileSync(stylePath, 'utf8');

assert.match(
    style,
    /\.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*width:\s*46px;[^}]*height:\s*40px;[^}]*border-radius:\s*16px;/s,
    'trust icon container uses approved 46x40 geometry with 16px radius'
);

console.log('UI17.5H trust geometry contract: PASS');
