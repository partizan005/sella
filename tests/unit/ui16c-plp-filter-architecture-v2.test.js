const fs = require('fs');
const path = require('path');
const test = require('node:test');
const assert = require('node:assert/strict');

let plp;
try {
    plp = require('../../webapp/js/dz-plp-filter-architecture.js');
}
catch (_) {
    plp = null;
}

const ROOT = path.resolve(__dirname, '..', '..');
const plpCss = fs.readFileSync(path.join(ROOT, 'webapp/css/dz-plp-filter-architecture.css'), 'utf8');

const products = [
    {
        id: 'coat-1',
        category: 'clothes',
        name: 'Тёплая куртка',
        brand: 'DZ',
        article: 'DZ-COAT-1',
        description: 'Непромокаемая куртка для прохладной погоды',
        subcategory: 'Верхняя одежда',
        pickup_city: 'Махачкала',
        stock: 2,
        price: 4500,
        previous_price: 6000,
        created_at: '2026-09-06T10:00:00Z'
    },
    {
        id: 'dress-1',
        category: 'clothes',
        name: 'Платье',
        brand: 'DZ',
        article: 'DZ-DRESS-1',
        description: 'Лёгкое платье',
        subcategory: 'Платья',
        pickup_city: 'Каспийск',
        stock: 0,
        price: 3200,
        created_at: '2026-09-07T10:00:00Z'
    },
    {
        id: 'cream-1',
        category: 'beauty',
        name: 'Крем для лица',
        brand: 'Noor',
        article: 'NOOR-1',
        description: 'Халяльный уход',
        is_halal: true,
        stock: 4,
        price: 1200,
        created_at: '2026-09-07T11:00:00Z'
    }
];

test('PLP state keeps category filters isolated and sorting outside the active-filter count', () => {
    assert.ok(plp, 'UI16C reusable PLP filter module must exist');

    const store = plp.createStore();
    store.applyFilters('clothes', {
        subcategory: 'Верхняя одежда',
        onlyDiscount: true,
        inStock: true
    });
    store.setSort('clothes', 'price_asc');

    assert.deepEqual(store.get('clothes').filters, {
        subcategory: 'Верхняя одежда',
        presetKey: '',
        presetLabel: '',
        halalOnly: false,
        pickupCity: '',
        onlyDiscount: true,
        inStock: true
    });
    assert.equal(plp.countActiveFilters(store.get('clothes')), 3);
    assert.equal(store.get('clothes').sortBy, 'price_asc');
    assert.deepEqual(store.get('shoes').filters, plp.createDefaultState('shoes').filters);
    assert.equal(store.get('shoes').sortBy, 'newest');
});

test('PLP scoped search searches category fields and never returns another category', () => {
    assert.ok(plp, 'UI16C reusable PLP filter module must exist');

    const state = plp.createDefaultState('clothes');
    state.query = 'непромокаемая';

    assert.deepEqual(
        plp.applyCatalogState(products, state, 'clothes').map(item => item.id),
        ['coat-1']
    );

    state.query = 'крем';
    assert.deepEqual(plp.applyCatalogState(products, state, 'clothes'), []);
});

test('PLP draft filters apply once, discard safely, and reset without changing sorting', () => {
    assert.ok(plp, 'UI16C reusable PLP filter module must exist');

    const store = plp.createStore();
    store.setSort('beauty', 'discount');
    const draft = store.openDraft('beauty');
    draft.halalOnly = true;
    store.discardDraft('beauty');

    assert.equal(store.get('beauty').filters.halalOnly, false);
    assert.equal(store.get('beauty').sortBy, 'discount');

    store.openDraft('beauty').halalOnly = true;
    store.applyDraft('beauty');

    assert.equal(store.get('beauty').filters.halalOnly, true);
    store.resetDraft('beauty');
    assert.equal(store.getDraft('beauty').halalOnly, false);
    assert.equal(store.get('beauty').filters.halalOnly, true);
    assert.equal(store.get('beauty').sortBy, 'discount');
});

test('PLP schema enables each filter through one reusable category definition', () => {
    assert.ok(plp, 'UI16C reusable PLP filter module must exist');

    assert.deepEqual(plp.getCategorySchema('clothes').fields, [
        'subcategory', 'onlyDiscount', 'inStock', 'pickupCity'
    ]);
    assert.ok(plp.getCategorySchema('beauty').fields.includes('halalOnly'));
    assert.ok(plp.getCategorySchema('perfume').fields.includes('halalOnly'));
    assert.equal(plp.getCategorySchema('shoes').fields.includes('halalOnly'), false);
});

test('PLP presentation copy is category-aware without branching the renderer', () => {
    assert.ok(plp, 'UI16C reusable PLP filter module must exist');
    assert.deepEqual(plp.getCategoryPresentation('perfume'), {
        subcategoryTitle: 'Для кого',
        allLabel: 'Все'
    });
    assert.deepEqual(plp.getCategoryPresentation('shoes'), {
        subcategoryTitle: 'Категория',
        allLabel: 'Все'
    });
    assert.deepEqual(plp.getCategoryPresentation('accessories'), {
        subcategoryTitle: 'Категория',
        allLabel: 'Все'
    });
});

test('PLP action icons are semantic and filter options render as one Telegram grouped list', () => {
    assert.match(plpCss, /\.dz-plp-action:first-child::before/);
    assert.match(plpCss, /\.dz-plp-action:nth-child\(2\)::before/);
    assert.match(plpCss, /\.dz-plp-action > svg[\s\S]*?display:\s*none/);
    assert.match(plpCss, /\.dz-plp-sheet-options\s*\{[\s\S]*?gap:\s*0/);
    assert.match(plpCss, /\.dz-plp-sheet-options\s*\{[\s\S]*?overflow:\s*hidden/);
    assert.match(plpCss, /\.dz-plp-sheet-option \+ \.dz-plp-sheet-option[\s\S]*?border-top:/);
});
