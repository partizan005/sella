'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));

function element(tag) {
  return {
    tagName: String(tag || '').toUpperCase(),
    children: [],
    attributes: {},
    className: '',
    classList: { add(){}, remove(){}, toggle(){}, contains(){ return false; } },
    style: {},
    dataset: {},
    hidden: false,
    listeners: {},
    parentNode: null,
    id: '',
    type: '',
    value: '',
    textContent: '',
    appendChild(child){ if (child) { child.parentNode=this; this.children.push(child); } return child; },
    append(...items){ items.forEach(item => this.appendChild(item)); },
    replaceChildren(...items){ this.children=[]; this.append(...items); },
    setAttribute(key,value){ this.attributes[key]=String(value); },
    addEventListener(key,fn){ this.listeners[key]=fn; },
    querySelector(){ return null; },
    querySelectorAll(){ return []; }
  };
}

function makeRoot() {
  const page = element('section');
  page.id = 'storefrontPage';
  const body = element('body');
  body.appendChild(page);
  let loads = 0;
  const plpApi = {
    createDefaultFilters(){ return { onlyDiscount:false, inStock:false, brands:[], priceBand:'' }; },
    countActiveFilters(state){
      const f=(state && state.filters) || {};
      return (f.onlyDiscount?1:0)+(f.inStock?1:0)+(Array.isArray(f.brands)&&f.brands.length?1:0)+(f.priceBand?1:0);
    },
    applyCatalogState(items,state,category){
      let out=items.filter(item => item.category===category);
      if (state.query) out=out.filter(item => String(item.name||'').toLowerCase().includes(String(state.query).toLowerCase()));
      if (state.filters && state.filters.onlyDiscount) out=out.filter(item => Number(item.previous_price)>Number(item.price));
      if (state.sortBy==='newest') out=out.slice().sort((a,b)=>String(b.created_at).localeCompare(String(a.created_at)));
      if (state.sortBy==='price_asc') out=out.slice().sort((a,b)=>Number(a.price)-Number(b.price));
      if (state.sortBy==='price_desc') out=out.slice().sort((a,b)=>Number(b.price)-Number(a.price));
      return out;
    }
  };
  return {
    root: {
      document: {
        body,
        documentElement:{dataset:{}},
        createElement: element,
        getElementById(id){ return id==='storefrontPage'?page:null; },
        querySelector(){ return null; }
      },
      DZ_PLP_FILTERS: plpApi,
      DZ_HOME_V2: { getProductCardModel(p){ return {title:p.name,price:p.price,previousPrice:p.previous_price,discount:0,rating:0,reviewsCount:0,showRating:false}; } },
      safeHttpsUrl(){ return ''; },
      renderLucide(){},
      updatePage(){},
      loadCatalog(){ loads += 1; throw new Error('storefront browse must not reload marketplace catalog'); },
      openProductDirect(){},
      isFavorite(){ return false; }
    },
    loads: () => loads
  };
}

function product(id, category, name, price, previousPrice) {
  return {
    id, category, name, price, previous_price: previousPrice || null,
    stock: 3, stock_status: 'in_stock', created_at: '2026-09-' + String(id).padStart(2,'0') + 'T00:00:00Z',
    extra_fields:{is_published:true}
  };
}

const PRODUCTS = [
  product(1,'clothes','Белая рубашка',3000,5000),
  product(2,'clothes','Чёрная рубашка',2000,null),
  product(3,'shoes','Белые кеды',4500,6000),
  product(4,'shoes','Чёрные ботинки',7000,null)
];

function ids(controller){ return controller.getState().model.products.map(item=>item.id); }

test('category, query and sorting stay inside the loaded shop catalog', () => {
  const env=makeRoot();
  const controller=api.createController(env.root);
  controller.render({id:1,slug:'shop',shop_name:'Shop'},PRODUCTS,{category:'all',query:'',sortBy:'newest',filters:{}});

  assert.equal(typeof controller.setCategory,'function');
  assert.equal(typeof controller.setQuery,'function');
  assert.equal(typeof controller.setSort,'function');

  controller.setCategory('shoes');
  assert.deepEqual(ids(controller),[4,3]);
  controller.setQuery('бел');
  assert.deepEqual(ids(controller),[3]);
  controller.setQuery('');
  controller.setSort('price_asc');
  assert.deepEqual(ids(controller),[3,4]);
  assert.equal(env.loads(),0,'browse interactions never reload broad or shop catalog');
});

test('filters, reset and discount promo update visible products without navigation', () => {
  const env=makeRoot();
  const controller=api.createController(env.root);
  controller.render({id:1,slug:'shop',shop_name:'Shop'},PRODUCTS,{category:'all',query:'',sortBy:'newest',filters:{}});

  assert.equal(typeof controller.applyFilters,'function');
  assert.equal(typeof controller.resetFilters,'function');
  assert.equal(typeof controller.applyDiscountPromo,'function');
  assert.equal(typeof controller.getActiveFilterCount,'function');

  controller.applyFilters({onlyDiscount:true});
  assert.deepEqual(ids(controller),[3,1]);
  assert.equal(controller.getActiveFilterCount(),1);
  controller.resetFilters();
  assert.equal(controller.getState().model.productCount,4);
  assert.equal(controller.getActiveFilterCount(),0);
  controller.applyDiscountPromo();
  assert.deepEqual(new Set(ids(controller)),new Set([1,3]));
  assert.equal(controller.getActiveFilterCount(),1);
  assert.equal(env.loads(),0);
});

test('switching category drops incompatible filters but preserves shop query and sort state', () => {
  const env=makeRoot();
  const controller=api.createController(env.root);
  controller.render({id:1,slug:'shop',shop_name:'Shop'},PRODUCTS,{
    category:'clothes', query:'рубаш', sortBy:'price_desc', filters:{onlyDiscount:true,brands:['DZ']}
  });
  controller.setCategory('shoes');
  const state=controller.getState().view;
  assert.equal(state.category,'shoes');
  assert.equal(state.query,'рубаш');
  assert.equal(state.sortBy,'price_desc');
  assert.deepEqual(state.filters, env.root.DZ_PLP_FILTERS.createDefaultFilters('shoes'));
  assert.equal(env.loads(),0);
});
