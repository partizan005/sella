'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const workspace = fs.readFileSync(path.join(ROOT, 'webapp/js/seller-workspace-runtime.js'), 'utf8');
const composition = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-core-composition.js'), 'utf8');
const tabsPolish = fs.readFileSync(path.join(ROOT, 'webapp/css/launch2-seller-tabs-polish.css'), 'utf8');

test('native seller orders and analytics skip the legacy presentation loader once Telegram owner is installed', () => {
  assert.match(workspace, /nativeOwnsPresentation/);
  assert.match(workspace, /window\.NEVO_SELLER_TELEGRAM/);
  assert.match(workspace, /nevo-seller-telegram-native/);
  assert.match(workspace, /target === 'orders'/);
  assert.match(workspace, /target === 'stats'/);
  assert.match(workspace, /if \(nativeOwnsPresentation\) return;/);
});

test('composition cache-busts the seller workspace runtime and tab polish', () => {
  assert.match(composition, /seller-workspace-runtime\.js\?v=LAUNCH3C\.0/);
  assert.match(composition, /nevoSellerWorkspaceRuntime[\s\S]*16\.2\.1/);
  assert.match(composition, /launch2-seller-tabs-polish\.css\?v=LAUNCH2\.2/);
  assert.match(composition, /dzLaunch2SellerTabsPolish[\s\S]*LAUNCH2\.2/);
});

test('active seller order tab uses a soft glow rather than a hard accent ring or filled state', () => {
  assert.match(tabsPolish, /button\[aria-pressed="true"\]/);
  assert.match(tabsPolish, /0 0 14px/);
  assert.match(tabsPolish, /16%/);
  assert.doesNotMatch(tabsPolish, /0 0 0 2px/);
  assert.doesNotMatch(tabsPolish, /56%/);
  assert.doesNotMatch(tabsPolish, /background\s*:\s*color-mix\(in srgb,\s*var\(--sw-accent\)/);
});
