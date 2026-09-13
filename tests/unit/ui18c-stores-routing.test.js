'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '..', '..');
const routing = require(path.join(ROOT, 'webapp', 'js', 'dz-stores-routing.js'));
const model = require(path.join(ROOT, 'webapp', 'js', 'dz-stores-index.js'));

class ClassList {
  constructor(){ this.items = new Set(); }
  add(v){ this.items.add(v); }
  remove(v){ this.items.delete(v); }
  contains(v){ return this.items.has(v); }
}
class El {
  constructor(tag){
    this.tagName = String(tag || '').toUpperCase();
    this.children = [];
    this.attributes = {};
    this.className = '';
    this.classList = new ClassList();
    this.style = {};
    this.hidden = false;
    this.dataset = {};
    this.listeners = {};
    this.parentNode = null;
    this.id = '';
    this.textContent = '';
    this.type = '';
  }
  appendChild(x){ x.parentNode = this; this.children.push(x); return x; }
  append(...xs){ xs.forEach(x => this.appendChild(x)); }
  replaceChildren(...xs){ this.children=[]; this.append(...xs); }
  setAttribute(k,v){ this.attributes[k] = String(v); }
  addEventListener(k,fn){ this.listeners[k] = fn; }
}
class Doc {
  constructor(){
    this.body = new El('body');
    this.body.classList = new ClassList();
    this.documentElement = new El('html');
    this.documentElement.dataset = {};
    this.ids = new Map();
    const home = this.register('homePage', new El('section'));
    this.body.appendChild(home);
  }
  createElement(tag){ return new El(tag); }
  register(id, el){ el.id=id; this.ids.set(id, el); return el; }
  getElementById(id){ return this.ids.get(id) || null; }
  querySelector(){ return null; }
  addEventListener(){}
}
function makeRoot(){
  const document = new Doc();
  const backHandlers = [];
  const backButton = {
    showCount: 0,
    onClick(fn){ backHandlers.push(fn); },
    offClick(fn){ const i=backHandlers.indexOf(fn); if(i>=0) backHandlers.splice(i,1); },
    show(){ this.showCount += 1; },
    hide(){}
  };
  const calls = [];
  const storefrontPage = document.register('storefrontPage', new El('section'));
  storefrontPage.hidden = true;
  storefrontPage.style.display = 'none';
  document.body.appendChild(storefrontPage);
  const storefront = {
    install(){ calls.push(['storefront-install']); },
    open(){
      calls.push(['storefront-open']);
      storefrontPage.hidden = false;
      storefrontPage.style.display = 'block';
    },
    hide(){
      calls.push(['storefront-hide']);
      storefrontPage.hidden = true;
      storefrontPage.style.display = 'none';
    }
  };
  const root = {
    document,
    _shopSlug: '',
    _currentShop: null,
    _catalog: [
      {id:1, category:'clothes', seller_id:1, sellers:{id:1, slug:'alpha', shop_name:'Альфа', merchandising:{visible:true, featured:false, position:20}}},
      {id:2, category:'shoes', seller_id:2, sellers:{id:2, slug:'beta', shop_name:'Бета', merchandising:{visible:true, featured:true, position:1}}}
    ],
    DZ_STOREFRONT_V2_CONTROLLER: storefront,
    DZ_STOREFRONT_V2_READY: Promise.resolve(storefront),
    NEVO_TELEGRAM: { webApp: { BackButton: backButton } },
    updatePage(id){ calls.push(['page',id]); this.document.getElementById('homePage').style.display='block'; },
    openHomePage(){ calls.push(['home']); this.document.getElementById('homePage').style.display='block'; },
    openProfile(){ calls.push(['profile']); },
    openCatalog(){ calls.push(['catalog']); },
    openCart(){ calls.push(['cart']); },
    openOrders(){ calls.push(['orders']); },
    goHome(){ calls.push(['go-home']); this.document.getElementById('homePage').style.display='block'; },
    async loadCatalog(opts){
      calls.push(['load', this._shopSlug || 'broad', Boolean(opts && opts.throwOnError)]);
      if (!this._shopSlug) this._catalog = this._catalog.map(x => ({...x}));
      return this._catalog;
    },
    renderLucide(){},
    safeHttpsUrl(v){ return String(v||'').startsWith('https://') ? String(v) : ''; },
    setTimeout(fn){ fn(); },
    localStorage: { getItem(){ return 'all'; } },
    DZ_HOME_V2: {
      AUDIENCE_STORAGE_KEY: 'dz_home_audience',
      showCanonicalHome(){ calls.push(['canonical-home']); this._shopSlug = ''; document.getElementById('homePage').style.display='block'; return Promise.resolve(true); },
      deriveStoreModel(products){
        return model.deriveStores(products).map(s => ({
          id:s.sellerId, slug:s.slug, name:s.name, logo:s.logo,
          rating:s.rating, reviewsCount:s.reviewsCount, showRating:s.showRating,
          productCount:s.productCount
        }));
      }
    }
  };
  return {root,calls,backButton,backHandlers,storefrontPage};
}

(async () => {
  const {root,calls} = makeRoot();
  const controller = routing.createController(root, model);
  controller.install();
  assert.equal(typeof root.openAllShops, 'function');
  assert.equal(controller.state().storefrontOrigin, '');

  await root.openAllShops();
  const page = root.document.getElementById('storesPage');
  assert.ok(page, 'storesPage is created exactly once by the runtime');
  assert.equal(page.hidden, false);
  assert.equal(root.document.getElementById('homePage').style.display, 'none');
  assert.equal(controller.getStores().map(s => s.slug).join(','), 'beta,alpha');

  root.updatePage('catalogHubPage');
  assert.equal(page.hidden, true, 'bottom/global navigation closes Stores before delegating');
  assert.ok(calls.some(x => x[0] === 'page' && x[1] === 'catalogHubPage'));

  await root.openAllShops();
  assert.equal(page.hidden, false);
  await controller.openStorefront({slug:'beta'}, {origin:'stores'});
  assert.equal(root._shopSlug, 'beta');
  assert.equal(controller.state().storefrontOrigin, 'stores');
  assert.ok(calls.some(x => x[0]==='load' && x[1]==='beta'));

  // Regression: returning from a storefront opened from Stores must be atomic.
  // Hold the broad catalog refresh open and assert that Stores is already visible
  // while Home remains hidden for the entire asynchronous refresh window.
  const originalLoadCatalog = root.loadCatalog;
  let resolveBroadCatalog = null;
  root.loadCatalog = function(opts){
    calls.push(['load', this._shopSlug || 'broad', Boolean(opts && opts.throwOnError)]);
    if (this._shopSlug) return originalLoadCatalog.call(this, opts);
    return new Promise(resolve => {
      resolveBroadCatalog = () => {
        this._catalog = this._catalog.map(x => ({...x}));
        resolve(this._catalog);
      };
    });
  };
  const homePageCallsBeforeBack = calls.filter(x => x[0] === 'page' && x[1] === 'homePage').length;
  const returnPending = controller.returnFromStorefront();
  await Promise.resolve();
  assert.equal(root._shopSlug, '');
  assert.equal(controller.state().storefrontOrigin, '');
  assert.equal(page.hidden, false, 'Stores Index is restored before broad catalog refresh resolves');
  assert.equal(root.document.getElementById('homePage').style.display, 'none', 'Home never flashes while returning to Stores');
  assert.equal(controller.state().storesVisible, true);
  assert.equal(typeof resolveBroadCatalog, 'function', 'broad catalog refresh is running in the background');
  assert.equal(
    calls.filter(x => x[0] === 'page' && x[1] === 'homePage').length,
    homePageCallsBeforeBack,
    'return to Stores does not reactivate Home'
  );
  resolveBroadCatalog();
  await returnPending;
  root.loadCatalog = originalLoadCatalog;
  assert.equal(page.hidden, false);
  assert.ok(calls.some(x => x[0]==='load' && x[1]==='broad' && x[2]===true));

  await controller.openStorefront({slug:'alpha'}, {origin:'home'});
  await controller.returnFromStorefront();
  assert.equal(root.document.getElementById('homePage').style.display, 'block');
  assert.ok(calls.some(x => x[0] === 'canonical-home'));
  assert.equal(root.document.getElementById('storesPage').hidden, true);

  for (const failure of ['catalog', 'composition']) {
    const recovery = makeRoot();
    const broadCatalog = recovery.root._catalog.map(item => ({...item}));
    recovery.root.loadCatalog = async function(opts){
      const scope = this._shopSlug || 'broad';
      recovery.calls.push(['load', scope, Boolean(opts && opts.throwOnError)]);
      if (failure === 'catalog' && scope !== 'broad') throw new Error('shop catalog unavailable');
      if (scope === 'broad') {
        this._catalog = broadCatalog.map(item => ({...item}));
        this._currentShop = null;
      } else {
        this._catalog = broadCatalog.filter(item => item.sellers.slug === scope);
        this._currentShop = this._catalog[0] && this._catalog[0].sellers;
      }
      return this._catalog;
    };
    if (failure === 'composition') {
      recovery.root.DZ_STOREFRONT_V2_CONTROLLER = null;
      recovery.root.DZ_STOREFRONT_V2_READY = Promise.resolve(null);
    }
    const recoveryController = routing.createController(recovery.root, model);
    recoveryController.install();

    assert.equal(await recoveryController.openStorefront({slug:'alpha'}, {origin:'home'}), false);
    assert.equal(recovery.root._shopSlug, '', `${failure} failure clears shop slug after recovery begins`);
    assert.equal(recovery.root._currentShop, null, `${failure} failure clears current shop`);
    assert.deepEqual(recovery.root._catalog.map(item => item.id), broadCatalog.map(item => item.id), `${failure} failure restores broad catalog before Home paint`);
    const broadLoad = recovery.calls.findIndex(call => call[0] === 'load' && call[1] === 'broad');
    const homePaint = recovery.calls.findIndex(call => call[0] === 'canonical-home');
    assert.ok(broadLoad >= 0, `${failure} failure performs a broad catalog reload`);
    assert.ok(homePaint > broadLoad, `${failure} failure paints canonical Home only after broad catalog recovery`);
  }

  const returnFailure = makeRoot();
  const returnFailureController = routing.createController(returnFailure.root, model);
  returnFailureController.install();
  assert.equal(await returnFailureController.openStorefront({slug:'alpha'}, {origin:'home'}), true);
  const homePaintCount = returnFailure.calls.filter(call => call[0] === 'canonical-home').length;
  returnFailure.root.loadCatalog = async function(){ throw new Error('broad catalog unavailable'); };
  assert.equal(await returnFailureController.returnFromStorefront(), false);
  assert.equal(returnFailure.root._shopSlug, '', 'failed Home return still clears shop scope');
  assert.equal(returnFailure.storefrontPage.hidden, true, 'failed Home return keeps Storefront hidden');
  assert.ok(
    returnFailure.calls.filter(call => call[0] === 'canonical-home').length > homePaintCount,
    'failed broad reload still restores canonical Home with its empty/error state'
  );

  // UI18E: bottom navigation must leave shop mode completely, not merely hide
  // the Storefront DOM while retaining a shop-scoped catalog.
  const nav = makeRoot();
  const navController = routing.createController(nav.root, model);
  navController.install();
  await navController.openStorefront({slug:'alpha'}, {origin:'home'});
  assert.equal(nav.root._shopSlug, 'alpha');
  assert.equal(typeof navController.exitStorefrontToNav, 'function');
  await navController.exitStorefrontToNav('profile');
  assert.equal(nav.root._shopSlug, '');
  assert.equal(nav.root._currentShop, null);
  assert.equal(nav.storefrontPage.hidden, true);
  assert.ok(nav.calls.some(x => x[0]==='load' && x[1]==='broad' && x[2]===true));
  assert.ok(nav.calls.some(x => x[0]==='profile'));
  assert.equal(navController.state().storefrontOrigin, '');

  const deep = makeRoot();
  deep.root._shopSlug = 'deep-link-shop';
  const deepController = routing.createController(deep.root, model);
  deepController.install();
  assert.equal(deepController.state().storefrontOrigin, '');
  assert.equal(deep.root._shopSlug, 'deep-link-shop', 'install does not fabricate Stores origin for deep links');

  const homeStores = controller.deriveHomeStores();
  assert.equal(homeStores[0].slug, 'beta', 'featured store wins Home merchandising order');

  console.log('UI18C Stores routing contract: PASS');
})().catch(error => { console.error(error); process.exit(1); });
