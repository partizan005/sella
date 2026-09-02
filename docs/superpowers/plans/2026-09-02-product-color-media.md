# DZ Product Color Media / Variant Gallery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add marketplace-grade per-color product galleries so a buyer choosing a color sees that exact visual variant, while preserving the current exact `size × color × stock` inventory authority, Telegram-only buyer security, seller media ownership, and backward compatibility.

**Architecture:** Keep `product_variants` unchanged. Add first-class `products.color_media` JSONB for per-color photo arrays, validate all writes server-side, expose color media lazily only for an opened PDP through a Telegram-gated safe GET, keep Seller Workspace as the sole seller-facing editor, keep `marketplace-app.js` as buyer interaction authority, and derive the authoritative order photo inside the existing checkout database transaction after canonical color resolution.

**Tech Stack:** PostgreSQL/Supabase, Python/FastAPI, Supabase Storage/media registry, vanilla JavaScript/CSS Telegram Mini App, Pytest, Playwright, GitHub Actions, Vercel, Timeweb.

**Spec:** `docs/superpowers/specs/2026-09-02-product-color-media-design.md`

## Global Constraints

- Follow DZ workflow: AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT.
- Work only on `stage/product-color-media`, based on main `492a890e42cb95731f4c43a818052112e16df198` unless main advances; if it advances, refresh read-only before continuing.
- Do not touch unrelated NEVO/DZ rebrand debt, payment work, Platega, seller bot behavior, or Control Plane content.
- Do not alter `product_variants` schema or stock semantics.
- Do not add a browser Supabase client or expose service-role/secret credentials.
- Do not trust seller IDs, color names, media URLs, prices, stock, or order photo values from the frontend.
- Do not add a MutationObserver healing layer for PDP media.
- Do not add `color_media` to `/public-catalog`; keep it lazy.
- `/public/product-media` must remain behind the same Telegram-only `/public-*` HTTP policy and the browser API client must attach `X-Telegram-Init-Data` for this path.
- Existing products with no color media must behave exactly as today.
- Existing known-red global gates are baseline debt; evaluate regressions by exact test identity/differential against current main, not by hiding failures.
- No Timeweb deploy until schema, backend, API contracts, frontend, and focused CI are green.
- Before any live SQL call, inspect the exact migration file and confirm it matches the approved DDL/function-only scope.

---

## Task 1: Lock the pure color-media contract with RED tests

**Files:**
- Create: `bot/product_color_media.py`
- Create: `tests/backend/test_product_color_media.py`

**Consumes:** normalized product color options and raw JSON-like color-media values.

**Produces:** canonical `{color: [urls...]}` mappings and a flattened ordered URL collection with no database or HTTP dependency.

- [ ] Add RED tests in `tests/backend/test_product_color_media.py` for:
  - valid canonical colors;
  - case-insensitive key canonicalization;
  - duplicate key after case-folding rejected (`Black` + `black`);
  - unknown key rejected in strict-write mode;
  - stale/unknown key dropped in stored-data sanitizer mode;
  - non-object raw value rejected;
  - more than 40 color keys rejected;
  - non-array gallery rejected;
  - more than 5 photos for one color rejected;
  - duplicate URLs de-duplicated while preserving order;
  - empty arrays pruned;
  - malformed stored data fails contained during tolerant read/delete sanitization;
  - URL flattening de-duplicates across colors in stable order.
- [ ] Run RED:

```bash
python -m pytest tests/backend/test_product_color_media.py -q
```

Expected: failures because the new module/API does not exist yet.

- [ ] Implement `bot/product_color_media.py` with one isolated contract, for example:

```python
MAX_COLOR_MEDIA_KEYS = 40
MAX_COLOR_MEDIA_PHOTOS = 5

class ColorMediaShapeError(ValueError):
    pass

def normalize_color_media_shape(raw, color_options, *, reject_unknown=True): ...
def sanitize_stored_color_media(raw, color_options): ...
def iter_color_media_urls(raw): ...
```

- [ ] Keep this module framework-neutral: no FastAPI, no Supabase client, no storage ownership logic.
- [ ] Run GREEN:

```bash
python -m pytest tests/backend/test_product_color_media.py -q
```

Expected: all tests pass.

- [ ] Commit only the pure helper + focused tests:

```bash
git add bot/product_color_media.py tests/backend/test_product_color_media.py
git commit -m "test: define DZ product color media contract"
```

---

## Task 2: Lock server-side ownership/persistence semantics with RED tests

**Files:**
- Modify: `tests/backend/test_fastapi_product_mutation_service.py`
- Modify: `bot/fastapi_product_mutation_common.py`
- Modify: `bot/fastapi_product_create_service.py`
- Modify: `bot/fastapi_product_update_service.py`

**Consumes:** seller-resolved product mutation payload plus canonical color options.

**Produces:** seller-owned canonical `color_media` persisted on create/update.

- [ ] Extend backend test fixtures so product rows can contain `color_media`.
- [ ] Add RED tests proving:
  - create accepts `Black -> [owned seller image]` and writes canonical mapping;
  - create rejects foreign seller image;
  - create rejects unknown color;
  - create defaults omitted `color_media` to `{}`;
  - update explicit mapping replaces existing mapping after validation;
  - update explicit `{}` clears mapping;
  - metadata-only update that omits `color_media` preserves existing mapping;
  - old client changes `colors` but omits `color_media`: still-valid mappings remain and removed-color mappings are pruned;
  - previously accepted existing media URL can remain on update even if it predates current owned-path validation, matching the existing general-media compatibility policy;
  - product mutation audit behavior and variant replacement behavior do not change.
- [ ] Run focused RED:

```bash
python -m pytest tests/backend/test_fastapi_product_mutation_service.py -q
```

Expected: only new color-media assertions fail; existing product mutation tests remain green.

- [ ] Add one canonical ownership validator in `bot/fastapi_product_mutation_common.py`, e.g. `_validated_product_color_media(...)`, reusing `owned_media_url(..., "product_image")` and the pure shape helper.
- [ ] Do not copy validation into HTTP adapters, create service, update service, or frontend.
- [ ] In create service:
  - normalize `colors` first;
  - validate supplied `color_media` or `{}`;
  - insert `color_media` with the product.
- [ ] In update service:
  - include `color_media` in the ownership check SELECT;
  - determine effective colors from the incoming replacement inventory or existing row;
  - strict-validate explicit `color_media`;
  - when omitted, sanitize/prune the existing mapping against effective colors;
  - include canonical mapping in `update_data`.
- [ ] Run GREEN:

```bash
python -m pytest tests/backend/test_product_color_media.py tests/backend/test_fastapi_product_mutation_service.py tests/backend/test_fastapi_product_mutations.py -q
```

- [ ] Commit backend write authority:

```bash
git add bot/product_color_media.py bot/fastapi_product_mutation_common.py bot/fastapi_product_create_service.py bot/fastapi_product_update_service.py tests/backend/test_fastapi_product_mutation_service.py
git commit -m "feat: validate seller color media server-side"
```

---

## Task 3: Lock media-reference and product-delete safety with RED tests

**Files:**
- Modify: `tests/backend/test_fastapi_media_service.py`
- Modify: `tests/backend/test_fastapi_product_mutation_service.py`
- Modify: `bot/fastapi_media_service.py`
- Modify: `bot/fastapi_product_delete_service.py`

**Consumes:** all media references owned by seller products.

**Produces:** no deletion of in-use color media and complete cleanup collection on product deletion.

- [ ] Add RED test: `_media_url_is_referenced_sync` returns true when URL is referenced only inside `products.color_media`.
- [ ] Add RED test: deleting a product returns color-only photo URLs in `ProductDeleteResult.media_urls`, de-duplicated with general photos/video.
- [ ] Add malformed/stale stored JSON test: reference scan fails contained and does not treat attacker-controlled non-URL structure as a valid reference.
- [ ] Run RED:

```bash
python -m pytest tests/backend/test_fastapi_media_service.py tests/backend/test_fastapi_product_mutation_service.py -q
```

- [ ] Change media reference SELECT to include `color_media` and scan nested URLs through the pure helper.
- [ ] Change product delete SELECT to include `color_media`; flatten and deduplicate it into cleanup URLs.
- [ ] Do not alter storage buckets, media registry schema, upload quotas, or delete authority.
- [ ] Run GREEN:

```bash
python -m pytest tests/backend/test_fastapi_media_service.py tests/backend/test_fastapi_product_mutation_service.py tests/backend/test_fastapi_media_mutations.py -q
```

- [ ] Commit:

```bash
git add bot/fastapi_media_service.py bot/fastapi_product_delete_service.py tests/backend/test_fastapi_media_service.py tests/backend/test_fastapi_product_mutation_service.py
git commit -m "fix: protect DZ color media references"
```

---

## Task 4: Prepare the exact schema-first migration from LIVE database truth

**Files:**
- Create: `sql/20260902_stage_product_color_media.sql`
- Modify/add focused DB contract tests only if repository test conventions require static migration assertions.

**Consumes:** current live `products` schema and exact live `public.nevo_create_checkout_reservation(...)` definition.

**Produces:** additive `products.color_media`, object constraint, and server-authoritative selected-color order photo snapshot.

- [ ] Re-read live Supabase immediately before writing the migration:
  - `products.color_media` must still be absent;
  - `products` RLS must still be enabled;
  - fetch exact current definitions of `nevo_create_checkout_reservation` and `dz_create_checkout_reservation`;
  - verify no concurrent migration already changed the checkout function.
- [ ] Create `sql/20260902_stage_product_color_media.sql` from the **live function definition**, not from an old migration file.
- [ ] The structural DDL must be exactly:

```sql
ALTER TABLE public.products
ADD COLUMN color_media jsonb NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE public.products
ADD CONSTRAINT products_color_media_object_check
CHECK (jsonb_typeof(color_media) = 'object');
```

- [ ] In the live checkout function body change only the authoritative order snapshot photo expression after canonical `color_value` is known. Intended logic:

```sql
'photo', coalesce(
    case
        when color_value <> ''
         and jsonb_typeof(product_snapshot->'color_media'->color_value) = 'array'
         and jsonb_array_length(product_snapshot->'color_media'->color_value) > 0
        then nullif(product_snapshot->'color_media'->color_value->>0, '')
        else null
    end,
    nullif(product_snapshot->>'photo', '')
),
```

- [ ] Do not change the `dz_create_checkout_reservation` external signature or Python DB contract name.
- [ ] Do not change order columns, inventory reservations, stock movements, idempotency, payment fields, status state machine, or seller grouping.
- [ ] Before live apply, inspect the complete SQL file and compare the function body to live truth. The diff must contain only:
  1. new column;
  2. new check constraint;
  3. color-photo fallback expression in checkout snapshot.
- [ ] Hard checkpoint: if any other live function difference appears, stop and re-audit rather than overwriting it.
- [ ] Commit the reviewed migration file **before applying it**:

```bash
git add sql/20260902_stage_product_color_media.sql
git commit -m "db: prepare DZ product color media schema"
```

---

## Task 5: Apply the approved Supabase migration and verify live schema before code rollout

**Live system:** Supabase project `afuqlhopqxuxiyrmckwo`.

- [ ] Apply exactly `sql/20260902_stage_product_color_media.sql` using the Supabase migration action; do not execute ad-hoc alternate DDL.
- [ ] Verify live column:

```sql
select column_name, data_type, is_nullable, column_default
from information_schema.columns
where table_schema = 'public'
  and table_name = 'products'
  and column_name = 'color_media';
```

Expected: `jsonb`, NOT NULL, default `{}`.

- [ ] Verify the check constraint definition through `pg_constraint`.
- [ ] Verify all existing products have an object-valued mapping and legacy rows read `{}`.
- [ ] Re-read `nevo_create_checkout_reservation` and confirm the selected-color photo expression exists while reservation/stock logic is otherwise unchanged.
- [ ] Confirm `dz_create_checkout_reservation` still delegates/behaves through the same DZ contract.
- [ ] Run Supabase security advisors and performance advisors. Record only new findings attributable to this migration.
- [ ] Do not deploy Timeweb yet. Old code must continue working against the additive schema.

---

## Task 6: Add the Telegram-gated lazy product-media read with RED tests

**Files:**
- Modify: `tests/backend/test_fastapi_safe_reads.py`
- Modify: `tests/backend/test_fastapi_foundation.py`
- Modify: `bot/fastapi_read_service.py`
- Modify: `bot/fastapi_safe_reads.py`
- Modify: `webapp/js/api-client.js`
- Add/modify a focused frontend/API-client contract test if needed by current test style.

**Consumes:** `product_id` for a currently visible catalog product.

**Produces:** sanitized `{product_id, color_media}` only for published products owned by active sellers, through the existing Telegram-only buyer path.

- [ ] Add RED service tests for `public_product_media_sync`:
  - published + active seller returns sanitized mapping;
  - unpublished product returns unavailable;
  - inactive/blocked seller returns unavailable;
  - malformed stored mapping becomes safe `{}` instead of raw leakage;
  - response never includes seller-private fields.
- [ ] Add RED HTTP tests:
  - valid numeric product ID returns mapping;
  - invalid/oversized ID rejected before DB access;
  - unknown/hidden product returns generic 404;
  - rate limit key is `public-product-media:<ip>`;
  - exceptions return contained error without raw exception text.
- [ ] Add RED foundation security test: request to `/public/product-media` without valid Telegram header is rejected by canonical middleware with the same `TELEGRAM_ONLY` contract as `/public-catalog`.
- [ ] Add RED client-side contract: `webapp/js/api-client.js` recognizes `/public/product-media` as a Telegram-only API path and attaches `X-Telegram-Init-Data` through existing machinery.
- [ ] Run RED:

```bash
python -m pytest tests/backend/test_fastapi_safe_reads.py tests/backend/test_fastapi_foundation.py -q
```

- [ ] Implement `public_product_media_sync(client, product_id)` in `fastapi_read_service.py` using a narrow SELECT such as `id,seller_id,colors,color_media,extra_fields` plus active seller check.
- [ ] Add `GET /public/product-media` in `fastapi_safe_reads.py`; keep Telegram validation in canonical middleware rather than duplicating initData parsing in the handler.
- [ ] Validate product ID before DB access.
- [ ] Add `/public/product-media` to `TELEGRAM_ONLY_API_PATHS` in `webapp/js/api-client.js`.
- [ ] Do not add `color_media` to `PUBLIC_PRODUCT_FIELDS` or `/public-catalog`.
- [ ] Run GREEN focused tests.
- [ ] Commit:

```bash
git add bot/fastapi_read_service.py bot/fastapi_safe_reads.py webapp/js/api-client.js tests/backend/test_fastapi_safe_reads.py tests/backend/test_fastapi_foundation.py
git commit -m "feat: add Telegram-gated DZ color media read"
```

---

## Task 7: Update canonical FastAPI/API-contract metadata for operation 46

**Files:**
- Modify: `bot/fastapi_server.py`
- Modify: `tooling/fastapi-migration-status.json`
- Modify: `tooling/api-contract-surface.json`
- Modify: `openapi/dz-api-safe.openapi.json`
- Modify: `tests/backend/test_fastapi_foundation.py`
- Modify: `tests/backend/test_openapi_contract.py`
- Inspect/modify: `tests/backend/test_schemathesis_contract.py` only if its operation allowlist is explicit.

**Consumes:** one new safe GET operation.

**Produces:** truthful canonical route counts/manifests without broadening mutation or webhook surfaces.

- [ ] Add RED assertions reflecting the new exact surface:
  - literal unique operations: 44;
  - total operations: 46;
  - canonical FastAPI target: 46;
  - native route count: 46;
  - migration phase: `canonical-parity-46-of-46`;
  - public-read category includes `GET /public/product-media`;
  - safe OpenAPI paths count becomes 9 and includes `/public/product-media`;
  - Schemathesis allowed operation count/list becomes 9 if explicitly tracked.
- [ ] Preserve OpenAPI info version `5.2.0` unless an existing repository versioning rule/test explicitly requires a version bump; do not invent a version bump.
- [ ] Keep existing two legacy dynamic operations unchanged.
- [ ] Do not rewrite unrelated stale release metadata while editing the manifests.
- [ ] Update `bot/fastapi_server.py` route metadata only:

```text
CANONICAL_ROUTE_TARGET = 46
NATIVE_ROUTE_COUNT = 46
MIGRATION_PHASE = canonical-parity-46-of-46
```

- [ ] Keep `FASTAPI_FOUNDATION_VERSION = FAPI.6.2D` unless a failing existing contract proves a bump is mandatory.
- [ ] Run:

```bash
python -m pytest tests/backend/test_fastapi_foundation.py tests/backend/test_openapi_contract.py tests/backend/test_schemathesis_contract.py -q
python scripts/tooling_openapi_contract_regression_check.py
```

- [ ] Commit contract metadata:

```bash
git add bot/fastapi_server.py tooling/fastapi-migration-status.json tooling/api-contract-surface.json openapi/dz-api-safe.openapi.json tests/backend/test_fastapi_foundation.py tests/backend/test_openapi_contract.py tests/backend/test_schemathesis_contract.py
git commit -m "chore: register DZ product media safe read"
```

Only include `tests/backend/test_schemathesis_contract.py` if it actually changed.

---

## Task 8: Lock checkout/order snapshot behavior after live schema migration

**Files:**
- Modify: `tests/backend/test_fastapi_order_mutation_service.py`
- Modify backend code only if the Python preflight needs `color_media`; authoritative snapshot remains in PostgreSQL.

**Consumes:** canonical server-selected product/size/color.

**Produces:** order items whose `photo` represents the selected color when mapped, otherwise the general cover.

- [ ] Add test fixture coverage proving checkout Python still does **not** accept/trust a client `photo` field.
- [ ] Add a live/database verification test or Stage verification query for:
  - mapped color → first color photo in `orders.items[].photo`;
  - unmapped color → `products.photo`;
  - no-color legacy product → `products.photo`;
  - case-insensitive requested color resolves to canonical stored color before media lookup;
  - stock reservation and movement values remain identical to baseline behavior.
- [ ] If Python checkout SELECT does not need `color_media`, leave it unchanged. Do not duplicate the authoritative photo choice in Python.
- [ ] Run order mutation tests:

```bash
python -m pytest tests/backend/test_fastapi_order_mutation_service.py tests/backend/test_fastapi_order_mutations.py -q
```

- [ ] Commit only if repository tests/code changed for this task.

---

## Task 9: Implement Seller Workspace color photo scopes with TDD

**Files:**
- Create: `tests/e2e/product-color-media.spec.js`
- Modify: `webapp/js/seller-workspace-products.js`
- Modify: `webapp/css/seller-workspace-products.css`
- Reuse: `webapp/js/seller-image-pipeline.js` without duplicating its processing logic.

**Consumes:** product colors plus general/color media items.

**Produces:** one seller editor with `Общие` + one scope per color, independent ordered photo sets, and one canonical save payload.

- [ ] Add RED Playwright contracts for seller editor:
  - scopes render as `Общие`, then canonical product colors;
  - no color means only `Общие`;
  - each color owns an independent 0–5 image list;
  - general gallery retains 1–5 requirement and general first-photo cover behavior;
  - add/reorder/remove operations affect only active scope;
  - MAX_PHOTOS applies per scope;
  - AI description still uses the general cover, not selected color scope;
  - existing crop/quality preparation runs for color media too;
  - save payload contains canonical `color_media`;
  - dirty fingerprint changes when color media changes;
  - unsaved upload cleanup sees color uploads;
  - saved obsolete-media cleanup sees removed color URLs;
  - removing a color with mapped photos requires confirmation;
  - cancelling that confirmation aborts save;
  - confirming prunes only removed-color mappings;
  - legacy product with no mapping opens and saves normally.
- [ ] Run RED:

```bash
npx playwright test tests/e2e/product-color-media.spec.js --project=chromium-mobile
```

- [ ] Refactor editor state to make general and color galleries explicit, e.g.:

```js
editorState.photos
editorState.colorPhotos
editorState.mediaScope
```

- [ ] Introduce small helpers rather than branching every old media function:
  - `activePhotoItems()`;
  - `allPhotoItems()`;
  - `renderMediaScopes()`;
  - `setMediaScope()`;
  - `colorMediaPayload()`;
  - `mappedColorsRemoved()`.
- [ ] Keep cover preview and AI cover tied to `editorState.photos[0]`.
- [ ] Expand `originalMedia`, fingerprinting, upload queue, unsaved cleanup, and obsolete cleanup to include all color galleries.
- [ ] Reuse existing `/media/upload` and seller-owned image pipeline; do not create a new upload route.
- [ ] Add Telegram-native horizontal scope chips in `seller-workspace-products.css`; reuse existing tokens, spacing, radii, and light/dark variables.
- [ ] Run GREEN plus existing image pipeline regressions:

```bash
npx playwright test tests/e2e/product-color-media.spec.js tests/e2e/seller-image-pipeline.spec.js --project=chromium-mobile
```

- [ ] Commit seller UX:

```bash
git add webapp/js/seller-workspace-products.js webapp/css/seller-workspace-products.css tests/e2e/product-color-media.spec.js
git commit -m "feat: add seller color photo galleries"
```

---

## Task 10: Implement buyer lazy gallery switching without changing SKU authority

**Files:**
- Modify: `tests/e2e/product-color-media.spec.js`
- Modify: `webapp/js/marketplace-app.js`
- Modify: `webapp/js/dz-buyer-product.js`
- Modify CSS only if a proven visual regression requires it; do not redesign PDP.

**Consumes:** existing general product media, selected color, lazy `/public/product-media` response.

**Produces:** active gallery representing selected color while size/color stock logic remains unchanged.

- [ ] Add RED buyer tests:
  - PDP renders general gallery immediately before lazy response;
  - opening PDP requests `/public/product-media` once per product/session cache;
  - selecting mapped color changes active gallery and visible hero to first mapped photo;
  - selecting unmapped color restores/preserves general fallback;
  - selected SKU/stock result remains identical before/after media feature;
  - selecting color before lazy fetch resolves does not block stock selection;
  - late response switches gallery only when the same product/color is still active;
  - rapid Black → White change cannot let stale Black response repaint White selection;
  - changing product cannot let prior product response repaint the new PDP;
  - global video remains available in the gallery but visible hero on color selection is first color photo;
  - dots and swipe reflect the active media list;
  - fullscreen opens the active color photo list, not stale `product.photos`;
  - adaptive hero aspect resyncs after media change;
  - no MutationObserver is introduced.
- [ ] Run RED focused test.
- [ ] In `marketplace-app.js` introduce bounded helpers, e.g.:

```js
const productColorMediaCache = new Map();
const productColorMediaInFlight = new Map();

function getGeneralProductPhotos(product) { ... }
function getProductColorPhotos(product, color) { ... }
function renderProductMedia(product, photos, options = {}) { ... }
async function ensureProductColorMedia(product) { ... }
function applySelectedProductMedia() { ... }
```

- [ ] Refactor current `openProductDetail()` media construction into `renderProductMedia()` so initial general rendering and color rendering share one implementation.
- [ ] Keep `selectColor()` business authority in `marketplace-app.js`: set selected color and refresh availability first, then apply media.
- [ ] Dispatch `dz:buyer-product-media-changed` after active gallery changes.
- [ ] In `dz-buyer-product.js`, listen only for that explicit event and call existing presentation/aspect sync. Do not duplicate color/media selection logic there.
- [ ] Run GREEN:

```bash
npx playwright test tests/e2e/product-color-media.spec.js tests/e2e/product-page-post-merge-polish.spec.js tests/e2e/product-page-telegram-native.spec.js --project=chromium-mobile
```

- [ ] Commit buyer gallery behavior:

```bash
git add webapp/js/marketplace-app.js webapp/js/dz-buyer-product.js tests/e2e/product-color-media.spec.js
git commit -m "feat: switch DZ product gallery by color"
```

---

## Task 11: Preserve selected-color image through Cart and Buy Now

**Files:**
- Modify: `tests/e2e/product-color-media.spec.js`
- Modify: `webapp/js/marketplace-app.js`

**Consumes:** selected product color plus cached color media.

**Produces:** presentation snapshot showing the chosen variant in cart/buy-now without influencing authoritative checkout.

- [ ] Add RED tests:
  - Add to Cart with mapped Black stores first Black color photo;
  - Buy Now with mapped White stores first White color photo;
  - unmapped color falls back `product.photo`, then `product.photos[0]`, then null;
  - catalog refresh does not overwrite a stored colored-item snapshot with general cover;
  - legacy cart rows without a variant image continue to receive current general-cover fallback;
  - client checkout request never relies on the cart photo for authority.
- [ ] Add one helper such as `resolveProductVariantDisplayImage(product, color)` and reuse it in all buyer snapshot creation paths.
- [ ] Fix cart refresh so an existing variant-specific snapshot wins when the main catalog lacks lazy color media.
- [ ] Do not add `photo` as a trusted server checkout input.
- [ ] Run GREEN focused buyer + cart journey tests:

```bash
npx playwright test tests/e2e/product-color-media.spec.js tests/e2e/buyer-journey.spec.js --project=chromium-mobile
```

- [ ] Commit:

```bash
git add webapp/js/marketplace-app.js tests/e2e/product-color-media.spec.js
git commit -m "fix: preserve selected color image in DZ cart"
```

---

## Task 12: Add a focused Stage CI gate

**Files:**
- Create: `.github/workflows/stage-product-color-media.yml`

- [ ] Add a focused workflow triggered for `stage/product-color-media` / PR changes in this Stage scope.
- [ ] Backend job runs at minimum:

```bash
python -m pytest \
  tests/backend/test_product_color_media.py \
  tests/backend/test_fastapi_product_mutation_service.py \
  tests/backend/test_fastapi_media_service.py \
  tests/backend/test_fastapi_safe_reads.py \
  tests/backend/test_fastapi_order_mutation_service.py \
  tests/backend/test_fastapi_foundation.py \
  tests/backend/test_openapi_contract.py \
  tests/backend/test_schemathesis_contract.py -q
```

- [ ] Frontend job runs at minimum:

```bash
npx playwright test \
  tests/e2e/product-color-media.spec.js \
  tests/e2e/product-page-post-merge-polish.spec.js \
  tests/e2e/product-page-telegram-native.spec.js \
  tests/e2e/seller-image-pipeline.spec.js \
  --project=chromium-mobile
```

- [ ] Do not suppress unrelated failures inside these focused suites.
- [ ] Commit workflow:

```bash
git add .github/workflows/stage-product-color-media.yml
git commit -m "ci: verify DZ product color media"
```

---

## Task 13: Full VERIFY and regression differential before any runtime deploy

- [ ] Run Python syntax/compile for changed backend files.
- [ ] Run all focused backend tests from Task 12.
- [ ] Run all focused Playwright tests from Task 12.
- [ ] Run existing product image pipeline gate.
- [ ] Run canonical PDP regression.
- [ ] Run API/OpenAPI contract regression.
- [ ] Run the relevant full backend suite on branch and current `main` with identical dependencies.
- [ ] Compare failing/error test identities branch vs main:
  - `NEW_BAD` must be 0;
  - known baseline failures may remain only if exact identities match main.
- [ ] Re-check live Supabase schema/function and advisors; no new unexpected security advisor is acceptable.
- [ ] Inspect branch diff against main. Expected feature scope may include:
  - spec + plan docs;
  - one SQL migration;
  - pure color-media helper;
  - product mutation/read/media/delete backend files;
  - FastAPI/API-contract metadata;
  - `webapp/js/api-client.js`;
  - seller workspace JS/CSS;
  - buyer PDP JS files;
  - focused tests/workflow.
- [ ] Reject any unrelated payment, bot, Control Plane, legacy aiohttp, dependency, or RLS changes.

---

## Task 14: Open/refresh Draft PR and verify Vercel Preview

- [ ] Open Draft PR from `stage/product-color-media` to `main` with title:

```text
Stage: DZ Product Color Media / Variant Gallery
```

- [ ] PR body records:
  - schema addition and live migration verification;
  - Telegram-gated lazy read;
  - seller color scopes;
  - PDP switching;
  - cart/order snapshots;
  - media cleanup safety;
  - focused CI results;
  - known unrelated baseline gates explicitly separated.
- [ ] Verify Vercel Preview is READY for exact branch head.
- [ ] Do not merge.

---

## Task 15: Deploy backend branch only after schema + CI are green

**Runtime:** Timeweb Docker DZ only for FastAPI changes. Do not redeploy DZ MARKETPLACE unless exact diff proves its bot runtime needs a changed file.

- [ ] Re-audit current Timeweb production commit immediately before changing runtime branch/deploy.
- [ ] Confirm live schema already supports branch code.
- [ ] Deploy the exact verified branch head to Docker DZ using the existing safe Timeweb workflow/settings; do not modify secrets/env unless a proven requirement appears.
- [ ] Verify:
  - `/health/live` 200;
  - `/health/ready` expected healthy state;
  - FastAPI health reports route target/native route count 46;
  - no startup/OOM regression;
  - existing catalog/home reads still work inside Telegram.
- [ ] Do not deploy merely because a frontend file changed; Vercel handles frontend Preview.

---

## Task 16: Real Telegram/iPhone smoke with one controlled multi-color product

- [ ] Use the already-closed `/preview` gate to open the exact Vercel PR Preview inside `@dz_app_bot`.
- [ ] Use a controlled seller product with at least two colors and distinct image sets; do not modify unrelated production catalog content just for cosmetics.
- [ ] Seller smoke:
  - open product editor;
  - `Общие` + color scopes visible;
  - add/reorder/remove color photo;
  - save succeeds;
  - removing mapped color prompts confirmation.
- [ ] Buyer smoke:
  - initial gallery = general;
  - select Color A → gallery/hero changes to A;
  - select Color B → changes to B;
  - size availability remains correct;
  - unmapped color falls back to general if applicable;
  - swipe/dots/fullscreen work;
  - light theme and dark theme remain coherent.
- [ ] Cart smoke:
  - chosen color image appears in cart;
  - reopening/refreshing cart does not revert to general cover.
- [ ] Checkout smoke only when safe for the controlled test flow:
  - authoritative order snapshot shows chosen color photo;
  - inventory reservation semantics remain correct.
- [ ] Capture screenshots/evidence for Stage report.

---

## Task 17: Final regression check, commit/push audit, and merge readiness

- [ ] Re-read current `main`; if advanced, refresh branch without force and rerun affected tests.
- [ ] Compare `main...stage/product-color-media` and enumerate every changed file.
- [ ] Verify every changed file belongs to this approved Stage.
- [ ] Verify no temporary CI verifier/debug file remains.
- [ ] Verify no secret/token/share URL is committed.
- [ ] Verify exact branch head is Vercel READY and focused CI green.
- [ ] Verify Docker DZ runs the exact intended backend head if a branch runtime deploy was used.
- [ ] Ensure `NEW_BAD=0` differential remains true.
- [ ] Mark PR Ready for review only after all checks pass.
- [ ] Merge with exact-head SHA protection.
- [ ] Let Vercel production deploy the merged main and verify READY.
- [ ] For Timeweb, deploy/return to merged `main` only as required by actual branch/runtime topology; verify the final production commit rather than blindly redeploying both services.

---

## Task 18: Stage report

- [ ] Create/update the Stage report with:
  - **Changed:** `products.color_media`, server validation, Telegram-gated lazy read, Seller Workspace scopes, buyer gallery switching, cart/order snapshot behavior, cleanup safety, API contract count 46.
  - **Verified:** live Supabase schema/function/advisors, focused Pytest/Playwright, full differential, Vercel Preview/production, Timeweb health, real Telegram/iPhone smoke.
  - **Risks closed:** foreign media injection, stale color mapping, public-read widening, payload bloat, orphan/broken media cleanup, cart image clobbering, client-injected order photo.
  - **Remaining:** intentionally excluded V1 features such as per-color pricing/video/article/barcode; unrelated baseline NEVO/DZ debt remains separate.
  - **Next Stage:** choose from product launch priorities only after production stabilization; do not automatically expand Color Media scope.
- [ ] Commit/push report with the complete agreed final file set if the report is part of the same PR; otherwise record it immediately after merge according to current DZ Stage-report convention.
