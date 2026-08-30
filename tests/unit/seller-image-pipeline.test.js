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

function close(actual, expected, tolerance = 0.001) {
  assert.ok(
    Math.abs(actual - expected) <= tolerance,
    `expected ${actual} to be within ${tolerance} of ${expected}`,
  );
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

test('createDefaultCropState follows the safe automatic recommendation', () => {
  const pipeline = loadPipeline();

  assert.deepEqual(
    pipeline.createDefaultCropState(900, 1200),
    { mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 1 },
  );
  assert.deepEqual(
    pipeline.createDefaultCropState(1200, 900),
    { mode: 'contain', centerX: 0.5, centerY: 0.5, zoom: 1 },
  );
});

test('computeRenderPlan keeps a risky landscape image whole in contain mode', () => {
  const pipeline = loadPipeline();
  const plan = pipeline.computeRenderPlan(1200, 900, {
    mode: 'contain', centerX: 0.5, centerY: 0.5, zoom: 1,
  });

  assert.deepEqual(plan.source, { x: 0, y: 0, width: 1200, height: 900 });
  close(plan.destination.x, 0);
  close(plan.destination.y, 262.5);
  close(plan.destination.width, 900);
  close(plan.destination.height, 675);
});

test('computeRenderPlan fill mode produces a centered fixed 3:4 crop', () => {
  const pipeline = loadPipeline();
  const plan = pipeline.computeRenderPlan(1200, 900, {
    mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 1,
  });

  close(plan.source.x, 262.5);
  close(plan.source.y, 0);
  close(plan.source.width, 675);
  close(plan.source.height, 900);
  assert.deepEqual(plan.destination, { x: 0, y: 0, width: 900, height: 1200 });
});

test('fill zoom is calculated from the untouched source and remains centered', () => {
  const pipeline = loadPipeline();
  const plan = pipeline.computeRenderPlan(1200, 900, {
    mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 2,
  });

  close(plan.source.x, 431.25);
  close(plan.source.y, 225);
  close(plan.source.width, 337.5);
  close(plan.source.height, 450);
});

test('fill crop center is clamped so panning can never expose empty canvas', () => {
  const pipeline = loadPipeline();
  const plan = pipeline.computeRenderPlan(1200, 900, {
    mode: 'fill', centerX: 0, centerY: 1, zoom: 1,
  });

  close(plan.source.x, 0);
  close(plan.source.y, 0);
  close(plan.source.width, 675);
  close(plan.source.height, 900);
});

test('assessQuality warns about upscaling without blocking publication', () => {
  const pipeline = loadPipeline();

  const smallFill = pipeline.assessQuality(600, 800, 'fill');
  assert.equal(smallFill.lowResolution, true);
  assert.ok(smallFill.upscaleFactor > 1);
  assert.equal(smallFill.blocking, false);

  const largeFill = pipeline.assessQuality(1200, 1600, 'fill');
  assert.equal(largeFill.lowResolution, false);
  assert.equal(largeFill.blocking, false);

  const smallContain = pipeline.assessQuality(600, 450, 'contain');
  assert.equal(smallContain.lowResolution, true);
  assert.equal(smallContain.blocking, false);

  const largeContain = pipeline.assessQuality(1200, 900, 'contain');
  assert.equal(largeContain.lowResolution, false);
  assert.equal(largeContain.blocking, false);
});

test('assessQuality includes manual fill zoom when deciding whether resolution is low', () => {
  const pipeline = loadPipeline();

  const source = { width: 1800, height: 2400 };
  const unzoomed = pipeline.assessQuality(source.width, source.height, {
    mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 1,
  });
  const zoomed = pipeline.assessQuality(source.width, source.height, {
    mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 3,
  });

  assert.equal(unzoomed.lowResolution, false);
  assert.equal(zoomed.lowResolution, true);
  assert.ok(zoomed.upscaleFactor > 1);
  assert.equal(zoomed.blocking, false);
});
