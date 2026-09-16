'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const entry = fs.readFileSync(path.join(ROOT, 'webapp/js/frontend-composition.js'), 'utf8');
const buyer = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-buyer-experience-composition.js'), 'utf8');
const retirement = fs.readFileSync(path.join(ROOT, 'webapp/css/dz-reconciliation.css'), 'utf8');

test('reconciliation entry preserves production core ordering before buyer owners', () => {
  const core = entry.indexOf('frontend-core-composition.js');
  const preview = entry.indexOf('dz-buyer-experience-composition.js');
  assert.ok(core !== -1 && preview !== -1 && core < preview);
  assert.match(entry, /dzFrontendReconciliation/);
});

test('buyer composition owns presentation only', () => {
  assert.doesNotMatch(buyer, /\/returns\/(?:create|action|list)/);
  assert.doesNotMatch(buyer, /seller-workspace-runtime\.js/);
  assert.doesNotMatch(buyer, /seller-workspace-telegram\.js/);
  assert.doesNotMatch(buyer, /SUPABASE_(?:KEY|SERVICE|ROLE)/);
  assert.match(buyer, /dz-home-v2\.js/);
  assert.match(buyer, /dz-catalog-hub-v2\.js/);
  assert.match(buyer, /dz-stores-routing\.js/);
  assert.match(buyer, /dz-storefront-v2\.js/);
});

test('legacy Home cannot visually coexist with Home V2', () => {
  assert.match(retirement, /#homePage\.dz-home-v2-ready/);
  assert.match(retirement, /:not\(#dzHomeV2\)/);
  assert.match(retirement, /#shopBanner/);
  assert.match(retirement, /display:\s*none\s*!important/);
});
