'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const css = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/css/runtime-stability.css'),
  'utf8'
);

test('buyer splash fades by opacity without immediate visibility removal', () => {
  const buyerExit = css.match(/html\.nevo-runtime-ready body\.nevo-native-app #nevoBootSplash,[\s\S]*?\n\}/);
  assert.ok(buyerExit, 'buyer splash exit rule must exist');
  assert.match(buyerExit[0], /opacity:\s*0/);
  assert.match(buyerExit[0], /pointer-events:\s*none/);
  assert.match(buyerExit[0], /visibility:\s*visible\s*!important/,
    'WebKit must keep the composited splash visible while opacity animates');
  assert.doesNotMatch(buyerExit[0], /visibility:\s*hidden/,
    'buyer exit must not remove the layer before the opacity transition paints');
});

test('buyer splash keeps an opacity transition for the configured exit duration', () => {
  assert.match(css, /body\.nevo-native-app #nevoBootSplash[\s\S]*opacity var\(--dz-launch-exit-ms, 300ms\) ease/);
});
