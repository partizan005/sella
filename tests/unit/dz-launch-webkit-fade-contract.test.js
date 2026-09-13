'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = fs.readFileSync(
  path.resolve(__dirname, '../../webapp/js/runtime-stability.js'),
  'utf8'
);

test('buyer runtime keeps splash composited while opacity fades on WebKit', () => {
  assert.match(runtime,
    /setProperty\(['"]visibility['"],\s*['"]visible['"],\s*['"]important['"]\)/,
    'runtime must override legacy visibility:hidden during the fade window');
  assert.match(runtime,
    /setProperty\(['"]pointer-events['"],\s*['"]none['"]\)/,
    'fading splash must stop intercepting input');
  assert.match(runtime,
    /classList\.add\(['"]nevo-splash-hide['"]\)[\s\S]*setTimeout\(\(\)=>s\.remove\(\),exit\)/,
    'splash must stay mounted until the configured opacity fade finishes');
});

test('WebKit visibility override is applied before runtime-ready can trigger legacy hiding', () => {
  const visibilityIndex = runtime.indexOf("setProperty('visibility','visible','important')");
  const readyIndex = runtime.indexOf("root.classList.add('nevo-runtime-ready')");
  assert.ok(visibilityIndex >= 0, 'visibility override must exist');
  assert.ok(readyIndex >= 0, 'runtime-ready transition must exist');
  assert.ok(visibilityIndex < readyIndex,
    'visibility override must be installed before runtime-ready class changes CSS');
});
