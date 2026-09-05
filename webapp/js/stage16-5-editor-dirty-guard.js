/* Stage 16.5 — Protect seller size/fit-only edits from accidental close. */
(function () {
    'use strict';

    const BUILD = '16.5.0';
    let overlay = null;
    let stageBaseline = '';
    let coreBaseline = '';
    let stageBaselineObserver = null;

    function editor() {
        const target = document.querySelector('.swp-editor-overlay');
        return target && !target.hidden && target.getAttribute('aria-hidden') !== 'true' ? target : null;
    }

    function stageFingerprint(target) {
        if (!target) return '';
        const section = target.querySelector('[data-dz-size-fit-editor]');
        if (!section) return '';
        return JSON.stringify({
            behavior: section.querySelector('[data-size-behavior].is-selected')?.dataset.sizeBehavior || '',
            rows: Array.from(section.querySelectorAll('[data-size-chart-row]')).map(row => ({
                size: row.dataset.sizeChartRow || '',
                values: Array.from(row.querySelectorAll('[data-chart-field]')).map(input => [
                    input.dataset.chartField || '',
                    String(input.value || '')
                ])
            }))
        });
    }

    function coreFingerprint(target) {
        if (!target) return '';
        return JSON.stringify(Array.from(target.querySelectorAll(
            '.swp-input, .swp-select, .swp-textarea, .swp-switch-row input[type="checkbox"]'
        )).map(field => ({
            tag: field.tagName,
            type: field.type || '',
            value: field.type === 'checkbox' ? Boolean(field.checked) : String(field.value || '')
        })));
    }

    function stopStageBaselineObserver() {
        if (!stageBaselineObserver) return;
        stageBaselineObserver.disconnect();
        stageBaselineObserver = null;
    }

    function captureStageBaselineWhenReady() {
        if (!overlay || editor() !== overlay) {
            stopStageBaselineObserver();
            return;
        }
        if (!overlay.querySelector('[data-dz-size-fit-editor]')) return;
        stageBaseline = stageFingerprint(overlay);
        stopStageBaselineObserver();
    }

    function captureBaseline() {
        stopStageBaselineObserver();
        overlay = editor();
        if (!overlay) return;
        coreBaseline = coreFingerprint(overlay);
        stageBaseline = stageFingerprint(overlay);
        overlay.dataset.dzSizeFitDirtyGuard = BUILD;
        if (overlay.querySelector('[data-dz-size-fit-editor]')) return;

        stageBaselineObserver = new MutationObserver(captureStageBaselineWhenReady);
        stageBaselineObserver.observe(overlay, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ['aria-hidden']
        });
    }

    function stageDirty() {
        return Boolean(overlay && stageFingerprint(overlay) !== stageBaseline);
    }

    function coreDirty() {
        return Boolean(overlay && coreFingerprint(overlay) !== coreBaseline);
    }

    document.addEventListener('nevo:seller-product-editor-open', () => {
        window.requestAnimationFrame(captureBaseline);
    });

    document.addEventListener('click', event => {
        const current = editor();
        if (!current || current !== overlay || !stageDirty() || coreDirty()) return;
        const close = event.target.closest?.('.swp-editor-close');
        const backdrop = event.target === current;
        if (!close && !backdrop) return;
        if (window.confirm('Есть несохранённые изменения размера и посадки. Закрыть без сохранения?')) {
            stageBaseline = stageFingerprint(current);
            return;
        }
        event.preventDefault();
        event.stopImmediatePropagation();
    }, true);
})();
