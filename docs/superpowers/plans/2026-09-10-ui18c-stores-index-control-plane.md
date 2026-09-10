# UI18C Stores Index + Control Plane Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the legacy external all-shops redirect with an internal Telegram-native Stores Index, add deterministic store merchandising to Home and Stores, and make visibility/featured/order controllable through the trusted DZ Control Plane without future frontend deploys.

**Architecture:** Buyer store discovery remains catalog-derived. `/public-catalog` stays the only buyer transport and each sanitized seller object gains a safe nested `merchandising` payload. A new server-only `store_merchandising` table owns promotional visibility/featured/order only; seller/product business availability remains authoritative in existing `sellers` and product publication logic. A single framework-neutral Python service owns merchandising reads/writes so the canonical FastAPI runtime and legacy aiohttp rollback adapter cannot diverge.

**Tech Stack:** Python 3 / FastAPI / aiohttp compatibility adapter / Supabase Postgres + RLS / vanilla JavaScript UMD modules / CSS / Node unit contracts / pytest backend contracts / Vercel Preview / Telegram iPhone WebView UAT.

**Spec:** `docs/superpowers/specs/2026-09-10-ui18c-stores-index-control-plane-design.md`

## Global Constraints

- Preserve the DZ workflow: AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT.
- UI18C must not redesign UI16B Profile, UI16C PLP filters, UI16D sheets, UI18B Home hero/audience/trust geometry (`52×40`), Catalog Hub V2, product cards, cart/checkout/orders, seller workspace, payments, subscriptions, or Storefront V2.
- No browser read/write of `store_merchandising`; all reads and mutations flow through trusted backend code.
- Never use a frontend-provided `seller_id` as authority. Control Plane mutations re-resolve the seller server-side and require verified superadmin Telegram initData.
- `is_visible=false` is merchandising-only. It hides a store from Home store promotion and Stores Index, but must not remove the seller's published products from normal catalog/search.
- A seller still requires existing `active=true`, `status=active` and at least one buyer-visible product to appear buyer-side.
- Control Plane changes use required audit logging and optimistic versioning.
- The approved SQL/DDL scope is exactly the `store_merchandising` table + RLS enablement from the design spec. Do not add policies, triggers, indexes, functions, grants/revokes, columns, or other DDL without a new explicit SQL approval.
- Applying the approved Supabase migration is allowed after the preflight in Task 2. Backend production deployment is a separate production gate and is not authorized by this plan; do not deploy backend production without explicit user approval.
- Frontend verification uses a Vercel Preview whose deployment SHA must exactly equal the final branch HEAD and `target` must be null.
- Do not freeze UI18C before iPhone Telegram WebView UAT.
- Current GitHub code declares FastAPI production authority (`bot/fastapi_server.py`), while `tooling/fastapi-migration-status.json` still contains stale pre-cutover metadata. Do not choose an implementation path from that metadata file. Keep business logic framework-neutral and wire both FastAPI and aiohttp adapters where UI18C adds routes/serialization so rollback parity remains intact.

---

## Task 1: Establish RED contracts for database and merchandising semantics

**Files:**
- Create: `tests/backend/test_ui18c_store_merchandising_service.py`
- Create: `tests/backend/test_ui18c_store_merchandising_sql.py`
- Create later in Task 2: `sql/20260910_ui18c_store_merchandising.sql`

- [ ] **1.1 Write SQL source-contract tests before the migration file exists.**

Assert the planned migration must contain:
- `public.store_merchandising`
- `seller_id bigint primary key` referencing `public.sellers(id) on delete cascade`
- `is_visible`, `is_featured`, `position`, `version`
- creator/updater Telegram IDs and timestamps
- position/version/featured-visible checks
- `enable row level security`
- no `create policy`

- [ ] **1.2 Write service-level RED tests for default public merchandising.**

Define expected public fallback for an unmaterialized seller:

```python
{"visible": True, "featured": False, "position": 1000}
```

Assert internal `version=0` is never present in the buyer public payload.

- [ ] **1.3 Write RED tests for batch merchandising lookup.**

Given seller IDs `[1, 2, 3]` and rows only for sellers 1 and 3, expect seller 2 to receive the default public merchandising values. Reject malformed rows rather than leaking arbitrary columns.

- [ ] **1.4 Write RED tests that merchandising visibility does not become product publication authority.**

A seller with `visible=false` must still remain in the public product set; only its attached merchandising payload is false.

- [ ] **1.5 Run the focused tests and record RED caused by missing migration/service implementation.**

Target command:

```bash
pytest -q tests/backend/test_ui18c_store_merchandising_sql.py tests/backend/test_ui18c_store_merchandising_service.py
```

Expected: fail for missing migration/service, not syntax/import-environment noise.

---

## Task 2: Create and apply the approved Supabase migration

**Files:**
- Create: `sql/20260910_ui18c_store_merchandising.sql`

- [ ] **2.1 Re-run live read-only DDL preflight immediately before applying anything.**

Verify:
- `public.store_merchandising` does not already exist;
- `public.sellers.id` is still `bigint` and is a valid referenced key;
- existing Control Plane tables still have RLS enabled;
- no conflicting table/view/function with the intended name exists.

If any assumption changed, STOP and return to the user; do not adapt the DDL silently.

- [ ] **2.2 Write the migration file using exactly the approved schema.**

Use repository SQL conventions (`begin; … commit;`) but do not add unapproved DDL. The executable body is:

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

- [ ] **2.3 Run SQL source-contract tests to GREEN before applying.**

```bash
pytest -q tests/backend/test_ui18c_store_merchandising_sql.py
```

- [ ] **2.4 Apply the migration once through the Supabase migration tool.**

Use migration name `ui18c_store_merchandising`. Do not execute a second hand-written DDL path after a successful migration.

- [ ] **2.5 Verify live database state read-only.**

Confirm:
- exact columns/types/defaults;
- PK/FK and three check constraints;
- RLS enabled;
- zero anon/authenticated RLS policies;
- initial table row count is zero.

- [ ] **2.6 Commit migration + SQL contract tests.**

Suggested message:

```text
feat(ui18c): add store merchandising schema
```

---

## Task 3: Implement one framework-neutral store merchandising service

**Files:**
- Create: `bot/store_merchandising_service.py`
- Modify: `tests/backend/test_ui18c_store_merchandising_service.py`

- [ ] **3.1 Expand RED tests for public payload normalization.**

Cover:
- defaults for no row;
- explicit visible/featured/position values;
- no internal version/audit metadata in public payload;
- stable mapping by normalized seller ID.

- [ ] **3.2 Add RED Control Plane list tests.**

Expected `list_store_controls_sync(client)` behavior:
- returns only existing active/status-active sellers for management list;
- includes zero-product sellers with `product_count=0`;
- counts only products that existing publication semantics treat as published;
- returns merchandising `version=0` when no row exists;
- returns stored version for materialized rows.

- [ ] **3.3 Add RED save tests.**

Expected `save_store_merchandising_sync(...)` behavior:
- normalize and validate seller ID server-side;
- verify seller exists;
- require actual Python booleans for `is_visible` and `is_featured`;
- enforce `0 <= position <= 1_000_000`;
- reject `is_featured=true` + `is_visible=false`;
- `expected_version=0` creates row version 1 only when no row exists;
- existing row + `expected_version=0` -> `409 VERSION_CONFLICT`;
- updates require exact current version and increment once;
- no-op returns unchanged without incrementing version;
- stale update -> `409 VERSION_CONFLICT`;
- required audit request must succeed before insert/update;
- success/failure audit events use `entity_type=store_merchandising` and changed-field metadata only.

- [ ] **3.4 Implement the minimum shared service to make tests GREEN.**

Expose narrow functions/constants such as:

```python
DEFAULT_STORE_MERCHANDISING = {
    "visible": True,
    "featured": False,
    "position": 1000,
}

def public_store_merchandising_map_sync(client, seller_ids): ...
def list_store_controls_sync(client): ...
def save_store_merchandising_sync(client, actor_telegram_id, data, client_address): ...
```

Use `bot.audit_log_service.append_audit_event_sync` for mutations so FastAPI and aiohttp adapters share the same required audit path.

- [ ] **3.5 Run focused tests to GREEN.**

```bash
pytest -q tests/backend/test_ui18c_store_merchandising_service.py
```

- [ ] **3.6 Commit shared service.**

Suggested message:

```text
feat(ui18c): add store merchandising service
```

---

## Task 4: Enrich the trusted public catalog without changing product availability

**Files:**
- Modify: `bot/fastapi_read_service.py`
- Modify: `bot/api.py`
- Modify: `tests/backend/test_fastapi_safe_reads.py`
- Modify: `tests/backend/test_aiohttp_handlers.py` only where public-catalog rollback parity needs coverage
- Modify: `openapi/dz-api-safe.openapi.json` only if schema assertions require documenting the safe nested seller field
- Modify: `tests/backend/test_openapi_contract.py` if the contract file changes

- [ ] **4.1 Add RED FastAPI catalog tests.**

Assert:
- each returned sanitized seller gains only `merchandising.visible`, `.featured`, `.position`;
- unmaterialized seller receives defaults;
- `visible=false` does not remove seller products;
- selected `shop` payload gets the same safe merchandising object;
- no `version`, actor IDs or timestamps leak.

- [ ] **4.2 Add rollback-parity RED coverage for aiohttp public catalog.**

The legacy runtime target still exists in `runtime_entrypoint.py`; it must serialize the same buyer-safe field if used for rollback.

- [ ] **4.3 Implement batch enrichment using the shared service.**

Fetch merchandising once per catalog request for the already-resolved seller ID set. Do not perform per-product queries.

If merchandising configuration lookup is temporarily unavailable, keep the catalog available using the documented default merchandising values; this configuration is promotional, not a security/business-availability gate.

- [ ] **4.4 Run focused backend tests.**

```bash
pytest -q \
  tests/backend/test_fastapi_safe_reads.py \
  tests/backend/test_aiohttp_handlers.py \
  tests/backend/test_openapi_contract.py
```

- [ ] **4.5 Commit safe-read enrichment.**

Suggested message:

```text
feat(ui18c): expose safe store merchandising
```

---

## Task 5: Add trusted Control Plane store list/save routes with FastAPI + rollback parity

**Files:**
- Modify: `bot/fastapi_admin_reads.py`
- Modify: `bot/fastapi_control_mutations.py`
- Modify: `bot/control_plane.py`
- Modify: `tests/backend/test_fastapi_admin_reads.py`
- Create: `tests/backend/test_ui18c_control_plane_stores.py`
- Modify: `tests/backend/test_aiohttp_handlers.py` only for route/parity coverage
- Modify: `bot/fastapi_server.py` route-count constants only if the repository's route-count contract requires it
- Modify: `tooling/fastapi-migration-status.json` only if route inventory tests require native operation inventory to include the two new routes; do not use its stale `production_authority` flag to change runtime behavior

- [ ] **5.1 Write RED authorization/read-route tests.**

For `POST /control/stores/list`:
- invalid/missing Telegram initData -> 403;
- non-superadmin -> 403;
- rate limiting uses `control-stores-read:<telegram_id>`;
- successful response contains seller public identity, product count and control merchandising/version state.

- [ ] **5.2 Write RED mutation-route tests.**

For `POST /control/stores/save`:
- invalid JSON -> 400;
- non-superadmin -> 403;
- validation/service errors preserve 400/404/409/503 and codes;
- successful response returns saved control state;
- adapter does not perform seller-authority checks itself; shared service does.

- [ ] **5.3 Implement FastAPI adapters using existing auth/rate-limit helpers.**

Read route belongs with `register_fastapi_admin_reads()`; save route belongs with `register_fastapi_control_mutations()`. Both call synchronous shared service through the existing thread-offload path.

- [ ] **5.4 Wire equivalent aiohttp routes as thin adapters.**

Use existing `_verify_superadmin()` for request auth/rate scope, but delegate data/business logic to `bot/store_merchandising_service.py`; do not duplicate validation/version/audit rules in `control_plane.py`.

- [ ] **5.5 Update route inventory/count contracts if required.**

Current FastAPI code reports 46 native operations. Adding two routes means any intentionally exact native-route inventory/count must be updated consistently only after tests prove the requirement. Keep production authority unchanged.

- [ ] **5.6 Run focused Control Plane tests.**

```bash
pytest -q \
  tests/backend/test_fastapi_admin_reads.py \
  tests/backend/test_ui18c_control_plane_stores.py \
  tests/backend/test_aiohttp_handlers.py \
  tests/backend/test_fastapi_foundation.py \
  tests/backend/test_fastapi_cutover_runtime.py \
  tests/backend/test_fastapi_final_cutover_authority.py
```

- [ ] **5.7 Commit trusted Control Plane backend.**

Suggested message:

```text
feat(ui18c): add store control plane routes
```

---

## Task 6: Build the pure Stores Index buyer model and rendering contract

**Files:**
- Create: `webapp/js/dz-stores-index.js`
- Create: `tests/unit/ui18c-stores-index.test.js`
- Create: `tests/unit/ui18c-stores-index-render.test.js`

- [ ] **6.1 Write RED model tests.**

Use CommonJS/UMD loading like Catalog Hub V2. Cover:
- dedupe multiple products from same seller;
- ignore products without safe seller/slug;
- hidden merchandising store excluded;
- one actual buyer product is sufficient;
- product count is exact from current broad catalog;
- categories are actual normalized product categories only, max three display labels;
- rating visible only when `reviews_count > 0` and rating is positive;
- sorting: featured → position asc → reviewed rating desc → product count desc → stable Russian name.

- [ ] **6.2 Write RED render safety tests.**

Assert:
- text is inserted through DOM/textContent, not raw seller HTML;
- logo URL uses existing HTTPS safety boundary;
- missing logo gets deterministic text fallback;
- empty model renders calm empty state;
- card is a real button/interactive element with accessible label.

- [ ] **6.3 Implement pure derivation and DOM renderer.**

Keep network/data authority out of this module. It receives normalized broad catalog data from the existing marketplace runtime.

- [ ] **6.4 Run Node unit tests.**

```bash
node tests/unit/ui18c-stores-index.test.js
node tests/unit/ui18c-stores-index-render.test.js
```

- [ ] **6.5 Commit buyer model/runtime.**

Suggested message:

```text
feat(ui18c): add internal stores index runtime
```

---

## Task 7: Add Stores page shell, canonical styles and composition

**Files:**
- Modify: `webapp/index.html`
- Create: `webapp/css/dz-stores-index.css`
- Modify: `webapp/js/frontend-composition.js`
- Create: `tests/unit/ui18c-stores-composition.test.js`

- [ ] **7.1 Write RED composition/source contracts.**

Assert:
- `storesPage` exists exactly once;
- Stores assets are loaded only for marketplace path;
- cache build version is stage-owned;
- page uses canonical `--nv-*` / UI18A palette tokens;
- no active `sella-chi.vercel.app` all-shops destination remains after routing task completes.

- [ ] **7.2 Add minimal stable `storesPage` shell.**

Provide a page root and accessibility landmarks only. Runtime owns list rendering.

- [ ] **7.3 Add Telegram-native CSS.**

One-column list, canonical page/surface colors, safe long-name truncation, 44px+ tap targets, no oversized editorial banner, no second catalog.

- [ ] **7.4 Load Stores runtime/style through frontend composition.**

Bump only required asset build values; preserve frozen owners.

- [ ] **7.5 Run composition tests.**

```bash
node tests/unit/ui18c-stores-composition.test.js
```

- [ ] **7.6 Commit shell/composition.**

Suggested message:

```text
feat(ui18c): compose stores index page
```

---

## Task 8: Implement routing provenance and Home integration

**Files:**
- Modify: `webapp/js/marketplace-app.js`
- Modify: `webapp/js/dz-stores-index.js`
- Modify: `webapp/js/dz-home-v2.js`
- Create: `tests/unit/ui18c-stores-routing.test.js`
- Modify: `tests/unit/ui17-home-v2-contract.test.js` only for new Stores delegate contract

- [ ] **8.1 Write RED routing contracts.**

Cover:
- `openAllShops()` no longer redirects externally and delegates internally;
- `storesPage` participates in `updatePage()`;
- Telegram BackButton shows on Stores page;
- Home → Stores records Home origin;
- Stores → Back returns Home;
- Stores → Storefront records Stores origin;
- Stores-origin Storefront → Back clears shop state, reloads broad catalog, then renders Stores;
- direct `?shop=` / `startapp=shop_*` has no fabricated Stores origin;
- Home-direct storefront can safely return Home without being mistaken for Stores origin;
- no stale shop-scoped `_catalog` is reused as the Stores source.

- [ ] **8.2 Implement minimal provenance state in Stores runtime.**

Do not introduce a generic browser history stack. Track only the source needed by UI18C (`home`, `stores`, unset/deep-link) and expose narrow delegates for marketplace/Home integration.

- [ ] **8.3 Replace legacy `openAllShops()` external redirect.**

Delegate to `window.DZ_STORES_INDEX.open(...)`. No hardcoded external fallback.

- [ ] **8.4 Teach `updatePage()` and Telegram BackButton about `storesPage`.**

Do not change unrelated page behavior.

- [ ] **8.5 Make Home store derivation merchandising-aware.**

In `dz-home-v2.js`:
- hide seller only from the Home Stores section when `merchandising.visible === false`;
- sort featured first, position next, then existing truthful rating/product-count fallback;
- keep Home `Все ›` internal;
- direct Home store card uses shared Stores routing delegate instead of duplicating `_shopSlug/loadCatalog` logic.

- [ ] **8.6 Run focused Node tests including UI18B contracts.**

```bash
node tests/unit/ui18c-stores-routing.test.js
node tests/unit/ui18c-stores-index.test.js
node tests/unit/ui18c-stores-index-render.test.js
node tests/unit/ui17-home-v2-contract.test.js
node tests/unit/ui18b-home-merchandising-uat.test.js
node tests/unit/ui18b-catalog-hub-v2.test.js
node tests/unit/ui18b-catalog-hub-v2-render.test.js
```

- [ ] **8.7 Commit routing/Home integration.**

Suggested message:

```text
feat(ui18c): route home stores internally
```

---

## Task 9: Extend the existing Superadmin Control Plane UI

**Files:**
- Modify: `webapp/js/control-plane-runtime.js`
- Modify: `webapp/css/nevo-control-plane.css`
- Create: `tests/unit/ui18c-store-control-plane.test.js`

- [ ] **9.1 Write RED browser Control Plane contracts.**

Assert the existing superadmin shell gains a `Магазины` control tab/section and calls only:
- `POST /control/stores/list`
- `POST /control/stores/save`

UI must never call Supabase directly.

- [ ] **9.2 Implement store-control list UI.**

Per seller show:
- safe logo/name;
- current published product count;
- `Показывать в магазинах` toggle;
- `Лучший магазин` toggle;
- priority numeric/order control;
- version-aware status.

Zero-product active seller may appear with `0 товаров` and explanatory state.

- [ ] **9.3 Implement save UX.**

Send only approved mutable fields + `expected_version`. On `409 VERSION_CONFLICT`, reload authoritative state. Disable featured when visibility is off and let backend remain final authority.

- [ ] **9.4 Preserve existing Home banner controls.**

Do not rewrite the current banner editor or its media upload path. Reuse the existing `switchTab`/`refreshCurrentTab` integration carefully so Home and Stores control tabs both refresh correctly.

- [ ] **9.5 Run browser-source contract.**

```bash
node tests/unit/ui18c-store-control-plane.test.js
```

- [ ] **9.6 Commit Control Plane UI.**

Suggested message:

```text
feat(ui18c): manage stores in control plane
```

---

## Task 10: Full verification and regression check before any deployment gate

**Files:**
- No production code changes unless a failure proves a root cause.

- [ ] **10.1 Run all focused UI18C backend tests.**

```bash
pytest -q \
  tests/backend/test_ui18c_store_merchandising_sql.py \
  tests/backend/test_ui18c_store_merchandising_service.py \
  tests/backend/test_ui18c_control_plane_stores.py \
  tests/backend/test_fastapi_safe_reads.py \
  tests/backend/test_fastapi_admin_reads.py \
  tests/backend/test_aiohttp_handlers.py \
  tests/backend/test_openapi_contract.py
```

- [ ] **10.2 Run frozen buyer regression contracts.**

At minimum:

```bash
node tests/unit/ui16b-profile-seller-hub.test.js
node tests/unit/ui16c-plp-filter-architecture-v2.test.js
node tests/unit/ui16c-plp-sheet-stability.test.js
node tests/unit/ui16d-native-sheet-swipe.test.js
node tests/unit/ui17-home-v2-contract.test.js
node tests/unit/ui18b-home-merchandising-uat.test.js
node tests/unit/ui18b-catalog-hub-v2.test.js
node tests/unit/ui18b-catalog-hub-v2-render.test.js
node tests/unit/ui18c-stores-index.test.js
node tests/unit/ui18c-stores-index-render.test.js
node tests/unit/ui18c-stores-composition.test.js
node tests/unit/ui18c-stores-routing.test.js
node tests/unit/ui18c-store-control-plane.test.js
```

- [ ] **10.3 Run FastAPI cutover/runtime regressions.**

```bash
pytest -q \
  tests/backend/test_fastapi_foundation.py \
  tests/backend/test_fastapi_cutover_runtime.py \
  tests/backend/test_fastapi_cutover_readiness.py \
  tests/backend/test_fastapi_final_cutover_authority.py
```

- [ ] **10.4 Run available browser regression jobs.**

Run existing Chromium mobile and WebKit/iPhone jobs if the environment/quota allows. A skipped/unavailable runner is not GREEN and must be reported as such.

- [ ] **10.5 Inspect the complete diff and changed-file set.**

Verify no accidental changes to frozen scopes, credentials, generated binaries, unrelated seller/payment logic, or legacy branding are included.

- [ ] **10.6 Commit/push the complete agreed UI18C implementation set.**

All stage files must be present on `ui/ui17-home-v2`. Record final HEAD.

---

## Task 11: Preview, backend production gate, Control Plane live verification and iPhone UAT

**Files:**
- No code changes unless verification exposes a proven defect.

- [ ] **11.1 Build Vercel Preview from exact final branch HEAD.**

Verify:
- deployment SHA == branch HEAD;
- state `READY`;
- `target=null`;
- build logs contain no build error.

Generate a fresh share URL with exactly one `_vercel_share` and deliver it through the DZ Preview Gate `/preview <share-url>` flow.

- [ ] **11.2 STOP at backend production deployment gate.**

The schema migration is separately approved, but deploying new API code to production requires explicit user approval under DZ production-first rules. Present the backend diff/tests/readiness evidence and ask for approval before changing the production API deployment/runtime.

- [ ] **11.3 After explicit backend deployment approval, verify production API safely.**

Read-only checks:
- `/health/live` and `/health/ready` healthy;
- current runtime is expected FastAPI authority;
- existing `/public-catalog` still serves Telegram-authenticated buyer requests;
- merchandising payload contains only safe fields;
- Control Plane store list works for superadmin;
- no mutation smoke test is performed unless explicitly needed and reversible.

- [ ] **11.4 Verify no-deploy Control Plane behavior with a reversible merchandising change.**

Only after user approval for the live control mutation, change one non-destructive store merchandising value, confirm buyer response/UI changes without frontend deploy, then restore the original value and confirm restoration. Record both versions/audit events.

- [ ] **11.5 User performs iPhone Telegram WebView UAT.**

Required scenarios:
- Light and Dark;
- Home → `Лучшие магазины` → `Все ›` opens internal Stores Index;
- no external `sella-chi.vercel.app` redirect;
- correct four currently non-empty stores appear unless Control Plane visibility says otherwise;
- zero-product seller is absent buyer-side;
- store card opens the correct storefront;
- Stores-origin storefront → Back → Stores;
- Stores → Back → Home;
- deep-linked storefront does not fabricate Stores origin;
- Home store order reflects featured/position safely;
- long names/missing logo do not overflow;
- Telegram BackButton and bottom navigation are correct;
- UI18B Home/Catalog/trust visuals remain unchanged.

- [ ] **11.6 Do not freeze until UAT is explicitly accepted.**

If UAT finds a bug, use systematic debugging: reproduce/root-cause → failing regression test → smallest fix → re-run affected regressions → new exact-SHA Preview.

---

## Task 12: UI18C Stage Report and handoff

- [ ] **12.1 Write a concise Stage Report** containing:
  - what changed;
  - what was verified and with what evidence;
  - routing/security/Control Plane risks closed;
  - any unavailable CI/WebKit evidence;
  - final branch HEAD and deployment identities;
  - what remains.

- [ ] **12.2 Freeze UI18C only after accepted iPhone UAT.**

- [ ] **12.3 Hand off to the next planned Stage:** `UI18D — Audience & Perfume Facets`, unless a proven regression changes priority.
