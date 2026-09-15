const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const source = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');

test('frontend composition loads UI-13 favorite feedback only on marketplace', () => {
  assert.match(source, /const DZ_FAVORITE_FEEDBACK_BUILD = 'UI13\.0';/);
  assert.match(source, /function loadDzFavoriteFeedback\(\)/);
  assert.match(source, /\.\/js\/dz-favorite-feedback\.js\?v=/);
  assert.match(source, /loadDzFavoriteFeedback\(\);/);
});
