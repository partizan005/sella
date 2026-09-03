# DZ Product Media Final Polish — Design

Date: 2026-09-03
Stage branch: `stage/product-media-final-polish`
Status: approved in chat; implementation not started

## 1. Goal

Finalize the DZ V1 product-media contract on top of the already merged Product Color Media Stage without rebuilding its architecture.

The final model must let a seller:

- keep general photos optional;
- choose one global product cover from any product photo, including a color-specific gallery;
- keep up to five photos per color;
- require a dedicated photo for newly sellable colors;
- stop uploading new seller videos in V1;
- preserve existing products and existing videos without regression.

This Stage is a contract and UX refinement of PR #102, not a replacement for Product Color Media.

## 2. Confirmed current state

Read-only audit on 2026-09-03 confirmed:

- PR #102 `DZ Product Color Media` is merged into `main`.
- `products.color_media` already exists as `jsonb NOT NULL DEFAULT '{}'` with `products_color_media_object_check`.
- `products.photo` is the current global/catalog cover.
- `products.photos[]` is the current general gallery.
- `products.color_media[color]` stores dedicated color galleries.
- `product_variants` remains the exact size + color + stock authority.
- buyer PDP lazy-loads color media and switches galleries after color selection.
- cart / Buy Now preserve the chosen-color display image.
- checkout derives the authoritative order-item photo server-side from canonical color media, then falls back to `products.photo`.
- seller media is server-owned, seller-scoped, registered and quota-limited.
- media deletion/reference safety already scans `color_media`.
- seller UI and backend currently require at least one general photo.
- seller UI currently treats index 0 inside each active gallery as `Обложка`, so the visual label is scope-local rather than a true product-level cover.
- seller video upload is still active for MP4 up to 25 MB.
- AI description generation currently depends on the first general photo.

Live Supabase read-only counts at audit time:

- 16 products total;
- 1 product with non-empty `color_media`;
- 1 product with non-empty `video_url`;
- 16/16 products with legacy `photo`;
- 16/16 products with legacy `photos[]`;
- 16/16 current covers are members of their current general `photos[]` gallery.

## 3. Final V1 media contract

The existing columns remain the only product-media data model:

```text
products.photo       -> one global product cover
products.photos[]    -> optional general gallery, 0..5 photos
products.color_media -> optional per-color galleries, 0..5 photos per color
products.video_url   -> legacy compatibility only; no new seller video uploads in V1
```

No `cover_url`, `cover_scope`, new media table, new storage bucket, new product-media RPC, or second color authority is introduced.

### Product-level invariants

1. Every newly created product must have at least one product image somewhere across `photo`, `photos[]`, and `color_media`.
2. Every product must have one valid global cover in `products.photo`.
3. `products.photo` may reference an image present in either the general gallery or any canonical color gallery.
4. `products.photo` no longer has to be `photos[0]` or even be present in `photos[]`.
5. General photos are optional.
6. A canonical color may have up to five dedicated photos.
7. Product variants remain the sole stock authority.
8. Existing video references remain readable and deletable through existing compatibility paths.

Example valid final product:

```text
photo  = brown-1.jpg
photos = []

color_media:
  Коричневый -> brown-1.jpg, brown-2.jpg, brown-3.jpg
  Белый      -> white-1.jpg, white-2.jpg
  Чёрный     -> black-1.jpg, black-2.jpg
```

## 4. Global cover semantics

The seller chooses a single product-level cover independently from gallery order.

`Сделать обложкой` on a photo sets that photo as the intended global `products.photo`. It must not reorder unrelated galleries merely to express cover state.

Only one photo across all scopes displays the global `Обложка` state.

The first image inside a color gallery remains that color's default gallery image for selected-color presentation, but it is not automatically the global product cover.

### Seller state

The editor should maintain an explicit in-memory cover reference, for example by media-item identity / URL, rather than deriving global cover from `editorState.photos[0]`.

Before save, the selected cover must resolve to a valid retained image URL after pending uploads complete.

If the seller removes the current cover:

- the editor must immediately require another cover before save;
- it must not silently assign an unrelated image behind the seller's back during normal editing;
- for legacy compatibility on initial load, the existing `product.photo` remains the selected cover.

For a brand-new product, the first uploaded image may be selected as the initial cover automatically because no prior seller choice exists yet. The seller can change it explicitly afterward.

## 5. General gallery UX

Rename the conceptual section from mandatory `general product photos` to optional `Общие` scope.

Purpose of `Общие`:

- packaging;
- sole / details;
- size chart;
- lifestyle image;
- angles that are not specific to a color.

`Общие` must allow 0..5 photos.

The seller is never required to duplicate a color image into `Общие` just to create a marketplace cover.

## 6. Color-gallery requirement

For the final V1 contract, a newly sellable color must have at least one dedicated color photo.

### New product

For each canonical color whose aggregate requested variant stock is greater than zero:

```text
color_media[color] must contain at least one photo
```

A color whose aggregate requested stock is zero may have zero photos.

### Existing product compatibility

Current DZ inventory predates the strict color-photo rule, so the Stage must not make ordinary edits to old products impossible.

Grandfathering rule:

- an already-existing canonical color that already had aggregate stock > 0 before the edit may remain without dedicated color media;
- a newly added canonical color with requested aggregate stock > 0 must have at least one dedicated photo;
- an existing canonical color whose previous aggregate stock was 0 and whose requested aggregate stock becomes > 0 must have at least one dedicated photo;
- an existing grandfathered color that stays > 0 may still be edited without forcing an immediate media migration;
- once dedicated media exists, normal media validation applies.

Case-only canonicalization changes do not create a new color.

This is compatibility, not a second permanent contract for new data.

## 7. Backend validation architecture

Keep validation server-authoritative.

### Product media validator

Refine the existing media validator so that:

- `photos` must still be an array and remain capped at five;
- zero general photos are valid;
- each general photo must remain seller-owned or preserved legacy media;
- `photo` is validated independently as the global cover;
- `photo` must resolve to a retained valid product image from either `photos[]` or `color_media` after canonical color-media validation;
- arbitrary foreign/external cover URLs remain rejected;
- create rejects a product with no retained images at all;
- update preserves compatibility for existing accepted media exactly as today.

Do not duplicate seller-ownership logic in the frontend.

### Color-stock media validator

Use one framework-neutral helper to compute aggregate stock per canonical color from normalized requested variants.

On create, validate all in-stock colors.

On update, compare requested aggregate stock against the authoritative pre-update `product_variants` snapshot before replacing inventory. The compatibility decision must be made from server-read state, never frontend claims.

The variant replacement itself remains under the existing canonical product-variant database contract.

## 8. Seller status UX

Media-scope tabs should communicate readiness without creating visual noise.

Recommended semantics:

```text
Общие       0/5
Коричневый  3/5  ✓
Белый       0/5  Нужно фото
Чёрный      2/5  ✓
```

`Нужно фото` appears only when that color is subject to the new strict rule and its requested aggregate stock is > 0 with no dedicated photo.

A grandfathered old in-stock color may show a softer compatibility state such as `Без фото · старый товар`, but it must not present the product as invalid when save is allowed.

The final wording may be shortened for mobile density; semantics are mandatory, exact copy is not.

## 9. AI description behavior

AI description must no longer depend on `editorState.photos[0]`.

The AI source becomes the selected global cover.

If the cover is a new local image, it is prepared/uploaded through the same existing image pipeline before AI analysis.

If the cover is an accepted legacy storage image, preserve the current safe legacy-to-owned preparation behavior before AI use.

If no valid cover exists, AI generation is unavailable with a clear seller-facing validation message.

## 10. Buyer catalog and PDP behavior

Catalog/search/home/favorites continue to use `products.photo` as the global cover. No new catalog payload is needed.

### Initial PDP gallery

Before a color is selected, construct the initial photo list as:

```text
products.photo
  + products.photos[]
  -> remove duplicates while preserving order
```

This guarantees that a cover chosen from a color gallery is still visible on initial PDP even when `photos[]` is empty.

### Selected color

When a canonical color is selected:

1. stock/variant selection behaves exactly as today;
2. if dedicated color photos exist, render that color gallery;
3. first dedicated color photo becomes the selected-color hero;
4. if color media is absent because of a grandfathered legacy product, fall back to the initial/general cover gallery;
5. swipe, dots, fullscreen, adaptive hero behavior and explicit media-change events remain intact.

No color is auto-selected merely for media presentation.

## 11. Cart, Buy Now and checkout

Buyer snapshot helper continues to prefer:

```text
selected color first photo
  -> products.photo
  -> first products.photos[]
  -> null
```

No cart schema change is required.

The authoritative checkout database function already prefers canonical selected-color media and falls back to `products.photo`. That behavior is already compatible with the new global-cover contract and does not require SQL/DDL changes.

## 12. Seller video upload removal

V1 stops accepting new seller product videos.

### Seller frontend

Remove from the seller editor:

- MP4 file input;
- `Выбрать MP4-видео` action;
- new-video filename/status UI;
- seller-side video size/type upload branch;
- video-specific dirty-state for newly chosen files.

Existing `video_url` data must still be loaded as compatibility metadata when needed for retention/deletion logic, but it is not exposed as a new-upload flow.

### Trusted backend

New `/media/upload` requests with seller media kind `product_video` must fail closed.

This prevents an old/custom client from bypassing the seller UI and continuing to create new product videos.

Existing registered video assets and existing `products.video_url` values remain valid compatibility data.

### Buyer

Do not remove buyer rendering of existing `video_url` in this Stage. Existing products with video continue to work.

### Future

A later Stage may re-enable video as a Pro feature or with dedicated quotas. No V1 code should promise that entitlement now.

## 13. Media cleanup and deletion

Keep the existing media reference safety introduced by Product Color Media.

Required invariants after this Stage:

- a global cover referenced only by `products.photo` cannot be deleted;
- a general photo referenced by `photos[]` cannot be deleted;
- a color photo referenced only inside `color_media` cannot be deleted;
- an existing video referenced by `video_url` cannot be deleted as an unreferenced asset;
- product deletion returns the deduplicated union of global cover, general photos, color photos and legacy video for cleanup after product deletion succeeds.

When seller save succeeds, obsolete-media cleanup must not delete the selected cover merely because it is outside `photos[]`.

## 14. Database / SQL plan

No SQL or DDL is required.

Specifically, this Stage does not:

- add or drop columns;
- alter `products.color_media`;
- change `product_variants` schema;
- add tables, indexes, triggers or policies;
- change RLS;
- change storage buckets;
- alter the checkout function.

If implementation discovers a genuine database constraint that makes the approved contract impossible, stop and return to DESIGN before any SQL is executed.

## 15. Security boundaries

- Seller identity remains server-resolved from verified Telegram initData.
- Never trust seller ID, cover ownership, canonical colors, previous stock or grandfathering status from frontend state.
- Product-media ownership remains checked by trusted backend policy.
- Variant stock authority remains `product_variants`.
- Buyer cart image is presentation only; checkout remains server-authoritative.
- New `product_video` upload is rejected by trusted backend, not merely hidden in UI.
- Existing service-role/server credentials remain server-only.
- No new browser Supabase mutation path is introduced.

## 16. Expected implementation touch points

Likely frontend:

- `webapp/js/seller-workspace-products.js`
- `webapp/css/seller-workspace-products.css`
- `webapp/js/marketplace-app.js`

Likely backend/domain:

- `bot/fastapi_product_mutation_common.py`
- `bot/fastapi_product_create_service.py`
- `bot/fastapi_product_update_service.py`
- `bot/fastapi_media_service.py`
- potentially a small focused framework-neutral product-media / variant-media helper if required to keep validation isolated

Focused tests:

- existing Product Color Media backend tests;
- seller Product Image Pipeline regressions;
- seller workspace media E2E/contracts;
- buyer PDP color-media E2E/contracts;
- media upload/delete safety tests;
- product mutation tests;
- checkout regressions proving no behavior loss.

Do not broaden into unrelated PDP redesign, storage refactor, rebrand cleanup, tariff work, payments, categories or admin Control Plane work.

## 17. TDD / verification contract

Implementation starts with failing focused tests.

### Backend contracts

- create accepts `photos=[]` when a valid color photo exists and is chosen as cover;
- create rejects a product with no image anywhere;
- cover may be a seller-owned color-media URL outside `photos[]`;
- foreign/unretained cover is rejected;
- general gallery remains capped at five;
- color gallery remains capped at five;
- create rejects a new in-stock color with no dedicated photo;
- create allows stock=0 color with no dedicated photo;
- update allows grandfathered old in-stock color without media to remain in stock;
- update requires media when an existing color transitions 0 -> >0;
- update requires media for a newly added in-stock color;
- compatibility comparison uses authoritative server-read previous variants;
- new `product_video` upload is rejected;
- existing `video_url` can be preserved on product update;
- media delete remains fail-closed for cover/general/color/video references;
- product deletion includes the complete deduplicated media set.

### Frontend contracts

- `Общие` can be empty;
- one global cover exists across all scopes;
- `Сделать обложкой` on a color photo does not move it into `Общие`;
- deleting current cover forces explicit replacement before save;
- media tabs show correct strict/legacy readiness state;
- AI description uses global cover from either scope;
- seller editor has no new video-upload control;
- seller save sends `photo`, optional `photos`, `color_media`, and preserves existing `video_url` compatibility as required;
- initial PDP shows cover first and deduplicated general photos next;
- selected color still swaps to dedicated gallery;
- grandfathered color still falls back safely;
- cart / Buy Now keep selected-color image behavior.

### Regression checks

At minimum rerun:

- Product Color Media focused suite;
- Product Image Pipeline focused suite;
- Buyer PDP Post-Merge Polish focused suite;
- Stage 17.7 Supabase Hardening read-only gate if it is still part of current repo CI;
- full backend differential versus current `main` if baseline failures remain;
- Vercel Preview build;
- real Telegram/iPhone smoke for seller editor and buyer PDP.

## 18. Rollout

Because no schema migration is required, rollout order is simpler:

1. implement and verify on Stage branch;
2. Vercel Preview + Telegram/iPhone seller/buyer smoke;
3. verify trusted backend candidate tests;
4. review full changed-file set and regression differential;
5. merge approved Stage;
6. deploy trusted backend because backend validation/media-upload behavior changes;
7. verify production backend health and seller media mutations;
8. verify production buyer catalog/PDP and one legacy video product;
9. verify no regression on current products using general-photo fallback.

Frontend-only Vercel promotion is not sufficient because the final contract includes backend mutation validation and server rejection of new videos.

## 19. Rollback

Rollback is code-only.

- no database rollback exists because no schema change is made;
- existing `photo`, `photos`, `color_media`, `video_url` data remain compatible with PR #102 behavior;
- if the new backend contract must be reverted, existing data still fits the old schema;
- do not delete color-media or video data during rollback.

## 20. Completion definition

This Stage is complete only when all of the following are true:

- `Общие` is optional;
- exactly one global cover can be chosen from any photo scope;
- newly sellable colors require their own photo;
- legacy in-stock colors remain editable through explicit grandfathering;
- AI uses the global cover;
- seller cannot upload new product videos through UI or trusted backend;
- existing videos continue to render;
- buyer initial and selected-color galleries behave correctly;
- cart and checkout image snapshots remain correct;
- media cleanup/reference safety remains fail-closed;
- focused + regression verification is green or any inherited baseline failures are proven unchanged relative to current `main`;
- changed-file audit is complete before commit/push/merge.
