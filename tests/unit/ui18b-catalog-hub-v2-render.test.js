'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const catalog = require(path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js'));

class MockClassList {
    constructor(element) { this.element = element; }
    contains(name) {
        return String(this.element.className || '').split(/\s+/).filter(Boolean).includes(name);
    }
}

class MockElement {
    constructor(tag) {
        this.tagName = String(tag || '').toUpperCase();
        this.className = '';
        this.children = [];
        this.parentNode = null;
        this.dataset = {};
        this.attributes = {};
        this.listeners = {};
        this.textContent = '';
        this.id = '';
        this.type = '';
        this.src = '';
        this.alt = '';
        this.loading = '';
        this.classList = new MockClassList(this);
    }
    appendChild(child) {
        child.parentNode = this;
        this.children.push(child);
        return child;
    }
    append(...children) { children.forEach(child => this.appendChild(child)); }
    setAttribute(name, value) { this.attributes[name] = String(value); }
    addEventListener(name, handler) { this.listeners[name] = handler; }
    remove() {
        if (!this.parentNode) return;
        this.parentNode.children = this.parentNode.children.filter(child => child !== this);
        this.parentNode = null;
    }
}

class MockDocument {
    constructor() {
        this.documentElement = new MockElement('html');
        this.elements = new Map();
    }
    createElement(tag) { return new MockElement(tag); }
    getElementById(id) { return this.elements.get(id) || null; }
    register(id, element) {
        element.id = id;
        this.elements.set(id, element);
        return element;
    }
}

const documentRef = new MockDocument();
const hub = documentRef.register('catalogHubPage', new MockElement('div'));
const header = new MockElement('header');
header.className = 'nv-catalog-hub-header';
const search = new MockElement('button');
search.className = 'nv-catalog-search-entry';
const legacyGrid = new MockElement('section');
legacyGrid.className = 'nv-catalog-hub-section';
legacyGrid.textContent = 'Категории Все Красота';
const legacyQuick = new MockElement('section');
legacyQuick.className = 'nv-catalog-hub-section';
legacyQuick.textContent = 'Быстрый выбор';
hub.append(header, search, legacyGrid, legacyQuick);

const navigation = [];
const root = {
    document: documentRef,
    renderLucide() {},
    openCategory(category) { navigation.push({ type: 'category', category }); },
    navigateToCategory(category, options) {
        navigation.push(options && options.subcategory
            ? { type: 'subcategory', category, options }
            : { type: 'category', category });
    }
};

const model = catalog.renderCatalog(root, [
    { id: 1, category: 'clothes', subcategory: 'Брюки', stock: 1 },
    { id: 2, category: 'clothes', subcategory: 'Пальто', stock: 1 },
    { id: 3, category: 'shoes', subcategory: 'Кроссовки', stock: 1 },
    { id: 4, category: 'beauty', subcategory: 'Уход', stock: 0 }
]);

assert.deepEqual(model.map(item => item.key), ['clothes', 'shoes']);
assert.equal(hub.children.includes(header), true, 'Catalog header is preserved');
assert.equal(hub.children.includes(search), true, 'Catalog search entry is preserved');
assert.equal(hub.children.includes(legacyGrid), false, 'legacy category grid is removed from the rendered Catalog');
assert.equal(hub.children.includes(legacyQuick), false, 'legacy Quick Choice section is removed from the rendered Catalog');

const v2Sections = hub.children.filter(child => child.classList.contains('dz-catalog-v2-section'));
assert.equal(v2Sections.length, 1, 'Catalog renders exactly one V2 category section');
const section = v2Sections[0];
const head = section.children[0];
assert.equal(head.children.length, 1, 'Catalog heading has no redundant All action');
assert.equal(head.children[0].textContent, 'Категории');

const list = section.children[1];
assert.equal(list.className, 'dz-catalog-v2-list');
assert.equal(list.children.length, 2, 'only non-empty eligible categories render');
assert.equal(list.children[0].className, 'dz-catalog-v2-card');

const clothesCard = list.children[0];
const mainButton = clothesCard.children[0];
mainButton.listeners.click();
assert.deepEqual(navigation.pop(), { type: 'category', category: 'clothes' });

const chipRow = clothesCard.children[1];
const firstChip = chipRow.children[0];
let stopped = false;
firstChip.listeners.click({ stopPropagation() { stopped = true; } });
assert.equal(stopped, true, 'subcategory chip stops category-card propagation');
assert.deepEqual(navigation.pop(), {
    type: 'subcategory',
    category: 'clothes',
    options: { subcategory: 'Брюки' }
});

console.log('UI18B Catalog Hub V2 render contract: PASS');
