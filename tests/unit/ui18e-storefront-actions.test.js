const test=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const api=require(path.join(__dirname,'../../webapp/js/dz-storefront-v2.js'));
class El{constructor(t){this.tagName=String(t).toUpperCase();this.children=[];this.dataset={};this.style={};this.attributes={};this.className='';this.hidden=false;this.textContent='';this.listeners={};this.parentNode=null;this.value='';this.type='';}appendChild(x){this.children.push(x);x.parentNode=this;return x;}append(...xs){xs.forEach(x=>this.appendChild(x));}replaceChildren(...xs){this.children=[];this.append(...xs);}setAttribute(k,v){this.attributes[k]=String(v);}addEventListener(k,fn){this.listeners[k]=fn;}remove(){if(this.parentNode)this.parentNode.children=this.parentNode.children.filter(x=>x!==this);}}
function walk(n,o=[]){for(const c of n.children||[]){o.push(c);walk(c,o);}return o;}function byId(body,id){return [body,...walk(body,[])].find(x=>x.id===id)||null;}function byData(body,k,v){return [body,...walk(body,[])].find(x=>String(x.dataset&&x.dataset[k])===String(v))||null;}
function root(){const body=new El('body'),nav=new El('nav');nav.className='bottom-nav';body.appendChild(nav);const calls=[];let subscribed=false,shares=0;
 const document={body,documentElement:{dataset:{}},createElement(t){const e=new El(t);Object.defineProperty(e,'id',{get(){return this._id||''},set(v){this._id=String(v||'')}});return e;},getElementById(id){return byId(body,id);},querySelector(sel){return sel==='.bottom-nav, .buyer-bottom-nav, #bottomNav'?nav:null;}};
 return {document,updatePage(){},renderLucide(){},safeHttpsUrl(){return '';},getTelegramInitData(){return 'signed-init';},showToast(){},shareShop(){shares++;},get shares(){return shares;},
 async apiJson(path,opts){calls.push({path,json:opts.json});if(path.endsWith('/status'))return {ok:true,response:{status:200},data:{subscribed}};if(path.endsWith('/set')){subscribed=Boolean(opts.json.subscribed);return {ok:true,response:{status:200},data:{subscribed}};}throw new Error('unexpected');},_calls:calls};}
const products=[{id:'p1',category:'clothes',name:'A',price:1000,stock:1,stock_status:'in_stock',extra_fields:{is_published:true}}];

test('buyer follow uses existing shop-subscriptions endpoints with Telegram initData',async()=>{const r=root(),c=api.createController(r);c.render({id:7,slug:'shop',shop_name:'DZ'},products,{category:'all'});
 assert.equal(typeof c.refreshSubscription,'function');await c.refreshSubscription();assert.equal(c.getState().subscription.subscribed,false);
 await c.toggleSubscription();assert.equal(c.getState().subscription.subscribed,true);
 assert.deepEqual(r._calls.map(x=>x.path),['/shop-subscriptions/status','/shop-subscriptions/set']);
 assert.equal(r._calls[1].json.init_data,'signed-init');assert.equal(r._calls[1].json.seller_id,'7');assert.equal(r._calls[1].json.subscribed,true);
});

test('overflow actions reuse canonical shop share and do not create a large CTA',()=>{const r=root(),c=api.createController(r);const page=c.render({id:7,slug:'shop',shop_name:'DZ'},products,{category:'all'});
 assert.equal(c.openStoreActionsSheet(),true);const overlay=r.document.getElementById('dzStorefrontActionsOverlay');assert.ok(overlay);const share=byData(overlay,'action','share-store');assert.ok(share);share.listeners.click();assert.equal(r.shares,1);
 const all=[page,...walk(page,[])];assert.equal(all.filter(x=>String(x.className).includes('share-primary')).length,0);
});
