'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const index = fs.readFileSync(path.join(ROOT, 'webapp', 'index.html'), 'utf8');
const homeRuntime = fs.readFileSync(path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js'), 'utf8');
const homeStyle = fs.readFileSync(path.join(ROOT, 'webapp', 'css', 'dz-home-v2.css'), 'utf8');
const nativeHomeSearchStyle = fs.readFileSync(path.join(ROOT, 'webapp', 'css', 'nevo-native-home-search.css'), 'utf8');
const storesRouting = fs.readFileSync(path.join(ROOT, 'webapp', 'js', 'dz-stores-routing.js'), 'utf8');
const marketplace = fs.readFileSync(path.join(ROOT, 'webapp', 'js', 'marketplace-app.js'), 'utf8');

// #homePage remains the canonical page-manager shell, but the retired buyer Home
// must not remain renderable underneath Home V2.
assert.match(index, /id=["']homePage["']/, 'canonical #homePage shell remains');
assert.match(index, /id=["']dzHomeV2["']/, 'Home V2 root is owned directly by the shell');
assert.match(index, /class=["'][^"']*buyer-topbar/, 'canonical buyer topbar remains');
assert.match(index, /id=["']topSearchBar["']/, 'canonical Home search remains');
assert.match(index, /id=["']inlineSearchResults["']/, 'inline search result host remains');

[
  'shopBanner',
  'heroSlider',
  'homeCategories',
  'homePicks',
  'allShopsBtn'
].forEach((id) => {
  assert.doesNotMatch(index, new RegExp(`id=["']${id}["']`), `retired legacy Home node #${id} must be deleted from source`);
});
assert.doesNotMatch(index, /class=["'][^"']*home-section(?:\s|["'])/, 'retired legacy .home-section markup must be deleted');

assert.doesNotMatch(homeStyle, /dz-home-v2-shop-mode/, 'Home V2 CSS must not preserve a legacy shop mode');
assert.doesNotMatch(homeStyle, /legacy Home stays available/i, 'Home V2 CSS must not preserve legacy Home as a resilience fallback');
assert.match(nativeHomeSearchStyle, /\/\* ===== FULL SEARCH PAGE ===== \*\//, 'the canonical full-search owner must survive Home retirement');
['native-search-header', 'search-panel', 'search-results-grid', 'search-result-card'].forEach((className) => {
  assert.match(nativeHomeSearchStyle, new RegExp(`\\.${className}\\b`), `full-search selector .${className} must remain`);
});
assert.doesNotMatch(nativeHomeSearchStyle, /SHOP REFERRAL BANNER|#shopBanner/, 'shop referral styling must remain retired');
assert.doesNotMatch(homeRuntime, /function\s+setShopMode\s*\(/, 'Home V2 runtime must not toggle legacy shop mode');
assert.doesNotMatch(homeRuntime, /renderHomePicks/, 'Home V2 must not depend on the retired homePicks renderer');
assert.match(homeRuntime, /function\s+showCanonicalHome\s*\(/, 'Home V2 must expose one canonical Home entrypoint');
assert.match(homeRuntime, /rootRef|root\._shopSlug/, 'Home authority keeps explicit shop-context handling');

assert.match(storesRouting, /showCanonicalHome/, 'Stores/Storefront routing must return through canonical Home V2');
assert.doesNotMatch(storesRouting, /home:\s*\['goHome',\s*'openHomePage',\s*'homePage'\]/, 'Storefront must not prefer legacy Home entrypoints');

// Legacy marketplace presentation code is retired, while shop-scoped catalog data
// remains valid for the separate Storefront V2.
assert.doesNotMatch(marketplace, /function\s+renderHomePicks\s*\(/, 'legacy Home product renderer must be deleted');
assert.doesNotMatch(marketplace, /function\s+renderShopStats\s*\(/, 'legacy embedded shop header renderer must be deleted');
assert.doesNotMatch(marketplace, /document\.getElementById\(['"]heroSlider['"]\)/, 'legacy hero runtime must be deleted');
assert.match(marketplace, /function\s+dispatchCatalogLoaded\s*\(/, 'catalog lifecycle dispatch must have one reusable owner');
assert.match(marketplace, /catch \(catalogError\)[\s\S]*?dispatchCatalogLoaded\(\[\],\s*catalogError\)[\s\S]*?if \(options\.throwOnError\)/, 'catalog errors notify Home before either fail-open return or rethrow');
assert.match(marketplace, /if \(!data\.length\)\s*\{[\s\S]*?dispatchCatalogLoaded\(\[\]\)[\s\S]*?return \[\]/, 'valid empty catalogs notify Home instead of leaving its root blank');
assert.match(marketplace, /window\._currentShop\s*=\s*catalogPayload\.shop\s*\|\|\s*null/, 'Storefront data authority remains available');

console.log('UI18E legacy Home retirement contract: PASS');
