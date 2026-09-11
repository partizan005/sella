const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const api = require(path.join(__dirname, '../../webapp/js/dz-storefront-v2.js'));

function element(id) {
  return {
    id,
    hidden: id !== 'homePage',
    style: { display: id === 'homePage' ? 'block' : 'none' },
    dataset: {},
    children: [],
    attributes: {},
    className: '',
    appendChild(x){ this.children.push(x); x.parentNode=this; return x; },
    append(...xs){ xs.forEach(x=>this.appendChild(x)); },
    replaceChildren(...xs){ this.children=[]; this.append(...xs); },
    setAttribute(k,v){ this.attributes[k]=String(v); },
    addEventListener(){},
    classList: { add(){}, remove(){}, toggle(){} }
  };
}

function createRoot() {
  const ids = new Map();
  const body = element('body');
  const nav = element('bottomNav');
  nav.className = 'bottom-nav';
  body.appendChild(nav);
  const home = element('homePage'); ids.set('homePage', home);
  const favorites = element('favoritesPage'); ids.set('favoritesPage', favorites);
  body.appendChild(home); body.appendChild(favorites);
  const doc = {
    body,
    documentElement: { dataset: {} },
    createElement(tag){
      const el=element(''); el.tagName=String(tag).toUpperCase();
      Object.defineProperty(el,'id',{get(){return this._id||''},set(v){this._id=String(v||'');if(this._id)ids.set(this._id,this)}});
      return el;
    },
    getElementById(id){ return ids.get(id) || null; },
    querySelector(selector){ return selector === '.bottom-nav, .buyer-bottom-nav, #bottomNav' ? nav : null; }
  };
  const calls=[];
  const root={
    document:doc,
    updatePage(pageId){
      calls.push(pageId);
      [home,favorites].forEach(el=>{
        const active=el.id===pageId;
        el.hidden=!active;
        el.style.display=active?'block':'none';
      });
    },
    safeHttpsUrl(){return '';},
    renderLucide(){},
    _calls:calls
  };
  return root;
}

test('Storefront V2 installs an isolated first-class page bridge without legacy source edits', () => {
  const root=createRoot();
  const controller=api.createController(root);
  assert.equal(typeof controller.install, 'function', 'controller must expose install()');
  controller.install();
  controller.render({shop_name:'DZ'},[],{category:'all'});
  root.updatePage('storefrontPage');
  const storefront=root.document.getElementById('storefrontPage');
  assert.ok(storefront);
  assert.equal(root.document.getElementById('homePage').style.display,'none');
  assert.equal(storefront.style.display,'block');
  assert.equal(storefront.hidden,false);
  root.updatePage('favoritesPage');
  assert.equal(storefront.style.display,'none','leaving storefront hides its surface');
  assert.equal(root.document.getElementById('favoritesPage').style.display,'block');
  assert.deepEqual(root._calls,['storefrontPage','favoritesPage']);
});
