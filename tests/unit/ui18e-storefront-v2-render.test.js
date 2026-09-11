const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));

class ClassList {
  constructor(owner) { this.owner = owner; }
  _set() { return new Set(String(this.owner.className || '').split(/\s+/).filter(Boolean)); }
  add(...xs) { const s=this._set(); xs.forEach(x=>s.add(x)); this.owner.className=[...s].join(' '); }
  remove(...xs) { const s=this._set(); xs.forEach(x=>s.delete(x)); this.owner.className=[...s].join(' '); }
  toggle(x, force) { const s=this._set(); const on=force===undefined?!s.has(x):Boolean(force); on?s.add(x):s.delete(x); this.owner.className=[...s].join(' '); return on; }
  contains(x) { return this._set().has(x); }
}
class El {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.children = [];
    this.attributes = {};
    this.className = '';
    this.classList = new ClassList(this);
    this.textContent = '';
    this.style = {};
    this.dataset = {};
    this.hidden = false;
    this.listeners = {};
    this.parentNode = null;
    this.id = '';
    this.type = '';
    this.value = '';
    this.src = '';
    this.alt = '';
  }
  appendChild(x){ if(x){ x.parentNode=this; this.children.push(x); } return x; }
  append(...xs){ xs.forEach(x=>this.appendChild(x)); }
  replaceChildren(...xs){ this.children.forEach(x=>{x.parentNode=null}); this.children=[]; this.append(...xs); }
  insertBefore(x, before){ x.parentNode=this; const i=this.children.indexOf(before); if(i<0)this.children.push(x); else this.children.splice(i,0,x); return x; }
  setAttribute(k,v){ this.attributes[k]=String(v); if(k==='id') this.id=String(v); }
  getAttribute(k){ return this.attributes[k] ?? null; }
  addEventListener(k,fn){ this.listeners[k]=fn; }
  querySelector(selector){ return findOne(this, selector); }
  querySelectorAll(selector){ return findAll(this, selector); }
  closest(selector){ let n=this; while(n){ if(matches(n, selector)) return n; n=n.parentNode; } return null; }
}
function matches(node, selector) {
  if (!node) return false;
  if (selector.startsWith('.')) return node.classList.contains(selector.slice(1));
  if (selector.startsWith('#')) return node.id === selector.slice(1);
  if (selector.startsWith('[')) {
    const key = selector.slice(1,-1).split('=')[0].replace(/^data-/, '');
    return Object.prototype.hasOwnProperty.call(node.dataset, key.replace(/-([a-z])/g, (_,c)=>c.toUpperCase()));
  }
  return node.tagName === selector.toUpperCase();
}
function walk(node, out=[]) { for (const child of node.children || []) { out.push(child); walk(child, out); } return out; }
function findAll(node, selector) { return walk(node, []).filter(x=>matches(x, selector)); }
function findOne(node, selector) { return findAll(node, selector)[0] || null; }
function text(node) { return [node.textContent, ...(node.children || []).map(text)].join(' ').replace(/\s+/g,' ').trim(); }

function createRoot() {
  const ids = new Map();
  const body = new El('body');
  const nav = new El('nav'); nav.className='bottom-nav'; body.appendChild(nav);
  const document = {
    body,
    createElement(tag){
      const el = new El(tag);
      Object.defineProperty(el, 'id', {
        get(){ return this._id || ''; },
        set(v){ this._id=String(v||''); if(this._id) ids.set(this._id,this); }
      });
      return el;
    },
    getElementById(id){ return ids.get(id) || null; },
    querySelector(selector){ if(selector==='.bottom-nav, .buyer-bottom-nav, #bottomNav') return nav; return findOne(body, selector); }
  };
  return {
    document,
    safeHttpsUrl(value){ return String(value || '').startsWith('https://') ? String(value) : ''; },
    DZ_HOME_V2: {
      getProductCardModel(product){
        const price=Number(product.price)||0;
        const prev=Number(product.previous_price)||0;
        const discount=prev>price&&price>0?Math.round((1-price/prev)*100):0;
        return {
          title:String(product.name||'Товар'), price, previousPrice:discount?prev:null, discount,
          storeName:'НЕ ДОЛЖЕН БЫТЬ В КАРТОЧКЕ', rating:Number(product._avgStars)||0,
          reviewsCount:Number(product._reviewCount)||0,
          showRating:Number(product._avgStars)>0&&Number(product._reviewCount)>0
        };
      }
    },
    isFavorite(){ return false; },
    renderLucide(){},
    openProductDirect(){}
  };
}
function product(i, overrides={}) {
  return Object.assign({
    id:String(i), category:i%2?'clothes':'shoes', name:'Товар '+i, price:1000+i*100,
    previous_price:null, stock:2, stock_status:'in_stock', created_at:`2026-09-${String(i).padStart(2,'0')}T00:00:00Z`,
    image_url:'https://cdn.example/p'+i+'.jpg', extra_fields:{is_published:true}
  }, overrides);
}

test('render creates compact independent storefront hierarchy with product-first flow', () => {
  assert.equal(typeof api.createController, 'function', 'Storefront V2 must expose DOM controller');
  const root=createRoot();
  const controller=api.createController(root);
  const products=[
    product(1,{price:800,previous_price:1000}),
    product(2,{price:600,previous_price:1000}),
    product(3), product(4), product(5), product(6)
  ];
  const page=controller.render({
    id:7, slug:'shop', shop_name:'Gencore', logo:'https://cdn.example/logo.png',
    description:'Корейская одежда и обувь', rating_avg:4.8, reviews_count:12,
    delivery_text:'Доставка по России', returns_text:'Возврат по правилам DZ', about_text:'О магазине'
  }, products, {category:'all',query:'',sortBy:'newest',filters:{}});
  assert.equal(page.id,'storefrontPage');
  assert.equal(page.hidden,false);
  const allText=text(page);
  assert.match(allText,/Gencore/);
  assert.match(allText,/4\.8/);
  assert.match(allText,/12 отзыв/);
  assert.doesNotMatch(allText,/На DZ с/);
  assert.doesNotMatch(allText,/НЕ ДОЛЖЕН БЫТЬ В КАРТОЧКЕ/);
  assert.equal(findAll(page,'.dz-storefront-v2-share-primary').length,0,'no large share CTA');
  assert.ok(findOne(page,'.dz-storefront-v2-category-rail'));
  assert.ok(findOne(page,'.dz-storefront-v2-search'));
  assert.ok(findOne(page,'.dz-storefront-v2-filter'));
  assert.ok(findOne(page,'.dz-storefront-v2-sort'));
  const flow=findOne(page,'.dz-storefront-v2-product-flow');
  const cards=flow.children.filter(x=>x.classList.contains('dz-storefront-v2-product-card'));
  assert.equal(cards.length,6);
  const promoIndex=flow.children.findIndex(x=>x.classList.contains('dz-storefront-v2-promo'));
  assert.equal(promoIndex,4,'promo is inserted after first four visible products');
  assert.match(text(flow.children[promoIndex]),/Скидки до 40%/);
  const trust=findOne(page,'.dz-storefront-v2-trust');
  assert.match(text(trust),/Отзывы/);
  assert.match(text(trust),/Доставка/);
  assert.match(text(trust),/Возврат/);
  assert.match(text(trust),/О магазине/);
});

test('render removes absent optional identity/trust rows and provides logo fallback', () => {
  const root=createRoot();
  const controller=api.createController(root);
  const page=controller.render({shop_name:'DZ Store',rating_avg:5,reviews_count:0,logo:'javascript:bad'},[product(1)],{category:'all'});
  assert.equal(findAll(page,'.dz-storefront-v2-rating').length,0);
  assert.equal(findAll(page,'.dz-storefront-v2-description').length,0);
  assert.equal(findAll(page,'.dz-storefront-v2-trust-row').length,0);
  assert.ok(findOne(page,'.dz-storefront-v2-logo-fallback'));
});

test('render distinguishes zero assortment from filtered no-results state', () => {
  const root=createRoot();
  const controller=api.createController(root);
  let page=controller.render({shop_name:'Empty'},[],{category:'all'});
  assert.match(text(page),/Пока нет товаров/);
  page=controller.render({shop_name:'Search'},[product(1)],{category:'all',query:'несуществующее'});
  assert.match(text(page),/Ничего не найдено/);
});
