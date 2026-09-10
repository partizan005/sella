'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '..', '..');
const stores = require(path.join(ROOT, 'webapp', 'js', 'dz-stores-index.js'));

class El {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.children = [];
    this.attributes = {};
    this.className = '';
    this.textContent = '';
    this.type = '';
    this.src = '';
    this.alt = '';
    this.listeners = {};
  }
  appendChild(x){ this.children.push(x); return x; }
  append(...xs){ xs.forEach(x => this.appendChild(x)); }
  replaceChildren(...xs){ this.children = []; this.append(...xs); }
  setAttribute(k,v){ this.attributes[k] = String(v); }
  addEventListener(k,fn){ this.listeners[k] = fn; }
}
const doc = { createElement: tag => new El(tag) };
const root = { document: doc, safeHttpsUrl: value => String(value || '').startsWith('https://') ? String(value) : '' };
const list = new El('div');
const opened = [];
const model = [
  { sellerId:'1', slug:'alpha', name:'<b>Альфа</b>', logo:'javascript:bad', rating:4.8, reviewsCount:2, showRating:true, productCount:3, categories:['Одежда','Обувь'], featured:false, position:1 },
  { sellerId:'2', slug:'beta', name:'Бета', logo:'https://cdn.test/logo.png', rating:0, reviewsCount:0, showRating:false, productCount:1, categories:[], featured:false, position:2 }
];

stores.renderStoreList(root, list, model, store => opened.push(store.slug));
assert.equal(list.children.length, 2);
const first = list.children[0];
assert.equal(first.tagName, 'BUTTON');
assert.equal(first.type, 'button');
assert.ok(first.attributes['aria-label'].includes('Альфа'));
assert.equal(first.children[0].children[0].tagName, 'SPAN', 'unsafe logo falls back to text');
assert.equal(first.children[1].children[0].textContent, '<b>Альфа</b>');
function hasClass(node, value) {
  if (String(node.className || '').includes(value)) return true;
  return Array.isArray(node.children) && node.children.some(child => hasClass(child, value));
}
assert.equal(hasClass(first.children[1], 'rating'), true);
first.listeners.click();
assert.deepEqual(opened, ['alpha']);

stores.renderStoreList(root, list, [], () => {});
assert.equal(list.children.length, 1);
assert.ok(String(list.children[0].className).includes('empty'));

console.log('UI18C Stores Index render contract: PASS');
