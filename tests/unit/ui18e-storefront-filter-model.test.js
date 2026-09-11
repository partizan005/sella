const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));

function makeRoot() {
  const ids = new Map();
  const body = { children: [], appendChild(x){this.children.push(x);x.parentNode=this;return x;}, insertBefore(x){return this.appendChild(x);} };
  const nav = { parentNode: body };
  const document = {
    body,
    documentElement:{dataset:{}},
    createElement(tag){
      const el={tagName:String(tag).toUpperCase(),children:[],dataset:{},style:{},attributes:{},className:'',hidden:false,textContent:'',listeners:{},
        appendChild(x){this.children.push(x);x.parentNode=this;return x;},append(...xs){xs.forEach(x=>this.appendChild(x));},replaceChildren(...xs){this.children=[];this.append(...xs);},
        setAttribute(k,v){this.attributes[k]=String(v);},addEventListener(k,fn){this.listeners[k]=fn;},remove(){ if(this.parentNode) this.parentNode.children=this.parentNode.children.filter(x=>x!==this); }
      };
      Object.defineProperty(el,'id',{get(){return this._id||''},set(v){this._id=String(v||'');if(this._id)ids.set(this._id,this)}});
      return el;
    },
    getElementById(id){return ids.get(id)||null;},
    querySelector(selector){return selector==='.bottom-nav, .buyer-bottom-nav, #bottomNav'?nav:null;}
  };
  const root={
    document, updatePage(){}, renderLucide(){}, safeHttpsUrl(){return '';},
    DZ_PLP_FILTERS:{
      PRICE_BANDS:[{key:'under_3000',label:'До 3 000 ₽'},{key:'3000_5000',label:'3 000–5 000 ₽'}],
      createDefaultFilters(){return {audience:'',sizes:[],colors:[],brands:[],priceBand:'',onlyDiscount:false,inStock:false};},
      getCategorySchema(){return {fields:['audience','sizes','colors','brands','priceBand','onlyDiscount','inStock']};},
      getFacetOptions(){return {
        audience:[{value:'men',label:'Мужской'},{value:'women',label:'Женский'}],
        sizes:['M','L'],colors:['Белый','Чёрный'],brands:['DZ','Other'],
        priceBands:[{value:'under_3000',label:'До 3 000 ₽'}],seasons:[],fits:[],concentrations:[]
      };},
      applyCatalogState(items,state,category){return items.filter(x=>x.category===category);}
    }
  };
  return root;
}
function p(id, category, extra={}) { return Object.assign({id,category,name:id,price:2000,stock:1,stock_status:'in_stock',extra_fields:{is_published:true}},extra); }
const products=[
  p('c1','clothes',{brand:'DZ',subcategory:'Футболки',extra_fields:{is_published:true,audience:'men'}}),
  p('c2','clothes',{brand:'Other',subcategory:'Рубашки',extra_fields:{is_published:true,audience:'women'}}),
  p('s1','shoes',{brand:'DZ',price:4000,previous_price:5000,pickup_city:'Москва',extra_fields:{is_published:true,audience:'unisex'}})
];

test('category filter descriptor is derived from canonical PLP schema and facets',()=>{
  const c=api.createController(makeRoot());
  c.render({shop_name:'DZ'},products,{category:'clothes',query:'',sortBy:'newest',filters:{}});
  assert.equal(typeof c.getFilterDescriptor,'function');
  const d=c.getFilterDescriptor();
  assert.equal(d.source,'canonical-plp');
  assert.deepEqual(d.fields,['audience','sizes','colors','brands','priceBand','onlyDiscount','inStock']);
  assert.deepEqual(d.groups.find(g=>g.key==='audience').options.map(x=>x.value),['men','women']);
  assert.deepEqual(d.groups.find(g=>g.key==='brands').options.map(x=>x.value),['DZ','Other']);
  assert.equal(d.groups.find(g=>g.key==='priceBand').options[0].label,'До 3 000 ₽');
});

test('all-category filter descriptor exposes only shared store facets',()=>{
  const c=api.createController(makeRoot());
  c.render({shop_name:'DZ'},products,{category:'all',query:'',sortBy:'newest',filters:{}});
  const d=c.getFilterDescriptor();
  assert.equal(d.source,'storefront-shared');
  assert.deepEqual(d.fields,['audience','brands','priceBand','onlyDiscount','inStock','pickupCity']);
  assert.deepEqual(d.groups.find(g=>g.key==='audience').options.map(x=>x.value),['men','unisex','women']);
  assert.deepEqual(d.groups.find(g=>g.key==='brands').options.map(x=>x.value),['DZ','Other']);
  assert.deepEqual(d.groups.find(g=>g.key==='pickupCity').options.map(x=>x.value),['Москва']);
});

test('sort descriptor uses only canonical Storefront sort values',()=>{
  const c=api.createController(makeRoot());
  c.render({shop_name:'DZ'},products,{category:'all'});
  assert.deepEqual(c.getSortOptions().map(x=>x.value),['newest','price_asc','price_desc','discount']);
});
