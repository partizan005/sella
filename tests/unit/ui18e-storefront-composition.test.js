'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(
  path.join(__dirname, '../../webapp/js/frontend-composition.js'),
  'utf8'
);

test('frontend composition owns versioned UI18E assets', () => {
  assert.match(source, /DZ_STOREFRONT_V2_BUILD\s*=\s*'UI18E\.0'/);
  assert.match(source, /\.\/css\/dz-storefront-v2\.css\?v=/);
  assert.match(source, /\.\/js\/dz-storefront-v2\.js\?v=/);
  assert.match(source, /\.\/js\/dz-storefront-pdp-return\.js\?v=/);
  assert.match(source, /DZ_STOREFRONT_V2_READY/);
});

test('Storefront V2 is ready before Stores routing can open a shop', () => {
  const storefront = source.indexOf("'./js/dz-storefront-v2.js?v='");
  const bridge = source.indexOf("'./js/dz-storefront-pdp-return.js?v='");
  const routing = source.indexOf("'./js/dz-stores-routing.js?v='");
  assert.ok(storefront >= 0, 'storefront runtime is composed');
  assert.ok(bridge > storefront, 'PDP return bridge loads after storefront runtime');
  assert.ok(routing > bridge, 'Stores routing loads only after UI18E runtime + bridge');
});

test('composition remains the only Storefront V2 asset owner', () => {
  const routingSource = fs.readFileSync(
    path.join(__dirname, '../../webapp/js/dz-stores-routing.js'),
    'utf8'
  );
  assert.doesNotMatch(routingSource, /\.\/js\/dz-storefront-v2\.js\?v=/);
  assert.doesNotMatch(routingSource, /\.\/css\/dz-storefront-v2\.css\?v=/);
  assert.doesNotMatch(routingSource, /\.\/js\/dz-storefront-pdp-return\.js\?v=/);
  assert.match(routingSource, /DZ_STOREFRONT_V2_READY/);
});

test('asset failure never promotes a partial storefront controller to ready', () => {
  const failStart = source.indexOf('const fail = function ()');
  assert.notEqual(failStart, -1, 'composition defines explicit Storefront failure handling');
  const loadBridgeStart = source.indexOf('const loadBridge = function ()', failStart);
  assert.ok(loadBridgeStart > failStart, 'failure handler is bounded before bridge loader');
  const failBody = source.slice(failStart, loadBridgeStart);
  assert.match(failBody, /resolveReady\(null\)/, 'readiness resolves null on any asset failure');
  assert.doesNotMatch(failBody, /finish\(null\)/, 'failure must not reuse a partially created global controller');
});
