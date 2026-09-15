'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const buyerSource = fs.readFileSync(path.join(ROOT, 'webapp/js/buyer-returns-runtime.js'), 'utf8');

test('buyer is told saved return details do not need to be explained again', () => {
  assert.match(buyerSource, /Повторно объяснять продавцу не нужно/);
  assert.match(buyerSource, /showToast/);
});
