const fs = require('fs');

function read(path) {
  return fs.readFileSync(path, 'utf8');
}

function requireText(source, text, label, failures) {
  if (!source.includes(text)) failures.push(label);
}

const js = read('webapp/js/seller-workspace-polish.js');
const css = read('webapp/css/seller-workspace-polish.css');
const failures = [];

requireText(js, 'window.visualViewport', 'visualViewport boundary is missing', failures);
requireText(js, '--dz-seller-keyboard-offset', 'keyboard offset CSS variable is missing', failures);
requireText(js, "viewport.addEventListener('resize'", 'visualViewport resize listener is missing', failures);
requireText(js, "viewport.addEventListener('scroll'", 'visualViewport scroll listener is missing', failures);
requireText(js, '.swp-save-button', 'save-button keyboard release hook is missing', failures);
requireText(js, 'active.blur()', 'focused control is not released before save', failures);
requireText(js, "scrollIntoView({ behavior: 'smooth', block: 'center' })", 'focused field visibility guard is missing', failures);
requireText(css, 'bottom: var(--dz-seller-keyboard-offset, 0px) !important;', 'footer keyboard offset rule is missing', failures);
requireText(css, 'padding-bottom: calc(120px + var(--dz-seller-keyboard-offset, 0px)) !important;', 'editor scroll keyboard clearance is missing', failures);
requireText(css, 'scroll-padding-bottom: calc(84px + var(--dz-seller-keyboard-offset, 0px));', 'editor scroll focus clearance is missing', failures);

if (js.includes('setInterval(')) failures.push('seller polish must not introduce recurring keyboard polling');

if (failures.length) {
  console.error('UI6_SELLER_KEYBOARD_CONTRACT_FAIL');
  failures.forEach((failure) => console.error(`- ${failure}`));
  process.exit(1);
}

console.log('UI6_SELLER_KEYBOARD_CONTRACT_OK');
