/* DZ Product Image Pipeline — seller-side image preparation policy.
 * Backend media validation remains the final authority.
 */
(function (root, factory) {
    'use strict';
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.DZ_SELLER_IMAGE_PIPELINE = Object.freeze(api);
})(typeof window !== 'undefined' ? window : null, function () {
    'use strict';

    const TARGET_WIDTH = 900;
    const TARGET_HEIGHT = 1200;
    const TARGET_RATIO = TARGET_WIDTH / TARGET_HEIGHT;
    const RISKY_CROP_LOSS_RATIO = 0.12;

    function finiteDimension(value) {
        const number = Number(value);
        return Number.isFinite(number) && number > 0 ? number : 0;
    }

    function assessGeometry(width, height) {
        const sourceWidth = finiteDimension(width);
        const sourceHeight = finiteDimension(height);
        if (!sourceWidth || !sourceHeight) {
            throw new Error('INVALID_IMAGE_GEOMETRY');
        }

        const sourceRatio = sourceWidth / sourceHeight;
        let retainedRatio;
        if (sourceRatio > TARGET_RATIO) {
            retainedRatio = TARGET_RATIO / sourceRatio;
        } else {
            retainedRatio = sourceRatio / TARGET_RATIO;
        }

        const cropLossRatio = Math.max(0, Math.min(1, 1 - retainedRatio));
        const risky = cropLossRatio > RISKY_CROP_LOSS_RATIO;

        return Object.freeze({
            sourceWidth,
            sourceHeight,
            sourceRatio,
            targetWidth: TARGET_WIDTH,
            targetHeight: TARGET_HEIGHT,
            targetRatio: TARGET_RATIO,
            cropLossRatio,
            risky,
            recommendedMode: risky ? 'contain' : 'fill'
        });
    }

    return Object.freeze({
        TARGET_WIDTH,
        TARGET_HEIGHT,
        TARGET_RATIO,
        RISKY_CROP_LOSS_RATIO,
        assessGeometry
    });
});
