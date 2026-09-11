const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../../webapp/js/dz-stores-routing.js'), 'utf8');

function body(name) {
  const start = source.indexOf(`function ${name}(`);
  assert.notEqual(start, -1, `${name} must exist`);
  const next = source.indexOf('\nasync function ', start + 1);
  return source.slice(start, next === -1 ? source.length : next);
}

test('UI18C opens the dedicated UI18E storefront after shop catalog load', () => {
  const open = body('openStorefront');
  assert.match(open, /DZ_STOREFRONT_V2_CONTROLLER/);
  assert.match(open, /\.open\s*\(/);
  assert.match(open, /_currentShop\s*\|\|\s*store/);
});

test('returning from storefront hides UI18E before restoring Stores Index', () => {
  const back = body('returnFromStorefront');
  assert.match(back, /DZ_STOREFRONT_V2_CONTROLLER/);
  assert.match(back, /\.hide\s*\(/);
  assert.ok(back.indexOf('.hide') < back.indexOf('showStoresPage'), 'storefront hides before Stores is shown');
});
