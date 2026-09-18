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
    /setAttribute\(\s*["']data-dz-icon["']\s*,\s*["']([a-z0-9-]+)["']/gi,
    /dataset\.dzIcon\s*=\s*["']([a-z0-9-]+)["']/gi,
    /DZ_ICONS\.create\(\s*["']([a-z0-9-]+)["']/gi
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
  assert.equal(icons.version, 'LAUNCH3C.1');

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
    'triangle-alert': 'alert-triangle',
    'profile-order-received': 'shield-check'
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


test('DZ icon authority is the only generic SVG icon source in webapp runtime', () => {
  const webapp = path.join(ROOT, 'webapp');
  const files = walk(webapp).filter((file) => /\.(?:html|js|css)$/.test(file));
  const authority = path.join(webapp, 'js', 'dz-icons.js');
  const legacyFile = path.join(webapp, 'js', 'nevo-icons.js');

  assert.equal(fs.existsSync(legacyFile), false, 'legacy nevo-icons.js must be deleted');

  const forbidden = [
    ['data-lucide', /data-lucide/g],
    ['data-nevo-icon', /data-nevo-icon/g],
    ['NEVO_ICONS', /\bNEVO_ICONS\b/g],
    ['renderLucide', /\brenderLucide\b/g],
    ['lucide.createIcons', /\blucide\.createIcons\b/g],
    ['window.lucide', /\bwindow\.lucide\b/g],
    ['dataset.lucide', /\bdataset\.lucide\b/g],
    ['legacy nevo-icons reference', /nevo-icons\.js/g],
    ['local paths registry', /const\s+paths\s*=\s*\{/g]
  ];

  const violations = [];
  for (const file of files) {
    const source = fs.readFileSync(file, 'utf8');
    const relative = path.relative(ROOT, file).replace(/\\/g, '/');

    for (const [label, pattern] of forbidden) {
      if (pattern.test(source)) violations.push(`${relative}: ${label}`);
      pattern.lastIndex = 0;
    }

    if (file !== authority && /data:image\/svg\+xml/i.test(source)) {
      violations.push(`${relative}: embedded SVG data URI`);
    }

    if (file !== authority && /createElementNS\([^)]*['"]svg['"]/i.test(source)) {
      violations.push(`${relative}: manual SVG element factory`);
    }

    if (file !== authority && /<svg\b/i.test(source)) {
      const count = (source.match(/<svg\b/gi) || []).length;
      const allowedSplash = relative === 'webapp/index.html' && count === 1;
      if (!allowedSplash) violations.push(`${relative}: inline SVG x${count}`);
    }
  }

  assert.deepEqual(violations, []);
});

test('app shells load DZ icon authority before icon consumers', () => {
  const shells = ['webapp/index.html', 'webapp/admin.html', 'webapp/superadmin.html'];

  for (const relative of shells) {
    const source = read(relative);
    const authorityNeedle = './js/dz-icons.js?v=LAUNCH3C.1';
    const authorityIndex = source.indexOf(authorityNeedle);
    assert.notEqual(authorityIndex, -1, `${relative}: DZ icon authority missing`);
    assert.equal(source.split(authorityNeedle).length - 1, 1, `${relative}: DZ icon authority must load once`);

    const compositionIndex = source.indexOf('./js/frontend-composition.js');
    assert.ok(authorityIndex < compositionIndex, `${relative}: authority must load before composition`);

    if (relative === 'webapp/index.html') {
      const sellerIdentityIndex = source.indexOf('./js/dz-seller-identity.js');
      const marketplaceIndex = source.indexOf('./js/marketplace-app.js');
      assert.ok(authorityIndex < sellerIdentityIndex, 'index: authority must load before seller identity');
      assert.ok(authorityIndex < marketplaceIndex, 'index: authority must load before marketplace runtime');
    }
  }
});


test('canonical DZ icon geometry is deduplicated and aliases are unique', () => {
  const source = read('webapp/js/dz-icons.js');
  const iconStart = source.indexOf('const ICONS = {');
  const aliasStart = source.indexOf('const ALIASES =');
  const metaStart = source.indexOf('const META =');
  assert.ok(iconStart >= 0 && aliasStart > iconStart && metaStart > aliasStart);

  const iconBlock = source.slice(iconStart, aliasStart);
  const entries = Array.from(iconBlock.matchAll(/^\s{8}(?:'([^']+)'|([a-z0-9-]+)):\s*'([^']*)',?\s*$/gmi))
    .map((match) => ({ name: match[1] || match[2], markup: match[3].replace(/\s+/g, ' ').trim() }));

  const geometryOwners = new Map();
  const duplicates = [];
  for (const entry of entries) {
    if (geometryOwners.has(entry.markup)) {
      duplicates.push([geometryOwners.get(entry.markup), entry.name]);
    } else {
      geometryOwners.set(entry.markup, entry.name);
    }
  }
  assert.deepEqual(duplicates, []);

  const aliasBlock = source.slice(aliasStart, metaStart);
  const aliasKeys = Array.from(aliasBlock.matchAll(/'([a-z0-9-]+)'\s*:/gi), (match) => match[1]);
  assert.equal(new Set(aliasKeys).size, aliasKeys.length, 'alias keys must be unique');
});
