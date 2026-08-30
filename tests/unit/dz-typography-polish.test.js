const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../..');
const typographyPath = path.join(root, 'webapp/css/dz-typography-polish.css');
const compositionPath = path.join(root, 'webapp/js/frontend-composition.js');

function weightFor(css, selector) {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = css.match(new RegExp(`${escaped}\\s*\\{[^}]*font-weight:\\s*([0-9]+)`, 'm'));
  return match ? Number(match[1]) : null;
}

test('DZ typography polish layer defines the approved commercial hierarchy', () => {
  assert.equal(fs.existsSync(typographyPath), true, 'typography polish stylesheet must exist');
  const css = fs.readFileSync(typographyPath, 'utf8');

  assert.equal(weightFor(css, 'body.nevo-native-app #productPage #productName'), 650);
  assert.equal(weightFor(css, 'body.nevo-native-app #productPage #productPrice'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app #productPage .product-detail-shop'), 500);
  assert.equal(weightFor(css, 'body.nevo-native-app #productPage .product-action-btn'), 600);

  assert.equal(weightFor(css, 'body.nevo-native-app .nv-catalog-card .product-name'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .nv-catalog-card .product-price'), 700);
  assert.equal(weightFor(css, 'body.nevo-native-app .home-section-title'), 600);
  assert.equal(weightFor(css, 'body.nevo-native-app .hero-slide-title'), 700);

  assert.equal(weightFor(css, '.swp-editor-sheet .swp-editor-header h2'), 650);
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-section-title'), 600);
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-field > span'), 500);
  assert.equal(weightFor(css, '.swp-editor-sheet .swp-editor-footer button'), 600);
});

test('frontend composition loads typography polish after marketplace feature styles', () => {
  const composition = fs.readFileSync(compositionPath, 'utf8');
  assert.match(composition, /DZ_TYPOGRAPHY_BUILD\s*=\s*'TP\.1'/);
  assert.match(composition, /\.\/css\/dz-typography-polish\.css\?v='\s*\+\s*encodeURIComponent\(DZ_TYPOGRAPHY_BUILD\)/);
});
