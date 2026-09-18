'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const icons = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-icons.js'), 'utf8');

test('refresh has exactly one canonical SVG definition', () => {
  assert.match(icons, /\n\s*refresh:\s*'<path d="M20 4\.5v5h-5"\/><path d="M20 9\.5A8 8 0 1 0 17\.6 16"\/>',/);
  assert.doesNotMatch(icons, /\n\s*'refresh-cw':\s*'<path/);
  assert.doesNotMatch(icons, /\n\s*'action-refresh':\s*'<path/);
  assert.doesNotMatch(icons, /\n\s*'orders-refresh':\s*'<path/);
});

test('legacy refresh names resolve only through aliases', () => {
  assert.match(icons, /'refresh-cw':\s*'refresh'/);
  assert.match(icons, /'action-refresh':\s*'refresh'/);
  assert.match(icons, /'orders-refresh':\s*'refresh'/);
});

test('counter-clockwise rotate remains distinct from refresh semantics', () => {
  assert.match(icons, /'rotate-ccw':\s*'<path/);
  assert.match(icons, /'refresh-ccw':\s*'rotate-ccw'/);
});

test('icon authority version advances after canonical cleanup', () => {
  assert.match(icons, /version:\s*'LAUNCH3C\.3'/);
});
