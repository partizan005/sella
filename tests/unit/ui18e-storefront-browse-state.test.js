const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));

function makeRoot() {
  const ids = new Map();
  const body = {
    children: [],
    appendChild(x){ this.children.push(x); x.parentNode=this; return x; },
    insertBefore(x){ this.children.push(x); x.parentNode=this; return x; }
  };
  const nav = { parentNode: body };
  const document = {
    body,
    documentElement: { dataset: {} },
    createElement(tag) {
      const el = {
        tagName: String(tag).toUpperCase(), children: [], dataset: {}, style: {}, attributes: {},
        className: '', hidden: false, value: '', type: '', textContent: '', listeners: {}, parentNode: null,
        appendChild(x){ this.children.push(x); x.parentNode=this; return x; },
        append(...xs){ xs.forEach(x=>this.appendChild(x)); },
        replaceChildren(...xs){ this.children=[]; this.append(...xs); },
        setAttribute(k,v){ this.attributes[k]=String(v); },
        addEventListener(k,fn){ this.listeners[k]=fn; }
      };
      Object.defineProperty(el, 'id', {
        get(){ return this._id || ''; },
        set(v){ this._id=String(v||''); if(this._id) ids.set(this._id,this); }
      });
      return el;
    },
    getElementById(id){ return ids.get(id) || null; },
    querySelector(selector){ return selector === '.bottom-nav, .buyer-bottom-nav, #bottomNav' ? nav : null; }
  };
  const plpCalls = [];
  const root = {
    document,
    DZ_PLP_FILTERS: {
      createDefaultFilters(){
        return { audience:'', brands:[], priceBand:'', onlyDiscount:false, inStock:false };
      },
      applyCatalogState(items, state, category){
        plpCalls.push({ category, state: JSON.parse(JSON.stringify(state)) });
        let result = items.filter(item => item.category === category);
        if (state.filters && state.filters.onlyDiscount) {
          result = result.filter(item => Number(item.previous_price) > Number(item.price));
        }
        return result;
      }
    },
    updatePage(){},
    renderLucide(){},
    safeHttpsUrl(){ return ''; },
    scrollTo(){},
    _plpCalls: plpCalls
  };
  return root;
}

function product(id, category, name, price, previousPrice, audience='') {
  return {
    id, category, name, price, previous_price: previousPrice || null,
    created_at: '2026-09-10T00:00:00Z', stock: 2, stock_status: 'in_stock',
    extra_fields: { is_published: true, audience }
  };
}

const products = [
  product('c1','clothes','Белая рубашка',2000,2500,'men'),
  product('c2','clothes','Чёрная рубашка',3000,null,'women'),
  product('s1','shoes','Белые кеды',5000,7000,'unisex')
];

test('controller exposes shop-scoped browse mutations', () => {
  const controller = api.createController(makeRoot());
  for (const name of ['setCategory','setQuery','setSort','applyFilters','showDiscounts','resetBrowse']) {
    assert.equal(typeof controller[name], 'function', `${name} must be exposed`);
  }
});

test('category mutation delegates category semantics to DZ_PLP_FILTERS and stays in shop state', () => {
  const root = makeRoot();
  const controller = api.createController(root);
  controller.render({shop_name:'DZ'}, products, {category:'all',query:'',sortBy:'newest',filters:{}});
  controller.setCategory('clothes');
  const current = controller.getState();
  assert.equal(current.view.category, 'clothes');
  assert.equal(current.model.productCount, 2);
  assert.ok(root._plpCalls.some(call => call.category === 'clothes'));
});

test('all-category query and audience filter remain shop-scoped', () => {
  const controller = api.createController(makeRoot());
  controller.render({shop_name:'DZ'}, products, {category:'all',query:'',sortBy:'newest',filters:{}});
  controller.setQuery('бел');
  assert.deepEqual(controller.getState().model.products.map(p=>p.id), ['s1','c1']);
  controller.applyFilters({ audience: 'men' });
  assert.deepEqual(controller.getState().model.products.map(p=>p.id), ['c1']);
});

test('sort mutation reorders only current store products', () => {
  const controller = api.createController(makeRoot());
  controller.render({shop_name:'DZ'}, products, {category:'all',query:'',sortBy:'newest',filters:{}});
  controller.setSort('price_desc');
  assert.deepEqual(controller.getState().model.products.map(p=>p.id), ['s1','c2','c1']);
});

test('discount promo action enables a real discount filter without leaving storefront', () => {
  const controller = api.createController(makeRoot());
  controller.render({shop_name:'DZ'}, products, {category:'all',query:'',sortBy:'newest',filters:{}});
  controller.showDiscounts();
  const current = controller.getState();
  assert.equal(current.view.filters.onlyDiscount, true);
  assert.deepEqual(current.model.products.map(p=>p.id), ['s1','c1']);
});

test('resetBrowse restores neutral shop-scoped state', () => {
  const controller = api.createController(makeRoot());
  controller.render({shop_name:'DZ'}, products, {category:'clothes',query:'руб',sortBy:'price_desc',filters:{onlyDiscount:true}});
  controller.resetBrowse();
  const view = controller.getState().view;
  assert.equal(view.category, 'all');
  assert.equal(view.query, '');
  assert.equal(view.sortBy, 'newest');
  assert.equal(view.filters.onlyDiscount, false);
});
