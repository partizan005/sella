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

    function clamp(value, min, max) {
        return Math.min(max, Math.max(min, value));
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

    function createDefaultCropState(width, height) {
        const geometry = assessGeometry(width, height);
        return {
            mode: geometry.recommendedMode,
            centerX: 0.5,
            centerY: 0.5,
            zoom: 1
        };
    }

    function normalizedCropState(state) {
        const source = state && typeof state === 'object' ? state : {};
        return {
            mode: source.mode === 'contain' ? 'contain' : 'fill',
            centerX: clamp(Number.isFinite(Number(source.centerX)) ? Number(source.centerX) : 0.5, 0, 1),
            centerY: clamp(Number.isFinite(Number(source.centerY)) ? Number(source.centerY) : 0.5, 0, 1),
            zoom: Math.max(1, Number.isFinite(Number(source.zoom)) ? Number(source.zoom) : 1)
        };
    }

    function computeRenderPlan(width, height, state, targetWidth, targetHeight) {
        const sourceWidth = finiteDimension(width);
        const sourceHeight = finiteDimension(height);
        const outputWidth = finiteDimension(targetWidth) || TARGET_WIDTH;
        const outputHeight = finiteDimension(targetHeight) || TARGET_HEIGHT;
        if (!sourceWidth || !sourceHeight) {
            throw new Error('INVALID_IMAGE_GEOMETRY');
        }

        const cropState = normalizedCropState(state);
        const outputRatio = outputWidth / outputHeight;

        if (cropState.mode === 'contain') {
            const scale = Math.min(outputWidth / sourceWidth, outputHeight / sourceHeight);
            const destinationWidth = sourceWidth * scale;
            const destinationHeight = sourceHeight * scale;
            return Object.freeze({
                mode: 'contain',
                source: Object.freeze({ x: 0, y: 0, width: sourceWidth, height: sourceHeight }),
                destination: Object.freeze({
                    x: (outputWidth - destinationWidth) / 2,
                    y: (outputHeight - destinationHeight) / 2,
                    width: destinationWidth,
                    height: destinationHeight
                }),
                outputWidth,
                outputHeight
            });
        }

        const sourceRatio = sourceWidth / sourceHeight;
        let cropWidth;
        let cropHeight;
        if (sourceRatio > outputRatio) {
            cropHeight = sourceHeight;
            cropWidth = cropHeight * outputRatio;
        } else {
            cropWidth = sourceWidth;
            cropHeight = cropWidth / outputRatio;
        }

        cropWidth /= cropState.zoom;
        cropHeight /= cropState.zoom;

        const halfWidth = cropWidth / 2;
        const halfHeight = cropHeight / 2;
        const centerX = clamp(sourceWidth * cropState.centerX, halfWidth, sourceWidth - halfWidth);
        const centerY = clamp(sourceHeight * cropState.centerY, halfHeight, sourceHeight - halfHeight);

        return Object.freeze({
            mode: 'fill',
            source: Object.freeze({
                x: centerX - halfWidth,
                y: centerY - halfHeight,
                width: cropWidth,
                height: cropHeight
            }),
            destination: Object.freeze({ x: 0, y: 0, width: outputWidth, height: outputHeight }),
            outputWidth,
            outputHeight
        });
    }

    function assessQuality(width, height, mode) {
        const sourceWidth = finiteDimension(width);
        const sourceHeight = finiteDimension(height);
        if (!sourceWidth || !sourceHeight) {
            throw new Error('INVALID_IMAGE_GEOMETRY');
        }

        let upscaleFactor;
        if (mode === 'contain') {
            upscaleFactor = Math.min(TARGET_WIDTH / sourceWidth, TARGET_HEIGHT / sourceHeight);
        } else {
            const plan = computeRenderPlan(sourceWidth, sourceHeight, {
                mode: 'fill', centerX: 0.5, centerY: 0.5, zoom: 1
            });
            upscaleFactor = Math.max(
                TARGET_WIDTH / plan.source.width,
                TARGET_HEIGHT / plan.source.height
            );
        }

        return Object.freeze({
            lowResolution: upscaleFactor > 1,
            upscaleFactor,
            blocking: false
        });
    }

    return Object.freeze({
        TARGET_WIDTH,
        TARGET_HEIGHT,
        TARGET_RATIO,
        RISKY_CROP_LOSS_RATIO,
        assessGeometry,
        createDefaultCropState,
        computeRenderPlan,
        assessQuality
    });
});
