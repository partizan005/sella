# DZ UI18B — Catalog Hub V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the duplicated buyer Catalog Hub with DZ Hybrid C category cards backed only by real catalog/subcategory data, and simplify Home audience selection to `Мужчинам / Женщинам / Все` while preserving unisex product matching.

**Architecture:** Add a dedicated `dz-catalog-hub-v2.js` pure model + DOM renderer and a dedicated CSS owner. Load both through `frontend-composition.js`, let the runtime render from the already-normalized `window._catalog`, and reuse existing `openCategory()` / `navigateToCategory(category, { subcategory })` contracts. Keep Home V2 as the owner of audience semantics but change its visible audience set and preference normalization in-place. Do not change backend, Supabase schema/RLS, seller workspace, Control Plane, Orders, checkout, or frozen UI16 geometry.

**Tech Stack:** Vanilla JavaScript, CSS, Node.js `assert` unit contracts, existing Playwright buyer projects, Telegram WebView runtime.

**Spec:** `docs/superpowers/specs/2026-09-09-ui18b-catalog-hub-v2-design.md`

## Global Constraints

- Work on branch `ui/ui17-home-v2`; never implement on `main`.
- Source of truth for buyer products remains `/public-catalog` → normalized `window._catalog`.
- No direct browser Supabase query for taxonomy.
- No SQL/DDL, RLS, auth, payment, seller/admin, Control Plane or production changes.
- Catalog visible category order is `clothes`, `shoes`, `beauty`, `accessories`, `perfume`.
- Buyer labels are `Одежда`, `Обувь`, `Косметика`, `Аксессуары`, `Парфюмерия`.
- Empty top-level categories are hidden.
- Only real non-empty `product.subcategory` values become chips; trim + deduplicate; maximum four direct chips.
- `Ещё N` opens the full top-level PLP and never creates a second accordion.
- Home visible audience values are exactly `men`, `women`, `all`; saved `unisex` migrates to `all`.
- `men` and `women` matching still include products whose metadata audience is `unisex`.
- Perfume audience/facet migration remains UI18D and is not refactored here.
- Trust strip geometry stays `46×40`, radius `16px`.
- UI18A surfaces stay light `#F4F6F8 / #FFFFFF / #EEF1F4`, dark `#11161C / #1B222A / #242C35` through existing `--nv-*` tokens.
- Do not freeze before iPhone Telegram WebView UAT.

---

### Task 1: Add RED contracts for Catalog Hub V2

**Files:**
- Create: `tests/unit/ui18b-catalog-hub-v2.test.js`
- Create later in GREEN: `webapp/js/dz-catalog-hub-v2.js`

**Interfaces:**
- Consumes: raw normalized product array with `category`, `subcategory`, optional `extra_fields`, `stock`, `stock_status`, `variants`.
- Produces from future runtime: `deriveCatalogModel(products)`, `formatProductCount(count)`, `CATEGORY_META`, `renderCatalog(root, products)`, `openCatalogSubcategory(root, category, subcategory)`.

- [ ] **Step 1: Write the failing test**

Create `tests/unit/ui18b-catalog-hub-v2.test.js` with:

```js
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const runtimePath = path.join(ROOT, 'webapp', 'js', 'dz-catalog-hub-v2.js');
const stylePath = path.join(ROOT, 'webapp', 'css', 'dz-catalog-hub-v2.css');
const compositionPath = path.join(ROOT, 'webapp', 'js', 'frontend-composition.js');
const homePath = path.join(ROOT, 'webapp', 'js', 'dz-home-v2.js');
const trustStylePath = path.join(ROOT, 'webapp', 'css', 'dz-home-v2-interactions.css');

assert.equal(fs.existsSync(runtimePath), true, 'UI18B must have a dedicated Catalog Hub V2 runtime');
const catalog = require(runtimePath);

assert.deepEqual(
    catalog.CATEGORY_ORDER,
    ['clothes', 'shoes', 'beauty', 'accessories', 'perfume']
);
assert.equal(catalog.CATEGORY_META.beauty.label, 'Косметика');
assert.match(catalog.CATEGORY_META.accessories.image, /ChatGPT%20acces\.png\?v=2$/);
assert.match(catalog.CATEGORY_META.perfume.image, /ChatGPT%20parfem\.png\?v=2$/);

const sample = [
    { id: 1, category: 'clothes', subcategory: ' Брюки ', stock: 1 },
    { id: 2, category: 'clothes', subcategory: 'Брюки', stock: 2 },
    { id: 3, category: 'clothes', subcategory: 'Пальто', stock: 1 },
    { id: 4, category: 'clothes', subcategory: 'Рубашки', stock: 1 },
    { id: 5, category: 'clothes', subcategory: 'Куртки', stock: 1 },
    { id: 6, category: 'clothes', subcategory: 'Джинсы', stock: 1 },
    { id: 7, category: 'shoes', subcategory: '', stock: 1 },
    { id: 8, category: 'perfume', subcategory: 'Женский', stock: 1 },
    { id: 9, category: 'beauty', subcategory: 'Уход', stock: 0 },
    { id: 10, category: 'accessories', subcategory: '', stock: 0, stock_status: 'out_of_stock' }
];

const model = catalog.deriveCatalogModel(sample);
assert.deepEqual(model.map(item => item.key), ['clothes', 'shoes', 'perfume']);

const clothes = model.find(item => item.key === 'clothes');
assert.equal(clothes.count, 6);
assert.deepEqual(clothes.subcategories, ['Брюки', 'Пальто', 'Рубашки', 'Куртки']);
assert.equal(clothes.moreCount, 1);

const shoes = model.find(item => item.key === 'shoes');
assert.equal(shoes.count, 1);
assert.deepEqual(shoes.subcategories, []);
assert.equal(shoes.moreCount, 0);

assert.equal(model.some(item => item.key === 'beauty'), false, 'zero-stock category must be hidden');
assert.equal(model.some(item => item.key === 'accessories'), false, 'out-of-stock category must be hidden');
assert.equal(clothes.subcategories.includes('Худи'), false, 'renderer must never invent a subcategory');

let navigation = null;
catalog.openCatalogSubcategory({
    navigateToCategory(category, options) {
        navigation = { category, options };
    }
}, 'shoes', 'Кроссовки');
assert.deepEqual(navigation, { category: 'shoes', options: { subcategory: 'Кроссовки' } });

assert.equal(fs.existsSync(stylePath), true, 'UI18B must have a dedicated Catalog CSS owner');
const style = fs.readFileSync(stylePath, 'utf8');
assert.match(style, /\.dz-catalog-v2-list\s*\{[^}]*display:\s*grid;/s);
assert.match(style, /\.dz-catalog-v2-card\s*\{[^}]*min-height:\s*128px;/s);
assert.match(style, /\.dz-catalog-v2-media\s*\{[^}]*width:\s*88px;[^}]*height:\s*88px;/s);
assert.match(style, /\.dz-catalog-v2-chip\s*\{[^}]*min-height:\s*30px;/s);
assert.doesNotMatch(style, /linear-gradient/i, 'Catalog must not introduce editorial gradients');

const composition = fs.readFileSync(compositionPath, 'utf8');
assert.match(composition, /DZ_CATALOG_HUB_V2_BUILD\s*=\s*'UI18B\.0'/);
assert.match(composition, /dz-catalog-hub-v2\.css/);
assert.match(composition, /dz-catalog-hub-v2\.js/);

const home = require(homePath);
assert.deepEqual(home.AUDIENCES, ['men', 'women', 'all']);
assert.equal(home.normalizeAudience('unisex'), 'all');
assert.equal(home.matchesAudience({ category: 'clothes', extra_fields: { audience: 'unisex' } }, 'men'), true);
assert.equal(home.matchesAudience({ category: 'clothes', extra_fields: { audience: 'unisex' } }, 'women'), true);

const trustStyle = fs.readFileSync(trustStylePath, 'utf8');
assert.match(
    trustStyle,
    /\.dz-home-trust \.dz-home-trust-item \.dz-home-trust-icon\s*\{[^}]*width:\s*46px;[^}]*height:\s*40px;[^}]*border-radius:\s*16px;/s
);

console.log('UI18B Catalog Hub V2 contract: PASS');
```

- [ ] **Step 2: Run the RED contract**

Run:

```bash
node tests/unit/ui18b-catalog-hub-v2.test.js
```

Expected: FAIL because `webapp/js/dz-catalog-hub-v2.js` does not exist yet.

- [ ] **Step 3: Commit only the RED contract**

```bash
git add tests/unit/ui18b-catalog-hub-v2.test.js
git commit -m "test(ui18b): define catalog hub v2 contract"
```

---

### Task 2: Implement the pure Catalog model and dedicated renderer

**Files:**
- Create: `webapp/js/dz-catalog-hub-v2.js`
- Create: `webapp/css/dz-catalog-hub-v2.css`
- Test: `tests/unit/ui18b-catalog-hub-v2.test.js`

**Interfaces:**
- Consumes: `window._catalog`, existing `openCategory`, `navigateToCategory`, `renderLucide`.
- Produces: global `window.DZ_CATALOG_HUB_V2`, CommonJS export for unit testing, `render(products)` and `install()`.

- [ ] **Step 1: Implement the minimal pure model**

`dz-catalog-hub-v2.js` must define:

```js
const CATEGORY_ORDER = Object.freeze(['clothes', 'shoes', 'beauty', 'accessories', 'perfume']);
const CATEGORY_META = Object.freeze({
    clothes: Object.freeze({ label: 'Одежда', image: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20clothes.png?v=2' }),
    shoes: Object.freeze({ label: 'Обувь', image: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20shoes.png?v=2' }),
    beauty: Object.freeze({ label: 'Косметика', image: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20beauti.png?v=2' }),
    accessories: Object.freeze({ label: 'Аксессуары', image: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20acces.png?v=2' }),
    perfume: Object.freeze({ label: 'Парфюмерия', image: 'https://afuqlhopqxuxiyrmckwo.supabase.co/storage/v1/object/public/products/categories/ChatGPT%20parfem.png?v=2' })
});
```

Eligibility must follow the already-normalized buyer catalog: reject unpublished rows, reject explicit out-of-stock states, and when variants exist require at least one positive variant stock. Derive real non-empty subcategories in first-seen order, deduplicate after trim, expose first four and `moreCount = allUnique.length - visible.length`.

- [ ] **Step 2: Implement DOM rendering**

Render into the existing `#catalogHubPage` shell without innerHTML from product data. Keep its header and search entry, replace the legacy category/quick-choice sections with one `section.dz-catalog-v2-section` containing `div.dz-catalog-v2-list`.

Each category card must contain:

```text
button.dz-catalog-v2-card
  span.dz-catalog-v2-media > img
  span.dz-catalog-v2-copy
    span.dz-catalog-v2-heading
      strong
      small
    span.dz-catalog-v2-chips
      button.dz-catalog-v2-chip (up to 4)
      button.dz-catalog-v2-more (`Ещё N`, only when needed)
  span.dz-catalog-v2-chevron
```

The card opens `openCategory(category.key)`. Each direct chip stops propagation and calls `navigateToCategory(category.key, { subcategory })`. `Ещё N` stops propagation and opens the full top-level category.

- [ ] **Step 3: Implement CSS using UI18A tokens**

Required core rules:

```css
body.nevo-native-app .nv-catalog-hub {
    padding: 10px 16px 88px;
    background: var(--nv-bg);
}
body.nevo-native-app .dz-catalog-v2-list {
    display: grid;
    gap: 12px;
}
body.nevo-native-app .dz-catalog-v2-card {
    width: 100%;
    min-height: 128px;
    display: grid;
    grid-template-columns: 88px minmax(0, 1fr) 24px;
    gap: 14px;
    align-items: center;
    padding: 14px;
    border: 1px solid var(--nv-border);
    border-radius: 22px;
    color: var(--nv-text);
    background: var(--nv-surface);
    box-shadow: var(--nv-shadow-card);
    text-align: left;
}
body.nevo-native-app .dz-catalog-v2-media {
    width: 88px;
    height: 88px;
    overflow: hidden;
    border-radius: 18px;
    background: var(--nv-surface-strong);
}
body.nevo-native-app .dz-catalog-v2-chip,
body.nevo-native-app .dz-catalog-v2-more {
    min-height: 30px;
    padding: 0 11px;
    border: 0;
    border-radius: 999px;
    color: var(--nv-text);
    background: var(--nv-surface-strong);
    font: inherit;
    font-size: 12px;
    font-weight: 650;
}
```

Chips wrap; no horizontal scrolling; no gradients.

- [ ] **Step 4: Run the focused contract**

```bash
node tests/unit/ui18b-catalog-hub-v2.test.js
```

Expected at this point: tests for model/CSS pass; composition/Home assertions still fail until Tasks 3–4.

- [ ] **Step 5: Commit the Catalog owner**

```bash
git add webapp/js/dz-catalog-hub-v2.js webapp/css/dz-catalog-hub-v2.css
git commit -m "feat(ui18b): add catalog hub v2 owner"
```

---

### Task 3: Compose Catalog V2 without growing marketplace business logic

**Files:**
- Modify: `webapp/js/frontend-composition.js`
- Test: `tests/unit/ui18b-catalog-hub-v2.test.js`

**Interfaces:**
- Consumes: `addStyle`, `addScript`, existing marketplace-only composition flow.
- Produces: loads Catalog V2 CSS + runtime with build `UI18B.0` before buyer interaction.

- [ ] **Step 1: Add the Catalog build token**

Add next to the Home build constant:

```js
const DZ_CATALOG_HUB_V2_BUILD = 'UI18B.0';
```

- [ ] **Step 2: Add `loadDzCatalogHubV2()`**

```js
function loadDzCatalogHubV2() {
    if (!isMarketplace) return;
    addStyle(
        'link[data-dz-catalog-hub-v2]',
        './css/dz-catalog-hub-v2.css?v=' + encodeURIComponent(DZ_CATALOG_HUB_V2_BUILD),
        'dzCatalogHubV2',
        DZ_CATALOG_HUB_V2_BUILD
    );
    addScript(
        'script[data-dz-catalog-hub-v2]',
        './js/dz-catalog-hub-v2.js?v=' + encodeURIComponent(DZ_CATALOG_HUB_V2_BUILD),
        'dzCatalogHubV2',
        DZ_CATALOG_HUB_V2_BUILD,
        { async: false }
    );
}
```

Call it immediately after `loadDzHomeV2();` and before `loadDzBuyerProduct();`.

The Catalog runtime `install()` must be resilient to being loaded before `marketplace-app.js`: on `DOMContentLoaded`, wrap the already-declared global `renderCategoryCounts` and `openCatalog` once; call `render(window._catalog || [])` after their original behavior. Also render immediately if catalog data already exists. No recurring interval is allowed.

- [ ] **Step 3: Run the focused contract**

```bash
node tests/unit/ui18b-catalog-hub-v2.test.js
```

Expected: composition assertions pass; Home audience assertions remain RED.

- [ ] **Step 4: Commit composition**

```bash
git add webapp/js/frontend-composition.js
git commit -m "feat(ui18b): compose catalog hub v2"
```

---

### Task 4: Simplify Home audience while preserving unisex matching

**Files:**
- Modify: `webapp/js/dz-home-v2.js`
- Modify: `tests/unit/ui17-home-v2-contract.test.js`
- Test: `tests/unit/ui18b-catalog-hub-v2.test.js`

**Interfaces:**
- Consumes: existing Home product audience metadata and persisted `dz_home_audience`.
- Produces: visible `AUDIENCES = ['men', 'women', 'all']`; normalization maps `unisex` and unknown legacy values to `all`; men/women product matching still treats metadata `unisex` as eligible.

- [ ] **Step 1: Update the existing Home contract first**

Change the old UI17 assertions so they express the approved UI18B behavior:

```js
assert.deepEqual(home.AUDIENCES, ['men', 'women', 'all'], 'Home buyer rail exposes only the approved three audience segments');
assert.deepEqual(home.AUDIENCE_LABELS, {
    men: 'Мужчинам', women: 'Женщинам', all: 'Все'
});
assert.equal(home.normalizeAudience('unisex'), 'all', 'legacy visible unisex preference migrates to All');
assert.equal(home.matchesAudience(unisex, 'men'), true, 'unisex products remain eligible for men');
assert.equal(home.matchesAudience(unisex, 'women'), true, 'unisex products remain eligible for women');
```

Remove assertions that require a visible/selectable `unisex` tab.

- [ ] **Step 2: Run Home contract and confirm RED**

```bash
node tests/unit/ui17-home-v2-contract.test.js
```

Expected: FAIL because runtime still exports four audiences / normalizes `unisex` to itself.

- [ ] **Step 3: Implement the minimum Home changes**

Change:

```js
const BUILD = 'UI18B.0';
const AUDIENCES = Object.freeze(['men', 'women', 'all']);
const AUDIENCE_LABELS = Object.freeze({
    men: 'Мужчинам', women: 'Женщинам', all: 'Все'
});
```

Keep a separate metadata whitelist for product interpretation:

```js
const PRODUCT_AUDIENCES = Object.freeze(['men', 'women', 'unisex', 'kids']);
```

`normalizeAudience(value)` must return only visible audience states:

```js
function normalizeAudience(value) {
    const key = String(value || '').trim().toLowerCase();
    return AUDIENCES.includes(key) ? key : 'all';
}
```

`getProductAudience()` must continue recognizing metadata `unisex` through `PRODUCT_AUDIENCES`.

`matchesAudience()` removes the direct selected-unisex branch but keeps:

```js
if (active === 'men') return value === 'men' || value === 'unisex';
if (active === 'women') return value === 'women' || value === 'unisex';
```

`readAudiencePreference()` must persist the migration:

```js
function readAudiencePreference() {
    try {
        const raw = root.localStorage.getItem(AUDIENCE_STORAGE_KEY);
        const normalized = normalizeAudience(raw);
        if (raw !== normalized) root.localStorage.setItem(AUDIENCE_STORAGE_KEY, normalized);
        return normalized;
    } catch (_) {
        return 'all';
    }
}
```

Remove the unused standalone `unisex` fallback copy from `heroFallbackForAudience` and keep `men`, `women`, `all` only.

- [ ] **Step 4: Run focused Home + UI18B contracts**

```bash
node tests/unit/ui17-home-v2-contract.test.js
node tests/unit/ui18b-catalog-hub-v2.test.js
```

Expected: PASS.

- [ ] **Step 5: Commit Home audience migration**

```bash
git add webapp/js/dz-home-v2.js tests/unit/ui17-home-v2-contract.test.js
git commit -m "feat(ui18b): simplify home audience rail"
```

---

### Task 5: Regression verification and preview gate

**Files:**
- No new production files unless a verified regression requires a fix.
- Existing regression tests only.

**Interfaces:**
- Consumes: completed UI18B branch.
- Produces: fresh evidence for freeze/UAT; no production deploy.

- [ ] **Step 1: Run required unit regressions**

```bash
node tests/unit/ui18b-catalog-hub-v2.test.js
node tests/unit/ui17-home-v2-contract.test.js
node tests/unit/ui17-home-merchandising.test.js
node tests/unit/ui17-home-trust-geometry.test.js
node tests/unit/ui17-home-trust-glyph-accents.test.js
node tests/unit/ui16c-plp-filter-architecture-v2.test.js
node tests/unit/ui16c-plp-sheet-stability.test.js
node tests/unit/ui16d-native-sheet-swipe.test.js
node tests/unit/ui18a-buyer-surface-unification.test.js
```

Expected: all PASS.

- [ ] **Step 2: Run buyer browser smoke when local Playwright is available**

```bash
npm run e2e:chromium
npm run e2e:webkit
```

If a browser dependency/environment prevents execution, record that as unavailable evidence rather than reporting green.

- [ ] **Step 3: Inspect the complete branch diff**

Verify only the agreed files changed and no backend/Supabase/seller/Admin/Orders/checkout files entered the diff.

- [ ] **Step 4: Verify Vercel preview**

Required before UAT:
- state `READY`
- Git SHA exactly equals current branch HEAD
- target is non-production / `null`
- production remains untouched

- [ ] **Step 5: iPhone Telegram WebView UAT**

Check:
- Light + Dark Catalog
- no horizontal overflow
- only non-empty categories
- sparse category with no subcategory still visible
- direct chip → correct filtered PLP
- category card → full PLP
- back navigation returns to Catalog
- Home shows `Мужчинам / Женщинам / Все`
- legacy saved `unisex` does not leave an invisible selection
- trust strip is visually unchanged

- [ ] **Step 6: Stage report**

Report exactly:
- what changed
- what was verified
- risks closed
- what remains
- next Stage (`UI18C — Stores Index + routing` unless UAT finds a regression)
