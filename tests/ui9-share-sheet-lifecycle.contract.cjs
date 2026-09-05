const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const lifecycleSource = fs.readFileSync('webapp/js/dz-interaction-lifecycle.js', 'utf8');

let closeCalls = 0;
const shareNode = {
  disabled: false,
  querySelector() { return null; },
  click() { throw new Error('share lifecycle should use closeShareSheet owner'); },
};

const backButton = {
  onClick() {},
  offClick() {},
  show() {},
  hide() {},
};

const document = {
  documentElement: { dataset: {} },
  querySelector(selector) {
    return String(selector).includes('#shareSheet.visible') ? shareNode : null;
  },
};

const window = {
  Telegram: { WebApp: { BackButton: backButton } },
  updatePage() {},
  NEVO_SELLER_WORKSPACE: { open() {} },
  setTimeout() {},
  closeShareSheet() { closeCalls += 1; },
};

vm.runInNewContext(lifecycleSource, {
  window,
  document,
  console,
  Object,
  WeakMap,
}, { filename: 'dz-interaction-lifecycle.js' });

assert.strictEqual(window.DZ_INTERACTION_LIFECYCLE.build, 'UI1.1');
assert.strictEqual(
  window.DZ_INTERACTION_LIFECYCLE.dismissTopForBack(),
  true,
  'Telegram Back lifecycle must recognize #shareSheet.visible as active',
);
assert.strictEqual(closeCalls, 1, 'Back lifecycle must call closeShareSheet exactly once');

closeCalls = 0;
assert.strictEqual(
  window.DZ_INTERACTION_LIFECYCLE.dismissNavigationTransients(),
  true,
  'page navigation lifecycle must recognize #shareSheet.visible as active',
);
assert.strictEqual(closeCalls, 1, 'navigation lifecycle must call closeShareSheet exactly once');

console.log('UI9_SHARE_SHEET_LIFECYCLE_CONTRACT_OK');
