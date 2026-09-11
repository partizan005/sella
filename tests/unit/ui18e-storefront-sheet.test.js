const test=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const api=require(path.join(__dirname,'../../webapp/js/dz-storefront-v2.js'));
const pdp=require(path.join(__dirname,'../../webapp/js/dz-storefront-pdp-return.js'));

class El{
  constructor(tag){this.tagName=String(tag).toUpperCase();this.children=[];this.dataset={};this.style={};this.attributes={};this.className='';this.hidden=false;this.textContent='';this.listeners={};this.parentNode=null;this.value='';this.type='';this.id='';}
  appendChild(x){this.children.push(x);x.parentNode=this;return x;} append(...xs){xs.forEach(x=>this.appendChild(x));}
  replaceChildren(...xs){this.children=[];this.append(...xs);} setAttribute(k,v){this.attributes[k]=String(v);} getAttribute(k){return this.attributes[k]??null;}
  addEventListener(k,fn){this.listeners[k]=fn;} remove(){if(this.parentNode)this.parentNode.children=this.parentNode.children.filter(x=>x!==this);}
}
function walk(n,out=[]){for(const c of n.children||[]){out.push(c);walk(c,out);}return out;}
function findById(root,id){return [root,...walk(root,[])].find(x=>x.id===id)||null;}
function findData(root,key,value){return [root,...walk(root,[])].find(x=>String(x.dataset&&x.dataset[key])===String(value))||null;}
function findClass(root,className){return [root,...walk(root,[])].find(x=>String(x.className||'').split(/\s+/).includes(className))||null;}
function makeRoot(){
  const body=new El('body'); const nav=new El('nav');nav.className='bottom-nav';body.appendChild(nav);
  const document={body,documentElement:{dataset:{}},createElement(tag){return new El(tag);},getElementById(id){return findById(body,id);},querySelector(sel){return sel==='.bottom-nav, .buyer-bottom-nav, #bottomNav'?nav:null;}};
  return {document,updatePage(){},renderLucide(){},safeHttpsUrl(){return '';},DZ_STOREFRONT_V2:api,DZ_PLP_FILTERS:{
    PRICE_BANDS:[{key:'under_3000',label:'До 3 000 ₽'}],createDefaultFilters(){return {audience:'',brands:[],priceBand:'',onlyDiscount:false,inStock:false};},
    getCategorySchema(){return {fields:['audience','brands','priceBand','onlyDiscount','inStock']};},getFacetOptions(){return {audience:[{value:'men',label:'Мужской'}],brands:['DZ'],priceBands:[{value:'under_3000',label:'До 3 000 ₽'}],sizes:[],colors:[],seasons:[],fits:[],concentrations:[]};},
    applyCatalogState(items,state,category){let r=items.filter(x=>x.category===category);if(state.filters.onlyDiscount)r=r.filter(x=>x.previous_price>x.price);return r;},formatShowProductsLabel(count){return `Показать ${count} товар`;}
  }};
}
const items=[{id:'1',category:'clothes',name:'A',brand:'DZ',price:2000,previous_price:2500,stock:1,stock_status:'in_stock',extra_fields:{is_published:true,audience:'men'}}];

test('sort and filters share one canonical DZ PLP sheet and apply together',()=>{
 const root=makeRoot();const base=api.createController(root),c=pdp.install(root,base);c.render({shop_name:'DZ'},items,{category:'clothes',filters:{}});
 assert.equal(c.openSortSheet(),true);
 const overlay=root.document.getElementById('dzStorefrontFilterOverlay');assert.ok(overlay);assert.equal(root.document.getElementById('dzStorefrontSortOverlay'),null);
 assert.match(overlay.className,/dz-plp-sheet-overlay/);assert.ok(findClass(overlay,'dz-plp-sheet'));assert.ok(findClass(overlay,'dz-plp-sheet-footer'));
 const price=findData(overlay,'sort','price_desc');assert.ok(price);price.listeners.click();
 const discount=findData(overlay,'filterKey','onlyDiscount');assert.ok(discount);discount.listeners.click();
 assert.equal(c.getState().view.sortBy,'newest');assert.equal(Boolean(c.getState().view.filters.onlyDiscount),false);
 const apply=findData(overlay,'action','apply-filters');assert.ok(apply);apply.listeners.click();
 assert.equal(c.getState().view.sortBy,'price_desc');assert.equal(c.getState().view.filters.onlyDiscount,true);assert.equal(root.document.getElementById('dzStorefrontFilterOverlay'),null);
});

test('unified filter stays shop-scoped and never calls legacy catalog navigation',()=>{
 const root=makeRoot();let legacyCalls=0;root.loadProducts=()=>legacyCalls++;
 const base=api.createController(root),c=pdp.install(root,base);c.render({shop_name:'DZ'},items,{category:'clothes',filters:{}});
 assert.equal(c.openFilterSheet(),true);const overlay=root.document.getElementById('dzStorefrontFilterOverlay');assert.ok(overlay);
 const apply=findData(overlay,'action','apply-filters');assert.ok(apply);apply.listeners.click();assert.equal(legacyCalls,0);
});
