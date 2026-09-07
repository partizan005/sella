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
const plpSource = fs.readFileSync(path.join(ROOT, 'webapp/js/dz-plp-filter-architecture.js'), 'utf8');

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

const variantProducts = [
    {
        id: 'shoe-split',
        category: 'shoes',
        name: 'Split variants',
        brand: 'Armani',
        subcategory: 'Кроссовки',
        price: 5780,
        previous_price: 7000,
        pickup_city: 'Каспийск',
        extra_fields: { audience: 'women', season: 'Зима' },
        _variantsLoaded: true,
        variants: [
            { size: '41', color: 'Белый', stock: 1 },
            { size: '42', color: 'Чёрный', stock: 1 },
            { size: '43', color: 'Синий', stock: 0 }
        ]
    },
    {
        id: 'shoe-match',
        category: 'shoes',
        name: 'Exact variant',
        brand: 'BOSS',
        subcategory: 'Кроссовки',
        price: 9000,
        pickup_city: 'Каспийск',
        extra_fields: { audience: 'men', season: 'Всесезон' },
        _variantsLoaded: true,
        variants: [
            { size: '41', color: 'Чёрный', stock: 1 },
            { size: '42', color: 'Белый', stock: 0 }
        ]
    },
    {
        id: 'shirt-match',
        category: 'clothes',
        name: 'Рубашка',
        brand: 'Adidas',
        subcategory: 'Рубашки',
        price: 3000,
        pickup_city: 'Махачкала',
        extra_fields: { audience: 'women', season: 'Лето', fit: 'Regular' },
        _variantsLoaded: true,
        variants: [
            { size: 'M', color: 'Белый', stock: 1 },
            { size: 'L', color: 'Синий', stock: 1 }
        ]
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

    assert.equal(store.get('clothes').filters.subcategory, 'Верхняя одежда');
    assert.equal(store.get('clothes').filters.onlyDiscount, true);
    assert.equal(store.get('clothes').filters.inStock, true);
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

test('PLP schema enables category-specific faceted coverage through one reusable definition', () => {
    assert.ok(plp, 'UI16C reusable PLP filter module must exist');

    assert.deepEqual(plp.getCategorySchema('clothes').fields, [
        'subcategory', 'audience', 'sizes', 'colors', 'brands', 'priceBand', 'season', 'fit',
        'onlyDiscount', 'inStock', 'pickupCity'
    ]);
    assert.deepEqual(plp.getCategorySchema('shoes').fields, [
        'subcategory', 'audience', 'sizes', 'colors', 'brands', 'priceBand', 'season',
        'onlyDiscount', 'inStock', 'pickupCity'
    ]);
    assert.ok(plp.getCategorySchema('beauty').fields.includes('brands'));
    assert.ok(plp.getCategorySchema('beauty').fields.includes('colors'));
    assert.ok(plp.getCategorySchema('perfume').fields.includes('concentration'));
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

test('size and color facets require one actually purchasable variant combination', () => {
    const state = plp.createDefaultState('shoes');
    state.filters.sizes = ['41'];
    state.filters.colors = ['Чёрный'];

    assert.deepEqual(
        plp.applyCatalogState(variantProducts, state, 'shoes').map(item => item.id),
        ['shoe-match']
    );

    state.filters.sizes = ['41'];
    state.filters.colors = ['Синий'];
    assert.deepEqual(plp.applyCatalogState(variantProducts, state, 'shoes'), []);
});

test('facet options are derived from live product fields and exclude sold-out variant values', () => {
    const facets = plp.getFacetOptions('shoes', variantProducts);
    assert.deepEqual(facets.sizes, ['41', '42']);
    assert.deepEqual(facets.colors, ['Белый', 'Чёрный']);
    assert.deepEqual(facets.brands, ['Armani', 'BOSS']);
    assert.deepEqual(facets.audience.map(option => option.value).sort(), ['men', 'women']);
    assert.ok(facets.priceBands.length >= 1);
    assert.equal(facets.sizes.includes('43'), false);
    assert.equal(facets.colors.includes('Синий'), false);
});

test('audience brand price season and fit facets filter existing catalog fields without backend changes', () => {
    const state = plp.createDefaultState('clothes');
    state.filters.audience = 'women';
    state.filters.brands = ['Adidas'];
    state.filters.priceBand = '3000_5000';
    state.filters.season = 'Лето';
    state.filters.fit = 'Regular';

    assert.deepEqual(
        plp.applyCatalogState(variantProducts, state, 'clothes').map(item => item.id),
        ['shirt-match']
    );
});

test('multi-value facet chips can be removed one value at a time', () => {
    const store = plp.createStore();
    store.applyFilters('shoes', { sizes: ['41', '42'], colors: ['Белый'], brands: ['BOSS'] });
    const before = plp.getActiveFilterEntries(store.get('shoes'));
    assert.ok(before.some(entry => entry.key === 'sizes::41' && entry.label === 'Размер 41'));
    assert.ok(before.some(entry => entry.key === 'sizes::42' && entry.label === 'Размер 42'));
    assert.ok(before.some(entry => entry.key === 'colors::Белый' && entry.label === 'Цвет Белый'));

    store.removeFilter('shoes', 'sizes::41');
    assert.deepEqual(store.get('shoes').filters.sizes, ['42']);
    assert.deepEqual(store.get('shoes').filters.colors, ['Белый']);
});

test('faceted sheet presentation is injected without duplicating marketplace business logic', () => {
    assert.match(plpSource, /function getFacetOptions\(/);
    assert.match(plpSource, /function injectFacetGroups\(/);
    assert.match(plpSource, /function toggleFacetValue\(/);
    assert.match(plpSource, /window\.setPlpDraftFilter/);
    assert.match(plpCss, /\.dz-plp-facet-chip-grid/);
    assert.match(plpCss, /\.dz-plp-facet-chip/);
});
