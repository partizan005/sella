# UI18C — Stores Index + Routing + Control Plane

Date: 2026-09-10  
Branch: `ui/ui17-home-v2`  
Design base HEAD: `218bb639ed100d780fa59561726efeb659d06ec4`

## 1. Goal

Replace the legacy external `openAllShops()` redirect with a first-class DZ buyer Stores Index and connect store merchandising to the existing trusted Control Plane.

The buyer flow becomes:

`Home → Лучшие магазины → Все › → Магазины → Storefront`

Back behavior becomes:

- `Stores Index → Back → Home`
- `Stores Index → Storefront → Back → Stores Index`
- direct/deep-linked storefront does not fabricate a Stores Index origin.

UI18C does not redesign the storefront itself. Storefront V2 remains UI18E.

## 2. Current-state audit

### Buyer frontend

- `openAllShops()` still redirects to the legacy external `https://sella-chi.vercel.app`.
- Home V2 already derives store cards from the normalized `/public-catalog` payload.
- Existing shop mode is slug-based through `window._shopSlug` and `/public-catalog?shop=<slug>`.
- Loading a shop replaces the global catalog with that shop-scoped catalog, so returning to Stores Index must reload the broad catalog instead of restoring stale global arrays manually.

### Trusted backend

The existing `/public-catalog` safe read already:

- reads products server-side;
- filters unpublished products;
- resolves only `active=true`, `status=active` sellers;
- serializes a bounded public seller payload;
- attaches seller metadata to products.

No buyer browser-side privileged Supabase read is needed for Stores Index.

### Live Supabase

At audit time there are five active sellers, four with published products and one with zero published products. Buyer Stores Index therefore needs to derive only non-empty buyer-visible stores from the current public catalog.

Existing Control Plane tables (`home_banners`, `control_media_assets`) have RLS enabled and no browser policies. Trusted server code owns their reads/mutations. Store merchandising must follow the same security posture.

## 3. Chosen architecture

### Option A — chosen

Use the existing `/public-catalog` as the buyer data transport and enrich each public seller payload with safe merchandising metadata from a separate Control Plane table.

Pros:
- no second buyer fetch;
- no duplicate seller/catalog eligibility logic;
- Stores Index and Home "Лучшие магазины" use one buyer authority;
- no direct browser Supabase access;
- merchandising changes apply without frontend deploy once Control Plane support is deployed.

### Option B — deferred

Add `/public/stores` with server pagination. This becomes appropriate when DZ has enough stores that catalog-derived store discovery is no longer efficient.

### Option C — rejected

Read `sellers` / merchandising directly from Supabase in the browser. This violates DZ server-first authority and creates a second security/data path.

## 4. Store merchandising data model

Create a dedicated `public.store_merchandising` table. Do not mix promotional placement with seller business state in `public.sellers`.

Proposed columns:

- `seller_id bigint primary key references public.sellers(id) on delete cascade`
- `is_visible boolean not null default true`
- `is_featured boolean not null default false`
- `position integer not null default 1000`
- `version integer not null default 1`
- `created_by_telegram_id text not null`
- `updated_by_telegram_id text not null`
- `created_at timestamptz not null default now()`
- `updated_at timestamptz not null default now()`

Constraints:

- `position between 0 and 1000000`
- `version >= 1`
- `is_featured => is_visible`

Security:

- enable RLS;
- create no anon/authenticated browser policy;
- trusted backend/service role is the only data path;
- no service-role credential is exposed to frontend.

Default semantics when a seller has no merchandising row:

- `is_visible = true`
- `is_featured = false`
- `position = 1000`
- `version = 0` from the Control Plane editing perspective, meaning "not materialized yet".

This makes the migration backward-compatible: existing active sellers with buyer-visible products remain visible without seeding rows.

## 5. Exact DDL plan — approval gate, DO NOT EXECUTE YET

The implementation stage may apply a migration equivalent to:

```sql
create table public.store_merchandising (
    seller_id bigint primary key
        references public.sellers(id) on delete cascade,
    is_visible boolean not null default true,
    is_featured boolean not null default false,
    position integer not null default 1000,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint store_merchandising_position_check
        check (position between 0 and 1000000),
    constraint store_merchandising_version_check
        check (version >= 1),
    constraint store_merchandising_featured_visible_check
        check (not is_featured or is_visible)
);

alter table public.store_merchandising enable row level security;
```

No public RLS policy is planned.

Before this DDL is executed, implementation must re-check that the table does not already exist, re-check `sellers.id` type/constraint compatibility, and show the exact migration to the user for explicit SQL/DDL approval.

## 6. Buyer public contract

Do not add a new public endpoint in UI18C.

Extend the safe seller object attached by `/public-catalog` with a nested field:

```json
{
  "merchandising": {
    "visible": true,
    "featured": false,
    "position": 1000
  }
}
```

Only these three buyer-safe values are exposed. Do not expose audit actor IDs, version, timestamps, or other Control Plane internals.

Important distinction:

- `merchandising.visible=false` hides a seller from Stores Index and Home store merchandising;
- it does **not** unpublish that seller's products from catalog/search;
- seller/product business availability stays authoritative in existing seller/product logic.

This avoids turning a merchandising switch into a hidden business-state mutation.

## 7. Buyer Stores Index model

Build a unique store model from the already normalized `window._catalog`.

A store appears only when all are true:

1. it is represented by at least one product in the current broad buyer catalog;
2. seller has a valid slug and public identity;
3. `merchandising.visible !== false`.

For each store derive:

- public seller `id` and `slug`;
- `shop_name`;
- `logo`;
- truthful count of buyer-visible products represented in the broad catalog;
- real category labels represented by those products;
- verified rating only when `reviews_count > 0` and a positive rating exists;
- `featured` and `position` from trusted public merchandising metadata.

Do not invent ratings, badges, categories, product counts, or "verified" claims.

Sorting:

1. featured stores first;
2. lower Control Plane `position` first;
3. real reviewed rating descending when available;
4. product count descending;
5. stable Russian name ordering as final tie-breaker.

## 8. Stores Index UI

New internal buyer page: `storesPage`.

Telegram-native hierarchy:

1. compact DZ page header;
2. title `Магазины`;
3. short secondary copy such as `Магазины с актуальными товарами в DZ`;
4. one-column store list;
5. existing bottom navigation.

Store card:

- circular or softly rounded store logo;
- store name as primary text;
- rating row only when supported by actual review data;
- truthful product count;
- up to two or three actual category labels derived from store products;
- chevron as navigation affordance;
- entire card is tappable.

Use the canonical UI18A buyer palette:

Light:
- page `#F4F6F8`
- surface `#FFFFFF`
- strong surface `#EEF1F4`

Dark:
- page `#11161C`
- surface `#1B222A`
- strong surface `#242C35`

Do not add large editorial banners, fake badges, seller ads, or a second catalog inside this page.

Empty/error behavior:

- if there are no buyer-visible stores, render a calm empty state;
- if broad catalog refresh fails when returning from storefront, retain the existing DZ error/offline behavior rather than showing stale store data as current;
- long names truncate safely without horizontal overflow.

## 9. Routing and navigation ownership

Replace the old external `openAllShops()` behavior with an internal delegate to the Stores Index runtime.

Navigation provenance is explicit but minimal:

- opening Stores Index from Home sets origin `home`;
- opening a storefront from Stores Index sets origin `stores`;
- direct `?shop=` / `startapp=shop_*` leaves origin unset.

When returning from a Stores Index-origin storefront:

1. clear shop mode (`_shopSlug`, `_currentShop`, shop-only UI state);
2. reload broad `/public-catalog` through the existing backend path;
3. rebuild Stores Index from the refreshed normalized catalog;
4. show `storesPage`;
5. preserve normal Telegram BackButton behavior.

Do not manually repopulate `_catalog` / `_products` from an old snapshot.

`updatePage()` and Telegram BackButton visibility must recognize `storesPage`.

The legacy `sella-chi.vercel.app` URL must not remain as an active routing destination.

## 10. Control Plane UX

Extend the existing Superadmin Control Plane shell instead of building a separate admin app.

Add a `Магазины` control section/tab alongside the existing Home controls.

Trusted list endpoint:

`POST /control/stores/list`

Requirements:

- verified Telegram initData;
- superadmin check through the existing `_verify_superadmin()` authority;
- same rate-limit posture as existing Control Plane reads;
- server query returns active sellers with published-product count plus current merchandising state;
- empty active sellers may appear in Control Plane with `0 товаров`, but never in buyer Stores Index until a published product exists.

Trusted save endpoint:

`POST /control/stores/save`

Accepted mutable fields only:

- `seller_id`
- `is_visible`
- `is_featured`
- `position`
- `expected_version`

Server validation:

- seller ID normalized server-side;
- seller must exist;
- booleans must be actual booleans;
- position bounds enforced;
- `featured` cannot be true while visible is false;
- optimistic concurrency via `version`;
- first materialization accepts `expected_version=0` and creates version 1;
- subsequent writes require exact current version;
- conflict returns `409 VERSION_CONFLICT`.

Every mutation requires the existing audit log:

- requested event;
- success/failure event;
- actor role `superadmin`;
- entity type `store_merchandising`;
- changed fields in metadata, not sensitive payload dumps.

Control Plane UI for each seller:

- seller name/logo;
- product count;
- toggle `Показывать в магазинах`;
- toggle `Лучший магазин` / featured;
- numeric/order control for priority;
- save status and version-conflict refresh;
- explicit note that changes apply without deploy.

No Control Plane control may activate a blocked/inactive seller or fabricate published products.

## 11. Home integration

Home `Лучшие магазины` continues to use its existing store derivation from catalog, but sorting/filtering becomes merchandising-aware:

- hide stores with `visible=false`;
- featured first;
- position next;
- existing rating/product-count ranking remains fallback.

`Все ›` opens the internal Stores Index.

UI18C does not otherwise redesign Home.

## 12. Preferred file ownership

Expected implementation areas:

### New

- `webapp/js/dz-stores-index.js` — pure store derivation + Stores Index DOM/runtime/navigation provenance
- `webapp/css/dz-stores-index.css` — buyer Stores Index visual owner
- unit contract(s) for store derivation/routing/merchandising
- Supabase migration for `store_merchandising` only after explicit DDL approval

### Existing, narrow changes

- `webapp/index.html` — stable `storesPage` shell/root
- `webapp/js/frontend-composition.js` — load Stores Index assets/version
- `webapp/js/marketplace-app.js` — remove external stores redirect, recognize `storesPage`, narrow back/delegate integration
- `webapp/js/dz-home-v2.js` — merchandising-aware Home store order/visibility and internal `Все ›`
- `bot/control_plane.py` — trusted store Control Plane list/save routes + audit/version validation
- canonical public catalog read service(s) — attach safe merchandising metadata without altering product availability semantics
- `webapp/js/control-plane-runtime.js` — Superadmin Stores UI inside existing Control Plane shell
- Control Plane CSS only as needed for the new section
- API/openapi contract tests as applicable.

Do not duplicate seller eligibility logic in multiple frontend modules.

## 13. TDD / RED contracts

Before implementation, add failing focused contracts for at least:

1. old external stores URL is no longer a routing destination;
2. unique stores derive from catalog products;
3. store with no buyer-visible product is absent from buyer Stores Index;
4. `visible=false` hides store from Stores Index but does not filter its products from catalog;
5. featured/position sorting is deterministic;
6. rating renders only when supported by real reviews;
7. store category labels are derived from real product categories only;
8. `Home → Stores → Back` returns Home;
9. `Stores → Storefront → Back` refreshes broad catalog and returns Stores;
10. direct/deep-linked storefront does not fabricate Stores origin;
11. `storesPage` participates in `updatePage()` and Telegram BackButton;
12. Control Plane list/save reject non-superadmin;
13. Control Plane validates booleans, position, seller identity and featured-visible invariant;
14. first save uses version 0 → 1; stale version returns 409 conflict;
15. Control Plane store mutation is audit-gated;
16. public catalog exposes only safe merchandising fields;
17. Home store section honors visibility/featured/position;
18. UI18B frozen Home/Catalog/PLP/trust contracts remain green.

## 14. Verification and regression

Required verification after implementation:

- focused unit contracts;
- backend safe-read / Control Plane tests;
- API contract/openapi tests where applicable;
- existing UI18B Home/Catalog contracts;
- UI16C PLP contracts;
- UI16B Profile regression;
- buyer Playwright Chromium mobile;
- WebKit/iPhone path when available;
- exact branch HEAD = Vercel Preview SHA;
- Preview READY, `target=null`;
- production untouched until separately approved.

Manual iPhone Telegram WebView UAT:

- Light and Dark;
- Home → `Лучшие магазины` → `Все ›` opens internal Stores Index;
- no legacy external redirect;
- store card opens correct storefront;
- Back from storefront returns Stores Index only when entered from Stores;
- Back from Stores returns Home;
- deep-linked storefront remains independent;
- zero-product store absent buyer-side;
- hidden store absent buyer Stores/Home store section;
- Control Plane changes visibility/featured/order without frontend deploy;
- long names and missing logos do not overflow;
- bottom nav and Telegram BackButton remain correct.

Do not freeze UI18C before user UAT.

## 15. Regression boundaries

UI18C must not redesign or alter the behavior of:

- UI16B Profile Seller Hub;
- UI16C PLP filter geometry/behavior;
- UI16D sheets;
- UI17/UI18B Home hero, audience, trust geometry (`52×40`) or product card system except the Stores section routing/order;
- Catalog Hub V2;
- cart/checkout/orders;
- seller editor/workspace;
- payments/Platega;
- seller subscription logic;
- Storefront visual redesign (UI18E);
- perfume audience architecture (UI18D).

## 16. Stage completion report

A completed UI18C report must state:

- what changed;
- what was verified;
- which routing/security/control-plane risks were closed;
- what remains;
- next Stage.

Expected next Stage after UI18C: UI18D — Audience & Perfume Facets, unless a proven regression changes priority.
