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
const marketplaceSource = fs.readFileSync(path.join(ROOT, 'webapp/js/marketplace-app.js'), 'utf8');

const products = [
    {
        id: 'coat-1', category: 'clothes', name: 'Тёплая куртка', brand: 'DZ', article: 'DZ-COAT-1',
        description: 'Непромокаемая куртка для прохладной погоды', subcategory: 'Верхняя одежда',
        pickup_city: 'Махачкала', stock: 2, price: 4500, previous_price: 6000,
        created_at: '2026-09-06T10:00:00Z'
    },
    {
        id: 'dress-1', category: 'clothes', name: 'Платье', brand: 'DZ', article: 'DZ-DRESS-1',
        description: 'Лёгкое платье', subcategory: 'Платья', pickup_city: 'Каспийск',
        stock: 0, price: 3200, created_at: '2026-09-07T10:00:00Z'
    },
    {
        id: 'cream-1', category: 'beauty', name: 'Крем для лица', brand: 'Noor', article: 'NOOR-1',
        description: 'Халяльный уход', is_halal: true, stock: 4, price: 1200,
        created_at: '2026-09-07T11:00:00Z'
    }
];

const variantProducts = [
    {
        id: 'shoe-split', category: 'shoes', name: 'Split variants', brand: 'Armani', subcategory: 'Кроссовки',
        price: 5780, previous_price: 7000, pickup_city: 'Каспийск',
        extra_fields: { audience: 'women', season: 'Зима' }, _variantsLoaded: true,
        variants: [
            { size: '41', color: 'Белый', stock: 1 },
            { size: '42', color: 'Чёрный', stock: 1 },
            { size: '43', color: 'Синий', stock: 0 }
        ]
    },
    {
        id: 'shoe-match', category: 'shoes', name: 'Exact variant', brand: 'BOSS', subcategory: 'Кроссовки',
        price: 9000, pickup_city: 'Каспийск', extra_fields: { audience: 'men', season: 'Всесезон' },
        _variantsLoaded: true,
        variants: [
            { size: '41', color: 'Чёрный', stock: 1 },
            { size: '42', color: 'Белый', stock: 0 }
        ]
    },
    {
        id: 'shirt-match', category: 'clothes', name: 'Рубашка', brand: 'Adidas', subcategory: 'Рубашки',
        price: 3000, pickup_city: 'Махачкала', extra_fields: { audience: 'women', season: 'Лето', fit: 'Regular' },
        _variantsLoaded: true,
        variants: [
            { size: 'M', color: 'Белый', stock: 1 },
            { size: 'L', color: 'Синий', stock: 1 }
        ]
    }
];

test('PLP state keeps category filters isolated and sorting outside the active-filter count', () => {
    assert.ok(plp);
    const store = plp.createStore();
    store.applyFilters('clothes', { subcategory: 'Верхняя одежда', onlyDiscount: true, inStock: true });
    store.setSort('clothes', 'price_asc');
    assert.equal(store.get('clothes').filters.subcategory, 'Верхняя одежда');
    assert.equal(store.get('clothes').filters.onlyDiscount, true);
    assert.equal(store.get('clothes').filters.inStock, true);
    assert.equal(plp.countActiveFilters(store.get('clothes')), 3);
    assert.equal(store.get('clothes').sortBy, 'price_asc');
    assert.deepEqual(store.get('shoes').filters, plp.createDefaultState('shoes').filters);
});

test('PLP scoped search searches category fields and never returns another category', () => {
    const state = plp.createDefaultState('clothes');
    state.query = 'непромокаемая';
    assert.deepEqual(plp.applyCatalogState(products, state, 'clothes').map(item => item.id), ['coat-1']);
    state.query = 'крем';
    assert.deepEqual(plp.applyCatalogState(products, state, 'clothes'), []);
});

test('PLP draft filters apply once, discard safely, and reset without changing sorting', () => {
    const store = plp.createStore();
    store.setSort('beauty', 'discount');
    store.openDraft('beauty').halalOnly = true;
    store.discardDraft('beauty');
    assert.equal(store.get('beauty').filters.halalOnly, false);
    store.openDraft('beauty').halalOnly = true;
    store.applyDraft('beauty');
    assert.equal(store.get('beauty').filters.halalOnly, true);
    store.resetDraft('beauty');
    assert.equal(store.getDraft('beauty').halalOnly, false);
    assert.equal(store.get('beauty').sortBy, 'discount');
});

test('UI17.3 Home sheet context reuses category-scoped UI16C state without changing normal PLP launches', () => {
    assert.equal(typeof plp.createFilterSheetContext, 'function');
    assert.deepEqual(
        plp.createFilterSheetContext('clothes', {
            source: 'home',
            categories: ['clothes', 'invalid', 'shoes', 'clothes'],
            navigateOnApply: true
        }),
        { category: 'clothes', source: 'home', categories: ['clothes', 'shoes'], navigateOnApply: true }
    );
    assert.deepEqual(
        plp.createFilterSheetContext('perfume'),
        { category: 'perfume', source: 'plp', categories: ['perfume'], navigateOnApply: false },
        'existing PLP entry points remain category-bound'
    );
});

test('UI17.3 switches Home categories inside the canonical sheet and preserves the legacy PLP apply path', () => {
    assert.match(marketplaceSource, /function openPlpFilterSheet\(category, options\)/);
    assert.match(marketplaceSource, /class="dz-plp-home-category-selector"/);
    assert.match(marketplaceSource, /function switchPlpFilterSheetCategory\(category\)/);
    assert.match(marketplaceSource, /window\.openPlpFilterSheet\(category, plpSheetContext\)/, 'switching must re-enter the wrapped canonical opener so abandoned presentation drafts cannot leak back');
    assert.match(marketplaceSource, /if \(navigateOnApply\) openCategory\(category\);\s*else loadProducts\(category\);/, 'Home Apply navigates while ordinary PLP Apply retains its existing reload behavior');
});

test('PLP schema enables category-specific faceted coverage through one reusable definition', () => {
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
    assert.equal(plp.getCategorySchema('shoes').fields.includes('halalOnly'), false);
});

test('PLP presentation copy is category-aware without branching the renderer', () => {
    assert.deepEqual(plp.getCategoryPresentation('perfume'), { subcategoryTitle: 'Для кого', allLabel: 'Все' });
    assert.deepEqual(plp.getCategoryPresentation('shoes'), { subcategoryTitle: 'Категория', allLabel: 'Все' });
});

test('PLP action icons are semantic and filter options render as one Telegram grouped list', () => {
    assert.match(plpCss, /\.dz-plp-action:first-child::before/);
    assert.match(plpCss, /\.dz-plp-action:nth-child\(2\)::before/);
    assert.match(plpCss, /\.dz-plp-sheet-options\s*\{[\s\S]*?gap:\s*0/);
    assert.match(plpCss, /\.dz-plp-sheet-option \+ \.dz-plp-sheet-option[\s\S]*?border-top:/);
});

test('size and color facets require one actually purchasable variant combination', () => {
    const state = plp.createDefaultState('shoes');
    state.filters.sizes = ['41'];
    state.filters.colors = ['Чёрный'];
    assert.deepEqual(plp.applyCatalogState(variantProducts, state, 'shoes').map(item => item.id), ['shoe-match']);
    state.filters.colors = ['Синий'];
    assert.deepEqual(plp.applyCatalogState(variantProducts, state, 'shoes'), []);
});

test('facet options are derived from live product fields and exclude sold-out variant values', () => {
    const facets = plp.getFacetOptions('shoes', variantProducts);
    assert.deepEqual(facets.sizes, ['41', '42']);
    assert.deepEqual(facets.colors, ['Белый', 'Чёрный']);
    assert.deepEqual(facets.brands, ['Armani', 'BOSS']);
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
    assert.deepEqual(plp.applyCatalogState(variantProducts, state, 'clothes').map(item => item.id), ['shirt-match']);
});

test('UI16C.3 groups multi-value selections into one removable chip per facet', () => {
    const store = plp.createStore();
    store.applyFilters('shoes', { sizes: ['37', '41'], colors: ['Белый', 'Чёрный'], brands: ['Armani', 'BOSS'] });
    const entries = plp.getActiveFilterEntries(store.get('shoes'));
    assert.ok(entries.some(entry => entry.key === 'sizes' && entry.label === 'Размер: 37, 41'));
    assert.ok(entries.some(entry => entry.key === 'colors' && entry.label === 'Цвет: Белый, Чёрный'));
    assert.ok(entries.some(entry => entry.key === 'brands' && entry.label === 'Бренд: Armani, BOSS'));
    assert.equal(entries.some(entry => entry.key.includes('::')), false);
    assert.equal(plp.countActiveFilters(store.get('shoes')), 3);
    store.removeFilter('shoes', 'sizes');
    assert.deepEqual(store.get('shoes').filters.sizes, []);
    assert.deepEqual(store.get('shoes').filters.colors, ['Белый', 'Чёрный']);
});

test('UI16C.3 supports exact manual min/max price ranges while retaining quick preset compatibility', () => {
    assert.equal(plp.encodePriceRange('5000', '10000'), 'range:5000:10000');
    assert.equal(plp.encodePriceRange('', '5000'), 'range::5000');
    assert.equal(plp.formatPriceFilterLabel('range:5000:10000'), '5 000–10 000 ₽');
    assert.equal(plp.formatPriceFilterLabel('range:25000:'), 'От 25 000 ₽');
    const state = plp.createDefaultState('shoes');
    state.filters.priceBand = 'range:6000:9500';
    assert.deepEqual(plp.applyCatalogState(variantProducts, state, 'shoes').map(item => item.id), ['shoe-match']);
    state.filters.priceBand = '5000_10000';
    assert.deepEqual(plp.applyCatalogState(variantProducts, state, 'shoes').map(item => item.id), ['shoe-split', 'shoe-match']);
});

test('UI16C.3 uses correct Russian plural forms in Show Products CTA', () => {
    assert.equal(plp.formatShowProductsLabel(0), 'Показать 0 товаров');
    assert.equal(plp.formatShowProductsLabel(1), 'Показать 1 товар');
    assert.equal(plp.formatShowProductsLabel(2), 'Показать 2 товара');
    assert.equal(plp.formatShowProductsLabel(4), 'Показать 4 товара');
    assert.equal(plp.formatShowProductsLabel(5), 'Показать 5 товаров');
    assert.equal(plp.formatShowProductsLabel(11), 'Показать 11 товаров');
    assert.equal(plp.formatShowProductsLabel(21), 'Показать 21 товар');
    assert.equal(plp.formatShowProductsLabel(24), 'Показать 24 товара');
    assert.equal(plp.formatShowProductsLabel(25), 'Показать 25 товаров');
});

test('UI16C.3 applies Baymard-informed category facet order without one universal hardcoded list', () => {
    assert.deepEqual(plp.getFacetOrder('shoes'), [
        'subcategory', 'audience', 'sizes', 'colors', 'priceBand', 'brands', 'season',
        'onlyDiscount', 'inStock', 'pickupCity'
    ]);
    assert.deepEqual(plp.getFacetOrder('clothes'), [
        'subcategory', 'audience', 'sizes', 'colors', 'priceBand', 'brands', 'fit', 'season',
        'onlyDiscount', 'inStock', 'pickupCity'
    ]);
    assert.deepEqual(plp.getFacetOrder('perfume'), [
        'subcategory', 'priceBand', 'brands', 'concentration', 'halalOnly', 'onlyDiscount', 'inStock', 'pickupCity'
    ]);
});

test('UI16C.3 sheet has manual price inputs, collapsible secondary facets and stronger selected chips', () => {
    assert.match(plpSource, /function createPriceFacetGroup\(/);
    assert.match(plpSource, /dz-plp-price-input/);
    assert.match(plpSource, /function applyFacetOrderAndCollapse\(/);
    assert.match(plpCss, /\.dz-plp-price-fields/);
    assert.match(plpCss, /\.dz-plp-collapsible/);
    assert.match(plpCss, /\.dz-plp-collapsible\.is-collapsed/);
    assert.match(plpCss, /\.dz-plp-facet-chip\[aria-pressed="true"\][\s\S]*?box-shadow:/);
    assert.match(plpCss, /\.dz-plp-facet-chip\[aria-pressed="true"\]::after/);
});

test('faceted sheet presentation is injected without duplicating marketplace business logic', () => {
    assert.match(plpSource, /function getFacetOptions\(/);
    assert.match(plpSource, /function injectFacetGroups\(/);
    assert.match(plpSource, /function toggleFacetValue\(/);
    assert.match(plpSource, /window\.setPlpDraftFilter/);
    assert.match(plpCss, /\.dz-plp-facet-chip-grid/);
});
