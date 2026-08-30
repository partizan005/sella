const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

function loadPipeline() {
  const modulePath = path.resolve(__dirname, '../../webapp/js/seller-image-pipeline.js');
  try {
    delete require.cache[require.resolve(modulePath)];
    return require(modulePath);
  } catch (error) {
    assert.fail(`seller-image-pipeline module is missing or unreadable: ${error.message}`);
  }
}

test('assessGeometry keeps safe 3:4-ish images filled and protects aggressive crops', () => {
  const pipeline = loadPipeline();

  const portrait = pipeline.assessGeometry(900, 1200);
  assert.equal(portrait.cropLossRatio, 0);
  assert.equal(portrait.risky, false);
  assert.equal(portrait.recommendedMode, 'fill');

  const nearPortrait = pipeline.assessGeometry(1200, 1500);
  assert.ok(nearPortrait.cropLossRatio <= 0.12);
  assert.equal(nearPortrait.risky, false);
  assert.equal(nearPortrait.recommendedMode, 'fill');

  const landscape = pipeline.assessGeometry(1200, 900);
  assert.ok(landscape.cropLossRatio > 0.4);
  assert.equal(landscape.risky, true);
  assert.equal(landscape.recommendedMode, 'contain');
});
