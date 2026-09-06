const fs = require('fs');
const path = require('path');
const vm = require('vm');
const test = require('node:test');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..', '..');
const MODULE = path.join(ROOT, 'webapp/js/dz-favorite-feedback.js');

function bootHarness({ initial = false, behavior } = {}) {
  let favorite = initial;
  const calls = [];
  const document = {
    readyState: 'complete',
    addEventListener() {},
  };
  const window = {
    isFavorite() { return favorite; },
    async toggleFavorite(productId) {
      if (behavior) return behavior({ productId, get favorite() { return favorite; }, setFavorite(value) { favorite = Boolean(value); } });
      favorite = !favorite;
    },
    hapticSelection() { calls.push('selection'); },
    hapticNotification(type) { calls.push(`notification:${type}`); },
  };
  const context = vm.createContext({ window, document, queueMicrotask, console, Set, Object, String, Boolean });
  vm.runInContext(fs.readFileSync(MODULE, 'utf8'), context, { filename: MODULE });
  return { window, calls, get favorite() { return favorite; } };
}

test('favorite toggle emits one selection haptic for a successful state change', async () => {
  const harness = bootHarness();
  await harness.window.toggleFavorite('product-1');
  assert.equal(harness.favorite, true);
  assert.deepEqual(harness.calls, ['selection']);
});

test('favorite rollback emits selection followed by error notification', async () => {
  const harness = bootHarness({ behavior: async () => undefined });
  await harness.window.toggleFavorite('product-1');
  assert.equal(harness.favorite, false);
  assert.deepEqual(harness.calls, ['selection', 'notification:error']);
});

test('duplicate favorite taps while mutation is in flight do not double-fire haptics', async () => {
  let release;
  const wait = new Promise(resolve => { release = resolve; });
  const harness = bootHarness({
    behavior: async ({ setFavorite }) => {
      await wait;
      setFavorite(true);
    },
  });
  const first = harness.window.toggleFavorite('product-1');
  const second = harness.window.toggleFavorite('product-1');
  assert.deepEqual(harness.calls, ['selection']);
  release();
  await first;
  await second;
  assert.deepEqual(harness.calls, ['selection']);
});

test('installing favorite feedback does not emit a launch/navigation haptic', () => {
  const harness = bootHarness();
  assert.deepEqual(harness.calls, []);
});
