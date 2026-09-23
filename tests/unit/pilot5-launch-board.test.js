'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function extract(file, start, end, context) {
  const source = fs.readFileSync(file, 'utf8');
  const from = source.indexOf(start);
  const to = source.indexOf(end, from + start.length);
  assert.ok(from >= 0 && to > from, `${file}: function bounds`);
  return vm.runInNewContext(source.slice(from, to) + `\n${start.match(/function (\w+)/)[1]}`, context);
}

function node(tag, className, text) {
  return {
    tag, className, text: text || '', children: [], style: {},
    appendChild(child) { this.children.push(child); },
    append(...children) { this.children.push(...children); },
    replaceChildren() { this.children = []; },
    addEventListener() {},
  };
}

const onboarding = {
  launch_complete: false, launch_done: 4, launch_total: 5, progress: 80,
  stage_title: 'Запуск магазина',
  tasks: [{ key: 'catalog', title: 'Товар', detail: 'Добавьте доступный остаток', done: false }],
  counts: { blocking_products: 2 },
  next_blocker: { task: 'catalog', code: 'exact_sku', detail: 'Добавьте доступные точные остатки товаров', view: 'products', count: 2 },
  next_action: { type: 'workspace', view: 'products', label: 'Откройте товары' },
  founding_seller: true, founding_seller_number: 1,
};

test('seller activation card shows exact blocker and existing products action', () => {
  const render = extract('webapp/js/seller-workspace-telegram.js', 'function renderActivationCard(', 'async function hydrateActivationCard(', {
    el: node, clean: value => String(value || ''), activationCopy: () => '',
    activationTaskRow: task => node('div', 'task', task.detail),
  });
  const card = node('div');
  render(card, onboarding);
  const flattened = JSON.stringify(card);
  assert.match(flattened, /Добавьте доступные точные остатки товаров/);
  assert.match(flattened, /Откройте товары/);
});

test('superadmin seller board reads server onboarding blocker and founding status', () => {
  const markup = extract('webapp/superadmin.html', 'function sellerActivationMarkup(', 'function renderSellers(', {
    escHtml: value => String(value).replace(/</g, '&lt;'),
  });
  const html = markup({ status: 'active', onboarding });
  assert.match(html, /Ready/);
  assert.match(html, /4 из 5/);
  assert.match(html, /Добавьте доступные точные остатки товаров/);
  assert.match(html, /2 блокирующ/);
  assert.match(html, /Founding #1/);
  assert.doesNotMatch(html, /buyer_name|buyer_phone|onclick=/);
});

test('read-only seller preview exposes blocker and count from the same onboarding payload', () => {
  const render = extract('webapp/js/superadmin-seller-preview.js', 'function renderOnboarding(', 'function renderMetrics(', {
    el: node, text: value => String(value || ''),
    section: (title, aside) => node('section', 'seller-preview-section', title + ' ' + aside),
  });
  const root = node('div');
  render(root, onboarding);
  const output = JSON.stringify(root);
  assert.match(output, /Добавьте доступные точные остатки товаров/);
  assert.match(output, /2 блокирующ/);
  assert.match(output, /Founding #1/);
  assert.doesNotMatch(output, /buyer_name|buyer_phone/);
});
