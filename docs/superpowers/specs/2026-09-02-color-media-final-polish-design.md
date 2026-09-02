# DZ Color Media Final Polish — Design

Date: 2026-09-02
Base: `main` at `39e83e2153dc322a6e0163a798dc0a5ffc7ba7cf`
Status: design approved in chat; implementation not started

## 1. Goal

Finish the Product Color Media UX without changing the database schema or stock engine.

The final product contract is:

- every product has exactly one effective cover image;
- the cover may come from `photos[]` (General) or from any `color_media[color][]` gallery;
- `photos[]` becomes optional general-purpose media rather than the mandatory source of truth for the cover;
- every published color with total stock greater than zero must have at least one color-specific image;
- colors with zero stock do not require color-specific images;
- legacy products continue to render with the existing General/cover fallback until they are edited;
- new product-video uploads are disabled for now, while existing stored `video_url` values remain readable and preserved.

## 2. Why

For a marketplace, a buyer must see the exact sellable variant. If a color can be purchased but has no own image, falling back silently to unrelated General media can misrepresent the variant.

At the same time, forcing sellers to duplicate the same image in General and in a color gallery is unnecessary. A product cover is a merchandising choice, not a separate gallery.

Video adds storage, bandwidth, mobile upload failure modes, and Telegram WebView complexity while contributing less value than correct color imagery at DZ's current stage.

## 3. Current production audit

Current production already has:

- `products.photo` — catalog/PDP fallback cover;
- `products.photos[]` — General gallery;
- `products.color_media` — per-color galleries;
- `products.video_url` — global video;
- canonical `product_variants` with size/color/stock rows;
- seller color-photo scopes and buyer lazy color-gallery switching.

Current limitations:

1. `_validated_product_media()` requires at least one General photo and forces `photo = photos[0]`.
2. Seller save sends `photo: photos[0]`.
3. Seller AI description requires a General photo instead of the chosen cover.
4. No server-side rule requires media for a color that has stock.
5. `product_video` uploads are still allowed through seller UI and `/media/upload`.

Live data at design time:

- 16 products total;
- 1 product currently has `color_media`;
- 1 product currently has `video_url`;
- product 43 (`Кроссовки`) has stock: `Белый=4`, `Коричневый=3`, `Чёрный=2`;
- product 43 has color media for White and Black but not Brown, which reproduces the exact legacy fallback case.

## 4. Cover authority

`products.photo` remains the single persisted cover URL used by catalog/search/favorites and as PDP fallback.

It is no longer required to be present inside `products.photos[]`.

Allowed cover sources:

1. any validated General image in `photos[]`;
2. any validated image in `color_media`.

Seller UI exposes `Сделать обложкой` on every image in every media scope. The selected image receives the `Обложка` badge.

If the current cover image is deleted, the seller editor chooses the next deterministic fallback:

1. first remaining General image;
2. otherwise first image from the first canonical color gallery that contains media;
3. otherwise no cover, and save validation fails until an image is added.

Backend remains authoritative and validates that `photo` belongs to the union of the submitted General and color-media URLs.

## 5. General media semantics

`Общие` stays in the seller editor but becomes optional.

General media is intended for images not tied to one color, such as:

- packaging;
- sole/detail/material shots;
- size or fit reference;
- lifestyle image covering multiple variants.

A product may have zero General photos if it has a valid cover selected from a color gallery.

Buyer behavior before a color is selected remains stable: use the persisted cover / General fallback. After a mapped color is selected, its color gallery becomes active.

Legacy fallback remains: if an old published product has no gallery for a selected color, buyer may still see General/cover media instead of an empty gallery.

## 6. Stock-to-media publication rule

Stock and media remain independent authorities. Missing media never changes stock.

For a published product:

- sum stock across all SKU rows for each canonical color;
- if `color_stock > 0`, `color_media[color]` must contain at least one valid image;
- if `color_stock == 0`, color-specific media is optional.

For drafts (`extra_fields.is_published == false`), incomplete color media is allowed.

Frontend validation gives immediate seller feedback, but the same rule is enforced server-side so crafted requests cannot bypass it.

Update behavior:

- when variants are submitted, validate against the submitted canonical variant matrix;
- for metadata-only updates, backend reads current `product_variants` and validates the current stock-by-color before accepting a published state.

Legacy migration policy:

- existing published products are not bulk-unpublished or mutated;
- they continue to work with current buyer fallback;
- the next save of an incomplete published product is rejected until the seller either adds the missing color image(s) or saves the product as a draft.

Expected seller error example:

`Добавьте хотя бы одно фото для цвета «Коричневый»: этот вариант есть в наличии.`

## 7. Seller UX polish

Media tabs stay horizontal:

`Общие · Коричневый · Белый · Чёрный ...`

Each color tab shows photo count and stock context, e.g.:

- `Белый 2/5 · 4 шт`
- `Коричневый 0/5 · 3 шт` with warning state
- `Чёрный 0/5 · 0 шт` without required-media warning

The active media scope scrolls into view automatically so the last color is not visually clipped after selection.

When save is blocked, the editor activates/scrolls to the first in-stock color that lacks media.

`Цвет` on the buyer PDP becomes `Цвет: <selected color>` after selection, while remaining `Цвет` before selection.

## 8. AI description

AI description uses the effective selected cover image instead of requiring `editorState.photos[0]`.

This preserves AI description when General media is empty and the product cover comes from a color gallery.

No AI backend contract changes are required unless the current seller call hard-codes General media; implementation must reuse the existing image pipeline and selected cover URL/blob.

## 9. Video pause

V1 policy: no new seller product-video uploads.

Seller UI:

- remove/hide `Выбрать MP4-видео` and new-video controls;
- remove the ambiguous per-scope label `Видео уже загружено` from the color-media editor;
- existing video may be represented only as legacy compatibility text if needed, but cannot be replaced with a new upload.

Backend defense:

- `/media/upload` rejects `X-Media-Kind: product_video` with a stable product-video-disabled error before reading/uploading the body;
- create-product rejects a non-empty new `video_url`;
- update-product permits only the exact existing `video_url` value or `null` according to current legacy retention/removal policy; it must not accept a different newly assigned video URL.

Existing video compatibility:

- existing `video_url` rows are not deleted by this Stage;
- buyer can continue rendering an existing video;
- storage cleanup behavior for existing video remains unchanged.

No bucket/schema deletion is part of this Stage.

## 10. Backend design

No SQL/DDL migration.

Primary backend changes:

- extend product-media validation so General photos may be empty;
- validate cover against submitted General + validated color media;
- choose deterministic cover only when frontend omits it;
- add reusable `in_stock_colors` / publication-media validation based on canonical variants;
- use current variants from DB for metadata-only updates;
- disable new `product_video` uploads and assignments while preserving legacy values.

Security invariants remain unchanged:

- seller identity is re-resolved server-side;
- seller-owned media URL validation remains mandatory;
- frontend seller_id is never authoritative;
- stock authority remains `product_variants` + canonical replacement RPC;
- RLS remains defense-in-depth.

## 11. Buyer design

No new buyer data model or endpoint.

Existing lazy `color_media` behavior remains.

Only buyer polish:

- selected color label becomes explicit (`Цвет: Белый`);
- existing fallback remains only for legacy/incomplete products;
- catalog/search cards continue to use `products.photo`, which may now originate from any gallery.

## 12. Media cleanup

Media reference authority already checks `product.photo`, `photos`, `color_media`, and `video_url` paths from the preceding Product Color Media Stage.

Implementation must ensure seller cleanup retains the chosen cover even when it is not in General media and must not delete a color image still used as `products.photo`.

Deleting a cover image in the editor must first choose the next effective cover in local state before save/cleanup.

## 13. Error handling

Server error codes should distinguish:

- invalid cover media;
- required color media missing for an in-stock published color;
- product video upload disabled;
- product video assignment disabled.

Seller UI maps required-color-media errors to the relevant color scope rather than showing a generic toast only.

No frontend workaround may weaken backend validation.

## 14. Testing

TDD focused tests must cover at minimum:

Backend:

- General gallery may be empty when cover is in color media;
- cover may reference any submitted validated color-media URL;
- cover outside submitted media union is rejected;
- published in-stock color without media is rejected;
- zero-stock color without media is accepted;
- draft with in-stock color and missing media is accepted;
- metadata-only update cannot bypass stock/media publication rule;
- existing legacy video is preserved on update;
- new product video assignment/upload is rejected.

Seller E2E:

- `Общие` can be empty;
- cover can be selected from a color scope;
- cover survives save/reopen;
- deleting cover chooses deterministic next cover;
- in-stock missing color media blocks published save and focuses the missing scope;
- zero-stock color does not block save;
- draft can save incomplete media;
- active color tab scrolls into view;
- video upload control is absent;
- AI description can use a color-gallery cover.

Buyer E2E:

- catalog/PDP uses color-derived cover correctly;
- selected color label is explicit;
- legacy missing-color-media fallback remains stable;
- existing color gallery switching/cart snapshot/order authority remain regression-green.

## 15. Verification and rollout

Sequence:

1. RED focused tests.
2. Backend GREEN.
3. Seller GREEN.
4. Buyer polish GREEN.
5. Product Color Media permanent CI.
6. Full backend differential against current `main`, requiring `NEW_BAD=[]`.
7. Seller image-pipeline and canonical PDP regressions.
8. Draft PR + Vercel Preview.
9. Real Telegram/iPhone preview smoke.
10. Merge to `main`.
11. Production Vercel + Timeweb health/security smoke.
12. Real seller production smoke on product 43: Brown stock currently exists but has no media; verify save is blocked until a Brown image is added (or product becomes draft), then verify buyer color switching.

## 16. Non-goals

This Stage does not:

- change database schema;
- change stock quantities automatically;
- add per-color price/article/barcode/video;
- delete the existing video bucket;
- delete existing video files automatically;
- remove legacy buyer fallback;
- redesign the PDP or Seller Workspace;
- change checkout/order stock authority.
