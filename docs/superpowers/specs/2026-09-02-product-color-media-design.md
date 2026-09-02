# DZ Product Color Media / Variant Gallery — Design

Date: 2026-09-02
Stage branch: `stage/product-color-media`
Status: design approved in chat; implementation not started

## 1. Goal

Add marketplace-grade color-specific product media without rebuilding the existing SKU/inventory system.

For a product with multiple colors, the buyer can select a color and immediately see photos of that exact color. Size continues to control availability through the existing `product_variants` matrix. General product photos remain the fallback for legacy products and colors without dedicated media.

This is a commercial UX feature, not only visual polish: it reduces uncertainty about shade/appearance, makes apparel and footwear cards feel like a mature marketplace, and keeps multiple colors inside one strong product card instead of forcing duplicate listings.

## 2. Current state confirmed by audit

- `products.photo` stores the product cover.
- `products.photos` stores up to five general product photos.
- `products.colors` stores the color option list.
- `product_variants` is the authority for exact `size + color + stock` inventory.
- Buyer PDP currently changes selected color and SKU availability, but always renders the general product gallery.
- Seller Workspace currently manages one general photo collection plus one optional global video.
- Cart snapshots currently use the general product cover.
- Checkout is server-authoritative and writes order item snapshots itself; it currently stores the general `product.photo`.
- Media upload is already server-owned, seller-scoped, registered in `media_assets`, inspected, quota-limited, and audited.
- Product delete and media delete reference checks currently know only `photo`, `photos`, and `video_url`.
- The canonical HTTP policy already gates buyer `/public-*` reads to valid Telegram WebApp traffic; an unauthenticated `/public-catalog` request is intentionally rejected.
- The browser API client explicitly attaches `X-Telegram-Init-Data` only for known Telegram-only buyer read paths, so any new `/public-*` buyer read must be registered there as well as remaining covered by server middleware.
- Live Supabase audit on 2026-09-02 showed 16 products total, 12 with colors, and 7 with multiple colors.

## 3. Product principles

1. One product remains one listing.
2. Color changes the visual representation of that product.
3. Size and color continue to select the stock variant.
4. The buyer must still explicitly choose color before purchase; no automatic first-color selection.
5. Old products must continue to work unchanged.
6. Seller UX must expose business language only; no JSON or internal field names.
7. Backend remains authoritative for media ownership, canonical colors, checkout snapshots, and sensitive mutations.
8. Do not copy WB/Ozon internal complexity that DZ does not yet need.
9. Do not broaden the existing Telegram-only buyer read surface merely to support color media.

## 4. Chosen data model

Add one first-class JSONB field to `products`:

```text
products.color_media JSONB NOT NULL DEFAULT '{}'
```

Canonical shape:

```json
{
  "Чёрный": [
    "https://.../black-1.jpg",
    "https://.../black-2.jpg"
  ],
  "Белый": [
    "https://.../white-1.jpg"
  ]
}
```

Existing media fields remain authoritative for general presentation:

```text
photo       -> general cover
photos[]    -> general/fallback gallery
video_url   -> one global product video
color_media -> per-color photo galleries
```

`product_variants` is not changed. It remains the sole inventory authority.

### Why JSONB instead of a new table

A dedicated `product_color_media` table would add RLS, new joins, new CRUD paths, and more synchronization risk without a current business need for per-media rows. `color_media` is bounded presentation metadata on one product and is naturally replaced atomically with the product edit. A JSONB object is therefore the lowest-complexity model that still provides an explicit schema contract.

Do not store this data inside `extra_fields`; color media is core product behavior, not optional descriptive metadata.

## 5. Exact DDL plan

No SQL has been executed yet.

The schema migration will contain only this structural change:

```sql
ALTER TABLE public.products
ADD COLUMN color_media jsonb NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE public.products
ADD CONSTRAINT products_color_media_object_check
CHECK (jsonb_typeof(color_media) = 'object');
```

No new table, storage bucket, RLS policy, trigger, index, or product-variant column is required for V1.

The same migration set will update the existing checkout reservation database function so order item snapshots select the first photo for the canonical chosen color, falling back to `products.photo`. The active DZ RPC contract remains `dz_create_checkout_reservation`; the current compatibility implementation may continue delegating internally to the existing database function. This Stage does not broaden into brand-debt cleanup.

### Migration order

1. Add `products.color_media` and the object check.
2. Update checkout reservation snapshot logic with the backward-compatible fallback.
3. Verify the column, constraint, function definitions, and representative legacy rows.
4. Only then deploy backend/frontend code that writes or reads color media.

Old code safely ignores the new column, so schema-first rollout is compatible.

### Rollback posture

A code rollback does not require dropping the column. The new field can remain unused with default `{}`. The checkout function always falls back to the existing general cover, so rollback is non-destructive.

## 6. Server-side color-media validation

Use one canonical shape helper plus one product-mutation ownership validator. Create/update paths reuse them; validation logic must not be duplicated in HTTP adapters or frontend code.

Rules:

- Missing `color_media` on create means `{}`.
- Missing `color_media` on metadata-only update preserves the existing mapping.
- If an older client changes the color list while omitting `color_media`, mappings for still-valid colors are preserved and mappings for removed colors are pruned; stale unknown keys are not retained.
- A supplied value must be a JSON object.
- Maximum color keys: same canonical color option limit as the product editor/runtime, currently 40.
- Each key must resolve case-insensitively to exactly one canonical value from normalized `products.colors`.
- Unknown colors are rejected on explicit writes.
- Ambiguous duplicate keys after case-folding, such as `Black` and `black`, are rejected.
- Each value must be an array.
- Maximum five images per color.
- Duplicate URLs inside one color array are removed while preserving order.
- A URL may intentionally be reused across multiple colors.
- Every new URL must pass seller ownership validation as `product_image`; arbitrary external URLs are rejected.
- Existing previously accepted URLs may be preserved during updates using the same compatibility principle already applied to general product media.
- Empty arrays are normalized away; the final stored object contains only colors with at least one image.
- Global `photo/photos/video_url` keep their current validation and limits.
- At least one general product photo remains required. Color galleries are additional, not a replacement for the cover/fallback gallery.

Security property: the frontend may suggest a mapping, but it cannot grant itself access to foreign media or introduce a non-existent color.

## 7. Buyer read architecture: lazy color media

Do **not** add full `color_media` to the general `/public-catalog` payload.

Reason: a product may have multiple colors with up to five URLs each. Returning all color galleries for every catalog card would inflate initial Mini App payloads even though most products are never opened.

Add one safe-read path dedicated to an opened PDP:

```text
GET /public/product-media?product_id=<id>
```

It returns only sanitized media metadata needed by the product page:

```json
{
  "ok": true,
  "product_id": "123",
  "color_media": {
    "Чёрный": ["https://..."],
    "Белый": ["https://..."]
  }
}
```

Requirements:

- implemented through the existing `fastapi_safe_reads.py` + framework-neutral `fastapi_read_service.py` pattern;
- remains behind the same canonical Telegram-only HTTP gate as `/public-catalog` and `/public/home`; no new unauthenticated public surface is introduced;
- `webapp/js/api-client.js` adds `/public/product-media` to `TELEGRAM_ONLY_API_PATHS` so valid Mini App requests attach `X-Telegram-Init-Data` before reaching that server gate;
- uses its own IP rate-limit key through the existing safe-read limiter;
- product ID is validated before database access;
- product must exist, be published, and belong to an active seller;
- no seller-private fields are returned;
- errors fail contained without raw backend details;
- buyer caches the resolved mapping in memory per product ID for the session.

This preserves fast catalog startup and the existing buyer security boundary end-to-end.

## 8. Seller Workspace UX

The seller must not see `color_media` or JSON.

Inside the existing `Фото и видео` section, add photo scopes based on current product colors:

```text
Фото товара
[Общие] [Чёрный] [Белый] [Коричневый]
```

### General scope

- preserves the existing photo workflow;
- 1–5 general photos;
- first general photo remains the marketplace cover;
- existing crop/quality/image pipeline remains unchanged;
- global video remains global in V1;
- AI description continues using the general cover.

### Color scopes

- generated from the same normalized `Цвета` field used by variants;
- no second independent color list;
- 0–5 photos per color;
- reuse existing image preparation/upload pipeline;
- reordering within a color gallery works like the general gallery;
- no separate cover flag: the first image is the color cover.

### Removing a color

If a seller removes a color with dedicated photos, the editor must not silently discard the mapping. At save time, show one confirmation listing affected colors. On confirmation, prune those mappings and proceed. Removed uploads become eligible for cleanup only after the product update succeeds.

### Dirty state and cleanup

Editor fingerprint/dirty-state calculation, unsaved upload cleanup, post-save obsolete-media cleanup, and `originalMedia` tracking include all color-specific URLs.

## 9. Buyer PDP behavior

On product open:

1. render current product data and the general gallery immediately;
2. start lazy fetch of color media;
3. cache the result by product ID;
4. keep normal size/color selection usable while the media request is in flight.

On color selection:

1. set the canonical selected color;
2. refresh exact SKU availability exactly as today;
3. resolve that color's media from the loaded cache;
4. if dedicated photos exist, rebuild the gallery from those photos plus the global video;
5. move the visible hero to the first color photo so the visual change is immediate;
6. if no dedicated photos exist, use general `photos[]` fallback;
7. preserve swipe, dots, fullscreen, and adaptive hero aspect behavior;
8. dispatch `dz:buyer-product-media-changed` so presentation adapters can resync without MutationObserver healing.

If the buyer taps a color before lazy media is loaded, stock selection succeeds immediately. General media remains visible until the response arrives; if the same product/color is still selected, the gallery switches once.

No color is auto-selected on initial PDP open.

### Ownership boundary

- `marketplace-app.js` remains business/interaction authority for selected color and gallery content.
- `dz-buyer-product.js` remains presentation authority and reacts to explicit events only.
- no duplicate media-selection business logic in the presentation adapter.

## 10. Cart and Buy Now snapshots

Use one buyer helper for the chosen variant display image:

```text
first photo in color_media[selectedColor]
    -> product.photo
    -> first product.photos[]
    -> null
```

When Add to Cart or Buy Now starts from a PDP whose color media is loaded, persist that resolved image in the item snapshot.

Catalog refresh must not overwrite a colored item's stored variant image merely because `color_media` is lazy and absent from the main catalog payload. Legacy cart rows without a variant image continue to fall back to the general cover.

Client-side snapshots are presentation only; checkout never trusts a client-provided photo for the authoritative order record.

## 11. Authoritative order snapshot

Checkout already canonicalizes product, seller, size, color, price, and stock server-side. Extend the existing database checkout snapshot logic to choose the photo after color canonicalization:

```text
canonical color
  -> products.color_media[canonical color]
  -> first non-empty array item if present
  -> products.photo fallback
```

Write the result to `orders.items[].photo` with existing name/price/size/color snapshot data.

This ensures My Orders, seller order views, and historical order snapshots show the selected visual variant, while the client cannot inject a fake photo URL. No new order column is required.

## 12. Media reference safety and deletion

Color-specific URLs may exist only inside `products.color_media`; both existing reference paths must be extended.

### Product deletion

`fastapi_product_delete_service.py` must:

- select `color_media` with existing media fields;
- collect all nested image URLs;
- deduplicate general photos, color photos, and video;
- return the complete cleanup set after successful product deletion.

### Individual media deletion

`_media_url_is_referenced_sync` must scan `color_media` in addition to `photo`, `photos`, and `video_url`.

A color photo still referenced by any seller product must return `Media is still in use` and must not be deleted.

## 13. Backward compatibility

The feature is additive.

Legacy product:

```text
color_media = {}
```

Behavior stays identical to today.

Product with a color but no dedicated gallery:

```text
selected color -> general photos fallback
```

Old seller clients omitting `color_media` preserve still-valid mappings. Old cart rows remain readable. Checkout of products without color media still writes `product.photo` exactly as before.

## 14. Scope boundaries for V1

Included:

- up to five photos per color;
- general fallback gallery;
- lazy Telegram-gated PDP media read;
- seller assignment UI;
- server validation;
- PDP gallery switching;
- cart/buy-now display snapshot;
- server-authoritative order photo snapshot;
- media reference/delete safety;
- legacy compatibility;
- Telegram/iPhone Preview smoke.

Excluded:

- different prices by color;
- per-color video;
- per-color descriptions;
- per-color article/barcode;
- new inventory engine;
- new storage bucket;
- second color authority;
- broad NEVO/DZ compatibility cleanup;
- unrelated PDP redesign.

## 15. Expected code/schema touch points

Schema/database:

- `sql/20260902_stage_product_color_media.sql` — add `products.color_media`, constraint, and update checkout snapshot function.

Backend/domain:

- `bot/product_color_media.py` — framework-neutral shape/canonicalization/URL-flattening helpers.
- `bot/fastapi_product_mutation_common.py`
- `bot/fastapi_product_create_service.py`
- `bot/fastapi_product_update_service.py`
- `bot/fastapi_product_delete_service.py`
- `bot/fastapi_media_service.py`
- `bot/fastapi_read_service.py`
- `bot/fastapi_safe_reads.py`
- `bot/fastapi_server.py` — canonical route metadata/version only because the new GET route increases the native surface.

API-contract metadata affected by the added safe GET:

- `tooling/fastapi-migration-status.json`
- `tooling/api-contract-surface.json`
- `openapi/dz-api-safe.openapi.json`
- `tests/backend/test_fastapi_foundation.py`
- `tests/backend/test_openapi_contract.py`

Frontend:

- `webapp/js/api-client.js` — register the new buyer read in the existing Telegram-only request-header allowlist.
- `webapp/js/seller-workspace-products.js`
- `webapp/css/seller-workspace-products.css`
- `webapp/js/marketplace-app.js`
- `webapp/js/dz-buyer-product.js`
- no permanent MutationObserver.

Tests additionally include focused product mutation, media delete, safe read, checkout, API-client Telegram gating, seller editor, PDP, cart/buy-now, and legacy regressions.

## 16. Test strategy

### Backend RED/GREEN contracts

- valid canonical mapping accepted;
- unknown color rejected;
- case-fold duplicate keys rejected;
- foreign seller media rejected;
- more than five photos per color rejected;
- metadata-only update preserves mapping;
- old-client color removal prunes removed-color mapping;
- explicit `{}` clears mapping;
- media delete refuses a URL referenced only by `color_media`;
- product delete includes color-only URLs;
- product-media read hides unpublished/inactive products;
- product-media route is rejected by the same Telegram-only HTTP gate as `/public-catalog` when called outside valid Telegram context;
- safe API/OpenAPI manifest includes the new GET route without mutation/webhook expansion;
- checkout chooses first canonical color photo;
- checkout falls back to general photo when mapping is absent.

### Frontend RED/GREEN contracts

- API client attaches `X-Telegram-Init-Data` for `/public/product-media` through the same Telegram-only path mechanism as the existing catalog/home reads;
- seller tabs derive from the same color options;
- each color maintains independent ordered media;
- removing a mapped color requires confirmation before save;
- legacy product editor still loads/saves normally;
- PDP initially shows general gallery;
- choosing a mapped color changes hero/gallery;
- choosing an unmapped color preserves general fallback;
- choosing color before lazy fetch completion does not delay SKU selection and switches only if the same selection remains active;
- size/stock behavior does not regress;
- fullscreen/swipe/dots work with active color gallery;
- cart and buy-now retain selected color image;
- cart refresh does not clobber variant image.

### Verification

- targeted Python/backend suite;
- focused Playwright suite;
- existing product image pipeline suite;
- canonical PDP regression;
- relevant full backend differential against current `main` if baseline failures remain;
- Supabase schema/function verification after migration;
- Supabase security/performance advisors after DDL;
- Vercel Preview READY;
- Timeweb backend health after required deploy;
- real Telegram/iPhone Preview smoke with one multi-color product;
- light and dark theme visual check.

## 17. Security and regression risks

### Foreign media injection
Mitigation: server validates every new URL against seller-owned product image storage/accepted existing media.

### Unknown/stale color mappings
Mitigation: canonical case-insensitive resolution; explicit unknown mappings fail, old-client omitted mappings are pruned to still-valid colors.

### Buyer read surface accidentally broadened
Mitigation: `/public/product-media` remains covered by the existing Telegram-only `/public-*` HTTP gate, and the browser client sends Telegram initData for that path through the existing allowlist mechanism; both halves get regression coverage.

### Catalog payload growth
Mitigation: lazy PDP-only media read; do not add full mapping to general catalog.

### Broken storage cleanup
Mitigation: extend both reference checking and product-delete media collection before seller writes are enabled.

### Cart snapshot regression
Mitigation: preserve variant image snapshots during catalog refresh and cover with regression tests.

### Checkout trust regression
Mitigation: client never controls authoritative order photo; database derives it from canonical product/color state.

### Existing products break after migration
Mitigation: non-null default `{}`, fallback behavior, schema-first rollout, update-omission preservation.

### Scope creep into SKU architecture
Mitigation: `product_variants` remains untouched.

## 18. Implementation order after spec approval

1. Write the detailed implementation plan from this spec.
2. Add RED tests for pure color-media contracts and backend persistence/security.
3. Prepare and review the exact migration file; apply only the already-approved DDL/function change to live Supabase, then verify.
4. Implement backend validation, safe lazy read, media reference safety, and checkout integration.
5. Update FastAPI/API-contract route metadata and browser Telegram-only request wiring for the new safe GET surface.
6. Implement Seller Workspace color media scopes.
7. Implement Buyer PDP lazy media loading/switching and cart/buy-now snapshots.
8. Run focused and differential verification.
9. Create/maintain Draft PR.
10. Deploy Preview/backend only when required by the Stage plan.
11. Run real Telegram/iPhone smoke.
12. Regression check.
13. Inspect and commit/push the complete agreed file set.
14. Stage report.
