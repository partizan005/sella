const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const storefrontApi = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));

let bridgeApi = null;
try {
  bridgeApi = require(path.join(__dirname, '../../webapp/js/dz-storefront-pdp-return.js'));
} catch (_) {}

function makeRoot() {
  const ids = new Map();
  const body = { children: [], appendChild(x){ this.children.push(x); x.parentNode=this; return x; }, insertBefore(x){ return this.appendChild(x); } };
  const nav = { parentNode: body };
  const calls = [];
  let backHandler = null;
  const BackButton = {
    show(){ calls.push(['back-show']); },
    hide(){ calls.push(['back-hide']); },
    onClick(fn){ calls.push(['back-on']); backHandler = fn; },
    offClick(fn){
      calls.push(['back-off']);
      if (!fn || backHandler === fn) backHandler = null;
    }
  };
  const document = {
    body,
    documentElement:{dataset:{}},
    createElement(tag){
      const el={tagName:String(tag).toUpperCase(),children:[],dataset:{},style:{},attributes:{},className:'',hidden:false,textContent:'',listeners:{},parentNode:null,value:'',type:'',scrollTop:0,
        appendChild(x){this.children.push(x);x.parentNode=this;return x;},append(...xs){xs.forEach(x=>this.appendChild(x));},replaceChildren(...xs){this.children=[];this.append(...xs);},
        setAttribute(k,v){this.attributes[k]=String(v);},getAttribute(k){return this.attributes[k]??null;},addEventListener(k,fn){this.listeners[k]=fn;},remove(){if(this.parentNode)this.parentNode.children=this.parentNode.children.filter(x=>x!==this);}
      };
      Object.defineProperty(el,'id',{get(){return this._id||''},set(v){this._id=String(v||'');if(this._id)ids.set(this._id,this)}});
      return el;
    },
    getElementById(id){return ids.get(id)||null;},
    querySelector(selector){return selector==='.bottom-nav, .buyer-bottom-nav, #bottomNav'?nav:null;}
  };
  const root = {
    document,
    scrollY: 428,
    Telegram:{WebApp:{BackButton}},
    updatePage(pageId){ calls.push(['page',pageId]); },
    scrollTo(arg){ calls.push(['scroll',arg]); },
    requestAnimationFrame(fn){ fn(); },
    openProductDirect(id){
      calls.push(['product',String(id)]);
      // Mirrors legacy updateTelegramBackButton('productPage'): it binds the
      // original lexical goBack after Storefront has suspended its own handler.
      BackButton.onClick(root.__legacyGoBack);
      BackButton.show();
    },
    goBack(){ calls.push(['legacy-back']); },
    renderLucide(){}, safeHttpsUrl(){return '';},
    _calls:calls,
    pressTelegramBack(){ if (typeof backHandler === 'function') return backHandler(); }
  };
  root.__legacyGoBack = root.goBack;
  return root;
}

const products=[
  {id:'p1',category:'clothes',name:'Рубашка',price:2000,previous_price:2500,stock:1,stock_status:'in_stock',created_at:'2026-09-10T00:00:00Z',extra_fields:{is_published:true}}
];

test('Telegram PDP Back restores exact storefront state without catalog reload',()=>{
  assert.ok(bridgeApi, 'PDP return bridge must exist');
  assert.equal(typeof bridgeApi.install, 'function');
  const root=makeRoot();
  let catalogReloads=0;
  root.loadCatalog=()=>{catalogReloads++;};
  const base=storefrontApi.createController(root);
  const c=bridgeApi.install(root, base);
  root.DZ_STOREFRONT_V2_CONTROLLER=c;
  c.render({id:7,slug:'shop',shop_name:'DZ'},products,{category:'clothes',query:'руб',sortBy:'price_desc',filters:{onlyDiscount:true}});

  assert.equal(typeof c.openProductFromStorefront,'function');
  assert.equal(typeof c.hasPendingProductReturn,'function');
  assert.equal(typeof c.restoreFromProduct,'function');
  assert.equal(c.openProductFromStorefront('p1'),true);
  assert.equal(c.hasPendingProductReturn(),true);
  assert.deepEqual(root._calls.find(x=>x[0]==='product'),['product','p1']);

  root.scrollY=0;
  root.pressTelegramBack();
  const state=c.getState();
  assert.equal(state.view.category,'clothes');
  assert.equal(state.view.query,'руб');
  assert.equal(state.view.sortBy,'price_desc');
  assert.equal(state.view.filters.onlyDiscount,true);
  assert.equal(c.hasPendingProductReturn(),false);
  assert.ok(root._calls.some(x=>x[0]==='legacy-back'),'legacy back runs first to clear PDP state');
  assert.ok(root._calls.some(x=>x[0]==='page'&&x[1]==='storefrontPage'));
  assert.ok(root._calls.some(x=>x[0]==='scroll'&&x[1]&&x[1].top===428));
  assert.equal(catalogReloads,0);
});

test('canonical direct product open treats an undefined result as success',()=>{
  const root=makeRoot();
  const base=storefrontApi.createController(root);
  const c=bridgeApi.install(root,base);
  c.render({id:7,slug:'shop',shop_name:'DZ'},products,{category:'all',query:'',sortBy:'newest',filters:{}});

  assert.equal(c.openProductFromStorefront('p1'),true,'only an explicit false result rejects the canonical direct open');
  assert.equal(c.hasPendingProductReturn(),true,'successful direct open preserves the storefront return snapshot');
  assert.deepEqual(root._calls.find(x=>x[0]==='product'),['product','p1']);
});

test('Stores routing only consumes composition readiness and owns PDP Back lifecycle',()=>{
  const routing=fs.readFileSync(path.join(__dirname,'../../webapp/js/dz-stores-routing.js'),'utf8');
  assert.doesNotMatch(routing,/\.\/js\/dz-storefront-v2\.js\?v=/);
  assert.doesNotMatch(routing,/\.\/css\/dz-storefront-v2\.css\?v=/);
  assert.doesNotMatch(routing,/\.\/js\/dz-storefront-pdp-return\.js\?v=/);
  assert.match(routing,/DZ_STOREFRONT_V2_READY/);
  assert.match(routing,/suspendForProduct/);
  assert.match(routing,/resumeAfterProductReturn/);
});
