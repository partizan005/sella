# DZ Product Media Final Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finalize the DZ V1 product-media contract so `products.photo` is one global cover selectable from any retained product image, `Общие` becomes optional, newly sellable colors require dedicated media without blocking legacy products, seller video uploads are disabled, and current buyer/cart/checkout compatibility remains intact.

**Architecture:** Keep the already-merged Product Color Media architecture. `products.photo` remains the catalog cover; `products.photos[]` becomes an optional general gallery; `products.color_media` remains canonical per-color media; `product_variants` remains the sole stock authority; existing `video_url` stays readable/retained but new `product_video` uploads fail closed. Add one framework-neutral media/stock policy helper, keep ownership checks in trusted backend services, and make Seller Workspace maintain an explicit global-cover identity instead of deriving cover from gallery order.

**Tech Stack:** Python 3.11/FastAPI, Supabase/PostgreSQL existing schema, Supabase Storage/media registry, vanilla JavaScript/CSS Telegram Mini App, Pytest, Playwright, GitHub Actions, Vercel/Timeweb verification.

**Spec:** `docs/superpowers/specs/2026-09-03-product-media-final-polish-design.md`

**Baseline:** `main` = `39e83e2153dc322a6e0163a798dc0a5ffc7ba7cf` at planning time; Stage branch = `stage/product-media-final-polish`. If `main` advances before implementation or merge, perform a fresh read-only diff/audit before continuing.

## Global Constraints

- Follow DZ workflow: AUDIT → DESIGN → IMPLEMENT → VERIFY → REGRESSION CHECK → COMMIT/PUSH → STAGE REPORT.
- Do not repeat or replace merged PR #102 Product Color Media architecture.
- No SQL/DDL, schema, RLS, policy, storage-bucket, trigger, index, checkout-function, or route-count changes are authorized by this Stage.
- If implementation reveals a real database limitation, stop and return to DESIGN before any database mutation.
- Never trust frontend seller ID, prior stock, cover ownership, color canonicalization, or grandfathering claims.
- Previous-stock/grandfathering decisions must use server-read `product_variants`.
- Existing checkout behavior remains authoritative: selected canonical color first media → `products.photo` fallback.
- Keep `product_video` in media inspection/registry/delete compatibility. Disable only creation of new seller video uploads.
- Preserve existing `video_url` values and buyer rendering.
- Do not add a browser Supabase client or new privileged frontend mutation path.
- Do not broaden into payments, tariffs, rebrand debt, Control Plane, category redesign, PDP redesign, or storage refactor.
- Start implementation changes from RED focused tests. Do not mask inherited baseline failures; prove differential versus current `main` when needed.
- Do not merge/deploy until focused verification, regression checks, changed-file audit, and Telegram Preview smoke are complete.

---

## Task 1: Define the framework-neutral color-stock media policy with RED tests

**Files:**
- Create: `bot/product_media_policy.py`
- Create: `tests/backend/test_product_media_policy.py`

**Purpose:** Keep aggregate color-stock and strict/grandfathered media requirements out of FastAPI adapters and frontend code.

- [ ] Add RED tests for these exact public helpers:

```python
def aggregate_color_stock(variants, color_options) -> dict[str, int]: ...
def required_color_media_on_create(variants, color_options) -> set[str]: ...
def required_color_media_on_update(previous_variants, requested_variants, color_options) -> set[str]: ...
def missing_required_color_media(required_colors, color_media) -> list[str]: ...
```

- [ ] Test `aggregate_color_stock`:
  - canonical colors matched case-insensitively;
  - stock summed across sizes for the same color;
  - missing/unknown/non-color rows ignored safely;
  - negative/malformed stock cannot create a positive requirement;
  - result keys use canonical `color_options` spelling/order.
- [ ] Test create policy:
  - requested aggregate stock `> 0` requires media;
  - aggregate stock `0` does not;
  - multiple sizes are summed before deciding.
- [ ] Test update grandfathering:
  - previous `> 0`, requested `> 0` does **not** become newly strict;
  - previous `0`, requested `> 0` is strict;
  - absent previous color, requested `> 0` is strict;
  - requested `0` is not strict;
  - case-only color spelling changes do not create a new color.
- [ ] Test missing-media helper returns canonical missing colors in stable canonical order and accepts only non-empty list galleries as present.
- [ ] Run RED:

```bash
python -m pytest tests/backend/test_product_media_policy.py -q
```

Expected: failure because the helper module does not exist.

- [ ] Implement the helper with no FastAPI, Supabase, storage, or HTTP dependencies.
- [ ] Run GREEN:

```bash
python -m pytest tests/backend/test_product_media_policy.py -q
```

Expected: all focused policy tests pass.

---

## Task 2: Refactor backend media validation for optional general photos and a true global cover

**Files:**
- Modify: `tests/backend/test_fastapi_product_mutation_service.py`
- Modify: `bot/fastapi_product_mutation_common.py`
- Modify: `bot/fastapi_product_create_service.py`
- Reuse: `bot/fastapi_product_color_media.py`
- Reuse: `bot/product_color_media.py`

**Current defect:** `_validated_product_media` forces `photo` into `photos[]`, requires a non-empty general gallery, and then rewrites `photo = photos[0]`.

- [ ] Add RED backend create tests proving:
  - `photos=[]` is valid when `color_media` contains an owned image and that image is `photo`;
  - global `photo` may be a color-media URL outside `photos[]`;
  - a product with no retained image anywhere is rejected;
  - a cover not present in retained `photos[] ∪ color_media` is rejected even if it merely looks like a URL;
  - foreign seller cover is rejected;
  - general gallery remains max five;
  - legacy `video_url` ownership validation remains unchanged.
- [ ] Run focused RED:

```bash
python -m pytest tests/backend/test_fastapi_product_mutation_service.py -q
```

Expected: new optional-general/global-cover tests fail while existing mutation tests remain green.

- [ ] Split general-media validation from cover resolution in `fastapi_product_mutation_common.py`. Use these exact responsibilities (names may remain private but must not be duplicated):

```python
def _validated_general_product_media(seller_id, photos, video_url, *, existing=None):
    # validates 0..5 general product_image URLs and legacy video compatibility
    # returns (normalized_photos, normalized_video_url)

def _validated_product_cover(seller_id, photo, photos, color_media, *, existing=None, allow_default=False):
    # retained image union = photos + iter_color_media_urls(color_media)
    # explicit cover must be a member of that union
    # create may default deterministically only when no explicit cover exists
```

- [ ] Do not treat seller ownership alone as sufficient for a cover: the cover must remain referenced by the product's retained gallery union.
- [ ] For create defaulting only: if `photo` is blank, choose first general photo; otherwise first color-media photo in canonical color order. If the union is empty, reject with `ProductMutationError(400, ..., code="PRODUCT_COVER_REQUIRED")`.
- [ ] In create service, validate in this order:
  1. normalized variants/colors;
  2. general photos/video;
  3. canonical seller-owned `color_media`;
  4. strict in-stock color-media requirement from Task 1;
  5. global cover against the final retained union;
  6. audit + insert + variant RPC as today.
- [ ] Use `COLOR_MEDIA_REQUIRED` for missing required color media and a clear Russian seller-facing message such as `Добавьте фото для цвета: Белый`.
- [ ] Keep product insert/variant replacement rollback behavior unchanged.
- [ ] Run GREEN:

```bash
python -m pytest tests/backend/test_product_media_policy.py tests/backend/test_product_color_media.py tests/backend/test_fastapi_product_mutation_service.py -q
```

---

## Task 3: Enforce authoritative update grandfathering from `product_variants`

**Files:**
- Modify: `tests/backend/test_fastapi_product_mutation_service.py`
- Modify: `bot/fastapi_product_update_service.py`
- Reuse: `bot/product_media_policy.py`
- Reuse: `bot/fastapi_product_mutation_common.py`

- [ ] Extend the backend FakeClient/fixtures so `product_variants` can be server-read and filtered by `product_id`/`seller_id` without trusting request payload state.
- [ ] Add RED tests:
  - metadata-only edit of a legacy in-stock color with no dedicated media still succeeds;
  - full inventory edit where legacy previous aggregate `> 0` stays `> 0` succeeds without forced media;
  - existing color previous `0` → requested `> 0` fails without dedicated photo;
  - newly added color requested `> 0` fails without dedicated photo;
  - adding the required dedicated photo makes those updates succeed;
  - previous state comes from server-read `product_variants`, not a spoofable frontend field;
  - case-only color spelling/canonicalization does not break grandfathering;
  - validation failure occurs before variant replacement RPC/product write.
- [ ] Run RED:

```bash
python -m pytest tests/backend/test_fastapi_product_mutation_service.py -q
```

- [ ] Add one private authoritative reader, preferably in `fastapi_product_update_service.py` unless reuse requires common placement:

```python
def _load_product_variants_sync(client, product_id, seller_id) -> list[dict]: ...
```

Select only fields needed for policy (`product_id,seller_id,color,stock`) and filter by verified product/seller identity.

- [ ] Only fetch previous variants when `replace_inventory` is true. A metadata-only edit must not introduce an unnecessary dependency or block legacy products.
- [ ] For inventory replacement:
  1. read/verify product ownership;
  2. read authoritative previous variants;
  3. normalize requested variants;
  4. compute effective canonical `color_media` (explicit validated mapping or preserved/pruned mapping);
  5. compute newly strict colors from previous vs requested variants;
  6. fail if any strict color lacks media;
  7. validate global cover against the final retained media union;
  8. only then execute variant RPC and product update.
- [ ] Preserve existing video URL when the client sends the existing value; do not create a new video attachment path.
- [ ] Run GREEN focused mutation tests.

---

## Task 4: Fail closed for new seller `product_video` uploads while preserving compatibility

**Files:**
- Modify: `tests/backend/test_fastapi_media_service.py`
- Modify: `tests/backend/test_fastapi_media_mutations.py`
- Modify: `bot/fastapi_media_service.py`
- Modify: `bot/fastapi_media_mutations.py`
- Do not remove: `product_video` from `bot/fastapi_media_inspection.py`

- [ ] Add RED service test: `prepare_media_upload_sync(... kind="product_video" ...)` raises before quota/storage registration with:
  - status `400`;
  - code `PRODUCT_VIDEO_UPLOAD_DISABLED`;
  - seller-safe message `Загрузка видео для товаров временно недоступна`.
- [ ] Add RED HTTP test: `/media/upload` with `X-Media-Kind: product_video` returns the same fail-closed contract before multipart inspection/storage work.
- [ ] Add/retain regression tests proving `product_image` and `shop_logo` upload paths are unchanged.
- [ ] Run RED:

```bash
python -m pytest tests/backend/test_fastapi_media_service.py tests/backend/test_fastapi_media_mutations.py -q
```

- [ ] Implement one shared guard in `fastapi_media_service.py`:

```python
PRODUCT_VIDEO_UPLOAD_DISABLED_CODE = "PRODUCT_VIDEO_UPLOAD_DISABLED"

def ensure_media_upload_kind_enabled(kind: str) -> None:
    if kind == "product_video":
        raise MediaMutationError(400, "Загрузка видео для товаров временно недоступна", code=PRODUCT_VIDEO_UPLOAD_DISABLED_CODE)
```

- [ ] Call the guard both:
  - at the start of trusted `prepare_media_upload_sync` so non-HTTP callers cannot bypass policy;
  - in `/media/upload` immediately after validating that the kind exists, before reading multipart bytes, for an efficient fail-closed HTTP path.
- [ ] Keep `MEDIA_KINDS["product_video"]`, MP4 inspection, existing media registry rows, delete/reference safety, and buyer video rendering intact.
- [ ] Run GREEN media tests including `test_fastapi_media_inspection.py` to prove old compatibility code was not removed.

---

## Task 5: Convert Seller Workspace to one explicit global cover and optional `Общие`

**Files:**
- Modify: `tests/e2e/product-color-media.spec.js`
- Modify: `tests/e2e/seller-image-pipeline.spec.js`
- Modify if fixture state is needed: `tests/e2e/seller-fixture.js`
- Modify: `webapp/js/seller-workspace-products.js`
- Modify: `webapp/css/seller-workspace-products.css`
- Modify: `webapp/js/frontend-composition.js` for seller asset cache-bust version only.

### RED seller contracts

- [ ] Change the image-pipeline cover regression so selecting the second general photo as cover:
  - moves the global cover badge/preview to that photo;
  - sends `photo = secondPhoto`;
  - keeps `photos = [firstPhoto, secondPhoto]` unchanged;
  - performs no upload for an existing URL.
- [ ] Add RED color-media E2E tests:
  - selecting a color photo as global cover does not move/copy it into `Общие`;
  - save sends `photo=<color photo>`, original optional `photos`, and canonical `color_media`;
  - exactly one visible photo across all scopes owns the `Обложка` state;
  - `Общие` may become empty and save still succeeds when a valid color cover/media exists;
  - deleting the current cover leaves no hidden fallback choice and save is blocked with `Выберите обложку товара` until another photo is explicitly chosen;
  - new product first added image may auto-become initial cover;
  - active newly strict color with no media displays `Нужно фото` and blocks save;
  - grandfathered legacy active color with no media remains saveable and is visually non-error/compatibility state;
  - stock-zero color with no media is optional;
  - AI request uses the selected global cover even when it comes from a color scope;
  - no seller MP4 picker/action is rendered;
  - an existing product `video_url` is preserved in the update payload without any new video upload request.
- [ ] Run RED:

```bash
npx playwright test tests/e2e/product-color-media.spec.js tests/e2e/seller-image-pipeline.spec.js --project=chromium-mobile
```

### Seller implementation

- [ ] Bump Seller Workspace build from `16.2I.4` to the next focused build, and update only the corresponding seller-products URL/data version in `frontend-composition.js` so Preview cannot serve stale JS/CSS.
- [ ] Remove `VIDEO_MAX_BYTES`, MP4 input/button/status, and the pending-video upload branch. Keep `editorState.videoUrl` initialized from an existing product and send it unchanged for compatibility.
- [ ] Add explicit editor cover state using stable media-item identity, e.g. `editorState.coverKey`.
- [ ] Add one helper that returns all retained editor media items across `Общие` and canonical color scopes without duplicating them.
- [ ] On existing product load, locate `product.photo` by URL across all scopes and assign that item's key as `coverKey`.
- [ ] If an old malformed product cover cannot be found in retained galleries, leave `coverKey` unset and require explicit seller choice before save; do not silently attach unrelated media.
- [ ] For a brand-new product only, when the first image item is added in any scope and no cover exists, assign it as initial cover.
- [ ] Replace current `makeCover(key)` reordering semantics with `setGlobalCover(key)` that only changes `coverKey`, updates the one global badge, preview, dirty state, and accessibility text.
- [ ] Removing the current cover sets `coverKey = null`; normal edits must not auto-promote another image.
- [ ] Update validation:
  - no requirement that `editorState.photos.length > 0`;
  - require a valid retained cover;
  - require media only for frontend-computed newly strict in-stock colors;
  - frontend readiness is UX only; backend remains authoritative.
- [ ] Compute seller UX strictness from the initial `variantsByProduct` snapshot versus current editor variant rows using case-insensitive canonical colors, matching backend semantics.
- [ ] Render compact scope status:
  - `Общие 0/5` optional;
  - active strict missing color: `Нужно фото`;
  - valid active color: success state;
  - grandfathered active old color without media: compatibility/soft state, not invalid.
- [ ] Upload pending general/color images through the existing Product Image Pipeline. After upload, resolve `coverKey` to the uploaded retained URL and send it as `photo`.
- [ ] Keep each gallery order independent. Global cover selection must never reorder `photos[]` or `color_media[color]`.
- [ ] Ensure obsolete-media cleanup retains the selected `photo` even when it is absent from `photos[]` and only referenced inside color media.
- [ ] Change the section copy from `Фото и видео` to photo-only wording and keep the existing Telegram-native visual language.
- [ ] Run GREEN seller Playwright tests on Chromium mobile.

---

## Task 6: Move AI description input from first general photo to the global cover

**Files:**
- Covered RED tests in: `tests/e2e/product-color-media.spec.js`
- Modify: `webapp/js/seller-workspace-products.js`

- [ ] Remove the current `editorState.photos[0]` precondition for AI generation.
- [ ] Resolve AI media from `editorState.coverKey`.
- [ ] If the cover is a pending/local image, prepare/upload it through the same existing safe Product Image Pipeline before `/generate-description`.
- [ ] If the cover is accepted legacy storage media, preserve the existing legacy-to-owned preparation behavior used by AI analysis.
- [ ] If no valid cover exists, do not call AI API; show a clear seller validation message.
- [ ] Re-run seller focused tests proving a color-scope global cover is the `photo_url` sent to `/generate-description`.

---

## Task 7: Put global cover first in initial Buyer PDP without changing selected-color behavior

**Files:**
- Modify: `tests/e2e/product-color-media.spec.js`
- Modify: `webapp/js/marketplace-app.js`

- [ ] Add RED buyer tests:
  - if `products.photo` is a color-derived cover and `photos=[]`, initial PDP still renders that cover before any color selection;
  - if `products.photo` is also present in `photos[]`, it appears once only;
  - cover is first, then remaining general photos in original order;
  - selecting a color with dedicated media still swaps to that color gallery;
  - grandfathered color without media falls back to the initial cover/general gallery;
  - existing global `video_url` behavior is unchanged;
  - cart/Buy Now selected-color image regression remains green.
- [ ] Run RED buyer portion of `product-color-media.spec.js`.
- [ ] Change the existing general-photo helper to construct a stable deduplicated list equivalent to:

```javascript
[product.photo, ...(Array.isArray(product.photos) ? product.photos : [])]
```

using existing safe-media URL normalization and preserving first occurrence/order.
- [ ] Do not auto-select a color to make media work.
- [ ] Do not change `/public/product-media`, catalog payload, selected-color hero semantics, fullscreen ownership, or checkout.
- [ ] Run GREEN buyer color-media and PDP regressions.

---

## Task 8: Extend existing Product Color Media CI instead of creating a duplicate workflow

**Files:**
- Modify: `.github/workflows/stage-product-color-media.yml`

- [ ] Add `stage/product-media-final-polish` to the existing push branch list.
- [ ] Add new paths if created:
  - `bot/product_media_policy.py`;
  - `tests/backend/test_product_media_policy.py`;
  - `bot/fastapi_product_mutation_common.py`;
  - `bot/fastapi_media_mutations.py`;
  - `tests/backend/test_fastapi_media_mutations.py`.
- [ ] Keep existing PR-to-main path coverage.
- [ ] Extend Python syntax command with the new helper and all directly changed backend files.
- [ ] Extend focused backend pytest command with `test_product_media_policy.py`, `test_fastapi_media_mutations.py`, and `test_fastapi_media_inspection.py` while keeping Product Color Media/delete safety/order/foundation/OpenAPI regressions.
- [ ] Keep canonical API inventory check. Expected route count remains 46; no OpenAPI/tooling manifest edits should be necessary.
- [ ] Keep existing Chromium buyer/seller focused suite and Product Image Pipeline/PDP regressions.
- [ ] Do not create a second permanent workflow for this polish Stage.

---

## Task 9: Local/focused verification before Preview

Run the exact focused verification set after implementation:

```bash
python -m py_compile \
  bot/product_media_policy.py \
  bot/product_color_media.py \
  bot/fastapi_product_color_media.py \
  bot/fastapi_product_mutation_common.py \
  bot/fastapi_product_create_service.py \
  bot/fastapi_product_update_service.py \
  bot/fastapi_media_service.py \
  bot/fastapi_media_mutations.py

python -m pytest \
  tests/backend/test_product_media_policy.py \
  tests/backend/test_product_color_media.py \
  tests/backend/test_product_color_media_delete_safety.py \
  tests/backend/test_fastapi_product_mutation_service.py \
  tests/backend/test_fastapi_media_service.py \
  tests/backend/test_fastapi_media_mutations.py \
  tests/backend/test_fastapi_media_inspection.py \
  tests/backend/test_fastapi_order_mutation_service.py \
  -q

node --check webapp/js/seller-workspace-products.js
node --check webapp/js/marketplace-app.js
node --check webapp/js/frontend-composition.js

npx playwright test \
  tests/e2e/product-color-media.spec.js \
  tests/e2e/seller-image-pipeline.spec.js \
  tests/e2e/product-page-post-merge-polish.spec.js \
  --project=chromium-mobile
```

- [ ] Run Product Color Media workflow-equivalent foundation/OpenAPI/Schemathesis tests and `python scripts/tooling_openapi_contract_regression_check.py`.
- [ ] Confirm no SQL file was added/modified and no Supabase mutation occurred.
- [ ] If any global/backend gate is already red on `main`, run the same exact command on current `main` and record test-identity differential; new bad failures must be empty.

---

## Task 10: iPhone/Telegram Preview verification

- [ ] Run focused WebKit/iPhone emulation:

```bash
npx playwright test \
  tests/e2e/product-color-media.spec.js \
  tests/e2e/seller-image-pipeline.spec.js \
  --project=webkit-iphone
```

- [ ] Produce/use Vercel Preview for the Stage branch.
- [ ] Real Telegram/iPhone smoke must verify:
  1. existing legacy seller product opens and can save a metadata-only edit without forced color photos;
  2. `Общие` can be empty when valid color media/cover exists;
  3. global cover can be selected from a color scope and remains catalog/PDP cover after reload;
  4. switching buyer color still swaps gallery correctly;
  5. a newly activated color with no photo is blocked with clear UX;
  6. no seller video-upload control exists;
  7. one existing legacy-video product still renders its video on buyer PDP;
  8. no horizontal overflow, broken sheet, stale cache, or Telegram BackButton/navigation regression.
- [ ] Because backend validation changes, frontend-only Preview is not enough: verify candidate backend tests/health before production promotion.

---

## Task 11: Regression check, changed-file audit, and release boundary

- [ ] Compare Stage branch against current `main`; review every changed file.
- [ ] Expected implementation scope is limited to:
  - `bot/product_media_policy.py`;
  - `bot/fastapi_product_mutation_common.py`;
  - `bot/fastapi_product_create_service.py`;
  - `bot/fastapi_product_update_service.py`;
  - `bot/fastapi_media_service.py`;
  - `bot/fastapi_media_mutations.py`;
  - `webapp/js/seller-workspace-products.js`;
  - `webapp/css/seller-workspace-products.css`;
  - `webapp/js/marketplace-app.js`;
  - `webapp/js/frontend-composition.js`;
  - focused backend/E2E tests and fixture only where required;
  - `.github/workflows/stage-product-color-media.yml`;
  - this plan/spec documentation.
- [ ] `fastapi_product_delete_service.py`, checkout SQL/functions, `fastapi_server.py`, OpenAPI manifests, `dz-buyer-product.js`, storage schema, and RLS should remain unchanged unless a verified regression proves otherwise. Any surprise change requires explicit review.
- [ ] Re-run Stage 17.7 Supabase hardening read-only gate if current CI still includes it; do not mutate DB.
- [ ] Verify canonical API inventory still reports 46 operations.
- [ ] Confirm there is no new frontend service-role/Supabase mutation path and no seller-ID authority moved into browser state.
- [ ] Only after verification, finalize the agreed code/test/workflow set for PR/merge. Do not leave partial unrelated changes outside the Stage set.

---

## Task 12: Production rollout and Stage report

After merge approval:

- [ ] Deploy trusted backend because product mutation validation and media upload policy changed.
- [ ] Verify production `/health/live` and readiness/canonical runtime status.
- [ ] Verify production seller product update for a safe legacy case and a strict newly-sellable-color rejection/acceptance path.
- [ ] Verify production buyer catalog/PDP global cover and selected-color gallery.
- [ ] Verify the existing legacy-video product still renders; do not upload a new video.
- [ ] Verify current old products continue using general-photo fallback where color media is absent.
- [ ] Produce Stage report with:
  - what changed;
  - what was verified;
  - security/regression risks closed;
  - inherited/remaining issues;
  - next Stage.

## Completion Definition

The Stage is complete only when all of these are proven:

- `Общие` is optional;
- one global cover is independent of gallery order and may come from any photo scope;
- global cover always references retained product media;
- newly sellable colors require their own photo under trusted backend authority;
- already-active legacy colors remain editable through server-derived grandfathering;
- seller AI uses the true global cover;
- seller cannot create new product videos through UI or trusted backend;
- existing video compatibility remains intact;
- Buyer PDP starts with global cover + deduplicated general photos and still swaps to selected-color media;
- cart/Buy Now/checkout image authority remains unchanged;
- media delete/reference safety remains fail-closed;
- no SQL/RLS/storage/schema change occurred;
- focused tests, CI regressions, iPhone/Telegram Preview smoke, changed-file audit, and production verification are complete.