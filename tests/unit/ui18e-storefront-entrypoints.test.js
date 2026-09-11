'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '..', '..');
const routing = require(path.join(ROOT, 'webapp', 'js', 'dz-stores-routing.js'));
const stores = require(path.join(ROOT, 'webapp', 'js', 'dz-stores-index.js'));

function classList() {
  const values = new Set();
  return {
    add(value){ values.add(value); },
    remove(value){ values.delete(value); },
    contains(value){ return values.has(value); }
  };
}

const seller = {
  id: 1,
  slug: 'alpha-shop',
  shop_name: 'Alpha shop',
  rating_avg: 4.8,
  reviews_count: 3
};
const catalog = [
  { id: 11, category: 'clothes', seller_id: 1, sellers: seller, price: 3000, stock: 2 }
];
const calls = [];
const root = {
  document: {
    getElementById(){ return null; },
    querySelector(){ return null; },
    createElement(){
      return {
        children: [], style: {}, dataset: {}, classList: classList(),
        appendChild(child){ this.children.push(child); return child; },
        append(...items){ this.children.push(...items); },
        replaceChildren(...items){ this.children = items; },
        setAttribute(){}, addEventListener(){},
      };
    },
    body: { classList: classList(), appendChild(){}, },
    documentElement: { dataset: {} },
    addEventListener(){}
  },
  _shopSlug: 'alpha-shop',
  _currentShop: seller,
  _catalog: catalog,
  updatePage(page){ calls.push(['page', page]); },
  loadCatalog(){ calls.push(['load']); return Promise.resolve(catalog); },
  DZ_STOREFRONT_V2_CONTROLLER: {
    open(shop, products, state){ calls.push(['open', shop, products, state]); },
    hide(){ calls.push(['hide']); }
  }
};

const controller = routing.createController(root, stores);
assert.equal(
  typeof controller.activateDeepLinkedStorefront,
  'function',
  'routing exposes a deep-link activation bridge after the shop catalog is already loaded'
);
assert.equal(controller.activateDeepLinkedStorefront(), true);
assert.equal(calls.filter(call => call[0] === 'load').length, 0, 'rendering an already-loaded deep link never requests catalog again');
const open = calls.find(call => call[0] === 'open');
assert.ok(open, 'Storefront V2 is opened');
assert.equal(open[1], seller, 'trusted shop payload is reused');
assert.equal(open[2], catalog, 'already shop-scoped catalog is reused');
assert.equal(open[3].category, 'all');
assert.equal(controller.state().storefrontOrigin, 'home', 'deep links back out to Home, never to Stores Index');

root._shopSlug = 'other-shop';
assert.equal(controller.activateDeepLinkedStorefront(), false, 'stale/mismatched seller payload is never rendered for another shop slug');

const marketplace = fs.readFileSync(path.join(ROOT, 'webapp', 'js', 'marketplace-app.js'), 'utf8');
assert.match(marketplace, /const _shopParam = new URLSearchParams\(window\.location\.search\)\.get\('shop'\)/, '?shop=<slug> remains a supported legacy entry');
assert.match(marketplace, /startParam[^\n]*startsWith\('shop_'\)/, 'Telegram shop_<slug> remains a supported startapp entry');
assert.match(marketplace, /window\._shopSlug\s*=\s*_shopParam/, '?shop assigns the canonical shop runtime slug before catalog load');
assert.match(marketplace, /window\._shopSlug\s*=\s*startParam\.replace\('shop_', ''\)/, 'Telegram startapp assigns the canonical shop runtime slug before catalog load');

console.log('UI18E Storefront entrypoint contract: PASS');
