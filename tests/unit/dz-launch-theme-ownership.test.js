'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtimeCss = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/runtime-stability.css'),
  'utf8'
);
const themeCss = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/theme-appearance.css'),
  'utf8'
);

test('buyer launch blue remains authoritative over the legacy theme splash palette', () => {
  assert.match(
    themeCss,
    /html\[data-nevo-theme\]\s+body\.nevo-native-app\s+#nevoBootSplash\s*\{[\s\S]*?background:\s*var\(--nv-bg\)\s*!important/,
    'test fixture must keep detecting the legacy theme rule that caused the iPhone UAT regression'
  );
  assert.match(
    runtimeCss,
    /html\[data-nevo-theme\]\s+body\.nevo-native-app:not\(\.admin-app\):not\(\.superadmin-app\)\s+#nevoBootSplash\s*\{[\s\S]*?background-color:\s*#2AABEE\s*!important;[\s\S]*?background-image:\s*none\s*!important;/i,
    'buyer runtime must own a higher-specificity blue splash in both themes'
  );
});
