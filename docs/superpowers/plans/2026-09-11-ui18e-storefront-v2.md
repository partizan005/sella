# UI18E Storefront V2 Implementation Plan

> Design authority: `docs/superpowers/specs/2026-09-11-ui18e-storefront-v2.md`
> Branch: `ui/ui18e-storefront-v2`
> Base: UI18C UAT-green `44ffb7b7c3b380a6f2dd3f9b04a7e79b46c9c451`

## Constraints

- Frontend-only Stage unless a verified blocker proves otherwise.
- No SQL/DDL.
- No new browser-side Supabase reads.
- Preserve UI18C Stores Index routing and the no-Home-flash fix.
- Do not redesign Home, Catalog or PDP.
- Use TDD: write the failing contract first, then the smallest implementation.
- Existing backend actions remain authoritative for subscription, favorites and reviews.

## Task 1 — Pure storefront model (RED -> GREEN)

**Create:**
- `tests/unit/ui18e-storefront-v2.test.js`
- `webapp/js/dz-storefront-v2.js`

Start with CommonJS-compatible pure helpers before DOM work.

Required model contracts:

- `deriveStoreCategories(products)`
  - canonical order from Catalog V2
  - only categories that contain eligible shop products
  - `Все` is UI state, not a fake product category
- `calculateDiscountPercent(product)`
  - requires numeric `price > 0` and `previous_price > price`
  - clamp/round safely
- `deriveDiscountPromo(products)`
  - requires >= 2 discounted products
  - max discount >= 15%
  - returns no promo otherwise
- `filterStoreProducts(products, state, plpApi)`
  - shop-scoped input only
  - category `all` supports query/basic generic filtering + sorting
  - category-specific path delegates compatible filter/sort semantics to `DZ_PLP_FILTERS`
- `buildStorefrontModel(shop, products, state)`
  - truthful rating/review display
  - optional seller fields do not create empty UI rows
  - product count reflects current visible result set

Run:

```bash
node --test tests/unit/ui18e-storefront-v2.test.js
```

Expected RED before implementation, then GREEN.

## Task 2 — Dedicated storefront shell and frozen visual hierarchy

**Modify:**
- `webapp/js/dz-storefront-v2.js`

**Create:**
- `webapp/css/dz-storefront-v2.css`
- `tests/unit/ui18e-storefront-v2-render.test.js`

The module dynamically creates `#storefrontPage` adjacent to the buyer page stack/bottom navigation, so `webapp/index.html` does not gain duplicated storefront markup.

Render order:

1. compact identity/header
2. category chips
3. search + filter
4. result count + sort
5. two-column products
6. optional discount promo after product 4–6
7. remaining products
8. secondary trust/info zone

Use DZ Home tokens/classes as visual reference, but namespace storefront-specific layout under `.dz-storefront-v2-*`.

Do not render Home hero/trust/promo/recommendation blocks.

Card renderer uses `DZ_HOME_V2.getProductCardModel(product)` where possible and omits store name in storefront context.

Test:

```bash
node --test tests/unit/ui18e-storefront-v2-render.test.js
```

Cover:

- compact header
- no large Share CTA
- no `На DZ с`
- no duplicate shop-name line in product cards
- promo insertion threshold/position
- missing logo/description/reviews/delivery/returns
- empty products and no-results state

## Task 3 — Minimal page-stack integration

**Modify:**
- `webapp/js/marketplace-app.js`
- `tests/unit/ui18e-storefront-page-contract.test.js`

Make the smallest explicit legacy bridge:

- add `storefrontPage` to `updatePage()` page IDs
- ensure Telegram BackButton can be shown for `storefrontPage`, without replacing origin-aware UI18C handlers

Do not move storefront rendering/business logic into `marketplace-app.js`.

Test the source contract so future cleanup cannot silently remove the page integration.

Run:

```bash
node --test tests/unit/ui18e-storefront-page-contract.test.js
```

## Task 4 — Integrate UI18C Stores routing with Storefront V2

**Modify:**
- `webapp/js/dz-stores-routing.js`
- `tests/unit/ui18c-stores-routing.test.js`
- `tests/unit/ui18e-storefront-routing.test.js`

After the existing shop-scoped `loadCatalog()` succeeds:

- call Storefront V2 with the already-loaded `window._currentShop` and `window._catalog`
- do not route to `homePage`
- retain `storefrontOrigin` (`stores` or `home`)
- retain the current atomic Back fix

Frozen navigation:

- `Stores -> Storefront -> Back -> Stores -> Back -> Home`
- `Home -> Storefront -> Back -> Home`
- no intermediate Home frame on the Stores-origin path

Run:

```bash
node --test tests/unit/ui18c-stores-routing.test.js tests/unit/ui18e-storefront-routing.test.js
```

## Task 5 — Deep-link and legacy store entry compatibility

**Modify only if required by failing tests:**
- `webapp/js/marketplace-app.js`
- `webapp/js/dz-storefront-v2.js`

**Create/extend:**
- `tests/unit/ui18e-storefront-entrypoints.test.js`

Ensure the existing `?shop=<slug>` / Telegram `shop_<slug>` path and any existing PDP seller-store action land on Storefront V2 after the same safe `/public-catalog?shop=...` load.

No second catalog request should be introduced solely for rendering.

Run:

```bash
node --test tests/unit/ui18e-storefront-entrypoints.test.js
```

## Task 6 — Search, category, filter and sort interactions

**Modify:**
- `webapp/js/dz-storefront-v2.js`
- `webapp/css/dz-storefront-v2.css`
- `tests/unit/ui18e-storefront-v2.test.js`
- `tests/unit/ui18e-storefront-v2-render.test.js`

Reuse `window.DZ_PLP_FILTERS` as the filter authority. Storefront owns only the shop-scoped adapter/state.

Required behavior:

- category chip changes stay inside shop
- query searches only shop products
- filter action uses existing mobile PLP sheet conventions
- sort options include newest / price ascending / price descending / discount where meaningful
- clear/reset updates count and grid without reloading broad marketplace catalog
- active filter count is visible when non-zero

Do not fork PLP facet definitions.

## Task 7 — Subscribe, favorite, share and trust actions

**Modify:**
- `webapp/js/dz-storefront-v2.js`
- tests above

Reuse existing global/backend-authoritative actions:

- subscription status/set
- favorite toggle
- shop share
- review open/action if currently supported

Rules:

- subscribe is secondary, compact
- share lives in overflow/secondary action
- delivery/returns/about rows appear only with content
- no fake verified/popular badges

Do not implement any mutation using seller authority from frontend.

## Task 8 — PDP return-state preservation

**Modify:**
- `webapp/js/dz-storefront-v2.js`
- minimal existing navigation hook only if required

**Create:**
- `tests/unit/ui18e-storefront-pdp-return.test.js`

Before opening a product from storefront capture:

- category
- query
- filters
- sort
- scrollY
- shop slug/id

When Back returns from that PDP, restore Storefront V2 and scroll after render without flashing Home/Catalog.

Run:

```bash
node --test tests/unit/ui18e-storefront-pdp-return.test.js
```

## Task 9 — Composition loader and asset contract

**Modify:**
- `webapp/js/frontend-composition.js`

**Create:**
- `tests/unit/ui18e-storefront-composition.test.js`

Add versioned assets:

- `/css/dz-storefront-v2.css?v=UI18E.0`
- `/js/dz-storefront-v2.js?v=UI18E.0`

Make load order explicit: Home V2 + PLP filter architecture must be available before Storefront V2 initialization uses their APIs; Stores routing must see the Storefront V2 API before opening a store.

Run:

```bash
node --test tests/unit/ui18e-storefront-composition.test.js
```

## Task 10 — Automated regression verification

Run all directly impacted contracts:

```bash
node --test \
  tests/unit/ui16c-plp-filter-architecture-v2.test.js \
  tests/unit/ui17-home-v2-contract.test.js \
  tests/unit/ui18b-catalog-hub-v2.test.js \
  tests/unit/ui18b-catalog-hub-v2-render.test.js \
  tests/unit/ui18c-stores-index.test.js \
  tests/unit/ui18c-stores-index-render.test.js \
  tests/unit/ui18c-stores-routing.test.js \
  tests/unit/ui18e-storefront-v2.test.js \
  tests/unit/ui18e-storefront-v2-render.test.js \
  tests/unit/ui18e-storefront-page-contract.test.js \
  tests/unit/ui18e-storefront-routing.test.js \
  tests/unit/ui18e-storefront-entrypoints.test.js \
  tests/unit/ui18e-storefront-pdp-return.test.js \
  tests/unit/ui18e-storefront-composition.test.js
```

Add Playwright coverage:

**Create:** `tests/e2e/ui18e-storefront-v2.spec.js`

Cover at minimum:

- Storefront is isolated from Home content
- category/search/sort flow
- open PDP and return with state
- Stores-origin Back path has no Home flash
- bottom navigation exits cleanly
- basic light/dark token integrity where test harness supports it

Run:

```bash
npx playwright test tests/e2e/ui18e-storefront-v2.spec.js --project=chromium-mobile
npx playwright test tests/e2e/ui18e-storefront-v2.spec.js --project=webkit-iphone
```

If GitHub Actions fails before allocating a runner (`steps: []`, `runner_id: 0`), record it as infrastructure/quota evidence, not a code failure. Do not waive local/preview/UAT verification.

## Task 11 — Diff/regression gate and Preview UAT

Before push/merge decision:

1. Compare branch against base `44ffb7b7...`.
2. Confirm no backend/SQL/Supabase files changed.
3. Confirm only intended frontend/tests/docs changed.
4. Confirm Home/Catalog/PDP screenshots/behavior remain unchanged outside intentional storefront entry/return hooks.
5. Wait for Vercel Preview `READY`.
6. iPhone Telegram WebView UAT in both light and dark.

Mandatory iPhone flow:

`Home -> Лучшие магазины -> Storefront -> category/filter -> PDP -> Back -> same Storefront state -> Back`

and

`Home -> Все магазины -> Storefront -> Back -> Все магазины -> Back -> Home`

Check:

- no Home flash
- no duplicate Home below store
- bottom nav works
- products visible high in the page
- subscribe/favorite/share work
- empty optional trust fields do not leave gaps

## Commit sequence

Prefer bounded commits:

1. `test(ui18e): define storefront v2 model contract`
2. `feat(ui18e): add product-first storefront surface`
3. `feat(ui18e): integrate storefront routing and buyer actions`
4. `test(ui18e): cover storefront navigation and regressions`
5. final polish only if iPhone UAT finds a proven issue

Do not merge/push a Stage report until VERIFY + REGRESSION CHECK + iPhone UAT are complete.
