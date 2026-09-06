const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const readinessCss = fs.readFileSync(path.join(ROOT, 'webapp/css/payment-readiness.css'), 'utf8');

test('seller entry visually joins tariffs and documents into one profile card', () => {
  assert.match(readinessCss, /#profilePage \.nevo-ref-seller-entry > button/);
  assert.match(readinessCss, /border-radius:\s*var\(--nevo-ref-radius\) var\(--nevo-ref-radius\) 0 0/);
  assert.match(readinessCss, /\[data-dz-compliance-link="tariffs"\]/);
  assert.match(readinessCss, /\[data-dz-compliance-link="documents"\]/);
  assert.match(readinessCss, /border-radius:\s*0 0 var\(--nevo-ref-radius\) var\(--nevo-ref-radius\)/);
});

test('seller hub typography matches ordinary profile rows instead of promotional bold', () => {
  assert.match(readinessCss, /\.nevo-ref-seller-entry-copy strong,[\s\S]*?font-weight:\s*500/);
  assert.match(readinessCss, /\.nevo-ref-seller-entry-copy small,[\s\S]*?font-weight:\s*400/);
  assert.match(readinessCss, /\[data-dz-compliance-link\] strong[\s\S]*?font-weight:\s*500/);
});

test('support and settings remain a separate card below seller compliance group', () => {
  assert.match(readinessCss, /\.nevo-ref-bottom-links > \.nevo-ref-list-row:not\(\[data-dz-compliance-link\]\):nth-last-child\(2\)/);
  assert.match(readinessCss, /margin-top:\s*10px/);
  assert.match(readinessCss, /\.nevo-ref-bottom-links > \.nevo-ref-list-row:not\(\[data-dz-compliance-link\]\):last-child/);
});
