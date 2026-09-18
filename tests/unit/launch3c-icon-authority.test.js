'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');

function read(relative) {
  return fs.readFileSync(path.join(ROOT, relative), 'utf8');
}

function fakeElement(tagName = 'svg') {
  const attrs = new Map();
  return {
    nodeType: 1,
    tagName: String(tagName).toUpperCase(),
    dataset: {},
    className: '',
    innerHTML: '',
    attributes: [],
    setAttribute(name, value) {
      attrs.set(String(name), String(value));
      this.attributes = Array.from(attrs, ([key, val]) => ({ name: key, value: val }));
      if (name === 'class') this.className = String(value);
      if (name === 'data-dz-icon') this.dataset.dzIcon = String(value);
      if (name === 'data-dz-icon-missing') this.dataset.dzIconMissing = String(value);
    },
    getAttribute(name) {
      return attrs.has(String(name)) ? attrs.get(String(name)) : null;
    },
    removeAttribute(name) {
      attrs.delete(String(name));
      this.attributes = Array.from(attrs, ([key, val]) => ({ name: key, value: val }));
    },
    matches() { return false; },
    querySelectorAll() { return []; },
    replaceWith() {}
  };
}

function loadAuthority() {
  const source = read('webapp/js/dz-icons.js');
  const document = {
    readyState: 'complete',
    documentElement: fakeElement('html'),
    querySelectorAll() { return []; },
    createElementNS(_ns, tagName) { return fakeElement(tagName); },
    addEventListener() {}
  };
  const warnings = [];
  const window = {
    requestAnimationFrame(callback) { callback(); return 1; },
    setTimeout,
    console: { warn(...args) { warnings.push(args.join(' ')); } }
  };
  class MutationObserver {
    constructor(callback) { this.callback = callback; }
    observe() {}
  }

  vm.runInNewContext(source, {
    window,
    document,
    MutationObserver,
    console: window.console,
    setTimeout,
    URL,
    Map,
    Set,
    Object,
    Array,
    String
  });

  return { icons: window.DZ_ICONS, warnings };
}

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return walk(full);
    return [full];
  });
}

function literalIconNames() {
  const files = walk(path.join(ROOT, 'webapp'))
    .filter((file) => /\.(?:html|js)$/.test(file))
    .filter((file) => !file.endsWith(path.join('js', 'dz-icons.js')));

  const names = new Set();
  const patterns = [
    /data-(?:lucide|dz-icon)\s*=\s*["']([a-z0-9-]+)["']/gi,
    /\bicon\(\s*["']([a-z0-9-]+)["']/gi,
    /\bicon\(\s*[^,()]{1,48},\s*["']([a-z0-9-]+)["']/gi,
    /\biconName\s*:\s*["']([a-z0-9-]+)["']/gi,
    /\bicon\s*:\s*["']([a-z0-9-]+)["']/gi,
    /setAttribute\(\s*["']data-lucide["']\s*,\s*["']([a-z0-9-]+)["']/gi
  ];

  for (const file of files) {
    const source = fs.readFileSync(file, 'utf8');
    for (const pattern of patterns) {
      for (const match of source.matchAll(pattern)) names.add(match[1]);
    }
  }
  return Array.from(names).sort();
}

test('DZ icon authority owns all literal runtime icon names', () => {
  const { icons } = loadAuthority();
  assert.ok(icons);
  assert.equal(icons.version, 'LAUNCH3C.0');

  const missing = literalIconNames().filter((name) => !icons.has(name));
  assert.deepEqual(missing, []);
});

test('legacy semantic names resolve to canonical DZ icons', () => {
  const { icons } = loadAuthority();
  const expected = {
    dashboard: 'layout-dashboard',
    products: 'shopping-bag',
    orders: 'package',
    stats: 'bar-chart-3',
    profile: 'store',
    share: 'square-arrow-up',
    box: 'package',
    chevron: 'chevron-right',
    ellipsis: 'more-horizontal',
    'triangle-alert': 'alert-triangle'
  };

  for (const [legacy, canonical] of Object.entries(expected)) {
    assert.equal(icons.resolve(legacy), canonical);
    assert.equal(icons.has(legacy), true);
  }
});

test('authority provides navigation, brand and CSS-mask assets locally', () => {
  const { icons } = loadAuthority();
  for (const name of [
    'nav-home',
    'nav-catalog',
    'nav-cart',
    'nav-orders',
    'nav-profile',
    'brand-telegram',
    'brand-whatsapp',
    'bell',
    'sliders-horizontal',
    'arrow-up-down',
    'receipt-text'
  ]) {
    assert.equal(icons.has(name), true, name);
  }

  assert.match(icons.maskUrl('bell'), /^url\("data:image\/svg\+xml,/);
});

test('unknown icons fail open visibly instead of silently impersonating a real icon', () => {
  const { icons, warnings } = loadAuthority();
  assert.equal(icons.has('definitely-missing'), false);
  assert.equal(icons.resolve('definitely-missing'), null);

  const svg = icons.create('definitely-missing');
  assert.equal(svg.getAttribute('data-dz-icon-missing'), 'definitely-missing');
  assert.equal(svg.getAttribute('data-dz-icon'), 'unknown');
  assert.equal(warnings.length, 1);

  icons.create('definitely-missing');
  assert.equal(warnings.length, 1, 'missing icon warning should be emitted once per name');
});
