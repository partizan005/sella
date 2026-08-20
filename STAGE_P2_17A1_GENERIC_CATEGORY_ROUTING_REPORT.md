# Stage P2.17A.1 — Generic Category Routing

## Status

Candidate-only. Production remains frozen on the bank-reviewed P2.5A baseline while the Platega review is active.

## Audit

P2.17A made category presentation metadata server-owned but deliberately kept category-code authority frozen to five values because buyer routing and the seller product editor were still static.

Read-only audit confirmed that buyer navigation duplicated five category pages and routed through a five-entry `pageMap`. P2.12B scoped search and P2.16B catalog presentation depend on those established page signals. The seller editor still exposes the same five category options and static subcategory definitions.

## Design

P2.17A.1 advances only the buyer routing layer:

- one reusable runtime category shell;
- one logical `categoryPage` / `categoryGrid` contract;
- schema-compatible safe category code grammar;
- existing five page IDs survive only as an active compatibility signal for the unchanged P2.12B scoped-search layer;
- the other four duplicated category pages are removed from the live DOM at boot;
- P2.16B keeps visual ownership;
- marketplace-app keeps catalog/filter/product business ownership;
- P2.17A keeps taxonomy authority frozen-five.

No new category creation is exposed in this Stage. P2.17A.2 must make the seller product editor and discovery taxonomy-aware before Control Plane can safely expose `Новая категория`.

## Implementation

Added `webapp/js/dz-generic-category-routing.js` (`P2.17A.1`). It:

- validates category codes with `^[a-z0-9][a-z0-9_-]{1,39}$`;
- reuses the existing clothes category page as the single reviewed DOM shell;
- removes the four duplicate runtime category pages;
- synchronizes title, summary, image and search label from P2.17A taxonomy metadata/fallback;
- replaces category navigation with one generic logical route;
- reuses trusted `loadCatalog`, `applyCategoryFilters`, `renderProductsGrid` and product-detail runtime;
- preserves per-category product arrays for existing product-card actions;
- preserves product-return scroll state through logical `categoryPage`;
- keeps current legacy page IDs only while the frozen-five authority is active so P2.12B can remain untouched;
- adds no API, database, privileged identity, polling or observer authority.

Frontend composition loads generic routing before P2.16B merchandising and P2.12B search/filter wrappers.

The inherited P2.17A regression was advanced from requiring five static buyer routes to requiring generic routing while still enforcing `new_code_creation = false`.

## Exact candidate scope

Expected scope: 6 files.

1. `.github/workflows/stage-p2-17a1-generic-category-routing.yml`
2. `STAGE_P2_17A1_GENERIC_CATEGORY_ROUTING_REPORT.md`
3. `scripts/stage_p2_17a1_generic_category_routing_regression_check.py`
4. `scripts/stage_p2_17a_control_plane_categories_regression_check.py`
5. `webapp/js/dz-generic-category-routing.js`
6. `webapp/js/frontend-composition.js`

No HTML, CSS, backend, bot, SQL, Supabase schema/RLS/storage, order, payment or Platega change is part of P2.17A.1.

## Security / regression boundaries

- No browser Supabase.
- No service-role or secret credentials.
- No seller/admin authority from frontend.
- No new API request path.
- No new category mutation authority.
- No SQL/DDL.
- Existing P2.12B scoped-search/filter code remains unchanged.
- Existing P2.16B catalog visual ownership remains unchanged.
- Existing P2.17A Control Plane code field remains read-only.
- Seller editor remains frozen-five pending P2.17A.2.

## Verification plan

1. JavaScript/Python syntax.
2. P2.17A.1 exact-scope regression.
3. P2.17A inherited frozen-authority regression.
4. P2.16D → P2.5A inherited candidate chain.
5. Exact-head Vercel Preview must be READY with `target=null`.
6. Runtime smoke: generic routing asset is present and composed before merchandising/search wrappers.
7. No production promotion and no live Supabase mutation.

## Remaining

P2.17A.2 — seller product editor + discovery taxonomy integration, followed by safe Control Plane new-category creation.
