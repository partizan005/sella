const fs = require('fs');

function read(path) { return fs.readFileSync(path, 'utf8'); }
function assert(condition, message) {
  if (!condition) {
    console.error('STAGE_16_2F1_FAIL:', message);
    process.exitCode = 1;
  }
}

const config = read('webapp/js/config.js');
const native = read('webapp/js/seller-workspace-telegram.js');
const polish = read('webapp/js/seller-workspace-polish.js');

assert(
  config.includes('NEVO_SELLER_OBSERVER_GUARD') &&
  config.includes("mode: 'seller-visible-only'") &&
  config.includes("callback.name || '') === 'sortVariantRows'") &&
  config.includes("source.includes('swp-editor-sheet')") &&
  config.includes("source.includes('mountEditorEnhancement')"),
  'performance guard must target only the known seller body observers'
);

assert(
  config.includes("target !== document.body") &&
  config.includes("options.childList !== true") &&
  config.includes("options.subtree !== true") &&
  config.includes("attributeFilter: ['style', 'class']"),
  'seller body observers must be lifecycle-scoped by Seller Workspace visibility'
);

assert(
  config.includes('nativeDisconnect();') &&
  config.includes('bodyConnected = false') &&
  config.includes('requestAnimationFrame') &&
  config.includes('framePending'),
  'seller observers must disconnect outside Seller Workspace and coalesce callbacks per frame'
);

assert(
  native.includes("new MutationObserver(sortVariantRows).observe(document.body, { childList: true, subtree: true })") &&
  polish.includes("editorObserver.observe(document.body, { childList: true, subtree: true })"),
  'guard fingerprints must still match the current seller runtimes; update the guard if runtime ownership changes'
);

assert(
  !config.includes('createClient(') &&
  !/\bsupabase\s*\.\s*from\s*\(/i.test(config),
  'performance guard must not introduce browser-side data authority'
);

if (!process.exitCode) console.log('STAGE_16_2F1_SELLER_PERFORMANCE_OK');
